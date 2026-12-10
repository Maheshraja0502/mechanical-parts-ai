

# FastAPI endpoints (/upload-invoice, /match, /compare, /review/confirm)

from contextlib import asynccontextmanager
import logging
from typing import List
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from scripts.database import get_connection, init_db_and_seed
from graph.workflow import specmatch_graph
from scripts.schemas import (
    ExtractedLineItem,
    InvoiceProcessResponse,
    MatchRequest,
    MatchResponse,
    ReviewConfirmationRequest,
    SearchMode,
)
import warnings
import os

warnings.filterwarnings("ignore", message="Found .* in available_models, but type is unknown")
from fastapi.middleware.cors import CORSMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db_and_seed()
    yield


app = FastAPI(title="SpecMatch Mechanical Parts API", version="1.1.0", lifespan=lifespan)
logger = logging.getLogger(__name__)



frontend_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,"
        "http://127.0.0.1:5174,https://desktop-fumfibm.tail1ad156.ts.net",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/upload-invoice", response_model=InvoiceProcessResponse)
async def upload_and_process_invoice(
    file: UploadFile = File(...),
    mode: SearchMode = Form("hybrid_llm"),
    top_k: int = Form(6),
):
    file_bytes = await file.read()
    try:
        state_out = specmatch_graph.invoke(
            {
                "file_bytes": file_bytes,
                "filename": file.filename or "invoice.pdf",
                "mode": mode,
                "top_k": top_k,
                "invoice_number": None,
                "vendor_name": None,
                "line_items": [],
                "processed_items": [],
            }
        )
    except Exception as exc:
        logger.exception("Invoice processing failed.")
        raise HTTPException(
            status_code=503,
            detail="Invoice processing is temporarily unavailable. Check the backend log for the upstream error.",
        ) from exc

    items: List[MatchResponse] = state_out["processed_items"]
    high_cnt = sum(1 for i in items if i.bucket == "HIGH_MATCH")
    review_cnt = sum(1 for i in items if i.bucket == "REVIEW")
    low_cnt = sum(1 for i in items if i.bucket == "LOW_MATCH")

    return InvoiceProcessResponse(
        invoice_number=state_out.get("invoice_number"),
        vendor_name=state_out.get("vendor_name"),
        total_items=len(items),
        high_confidence_count=high_cnt,
        needs_review_count=review_cnt,
        low_confidence_count=low_cnt,
        items=items,
    )


def run_single_match(query: str, mode: SearchMode, top_k: int = 6) -> MatchResponse:
    state_out = specmatch_graph.invoke(
        {
            "file_bytes": None,
            "filename": None,
            "mode": mode,
            "top_k": top_k,
            "invoice_number": None,
            "vendor_name": None,
            "line_items": [ExtractedLineItem(line_number=1, description=query)],
            "processed_items": [],
        }
    )
    return state_out["processed_items"][0]


@app.post("/match", response_model=MatchResponse)
def match_part(req: MatchRequest):
    try:
        return run_single_match(query=req.query, mode=req.mode, top_k=req.top_k)
    except Exception as exc:
        logger.exception("Part matching failed for mode %s.", req.mode)
        raise HTTPException(
            status_code=503,
            detail="Part matching is temporarily unavailable. Check backend DNS/connectivity and logs.",
        ) from exc


@app.post("/compare", response_model=List[MatchResponse])
def compare_four_approaches(query: str, top_k: int = 6):
    modes: List[SearchMode] = ["keyword", "vector", "hybrid", "hybrid_llm"]
    results: List[MatchResponse] = []
    for mode in modes:
        try:
            results.append(run_single_match(query=query, mode=mode, top_k=top_k))
        except Exception:
            logger.exception("Compare mode %s failed.", mode)
            results.append(
                MatchResponse(
                    line_number=1,
                    quantity=None,
                    query=query,
                    normalized_query=query.strip().lower(),
                    mode=mode,
                    part_code=None,
                    matched_description=None,
                    match_status="NO MATCH",
                    confidence_score=0.0,
                    bucket="LOW_MATCH",
                    reason="This mode could not reach its matching service; check the backend log.",
                    missing_specifications=[],
                    conflicting_specifications=[],
                    candidates=[],
                )
            )
    return results


@app.post("/review/confirm")
def confirm_mapping(req: ReviewConfirmationRequest):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO confirmed_mappings (invoice_id, raw_query, normalized_query, part_code, reviewer_note)
                VALUES (%s, %s, %s, %s, %s);
                """,
                (req.invoice_id, req.raw_query, req.normalized_query, req.part_code, req.reviewer_note),
            )
        conn.commit()
    return {"saved": True, "part_code": req.part_code}
