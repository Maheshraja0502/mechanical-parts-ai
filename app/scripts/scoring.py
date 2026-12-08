# Step 7: Deterministic spec validation & weighted scoring
from typing import List, Tuple
from scripts.schemas import BucketStatus, CandidatePart, LLMSpecDecision, MatchStatus

ATTRIBUTE_WEIGHTS = {
    "part_type": 0.15,
    "dimensions": 0.30,
    "material": 0.25,
    "grade_tolerance": 0.20,
    "thread_finish": 0.10,
}


def validate_and_score(
    decision: LLMSpecDecision,
    candidates: List[CandidatePart],
) -> Tuple[MatchStatus, float, BucketStatus, CandidatePart | None]:
    candidate_map = {c.part_code: c for c in candidates}
    selected_part = candidate_map.get(decision.part_code) if decision.part_code else None
    status: MatchStatus = decision.match_status

    if decision.part_code and selected_part is None:
        status = "NO MATCH"

    if status == "NO MATCH" or selected_part is None:
        top_sim = candidates[0].score if candidates else 0.0
        score = round(min(top_sim * 40.0, 45.0), 1)
        return "NO MATCH", score, "LOW_MATCH", None

    matched_keys = {k.lower() for k in decision.matched_attributes}
    raw_score = 0.0
    for attr_key, weight in ATTRIBUTE_WEIGHTS.items():
        if any(attr_key.split("_")[0] in mk for mk in matched_keys):
            raw_score += weight * 100.0

    if matched_keys and raw_score == 0.0:
        raw_score = min(len(matched_keys) * 20.0, 95.0)

    conflict_penalty = len(decision.conflicting_attributes) * 25.0
    missing_penalty = len(decision.missing_attributes) * 15.0
    final_score = max(0.0, min(100.0, round(raw_score - conflict_penalty - missing_penalty, 1)))

    if status == "AMBIGUOUS":
        final_score = min(final_score if final_score > 0 else 72.0, 82.0)
        return "AMBIGUOUS", final_score, "REVIEW", selected_part

    if decision.conflicting_attributes:
        return "NO MATCH", min(final_score, 45.0), "LOW_MATCH", None

    if final_score >= 90.0 and not decision.missing_attributes:
        bucket: BucketStatus = "HIGH_MATCH"
    elif final_score >= 60.0:
        bucket = "REVIEW"
    else:
        bucket = "LOW_MATCH"

    return status, final_score, bucket, selected_part