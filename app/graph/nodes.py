
import json
import logging
import math
from typing import List, Optional
from google.genai import types
from scripts.config import settings
from scripts.database import get_gemini_client
from scripts.extractor import extract_invoice_line_items
from graph.state import InvoiceWorkflowState
from scripts.retrieval import hybrid_search, keyword_search, normalize_description, vector_search
from scripts.schemas import CandidatePart, ExtractedLineItem, LLMSpecDecision, MatchResponse, SearchMode
from scripts.scoring import validate_and_score
from scripts.spec_validation import (
    compatible_candidates,
    infer_missing_specifications,
    is_catalog_query,
)
from scripts.prompt import MATCHING_SYSTEM_PROMPT


logger = logging.getLogger(__name__)


def _reason_with_gemini(
    user_query: str,
    normalized_query: str,
    candidates: List[CandidatePart],
) -> Optional[LLMSpecDecision]:
    try:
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
                system_instruction=MATCHING_SYSTEM_PROMPT,
                temperature=0.0,
                response_mime_type="application/json",
                response_schema=LLMSpecDecision,
            ),
        )
        if response.parsed is not None:
            return LLMSpecDecision.model_validate(response.parsed)
        return LLMSpecDecision.model_validate_json(response.text or "{}")
    except Exception:
        logger.exception("Gemini part-matching call failed; returning a review result.")
        return None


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

    def no_match(reason: str, score: float = 0.0) -> MatchResponse:
        return MatchResponse(
            line_number=item.line_number,
            quantity=item.quantity,
            query=item.description,
            normalized_query=normalized_q,
            mode=mode,
            part_code=None,
            matched_description=None,
            match_status="NO MATCH",
            confidence_score=round(score, 1),
            bucket="LOW_MATCH",
            reason=reason,
            missing_specifications=[],
            conflicting_specifications=[],
            candidates=candidates,
        )

    if not is_catalog_query(normalized_q):
        return no_match("The query does not contain a recognizable mechanical-part specification.")

    compatible = compatible_candidates(normalized_q, candidates)
    if not compatible:
        top_score = candidates[0].score if candidates else 0.0
        return no_match(
            "No catalog candidate satisfies all explicit specifications.",
            min(max(top_score, 0.0) * 45.0, 45.0),
        )

    # Non-LLM modes rank retrieval candidates, but only candidates that satisfy
    # explicit identifiers and specifications can be returned as a match.
    if mode != "hybrid_llm":
        top = compatible[0]

        if mode == "keyword":
            # ts_rank_cd is typically around 0.1 for a strong full-text match;
            # convert that scale to a display score without using a vector cutoff.
            score = 100.0 * (1.0 - math.exp(-30.0 * max(top.score, 0.0)))
            is_exact = len(compatible) == 1 and top.score >= 0.03
        else:
            score = min(top.score * 100.0, 99.0)
            retrieval_margin = (
                candidates[0].score - candidates[1].score
                if len(candidates) > 1
                else candidates[0].score
            )
            is_exact = (
                len(compatible) == 1
                and candidates[0].part_code == top.part_code
                and top.score >= 0.78
                and retrieval_margin >= 0.025
            )

        if len(compatible) > 1:
            status = "AMBIGUOUS"
            score = min(score, 82.0)
        elif is_exact:
            status = "EXACT"
        elif top.score >= (0.03 if mode == "keyword" else 0.60):
            status = "AMBIGUOUS"
            score = min(score, 82.0)
        else:
            return no_match(f"Top {mode} candidate did not meet the absolute relevance threshold.", score)

        missing = infer_missing_specifications(normalized_q, compatible) if status == "AMBIGUOUS" else []
        reason = (
            f"Multiple candidates satisfy the stated specifications. Clarify: {', '.join(missing)}."
            if status == "AMBIGUOUS" and missing
            else f"Selected the only candidate satisfying the explicit specifications via {mode} search."
            if status == "EXACT"
            else f"The top {mode} candidates are too close to call an exact match; manual review is needed."
        )
        return MatchResponse(
            line_number=item.line_number,
            quantity=item.quantity,
            query=item.description,
            normalized_query=normalized_q,
            mode=mode,
            part_code=top.part_code,
            matched_description=top.description,
            match_status=status,
            confidence_score=round(score, 1),
            bucket="HIGH_MATCH" if status == "EXACT" else "REVIEW",
            reason=reason,
            missing_specifications=missing,
            conflicting_specifications=[],
            candidates=compatible,
        )

    # Ambiguous and no-match cases can be decided from explicit constraints and
    # catalog variants; avoid spending an LLM call when it cannot resolve them.
    if len(compatible) > 1:
        missing = infer_missing_specifications(normalized_q, compatible)
        reason = (
            f"Multiple candidates satisfy the stated specifications. Clarify: {', '.join(missing)}."
            if missing
            else "Multiple candidates satisfy the stated specifications; manual review is needed."
        )
        return MatchResponse(
            line_number=item.line_number,
            quantity=item.quantity,
            query=item.description,
            normalized_query=normalized_q,
            mode=mode,
            part_code=compatible[0].part_code,
            matched_description=compatible[0].description,
            match_status="AMBIGUOUS",
            confidence_score=78.0,
            bucket="REVIEW",
            reason=reason,
            missing_specifications=missing,
            conflicting_specifications=[],
            candidates=compatible,
        )

    decision = _reason_with_gemini(
        user_query=item.description,
        normalized_query=normalized_q,
        candidates=candidates,
    )
    if decision is None:
        selected = compatible[0]
        return MatchResponse(
            line_number=item.line_number,
            quantity=item.quantity,
            query=item.description,
            normalized_query=normalized_q,
            mode=mode,
            part_code=selected.part_code,
            matched_description=selected.description,
            match_status="AMBIGUOUS",
            confidence_score=65.0,
            bucket="REVIEW",
            reason=f"Gemini verification failed after retry; candidate {selected.part_code} needs review.",
            missing_specifications=[],
            conflicting_specifications=[],
            candidates=compatible,
        )

    status, score, bucket, selected_part = validate_and_score(decision, candidates, normalized_q)
    missing = (
        infer_missing_specifications(normalized_q, compatible)
        if status == "AMBIGUOUS"
        else []
    )
    reason_mentions_part = bool(
        selected_part and selected_part.part_code.lower() in decision.reason.lower()
    )
    if status == "NO MATCH":
        reason = "No catalog candidate satisfies all explicit specifications."
    elif status == "AMBIGUOUS":
        reason = (
            f"Multiple candidates satisfy the stated specifications. Clarify: {', '.join(missing)}."
            if missing
            else decision.reason
        )
    elif not reason_mentions_part and decision.part_code != (selected_part.part_code if selected_part else None):
        reason = (
            f"{selected_part.part_code} is the only candidate satisfying the explicit specifications."
            if selected_part
            else decision.reason
        )
    else:
        reason = decision.reason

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
        reason=reason,
        missing_specifications=missing,
        conflicting_specifications=decision.conflicting_attributes if status == "NO MATCH" else [],
        candidates=compatible if status != "NO MATCH" else candidates,
    )


def match_line_items_node(state: InvoiceWorkflowState) -> dict:
    results: List[MatchResponse] = []
    for item in state["line_items"]:
        results.append(_match_single_line_item(item, state["mode"], state["top_k"]))
    return {"processed_items": results}
