"""Tests for article candidate sequence validation and selection (Feature F2.1)."""

from app.f2_structure.article_segmenter import Candidate, select_headers
from app.f2_structure.normalize import Line
from app.f2_structure.patterns import HeaderMatch


def _make_candidate(
    idx: int,
    base: int,
    suffix: str | None = None,
    weak: bool = False,
    bare: bool = False,
) -> Candidate:
    """Helper to synthesize a Candidate with minimal boilerplate."""
    match = HeaderMatch(
        base=base, suffix=suffix, rest="" if bare else "Texte", weak=weak, bare=bare
    )
    label = f"Art. {base}" + (f" {suffix}" if suffix else "")
    return Candidate(line_index=idx, page=1, match=match, line_text=label)


def test_select_headers_sequential_1_2_3() -> None:
    """Sequential candidates 1, 2, 3 are all accepted."""
    cands = [_make_candidate(0, 1), _make_candidate(1, 2), _make_candidate(2, 3)]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines)
    assert [a.match.base for a in acc] == [1, 2, 3]
    assert len(rej) == 0


def test_select_headers_duplicate_rejected() -> None:
    """Sequence 1, 2, 2, 3 rejects the duplicate 2 as backwards_or_duplicate."""
    cands = [
        _make_candidate(0, 1),
        _make_candidate(1, 2),
        _make_candidate(2, 2),
        _make_candidate(3, 3),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines)
    assert [a.match.base for a in acc] == [1, 2, 3]
    assert len(rej) == 1
    assert rej[0].reason == "backwards_or_duplicate"


def test_select_headers_isolated_jump_rejected() -> None:
    """Sequence 1, 2, 9, 3 rejects 9 as isolated_jump."""
    cands = [
        _make_candidate(0, 1),
        _make_candidate(1, 2),
        _make_candidate(2, 9),
        _make_candidate(3, 3),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines)
    assert [a.match.base for a in acc] == [1, 2, 3]
    assert len(rej) == 1
    assert rej[0].reason == "isolated_jump"


def test_select_headers_valid_jump_with_gap_flag() -> None:
    """Sequence 1, 2, 5, 6 accepts 5 with gap_before:3-4."""
    cands = [
        _make_candidate(0, 1),
        _make_candidate(1, 2),
        _make_candidate(2, 5),
        _make_candidate(3, 6),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines)
    assert [a.match.base for a in acc] == [1, 2, 5, 6]
    assert len(rej) == 0
    assert "gap_before:3-4" in acc[2].flags


def test_select_headers_suffix_chain() -> None:
    """Sequence 33, 33 bis, 33 ter, 34 accepted in order; 34 then 34 bis accepted."""
    cands = [
        _make_candidate(0, 33),
        _make_candidate(1, 33, "bis"),
        _make_candidate(2, 33, "ter"),
        _make_candidate(3, 34),
        _make_candidate(4, 34, "bis"),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines)
    assert len(acc) == 5
    assert len(rej) == 0


def test_select_headers_backwards_rejected() -> None:
    """Sequence 1, 2, 3 then 2 rejects 2 as backwards_or_duplicate."""
    cands = [
        _make_candidate(0, 1),
        _make_candidate(1, 2),
        _make_candidate(2, 3),
        _make_candidate(3, 2),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines)
    assert [a.match.base for a in acc] == [1, 2, 3]
    assert len(rej) == 1
    assert rej[0].reason == "backwards_or_duplicate"


def test_select_headers_jump_to_suffix_rejected() -> None:
    """Sequence 1, 2 then 4 bis rejects 4 bis as isolated_jump."""
    cands = [
        _make_candidate(0, 1),
        _make_candidate(1, 2),
        _make_candidate(2, 4, "bis"),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines)
    assert [a.match.base for a in acc] == [1, 2]
    assert len(rej) == 1
    assert rej[0].reason == "isolated_jump"


def test_select_headers_weak_candidate_handling() -> None:
    """Weak candidate accepted if next in sequence, rejected if out of sequence."""
    # Expected next (base 2) with weak=True
    cands_ok = [_make_candidate(0, 1), _make_candidate(1, 2, weak=True)]
    lines_ok = [Line(c.line_text, 1) for c in cands_ok]
    acc_ok, rej_ok = select_headers(cands_ok, lines_ok)
    assert len(acc_ok) == 2
    assert "weak_header" in acc_ok[1].flags
    assert len(rej_ok) == 0

    # Jump to weak (base 5 followed by 6)
    cands_bad = [
        _make_candidate(0, 1),
        _make_candidate(1, 5, weak=True),
        _make_candidate(2, 6),
    ]
    lines_bad = [Line(c.line_text, 1) for c in cands_bad]
    acc_bad, rej_bad = select_headers(cands_bad, lines_bad)
    assert [a.match.base for a in acc_bad] == [1]
    assert len(rej_bad) >= 1
    assert rej_bad[0].reason == "weak_out_of_sequence"
