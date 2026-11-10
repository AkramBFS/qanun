"""Integration tests on real legal document (Feature F2.1)."""

from pathlib import Path

import pytest

from app.f2_structure.article_segmenter import segment_pdf
from app.f2_structure.report import check_invariants

PDF_PATH = Path(__file__).resolve().parents[3] / "data" / "raw" / "loi90-11_1990.pdf"


@pytest.mark.skipif(not PDF_PATH.is_file(), reason="Real PDF absent (CI mode)")
def test_real_document_segmentation() -> None:
    """Run segment_pdf on loi 90-11 PDF and verify invariants and range 1..158."""
    result = segment_pdf(PDF_PATH)

    # Invariants audit (only WARN items allowed)
    violations = check_invariants(result)
    hard_violations = [v for v in violations if not v.startswith("WARN:")]
    assert not hard_violations, f"Invariant violations found: {hard_violations}"

    # Expected range taken from CDC Projet 1, section Sources, WIPO Lex row 'articles 1 à 158'
    base_numbers = [a.base_number for a in result.articles]
    expected_bases = list(range(1, 159))
    assert base_numbers == expected_bases

    # Ensure no article content equals the preamble
    for art in result.articles:
        assert art.content != result.preamble

    # Determinism check
    result2 = segment_pdf(PDF_PATH)
    assert result.model_dump() == result2.model_dump()
