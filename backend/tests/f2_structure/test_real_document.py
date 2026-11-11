"""Integration tests on real legal document (Feature F2.1)."""

import difflib
from pathlib import Path

import pytest

from app.f2_structure.article_segmenter import segment_pdf
from app.f2_structure.patterns import BARE_MARKER_RE
from app.f2_structure.report import check_invariants

PDF_PATH = Path(__file__).resolve().parents[3] / "data" / "raw" / "loi90-11_1990.pdf"


@pytest.mark.skipif(not PDF_PATH.is_file(), reason="Real PDF absent (CI mode)")
def test_real_document_segmentation() -> None:
    """Run segment_pdf on loi 90-11 PDF and verify units, contiguity, and invariants."""
    result = segment_pdf(PDF_PATH)

    # Invariants audit (only WARN items allowed)
    violations = check_invariants(result)
    hard_violations = [v for v in violations if not v.startswith("WARN:")]
    assert not hard_violations, f"Invariant violations found: {hard_violations}"

    # Main unit: articles 1 to 158
    assert result.main is not None
    main_bases = [a.base_number for a in result.main.articles]
    unique_main_bases = sorted(set(main_bases))
    assert unique_main_bases == list(range(1, 159))

    # Front unit: constitutional articles 54 to 59
    assert result.front is not None
    front_bases = [a.base_number for a in result.front.articles]
    unique_front_bases = sorted(set(front_bases))
    assert unique_front_bases == list(range(54, 60))

    # Sub-articles 73-1 through 73-6 in main
    main_numbers = {a.number for a in result.main.articles}
    for sub_i in range(1, 7):
        assert f"73-{sub_i}" in main_numbers

    # No article content line in front or main matches BARE_MARKER_RE
    all_articles = result.main.articles + (result.front.articles if result.front else [])
    for a in all_articles:
        for line in a.content.splitlines():
            s = line.strip()
            assert not BARE_MARKER_RE.match(s), f"Article {a.number} contains bare marker {s!r}"
            ratio = difflib.SequenceMatcher(None, s.lower(), "relations de travail").ratio()
            assert ratio < 0.9, f"Article {a.number} contains fuzzy header {s!r} (ratio {ratio})"

    # Determinism check
    result2 = segment_pdf(PDF_PATH)
    assert result.model_dump() == result2.model_dump()
