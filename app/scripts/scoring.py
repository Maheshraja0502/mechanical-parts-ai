from typing import List, Tuple

from scripts.schemas import BucketStatus, CandidatePart, LLMSpecDecision, MatchStatus
from scripts.spec_validation import compatible_candidates, is_catalog_query


def validate_and_score(
    decision: LLMSpecDecision,
    candidates: List[CandidatePart],
    normalized_query: str,
) -> Tuple[MatchStatus, float, BucketStatus, CandidatePart | None]:
    """Validate the LLM choice against stated specs and score only applicable data."""
    if not is_catalog_query(normalized_query):
        return "NO MATCH", 0.0, "LOW_MATCH", None

    compatible = compatible_candidates(normalized_query, candidates)
    if not compatible:
        top_score = candidates[0].score if candidates else 0.0
        return "NO MATCH", round(min(max(top_score, 0.0) * 45.0, 45.0), 1), "LOW_MATCH", None

    selected = next(
        (candidate for candidate in compatible if candidate.part_code == decision.part_code),
        compatible[0],
    )

    # Multiple candidates satisfy everything the customer actually stated.
    # Missing, unrequested properties do not reduce confidence in a match, but
    # they do make the result ambiguous and require reviewer attention.
    if len(compatible) > 1 or decision.match_status == "AMBIGUOUS":
        score = min(82.0, max(72.0, 72.0 + selected.score * 8.0))
        return "AMBIGUOUS", round(score, 1), "REVIEW", selected

    # A sole candidate that satisfies every explicit, recognized requirement is
    # a valid match even if the model omitted its code or emitted a contradictory
    # NO MATCH verdict. Similarity adjusts the score without counting absent or
    # inapplicable fields as failures.
    score = min(99.0, max(90.0, 85.0 + selected.score * 14.0))
    return "EXACT", round(score, 1), "HIGH_MATCH", selected
