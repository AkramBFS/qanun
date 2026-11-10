"""Tests for text normalization and header/footer removal (Feature F2.1)."""

from app.f1_collect.pdf_text import PageText
from app.f2_structure.normalize import normalize_pages


def test_repeated_header_removal_and_middle_retention() -> None:
    """Repeated zone headers on >= 3 pages are stripped; middle occurrences are preserved."""
    header = "FAKE JOURNAL OFFICIEL N° 12"
    unique_zone_words = [
        ("AlphaOne", "BetaOne", "GammaOne", "DeltaOne", "EpsilonOne"),
        ("ZetaTwo", "EtaTwo", "ThetaTwo", "IotaTwo", "KappaTwo"),
        ("LambdaThree", "MuThree", "NuThree", "XiThree", "OmicronThree"),
        ("PiFour", "RhoFour", "SigmaFour", "TauFour", "UpsilonFour"),
    ]
    pages = []
    for i in range(1, 5):
        w = unique_zone_words[i - 1]
        body = (
            f"{header}\n"  # line 0 (zone)
            f"{w[0]}\n"  # line 1 (zone)
            f"{w[1]}\n"  # line 2 (zone)
            f"{header}\n"  # line 3 (middle!)
            f"Content middle text\n"  # line 4
            f"{w[2]}\n"  # line 5 (zone)
            f"{w[3]}\n"  # line 6 (zone)
            f"{w[4]}"  # line 7 (zone)
        )
        pages.append(PageText(number=i, text=body))

    lines, removed = normalize_pages(pages)

    # Header was in zone (line 0) of all 4 pages -> removed as repeated_header_footer
    removed_hf = [r for r in removed if r.reason == "repeated_header_footer"]
    assert len(removed_hf) == 4
    # The middle occurrence of `header` (line 3, outside top 3 and bottom 3) is kept
    kept_texts = [line.text for line in lines]
    assert header in kept_texts


def test_page_number_removal_and_middle_retention() -> None:
    """Page number in zone is removed; a line '12' in the middle of a page is kept."""
    pages = [
        PageText(
            number=1,
            text=("Top line 1\nTop line 2\nTop line 3\n12\nBottom line 1\nBottom line 2\nPage 1"),
        )
    ]
    lines, removed = normalize_pages(pages)
    removed_pn = [r for r in removed if r.reason == "page_number"]
    assert len(removed_pn) == 1
    assert removed_pn[0].text == "Page 1"

    kept_texts = [line.text for line in lines]
    assert "12" in kept_texts


def test_nbsp_soft_hyphen_ligatures_and_degree_sign() -> None:
    """Test unicode whitespace, soft hyphen removal, ligatures, and degree sign preservation."""
    raw = "Loi\u00a0n°\u202f90-11\u2009rela\u00adtive\u200b aux o\ufb00ices et con\ufb01ance"
    pages = [PageText(number=1, text=raw)]
    lines, _ = normalize_pages(pages)
    assert len(lines) == 1
    assert lines[0].text == "Loi n° 90-11 relative aux offices et confiance"
    assert "°" in lines[0].text  # degree sign preserved


def test_blank_lines_collapse() -> None:
    """Multiple consecutive blank lines collapse into a single blank line."""
    raw = "First line\n\n\n   \n\nSecond line"
    pages = [PageText(number=1, text=raw)]
    lines, _ = normalize_pages(pages)
    assert [line.text for line in lines] == ["First line", "", "Second line"]


def test_article_header_never_removed_even_in_zone() -> None:
    """Article headers in zone are never removed even if repeated across pages."""
    art = "Art. 1 - Dispositions générales"
    pages = [
        PageText(number=1, text=f"{art}\nContent page 1\nMore content 1\nExtra 1\nLast 1"),
        PageText(number=2, text=f"{art}\nContent page 2\nMore content 2\nExtra 2\nLast 2"),
        PageText(number=3, text=f"{art}\nContent page 3\nMore content 3\nExtra 3\nLast 3"),
        PageText(number=4, text=f"{art}\nContent page 4\nMore content 4\nExtra 4\nLast 4"),
    ]
    lines, removed = normalize_pages(pages)
    art_kept = [line for line in lines if line.text == art]
    assert len(art_kept) == 4
    assert not any(r.text == art for r in removed)
