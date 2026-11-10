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
    sub: int | None = None,
) -> Candidate:
    """Helper to synthesize a Candidate with minimal boilerplate."""
    match = HeaderMatch(
        base=base, suffix=suffix, rest="" if bare else "Texte", weak=weak, bare=bare, sub=sub
    )
    if sub:
        label = f"Art. {base}-{sub}"
    elif suffix:
        label = f"Art. {base} {suffix}"
    else:
        label = f"Art. {base}"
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
    acc, rej = select_headers(cands, lines, start_base=33)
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


def test_sub_articles_sequence() -> None:
    """Sub-articles 73, 73-1, 73-2, 74 accepted in that order."""
    cands = [
        _make_candidate(0, 73),
        _make_candidate(1, 73, sub=1),
        _make_candidate(2, 73, sub=2),
        _make_candidate(3, 74),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines, start_base=73)
    assert len(acc) == 4
    assert len(rej) == 0
    assert [(a.match.base, a.match.sub) for a in acc] == [
        (73, None),
        (73, 1),
        (73, 2),
        (74, None),
    ]


def test_sub_jump_rejected() -> None:
    """Candidate 73-2 directly following 73 is rejected with reason sub_jump."""
    cands = [
        _make_candidate(0, 73),
        _make_candidate(1, 73, sub=2),
        _make_candidate(2, 74),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines, start_base=73)
    assert len(acc) == 2
    assert [a.match.base for a in acc] == [73, 74]
    assert len(rej) == 1
    assert rej[0].reason == "sub_jump"


def test_sub_without_base_rejected() -> None:
    """Candidate 74-1 directly following 73 is rejected with reason sub_without_base."""
    cands = [
        _make_candidate(0, 73),
        _make_candidate(1, 74, sub=1),
        _make_candidate(2, 74),
    ]
    lines = [Line(c.line_text, 1) for c in cands]
    acc, rej = select_headers(cands, lines, start_base=73)
    assert len(acc) == 2
    assert [a.match.base for a in acc] == [73, 74]
    assert len(rej) == 1
    assert rej[0].reason == "sub_without_base"


def test_start_logic_start_base_1_vs_none() -> None:
    """Art. 54 before Art. 1 rejected under start_base=1; accepted under start_base=None."""
    cands = [
        _make_candidate(0, 54),
        _make_candidate(1, 55),
        _make_candidate(2, 1),
        _make_candidate(3, 2),
    ]
    lines = [Line(c.line_text, 1) for c in cands]

    # start_base=1: 54 and 55 rejected before_start; 1 and 2 accepted
    acc1, rej1 = select_headers(cands, lines, start_base=1)
    assert [a.match.base for a in acc1] == [1, 2]
    assert [r.reason for r in rej1] == ["before_start", "before_start"]

    # start_base=None: 54 accepted as confirmed start (followed by 55);
    # then 1 rejected backwards; 2 accepted
    cands_front = [_make_candidate(0, 54), _make_candidate(1, 55)]
    lines_front = [Line(c.line_text, 1) for c in cands_front]
    acc_none, rej_none = select_headers(cands_front, lines_front, start_base=None)
    assert [a.match.base for a in acc_none] == [54, 55]
    assert len(rej_none) == 0
