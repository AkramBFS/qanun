"""Word-level comparison of two article texts (Feature F3.4)."""

import difflib
import re
import unicodedata
from collections.abc import Sequence

from app.common.models import DiffSegment

# A token is a word (with its Arabic vowel marks) or one punctuation sign, then its spaces.
_TOKEN_RE = re.compile(r"([\wً-ْٰ]+|[^\w\s])(\s*)")
_APOSTROPHES_RE = re.compile("[’‘ʼ]")


def _tokenize(text: str) -> tuple[list[str], list[str]]:
    """Split text into comparison keys and the exact source pieces.

    Keys ignore spacing and apostrophe style, so a new line break is not a legal change.
    Inputs: article text. Outputs: (keys, pieces) of equal length.
    Example: _tokenize("l’an deux") -> (["l", "'", "an", "deux"], ["l", "’", "an ", "deux"])
    """
    matches = list(_TOKEN_RE.finditer(unicodedata.normalize("NFC", text)))
    keys = [_APOSTROPHES_RE.sub("'", match.group(1)) for match in matches]
    return keys, [match.group() for match in matches]


def _count_words(keys: Sequence[str]) -> int:
    """Count the keys that are words, not punctuation. Example: ["un", "."] -> 1."""
    return sum(1 for key in keys if re.match(r"\w", key))


# @feature F3.4  compute_word_diff - compares two texts word by word
# @tests   backend/tests/f3_versions/test_diff.py
# @demo    make demo F=F3.4
def compute_word_diff(old: str, new: str) -> tuple[list[DiffSegment], int, int]:
    """Compare two texts word by word.

    Joining the 'equal' and 'insert' segments gives the new text; 'equal' and 'delete' give
    the old text, apart from spacing. A replacement is a 'delete' followed by an 'insert'.
    Inputs: old and new texts. Outputs: (segments, inserted words, deleted words).
    Example: compute_word_diff("trois jetons", "cinq jetons")[1:] -> (1, 1)
    """
    old_keys, old_pieces = _tokenize(old)
    new_keys, new_pieces = _tokenize(new)
    # autojunk=False: the default drops frequent words of long texts and gives wrong diffs.
    matcher = difflib.SequenceMatcher(a=old_keys, b=new_keys, autojunk=False)
    segments: list[DiffSegment] = []
    inserted = deleted = 0
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if tag == "equal":
            text = "".join(new_pieces[new_start:new_end])
            segments.append(DiffSegment(op="equal", text=text))
            continue
        if old_end > old_start:
            text = "".join(old_pieces[old_start:old_end])
            segments.append(DiffSegment(op="delete", text=text))
            deleted += _count_words(old_keys[old_start:old_end])
        if new_end > new_start:
            text = "".join(new_pieces[new_start:new_end])
            segments.append(DiffSegment(op="insert", text=text))
            inserted += _count_words(new_keys[new_start:new_end])
    return segments, inserted, deleted
