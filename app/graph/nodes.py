
import json
from typing import List
from google.genai import types
from scripts.config import settings
from scripts.database import get_gemini_client
from scripts.extractor import extract_invoice_line_items
from graph.state import InvoiceWorkflowState
from scripts.retrieval import hybrid_search, keyword_search, normalize_description, vector_search
from scripts.schemas import CandidatePart, ExtractedLineItem, LLMSpecDecision, MatchResponse, SearchMode
from scripts.scoring import validate_and_score
from scripts.prompt import EXTRACTION_SYSTEM_PROMPT



def _reason_with_gemini(
    user_query: str,
    normalized_query: str,
    candidates: List[CandidatePart],
) -> LLMSpecDecision:
    client = get_gemini_client()
    prompt = json.dumps(
        {
            "user_query": user_query,
            "normalized_query": normalized_query,
            "candidates": [c.model_dump() for c in candidates],
        }
    )
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=EXTRACTION_SYSTEM_PROMPT,
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=LLMSpecDecision,
        ),
    )
    if response.parsed is not None:
        return LLMSpecDecision.model_validate(response.parsed)
    return LLMSpecDecision.model_validate_json(response.text or "{}")


def extract_invoice_node(state: InvoiceWorkflowState) -> dict:
    # Step 2: If a file was uploaded, parse PDF / Excel / Image into line items
    filename = state.get("filename")
    file_bytes = state.get("file_bytes")
    if file_bytes and filename:
        extracted = extract_invoice_line_items(file_bytes, filename)
        return {
            "invoice_number": extracted.invoice_number,
            "vendor_name": extracted.vendor_name,
            "line_items": extracted.line_items,
        }
    return {}


def _match_single_line_item(item: ExtractedLineItem, mode: SearchMode, top_k: int) -> MatchResponse:
    # Step 3: Normalize descriptions
    normalized_q = normalize_description(item.description)

    # Step 4: Retrieve candidate parts
    if mode == "keyword":
        candidates = keyword_search(normalized_q, top_k=top_k)
    elif mode == "vector":
        candidates = vector_search(normalized_q, top_k=top_k)
    else:
        candidates = hybrid_search(normalized_q, top_k=top_k)

    # Pure retrieval comparison modes (without LLM reasoning)
    if mode != "hybrid_llm":
        if not candidates or candidates[0].score < 0.15:
            return MatchResponse(
                line_number=item.line_number,
                quantity=item.quantity,
                query=item.description,
                normalized_query=normalized_q,
                mode=mode,
                part_code=None,
                matched_description=None,
                match_status="NO MATCH",
                confidence_score=25.0,
                bucket="LOW_MATCH",
                reason=f"Top {mode} retrieval score was below threshold.",
                missing_specifications=[],
                conflicting_specifications=[],
                candidates=candidates,
            )
        top = candidates[0]
        score = round(min(top.score * 100.0, 99.0), 1)
        bucket = "HIGH_MATCH" if score >= 90.0 else ("REVIEW" if score >= 60.0 else "LOW_MATCH")
        return MatchResponse(
            line_number=item.line_number,
            quantity=item.quantity,
            query=item.description,
            normalized_query=normalized_q,
            mode=mode,
            part_code=top.part_code,
            matched_description=top.description,
            match_status="EXACT" if score >= 85.0 else "AMBIGUOUS",
            confidence_score=score,
            bucket=bucket,
            reason=f"Selected via {mode} retrieval rank #1.",
            missing_specifications=[],
            conflicting_specifications=[],
            candidates=candidates,
        )

    # Steps 5 & 6: LLM specification comparison & reasoning
    if not candidates:
        decision = LLMSpecDecision(
            part_code=None,
            match_status="NO MATCH",
            reason="No candidate parts retrieved from master catalog.",
        )
    else:
        decision = _reason_with_gemini(
            user_query=item.description,
            normalized_query=normalized_q,
            candidates=candidates,
        )

    # Step 7: Backend validation & weighted scoring
    status, score, bucket, selected_part = validate_and_score(decision, candidates)
    return MatchResponse(
        line_number=item.line_number,
        quantity=item.quantity,
        query=item.description,
        normalized_query=normalized_q,
        mode=mode,
        part_code=selected_part.part_code if selected_part else None,
        matched_description=selected_part.description if selected_part else None,
        match_status=status,
        confidence_score=score,
        bucket=bucket,
        reason=decision.reason,
        missing_specifications=decision.missing_attributes,
        conflicting_specifications=decision.conflicting_attributes,
        candidates=candidates,
    )


def match_line_items_node(state: InvoiceWorkflowState) -> dict:
    results: List[MatchResponse] = []
    for item in state["line_items"]:
        results.append(_match_single_line_item(item, state["mode"], state["top_k"]))
    return {"processed_items": results}