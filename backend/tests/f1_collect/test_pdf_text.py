"""Tests for PDF text extraction and stats (Feature F1.3)."""

from pathlib import Path

import pymupdf

from app.f1_collect.pdf_text import extract_pages, text_layer_stats


def test_extract_pages_fake_pdf(tmp_path: Path) -> None:
    """Test PDF text extraction on a synthetic 3-page FAKE document."""
    pdf_path = tmp_path / "fake_doc.pdf"
    doc = pymupdf.open()
    for i in range(1, 4):
        page = doc.new_page()
        page.insert_text((72, 72), "FAKE JOURNAL OFFICIEL DE LA REPUBLIQUE\n")
        page.insert_text((72, 100), f"FAKE article content on page {i}.\n")
        page.insert_text((72, 700), f"- {i} -\n")
    doc.save(str(pdf_path))
    doc.close()

    pages = extract_pages(pdf_path)
    assert len(pages) == 3
    for idx, page in enumerate(pages, start=1):
        assert page.number == idx
        assert "FAKE JOURNAL OFFICIEL" in page.text
        assert f"FAKE article content on page {idx}" in page.text

    stats = text_layer_stats(pages)
    assert stats["n_pages"] == 3
    assert stats["chars_min"] > 0
    assert stats["chars_max"] >= stats["chars_min"]
    assert stats["pages_below_200_chars"] == 3  # short fake texts
