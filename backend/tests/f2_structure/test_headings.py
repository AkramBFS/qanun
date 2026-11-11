"""Tests for heading pattern matching and validation (Feature F2.2)."""

import pytest

from app.f2_structure.patterns import HeadingMatch, match_heading


@pytest.mark.parametrize(
    ("line", "expected_level", "expected_label", "expected_title"),
    [
        ("TITRE I", 1, "TITRE I", ""),
        ("TITRE PREMIER", 1, "TITRE PREMIER", ""),
        ("CHAPITRE II - DU CONTRAT", 2, "CHAPITRE II", "DU CONTRAT"),
        ("Chapitre III : Les parties", 2, "CHAPITRE III", "Les parties"),
        ("SECTION 1", 3, "SECTION 1", ""),
        ("SOUS-SECTION 2", 4, "SOUS-SECTION 2", ""),
    ],
)
def test_match_heading_accepted(
    line: str,
    expected_level: int,
    expected_label: str,
    expected_title: str,
) -> None:
    """Verify acceptance of standard heading constructs."""
    result = match_heading(line)
    assert result is not None
    assert isinstance(result, HeadingMatch)
    assert result.level == expected_level
    assert result.label_head == expected_label
    assert result.title == expected_title


@pytest.mark.parametrize(
    "line",
    [
        "Section 3 du présent chapitre",  # cross-reference starting with lowercase
        "chapitre II",  # lowercase keyword
        "CHAPITRE CIVIL",  # pseudo-roman IVXLC letters that fail ROMAN_RE
        "Titre ici est un texte",  # invalid number token
        "SECTION 150",  # number > 2 digits
        "TITRE I - " + "A" * 141,  # line length > 140 characters
    ],
)
def test_match_heading_rejected(line: str) -> None:
    """Verify rejection of cross-references, invalid numbers, and long lines."""
    result = match_heading(line)
    assert result is None
