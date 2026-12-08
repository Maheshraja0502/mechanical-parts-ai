from typing import List
import warnings

warnings.filterwarnings("ignore", message="Found .* in available_models, but type is unknown")
import psycopg # type: ignore
from pgvector.psycopg import register_vector
from scripts.config import settings
from scripts.seed_data import MASTER_PARTS
from google import genai
from pydantic import SecretStr
from langchain_google_genai import GoogleGenerativeAIEmbeddings

_embeddings_client: GoogleGenerativeAIEmbeddings | None = None
_embedding_dim: int | None = None


_gemini_client: genai.Client | None = None


def get_gemini_client() -> genai.Client:
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = genai.Client(api_key=settings.gemini_api_key)
    return _gemini_client


def get_embeddings_client() -> GoogleGenerativeAIEmbeddings | None:
    global _embeddings_client
    if not settings.gemini_api_key:  # or settings.google_api_key
        return None
    if _embeddings_client is None:
        _embeddings_client = GoogleGenerativeAIEmbeddings(
            model=settings.gemini_embedding_model,  # e.g. "gemini-embedding-2-preview"
            api_key=SecretStr(settings.gemini_api_key),
            output_dimensionality= settings.embedding_dimensions,
        )
    return _embeddings_client

def get_embedding(text: str) -> List[float]:
    emb_client = get_embeddings_client()
    if emb_client is None:
        raise ValueError("NVIDIA_API_KEY is not configured; cannot generate embeddings.")
    return emb_client.embed_query(text)


def detect_embedding_dim() -> int:
    global _embedding_dim
    if _embedding_dim is None:
        vec = get_embedding("Hex head bolt, M10 x 50 mm, stainless steel 304")
        _embedding_dim = len(vec)
    return _embedding_dim


def get_connection() -> psycopg.Connection:
    conn = psycopg.connect(settings.psycopg_url)
    register_vector(conn)
    return conn


def init_db_and_seed() -> None:
    with psycopg.connect(settings.psycopg_url, autocommit=True) as setup_conn:
        setup_conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    dim = detect_embedding_dim()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS parts (
                    part_code TEXT PRIMARY KEY,
                    part_type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    search_tsv TSVECTOR GENERATED ALWAYS AS (
                        to_tsvector('english', coalesce(part_code, '') || ' ' || coalesce(part_type, '') || ' ' || coalesce(description, ''))
                    ) STORED,
                    embedding VECTOR({dim})
                );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_parts_tsv ON parts USING GIN (search_tsv);")

            # HNSW supports up to 768 dimensions for standard vector indexes
            if dim <= 768:
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_parts_embedding
                    ON parts USING hnsw (embedding vector_cosine_ops);
                """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS confirmed_mappings (
                    id SERIAL PRIMARY KEY,
                    invoice_id TEXT,
                    raw_query TEXT NOT NULL,
                    normalized_query TEXT NOT NULL,
                    part_code TEXT REFERENCES parts(part_code),
                    reviewer_note TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)

            for item in MASTER_PARTS:
                vec = get_embedding(item["description"])
                cur.execute(
                    """
                    INSERT INTO parts (part_code, part_type, description, embedding)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (part_code) DO UPDATE SET
                        part_type = EXCLUDED.part_type,
                        description = EXCLUDED.description,
                        embedding = EXCLUDED.embedding;
                    """,
                    (item["part_code"], item["part_type"], item["description"], vec),
                )
        conn.commit()