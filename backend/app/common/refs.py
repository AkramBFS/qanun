"""Canonical article reference formatting, parsing, and sort keys (Feature X2)."""

import re

REF_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")

SUFFIX_RANK: dict[str, int] = {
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

_ARTICLE_NUMBER_RE = re.compile(r"([0-9]+)(?:-([0-9]+)| ([a-z]+)(?: ([0-9]+))?)?")


def _validate_ref_parts(ref_key: str, number: str) -> None:
    """Validate legal text ref_key and article number components."""
    if not isinstance(ref_key, str) or REF_KEY_RE.fullmatch(ref_key) is None:
        raise ValueError(f"Invalid ref_key: {ref_key!r}")
    if not isinstance(number, str) or not number or number != number.strip() or "#" in number:
        raise ValueError(f"Invalid article number: {number!r}")


# @feature X2  format_article_ref - formats canonical '<ref_key>#<number>' reference
# @tests   backend/tests/common/test_refs.py
# @demo    make demo F=X2
def format_article_ref(ref_key: str, number: str) -> str:
    """Format a legal text slug and article number into '<ref_key>#<number>'.

    Inputs:
        ref_key: Lowercase slug matching REF_KEY_RE.
        number: Non-empty article number without leading/trailing spaces or '#'.

    Outputs:
        Canonical article reference string '<ref_key>#<number>'.

    Example:
        >>> format_article_ref('fake-law', '33 bis')
        'fake-law#33 bis'
    """
    _validate_ref_parts(ref_key, number)
    return f"{ref_key}#{number}"


# @feature X2  split_article_ref - splits canonical reference into (ref_key, number)
# @tests   backend/tests/common/test_refs.py
# @demo    make demo F=X2
def split_article_ref(ref: str) -> tuple[str, str]:
    """Split '<ref_key>#<number>' on the last '#' and validate both parts.

    Inputs:
        ref: Canonical article reference string.

    Outputs:
        Tuple (ref_key, number). Raises ValueError for invalid format.

    Example:
        >>> split_article_ref('fake-law#73-1')
        ('fake-law', '73-1')
    """
    if not isinstance(ref, str):
        raise ValueError(f"Invalid article reference: {ref!r}")
    ref_key, sep, number = ref.rpartition("#")
    if not sep:
        raise ValueError(f"Article reference missing '#': {ref!r}")
    _validate_ref_parts(ref_key, number)
    return ref_key, number


# @feature X2  article_sort_key - returns numeric sort tuple for article numbers
# @tests   backend/tests/common/test_refs.py
# @demo    make demo F=X2
def article_sort_key(number: str) -> tuple[int, int, int]:
    """Compute a sortable (base, sub_number, suffix_rank) tuple for an article number.

    Inputs:
        number: Article number like '33', '33 bis', or '73-1'.

    Outputs:
        Tuple (base, sub_number or 0, suffix_rank or 0). Raises ValueError otherwise.

    Example:
        >>> article_sort_key('33 bis')
        (33, 0, 1)
    """
    if not isinstance(number, str):
        raise ValueError(f"Invalid article number: {number!r}")
    match = _ARTICLE_NUMBER_RE.fullmatch(number)
    if match is None:
        raise ValueError(f"Unsupported article number format: {number!r}")
    base = int(match.group(1))
    sub = int(match.group(2)) if match.group(2) is not None else 0
    suffix = match.group(3)
    suffix_sub = int(match.group(4)) if match.group(4) is not None else 0
    if suffix is None:
        return (base, sub, 0)
    rank = SUFFIX_RANK.get(suffix)
    if rank is None:
        raise ValueError(f"Unknown article number suffix: {suffix!r}")
    return (base, sub or suffix_sub, rank)
