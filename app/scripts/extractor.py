# # Step 1-2 PDF (PyMuPDF), Excel



import io
import json
from pathlib import Path
from typing import List
# import PyMuPDF
import pymupdf
# import fitz
import pandas as pd
import pytesseract # type: ignore
from PIL import Image
from google.genai import types
from scripts.config import settings
from scripts.schemas import ExtractedInvoice, ExtractedLineItem
from scripts.prompt import EXTRACTION_SYSTEM_PROMPT

from scripts.database import get_gemini_client


pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"




def _extract_from_excel(file_bytes: bytes, filename: str) -> ExtractedInvoice:
    ext = Path(filename).suffix.lower()
    if ext == ".csv":
        df_raw = pd.read_csv(io.BytesIO(file_bytes), header=None)
    else:
        df_raw = pd.read_excel(io.BytesIO(file_bytes), header=None)

    # Locate the table header row containing 'description' or 'item'
    header_idx = 0
    for position, (_, row) in enumerate(df_raw.iterrows()):
        row_text = " ".join(str(v).lower() for v in row.values if pd.notna(v))
        if any(k in row_text for k in ["description", "part", "item", "particulars"]):
            header_idx = position
            break

    df = df_raw.iloc[header_idx + 1 :].copy()
    df.columns = [str(c).strip().lower() for c in df_raw.iloc[header_idx].values]

    desc_col = next((c for c in df.columns if any(k in c for k in ["desc", "item", "part", "particular"])), None)
    qty_col = next((c for c in df.columns if any(k in c for k in ["qty", "quantity", "nos", "count"])), None)
    price_col = next((c for c in df.columns if any(k in c for k in ["price", "rate", "unit"])), None)

    if desc_col is None:
        # Fallback: pass serialized sheet text to LLM parser
        raw_text = df_raw.dropna(how="all").to_string(index=False)
        return _parse_text_with_llm(raw_text)

    items: List[ExtractedLineItem] = []
    for i, (_, row) in enumerate(df.iterrows(), start=1):
        desc = str(row.get(desc_col, "")).strip()
        if not desc or desc.lower() in {"nan", "none", "total", "subtotal", "grand total"}:
            continue

        qty = None
        if qty_col and pd.notna(row.get(qty_col)):
            try:
                qty = float(str(row.get(qty_col)).replace(",", "").strip())
            except ValueError:
                qty = None

        unit_price = None
        if price_col and pd.notna(row.get(price_col)):
            try:
                unit_price = float(str(row.get(price_col)).replace(",", "").strip())
            except ValueError:
                unit_price = None

        items.append(
            ExtractedLineItem(
                line_number=len(items) + 1,
                description=desc,
                quantity=qty,
                unit_price=unit_price,
            )
        )

    return ExtractedInvoice(invoice_number=None, vendor_name=None, line_items=items)


def _extract_text_from_pdf(file_bytes: bytes) -> str:
    # doc = fitz.open(stream=file_bytes, filetype="pdf")
    doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    pages_text: List[str] = []

    for page in doc:
        text = getattr(page, "get_text")("text").strip()
        if len(text) >= 25:
            pages_text.append(text)
        else:
            # Scanned PDF page fallback -> render at 300 DPI and run OCR
            pix = getattr(page, "get_pixmap")(dpi=300)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            ocr_text = pytesseract.image_to_string(img)
            pages_text.append(ocr_text)

    return "\n".join(pages_text)


def _extract_text_from_image(file_bytes: bytes) -> str:
    img = Image.open(io.BytesIO(file_bytes))
    return pytesseract.image_to_string(img)

def _parse_text_with_llm(raw_text: str) -> ExtractedInvoice:
    client = get_gemini_client()
    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=raw_text,
        config=types.GenerateContentConfig(
            system_instruction=EXTRACTION_SYSTEM_PROMPT,
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=ExtractedInvoice,
        ),
    )
    if response.parsed is not None:
        return ExtractedInvoice.model_validate(response.parsed)
    return ExtractedInvoice.model_validate_json(response.text or "{}")




def extract_invoice_line_items(file_bytes: bytes, filename: str) -> ExtractedInvoice:
    ext = Path(filename).suffix.lower()

    if ext in {".xlsx", ".xls", ".csv"}:
        return _extract_from_excel(file_bytes, filename)

    if ext == ".pdf":
        raw_text = _extract_text_from_pdf(file_bytes)
        return _parse_text_with_llm(raw_text)

    if ext in {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}:
        raw_text = _extract_text_from_image(file_bytes)
        return _parse_text_with_llm(raw_text)

    # Plain text fallback
    return _parse_text_with_llm(file_bytes.decode("utf-8", errors="ignore"))