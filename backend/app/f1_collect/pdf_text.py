"""PDF text extraction and statistics (Feature F1.3)."""

import statistics
from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field


# @feature F1.3 PageText - text content of a single extracted PDF page
# @tests   backend/tests/f1_collect/test_pdf_text.py
# @demo    make demo F=F2.1
class PageText(BaseModel):
    """Represent extracted text content of a single PDF page.

    Inputs:
        number: 1-based page index.
        text: Raw extracted text of the page.

    Outputs:
        PageText instance.

    Example:
        >>> page = PageText(number=1, text="Sample text")
        >>> page.number
        1
    """

    number: int = Field(..., ge=1, description="1-based page index")
    text: str = Field(..., description="Extracted text of the page")


# @feature F1.3 extract_pages - extract text from all pages of a PDF document
# @tests   backend/tests/f1_collect/test_pdf_text.py
# @demo    make demo F=F2.1
def extract_pages(pdf_path: Path) -> list[PageText]:
    """Extract ordered text pages from a PDF document using PyMuPDF.

    Inputs:
        pdf_path: Path to the target PDF file on disk.

    Outputs:
        List of PageText objects, numbered starting from 1.

    Example:
        >>> pages = extract_pages(Path("sample.pdf"))
        >>> len(pages) >= 0
        True
    """
    doc = pymupdf.open(str(pdf_path))
    pages: list[PageText] = []
    try:
        for idx, page in enumerate(doc, start=1):
            text = page.get_text("text")
            pages.append(PageText(number=idx, text=text))
    finally:
        doc.close()
    return pages


# @feature F1.3 text_layer_stats - compute statistical metrics on extracted pages
# @tests   backend/tests/f1_collect/test_pdf_text.py
# @demo    make demo F=F2.1
def text_layer_stats(pages: list[PageText]) -> dict[str, int | float]:
    """Compute character count statistics across a collection of extracted pages.

    Inputs:
        pages: List of PageText objects.

    Outputs:
        Dictionary with n_pages, chars_min, chars_median, chars_max,
        and pages_below_200_chars.

    Example:
        >>> pages = [PageText(number=1, text="Hello world")]
        >>> stats = text_layer_stats(pages)
        >>> stats["n_pages"]
        1
    """
    if not pages:
        return {
            "n_pages": 0,
            "chars_min": 0,
            "chars_median": 0.0,
            "chars_max": 0,
            "pages_below_200_chars": 0,
        }

    lengths = [len(p.text) for p in pages]
    return {
        "n_pages": len(pages),
        "chars_min": min(lengths),
        "chars_median": float(statistics.median(lengths)),
        "chars_max": max(lengths),
        "pages_below_200_chars": sum(1 for length in lengths if length < 200),
    }
