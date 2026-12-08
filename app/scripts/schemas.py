# Pydantic schemas (Invoice line items + LLM decisions + API responses)

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

SearchMode = Literal["keyword", "vector", "hybrid", "hybrid_llm"]
MatchStatus = Literal["EXACT", "AMBIGUOUS", "NO MATCH"]
BucketStatus = Literal["HIGH_MATCH", "REVIEW", "LOW_MATCH"]


class ExtractedLineItem(BaseModel):
    line_number: int
    description: str
    quantity: Optional[float] = None
    unit_price: Optional[float] = None


class ExtractedInvoice(BaseModel):
    invoice_number: Optional[str] = None
    vendor_name: Optional[str] = None
    line_items: List[ExtractedLineItem] = Field(default_factory=list)


class CandidatePart(BaseModel):
    part_code: str
    part_type: str
    description: str
    score: float = 0.0
    
    
class LLMSpecDecision(BaseModel):
    part_code: Optional[str] = None
    match_status: MatchStatus
    matched_attributes: List[str] = Field(
        default_factory=list,
        description="List of matched specification names/values, e.g. ['part_type: bolt', 'diameter: M10']",
    )
    conflicting_attributes: List[str] = Field(default_factory=list)
    missing_attributes: List[str] = Field(default_factory=list)
    candidate_codes: List[str] = Field(default_factory=list)
    reason: str    


class MatchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    mode: SearchMode = "hybrid_llm"
    top_k: int = Field(default=6, ge=1, le=20)


class MatchResponse(BaseModel):
    line_number: int = 1
    quantity: Optional[float] = None
    query: str
    normalized_query: str
    mode: SearchMode
    part_code: Optional[str]
    matched_description: Optional[str]
    match_status: MatchStatus
    confidence_score: float
    bucket: BucketStatus
    reason: str
    missing_specifications: List[str]
    conflicting_specifications: List[str]
    candidates: List[CandidatePart]


class InvoiceProcessResponse(BaseModel):
    invoice_number: Optional[str]
    vendor_name: Optional[str]
    total_items: int
    high_confidence_count: int
    needs_review_count: int
    low_confidence_count: int
    items: List[MatchResponse]


class ReviewConfirmationRequest(BaseModel):
    invoice_id: Optional[str] = None
    raw_query: str
    normalized_query: str
    part_code: str
    reviewer_note: Optional[str] = None