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


def test_build_document_tree_flatten_and_to_dict() -> None:
    """Build nested StructuralNode tree from ArticleDrafts and Headings, serialize, and flatten."""
    from app.common.models import ArticleDraft
    from app.f2_structure.models import Heading
    from app.f2_structure.tree import StructuralNode, build_document_tree, flatten_tree

    headings = [
        Heading(level=1, label="TITRE I", page=1, title_line_count=1),
        Heading(level=2, label="CHAPITRE I", page=1, title_line_count=1),
        Heading(level=2, label="CHAPITRE II", page=2, title_line_count=1),
    ]
    articles = [
        ArticleDraft(
            number="1",
            base_number=1,
            content="Premier article.",
            paragraphs=["Premier article."],
            heading_path=["TITRE I", "CHAPITRE I"],
            page_start=1,
            page_end=2,
        ),
        ArticleDraft(
            number="2",
            base_number=2,
            content="Deuxième article.",
            paragraphs=["Deuxième article."],
            heading_path=["TITRE I", "CHAPITRE II"],
            page_start=2,
            page_end=2,
        ),
    ]
    root = build_document_tree(articles, headings)
    assert isinstance(root, StructuralNode)
    assert root.node_type == "root"
    assert [a.number for a in flatten_tree(root)] == ["1", "2"]

    payload = root.to_dict()
    chap1 = payload["children"][0]["children"][0]
    chap2 = payload["children"][0]["children"][1]
    assert chap1["label"] == "CHAPITRE I"
    assert chap1["children"][0]["article_number"] == "1"
    assert chap1["children"][0]["text"] == "Premier article."
    assert chap2["label"] == "CHAPITRE II"
    assert chap2["children"][0]["article_number"] == "2"

    # Empty inputs
    empty_root = build_document_tree([], [])
    assert flatten_tree(empty_root) == []
    assert empty_root.to_dict() == {"type": "root", "label": "Document", "level": 0}
