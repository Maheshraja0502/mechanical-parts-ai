import re
from typing import List
from scripts.database import get_connection, get_embedding
from scripts.schemas import CandidatePart


def normalize_description(text: str) -> str:
    s = text.lower().strip()
    replacements = [
        (r"\bss\s*316\b", "stainless steel 316"),
        (r"\bss\s*304\b", "stainless steel 304"),
        (r"\b304\s*ss\b", "stainless steel 304"),
        (r"\b316\s*ss\b", "stainless steel 316"),
        (r"\bfull\s*thread(ed)?\b", "fully threaded"),
        (r"\bhalf\s*thread(ed)?\b", "partially threaded"),
        (r"\bpartial\s*thread(ed)?\b", "partially threaded"),
        (r"\bnitrile(\s*rubber)?\b", "nbr"),
        (r"\bviton\b", "fkm"),
        (r"\binner\s*diameter\b", "id"),
        (r"\bcross[-\s]*section\b", "cross-section"),
        (r"\bhardness\s*(\d+)\b", r"\1 shore a"),
        (r"\bzinc\s*(coating|plated)\b", "zinc plated"),
        (r"\bblack\s*oxide\b", "black oxide coated"),
        (r"\b(mm|cm)\b", lambda m: f" {m.group(1)}"),
    ]
    for pattern, repl in replacements:
        s = re.sub(pattern, repl, s)
    s = re.sub(r"\s*[×x*]\s*", " × ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def keyword_search(normalized_query: str, top_k: int = 6) -> List[CandidatePart]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    part_code,
                    part_type,
                    description,
                    ts_rank_cd(search_tsv, plainto_tsquery('english', %s)) AS rank_score
                FROM parts
                WHERE search_tsv @@ plainto_tsquery('english', %s)
                ORDER BY rank_score DESC
                LIMIT %s;
                """,
                (normalized_query, normalized_query, top_k),
            )
            rows = cur.fetchall()
    return [
        CandidatePart(
            part_code=r[0],
            part_type=r[1],
            description=r[2],
            score=round(float(r[3] or 0.0), 4),
        )
        for r in rows
    ]


def vector_search(normalized_query: str, top_k: int = 6) -> List[CandidatePart]:
    query_vec = get_embedding(normalized_query)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    part_code,
                    part_type,
                    description,
                    1 - (embedding <=> %s::vector) AS cosine_sim
                FROM parts
                ORDER BY embedding <=> %s::vector
                LIMIT %s;
                """,
                (query_vec, query_vec, top_k),
            )
            rows = cur.fetchall()
    return [
        CandidatePart(
            part_code=r[0],
            part_type=r[1],
            description=r[2],
            score=round(max(0.0, float(r[3] or 0.0)), 4),
        )
        for r in rows
    ]


def hybrid_search(normalized_query: str, top_k: int = 6, rrf_k: int = 60) -> List[CandidatePart]:
    kw_results = keyword_search(normalized_query, top_k=top_k * 2)
    vec_results = vector_search(normalized_query, top_k=top_k * 2)

    scores: dict[str, float] = {}
    parts_map: dict[str, CandidatePart] = {}

    for rank, item in enumerate(kw_results, start=1):
        parts_map[item.part_code] = item
        scores[item.part_code] = scores.get(item.part_code, 0.0) + 1.0 / (rrf_k + rank)

    for rank, item in enumerate(vec_results, start=1):
        parts_map[item.part_code] = item
        scores[item.part_code] = scores.get(item.part_code, 0.0) + 1.0 / (rrf_k + rank)

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    max_rrf = ranked[0][1] if ranked else 1.0

    output: List[CandidatePart] = []
    for code, rrf_score in ranked:
        part = parts_map[code]
        output.append(
            CandidatePart(
                part_code=part.part_code,
                part_type=part.part_type,
                description=part.description,
                score=round(rrf_score / max_rrf, 4),
            )
        )
    return output