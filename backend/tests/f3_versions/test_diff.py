"""Tests for F3.4 word diff (invented texts, never real law)."""

import random
import re
from contextlib import closing
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import insert_article, insert_article_version, insert_legal_text
from app.f3_versions.version_manager import VersionManager
from app.f3_versions.word_diff import compute_word_diff


def _ops(old: str, new: str) -> list[tuple[str, str]]:
    """Return (op, text) pairs."""
    return [(segment.op, segment.text) for segment in compute_word_diff(old, new)[0]]


def _counts(old: str, new: str) -> tuple[int, int]:
    """Return (inserted, deleted) word counts."""
    return compute_word_diff(old, new)[1:]


def test_one_replaced_word() -> None:
    assert _ops("Il reçoit trois jetons.", "Il reçoit cinq jetons.") == [
        ("equal", "Il reçoit "),
        ("delete", "trois "),
        ("insert", "cinq "),
        ("equal", "jetons."),
    ]
    assert _counts("Il reçoit trois jetons.", "Il reçoit cinq jetons.") == (1, 1)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("", "", (0, 0)),
        ("", "un deux", (2, 0)),
        ("un deux", "", (0, 2)),
        ("un deux", "un deux", (0, 0)),
        ("un deux.", "un deux,", (0, 0)),
        ("quarante-quatre heures", "quarante heures", (0, 1)),
        ("a b c", "c b a", (2, 2)),
        ("un un un", "un", (0, 2)),
        ("Un", "un", (1, 1)),
        ("44 heures", "40 heures", (1, 1)),
        ("article 73-1", "article 73-2", (1, 1)),
        ("ثلاثة أيام", "خمسة أيام", (1, 1)),
    ],
)
def test_word_counts(old: str, new: str, expected: tuple[int, int]) -> None:
    assert _counts(old, new) == expected


def test_identical_texts_give_one_equal_segment() -> None:
    assert _ops("Même texte.", "Même texte.") == [("equal", "Même texte.")]
    assert _ops("", "") == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("ligne une\nligne deux", "ligne une ligne deux"),
        ("l’employé", "l'employé"),
        ("été", "été"),
        ("trois jours", "trois jours"),
    ],
)
def test_layout_and_typography_are_not_changes(old: str, new: str) -> None:
    assert _ops(old, new) == [("equal", new)]


def test_punctuation_change_is_shown_but_counts_no_word() -> None:
    assert _ops("un; deux", "un, deux") == [
        ("equal", "un"),
        ("delete", "; "),
        ("insert", ", "),
        ("equal", "deux"),
    ]


def test_arabic_vowel_marks_stay_inside_their_word() -> None:
    word = "كَتَبَ"
    assert _ops(f"{word} نص", f"{word} آخر")[0] == ("equal", f"{word} ")


def test_long_text_with_repeated_words_is_not_junked() -> None:
    """difflib ignores frequent items by default on long texts; this must stay off."""
    old = " ".join(["le mot"] * 300)
    assert _counts(old, old + " fin") == (1, 0)


def test_segments_rebuild_both_texts_on_random_inputs() -> None:
    rng = random.Random(5)
    words = ["un", "deux", "l'an", "73-1", "fin.", "«", "ثلاثة", "\n", ",", "É"]
    for _ in range(400):
        old, new = (" ".join(rng.choices(words, k=rng.randint(0, 25))) for _ in range(2))
        segments, inserted, deleted = compute_word_diff(old, new)
        rebuilt_old = "".join(s.text for s in segments if s.op != "insert")
        rebuilt_new = "".join(s.text for s in segments if s.op != "delete")
        assert "".join(rebuilt_old.split()) == "".join(old.split())
        assert rebuilt_new.strip() == new.strip()
        for op, count in (("insert", inserted), ("delete", deleted)):
            assert count == sum(len(re.findall(r"\w+", s.text)) for s in segments if s.op == op)
        assert all(s.text for s in segments)
        pairs = [s.op for s in segments]
        assert all(a != b for a, b in zip(pairs, pairs[1:], strict=False))


@pytest.fixture
def vm(tmp_path: Path) -> VersionManager:
    """Provide a FAKE database: versions 1 and 2 for article 1, version 3 for article 2."""
    path = tmp_path / "fake.sqlite"
    db_init(path)
    with closing(connect(path)) as conn:
        law = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
        for number, bodies in ((1, ("Trois jetons.", "Cinq jetons bleus.")), (2, ("Autre.",))):
            article = insert_article(
                conn,
                legal_text_id=law,
                unit_id=None,
                number=str(number),
                base_number=number,
                sub_number=None,
                suffix=None,
                order_idx=number,
            )
            for body in bodies:
                insert_article_version(conn, article_id=article, content=body, paragraphs=[body])
        conn.commit()
    return VersionManager(path)


def test_diff_between_two_versions(vm: VersionManager) -> None:
    diff = vm.diff(1, 2)
    assert (diff.from_version_id, diff.to_version_id) == (1, 2)
    assert (diff.inserted_words, diff.deleted_words) == (2, 1)
    assert vm.diff(2, 1).inserted_words == 1


def test_diff_with_itself_is_equal(vm: VersionManager) -> None:
    assert [s.op for s in vm.diff(1, 1).segments] == ["equal"]


@pytest.mark.parametrize("ids", [(1, 99), (99, 1), (99, 99)])
def test_unknown_version_raises(vm: VersionManager, ids: tuple[int, int]) -> None:
    with pytest.raises(ValueError, match="unknown version id: 99"):
        vm.diff(*ids)


def test_versions_of_two_articles_raise(vm: VersionManager) -> None:
    with pytest.raises(ValueError, match="same article"):
        vm.diff(1, 3)


def test_diff_needs_a_database(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        VersionManager(tmp_path / "missing.sqlite").diff(1, 2)
