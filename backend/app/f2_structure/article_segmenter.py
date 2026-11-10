"""Article sequence selection and document segmentation (Feature F2.1)."""

from dataclasses import dataclass

from app.f2_structure.models import RejectedCandidate
from app.f2_structure.normalize import Line
from app.f2_structure.patterns import HeaderMatch

_SUFFIX_RANKS = {
    None: 0,
    "bis": 1,
    "ter": 2,
    "quater": 3,
    "quinquies": 4,
    "sexies": 5,
    "septies": 6,
    "octies": 7,
    "nonies": 8,
    "decies": 9,
}


# @feature F2.1 Candidate - candidate article header line before sequence selection
# @tests   backend/tests/f2_structure/test_select_headers.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class Candidate:
    """Candidate article header line identified by regex match.

    Inputs:
        line_index: 0-based line index in the normalized document.
        page: 1-based source PDF page number.
        match: Parsed HeaderMatch object.
        line_text: Raw line text string.

    Outputs:
        Candidate instance.

    Example:
        >>> m = HeaderMatch(1, None, "", False, False)
        >>> c = Candidate(line_index=0, page=1, match=m, line_text="Art. 1")
        >>> c.page
        1
    """

    line_index: int
    page: int
    match: HeaderMatch
    line_text: str


# @feature F2.1 Accepted - accepted article header line after sequence validation
# @tests   backend/tests/f2_structure/test_select_headers.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class Accepted:
    """Accepted article header line that satisfies sequence constraints.

    Inputs:
        line_index: 0-based line index in the normalized document.
        page: 1-based source PDF page number.
        match: Parsed HeaderMatch object.
        flags: List of sequence and format flags.

    Outputs:
        Accepted instance.

    Example:
        >>> m = HeaderMatch(1, None, "", False, False)
        >>> a = Accepted(line_index=0, page=1, match=m, flags=[])
        >>> a.flags
        []
    """

    line_index: int
    page: int
    match: HeaderMatch
    flags: list[str]


def _build_context(line_index: int, lines: list[Line], fallback_text: str) -> str:
    """Extract context around a rejected candidate (up to 3 lines before and after)."""
    if not lines or line_index < 0 or line_index >= len(lines):
        return fallback_text
    start = max(0, line_index - 3)
    end = min(len(lines), line_index + 4)
    return " / ".join(lines[j].text for j in range(start, end))


# @feature F2.1 select_headers - filter and validate sequence of candidate headers
# @tests   backend/tests/f2_structure/test_select_headers.py
# @demo    make demo F=F2.1
def select_headers(
    candidates: list[Candidate], lines: list[Line]
) -> tuple[list[Accepted], list[RejectedCandidate]]:
    """Filter and order candidate headers enforcing monotonic numbering rules.

    Inputs:
        candidates: List of Candidate objects in document order.
        lines: Normalized document Line objects used for context windows.

    Outputs:
        Tuple of (accepted headers list, rejected candidates list).

    Example:
        >>> cand = [Candidate(0, 1, HeaderMatch(1, None, "", False, False), "Art. 1")]
        >>> acc, rej = select_headers(cand, [Line("Art. 1", 1)])
        >>> len(acc)
        1
    """
    last_base = 0
    last_rank = 0
    accepted: list[Accepted] = []
    rejected: list[RejectedCandidate] = []

    for idx, cand in enumerate(candidates):
        expected = last_base + 1
        base = cand.match.base
        suffix = cand.match.suffix
        rank = _SUFFIX_RANKS.get(suffix, 0)

        # 1. Classify candidate
        if base == expected and suffix is None:
            classification = "next"
        elif last_base > 0 and base == last_base and rank > last_rank:
            classification = "suffix_next"
        elif base == expected and suffix is not None:
            classification = "suffix_without_base"
        elif base > expected:
            classification = "jump"
        else:
            classification = "backwards"

        # 2. Check rejection conditions
        if classification == "suffix_without_base":
            ctx = _build_context(cand.line_index, lines, cand.line_text)
            rejected.append(
                RejectedCandidate(
                    page=cand.page,
                    line_text=cand.line_text,
                    reason="suffix_without_base",
                    context=ctx,
                )
            )
            continue

        if classification == "backwards":
            ctx = _build_context(cand.line_index, lines, cand.line_text)
            rejected.append(
                RejectedCandidate(
                    page=cand.page,
                    line_text=cand.line_text,
                    reason="backwards_or_duplicate",
                    context=ctx,
                )
            )
            continue

        if classification == "jump":
            can_jump = False
            if idx + 1 < len(candidates):
                nxt = candidates[idx + 1].match
                if (nxt.base == base + 1 and nxt.suffix is None) or (
                    nxt.base == base and nxt.suffix is not None
                ):
                    can_jump = True
            if not can_jump:
                ctx = _build_context(cand.line_index, lines, cand.line_text)
                rejected.append(
                    RejectedCandidate(
                        page=cand.page,
                        line_text=cand.line_text,
                        reason="isolated_jump",
                        context=ctx,
                    )
                )
                continue

        # 3. Weak candidate gate
        if cand.match.weak and classification not in ("next", "suffix_next"):
            ctx = _build_context(cand.line_index, lines, cand.line_text)
            rejected.append(
                RejectedCandidate(
                    page=cand.page,
                    line_text=cand.line_text,
                    reason="weak_out_of_sequence",
                    context=ctx,
                )
            )
            continue

        # 4. Accept
        flags: list[str] = []
        if classification == "jump":
            if expected == base - 1:
                flags.append(f"gap_before:{expected}")
            else:
                flags.append(f"gap_before:{expected}-{base - 1}")
        if cand.match.weak:
            flags.append("weak_header")
        if cand.match.bare:
            flags.append("bare_header")

        accepted.append(
            Accepted(
                line_index=cand.line_index,
                page=cand.page,
                match=cand.match,
                flags=flags,
            )
        )
        last_base = base
        last_rank = rank

    return accepted, rejected
