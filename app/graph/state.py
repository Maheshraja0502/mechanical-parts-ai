# LangGraph state (supports single query or full invoice batch)
from typing import List, Optional, TypedDict
from scripts.schemas import ExtractedLineItem, MatchResponse, SearchMode


class InvoiceWorkflowState(TypedDict):
    # Input options: either raw uploaded file OR pre-populated line_items
    file_bytes: Optional[bytes]
    filename: Optional[str]
    mode: SearchMode
    top_k: int

    # Step 2 output
    invoice_number: Optional[str]
    vendor_name: Optional[str]
    line_items: List[ExtractedLineItem]

    # Steps 3-7 output
    processed_items: List[MatchResponse]