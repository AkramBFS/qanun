"""Tests for article header matching and classification (Feature F2.1)."""

import pytest

from app.f2_structure.patterns import HeaderMatch, match_article_header


@pytest.mark.parametrize(
    ("line", "expected_base", "expected_sub", "expected_suffix", "expected_weak"),
    [
        ("Art. 1er. — La présente loi", 1, None, None, False),
        ("Article 1er. — La présente loi", 1, None, None, False),
        ("Article premier. — La présente loi", 1, None, None, False),
        ("Article ler - La présente loi", 1, None, None, False),
        ("Article Ier. — Texte", 1, None, None, False),
        ("Art. 2. — Les dispositions", 2, None, None, False),
        ("Art. 33.- Le contrat", 33, None, None, False),
        ("Art. 33 - Le contrat", 33, None, None, False),
        ("Art. 33 bis. — Le contrat", 33, None, "bis", False),
        ("Art. 33 ter - Le contrat", 33, None, "ter", False),
        ("Art. 33. bis. — Le contrat", 33, None, "bis", False),
        ("Art. 73-1 - Le licenciement", 73, 1, None, False),
        ("Art. 73-6. — Le travailleur", 73, 6, None, False),
        ("Art. 12 bis - Le contrat", 12, None, "bis", False),
        ("ARTICLE 12 : Les parties", 12, None, None, False),
        ("Art. 150. — Abrogé.", 150, None, None, False),
        ("Art.7. — « Les", 7, None, None, False),
        ("Art. 8. — (suite)", 8, None, None, False),
        ("Art. 9. — toute personne", 9, None, None, True),
        ("Article 12", 12, None, None, True),
    ],
)
def test_match_article_header_accepted(
    line: str,
    expected_base: int,
    expected_sub: int | None,
    expected_suffix: str | None,
    expected_weak: bool,
) -> None:
    """Verify acceptance and field extraction for valid article headers."""
    hm = match_article_header(line)
    assert hm is not None
    assert isinstance(hm, HeaderMatch)
    assert hm.base == expected_base
    assert hm.sub == expected_sub
    assert hm.suffix == expected_suffix
    assert hm.weak == expected_weak
    if line == "Article 12":
        assert hm.bare is True


@pytest.mark.parametrize(
    "line",
    [
        "article 55 de la présente loi",
        "Les dispositions de l'article 33 ci-dessus",
        "Art. 5 de la loi n° 90-11",
        "Art. 90-11",
        "Article lerne - texte",
        "Art. 73-1 bis - texte",
        "Articles 5 et 6",
        "Artifice. — texte",
        "",
        "Art.",
    ],
)
def test_match_article_header_rejected(line: str) -> None:
    """Verify rejection of invalid, lowercase, or non-header article mentions."""
    hm = match_article_header(line)
    assert hm is None
