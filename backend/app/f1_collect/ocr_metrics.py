"""Evaluation metrics for Arabic and French OCR accuracy and legal numbers (Feature F1.3)."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

_DELETE_CODEPOINTS: tuple[int, ...] = (
    *range(0x064B, 0x0653),
    0x0670,
    0x0640,
    0x200B,
    0x200C,
    0x200D,
    0x200E,
    0x200F,
    *range(0x202A, 0x202F),
    *range(0x2066, 0x206A),
    0xFEFF,
)

_DIGIT_MAP: dict[int, str] = {
    **{0x0660 + i: str(i) for i in range(10)},
    **{0x06F0 + i: str(i) for i in range(10)},
}

_NORM_TRANS = str.maketrans({**{cp: None for cp in _DELETE_CODEPOINTS}, **_DIGIT_MAP})
_NUMERIC_TOKEN_RE = re.compile(r"\d+(?:[-/.,]\d+)*", re.ASCII)


# @feature F1.3  normalize_for_eval - normalizes Arabic/Latin OCR text for evaluation
# @tests   backend/tests/f1_collect/test_ocr_metrics.py
# @demo    make demo F=F1.2
def normalize_for_eval(text: str) -> str:
    """Normalize text for OCR metric comparison (idempotent).

    Inputs:
        text: Raw reference or hypothesis OCR text.

    Outputs:
        NFC text stripped of Arabic marks, tatweel, bidi/ZW controls, with ASCII digits
        and single-space collapsed whitespace.

    Example:
        >>> normalize_for_eval("  \u0669\u0660-11 \n")
        '90-11'
    """
    cleaned = unicodedata.normalize("NFC", text).translate(_NORM_TRANS)
    return " ".join(cleaned.split())


# @feature F1.3  levenshtein - exact unit-cost edit distance via two-row DP
# @tests   backend/tests/f1_collect/test_ocr_metrics.py
# @demo    make demo F=F1.2
def levenshtein(a: Sequence[str], b: Sequence[str]) -> int:
    """Compute exact unit-cost Levenshtein edit distance in O(min(|a|, |b|)) memory.

    Inputs:
        a: First sequence of characters (str) or word tokens (list[str]).
        b: Second sequence of characters or word tokens.

    Outputs:
        Minimum number of single-element insertions, deletions, or substitutions.

    Example:
        >>> levenshtein("kitten", "sitting")
        3
    """
    if len(a) < len(b):
        a, b = b, a
    m = len(b)
    if m == 0:
        return len(a)
    prev = list(range(m + 1))
    curr = [0] * (m + 1)
    for item_a in a:
        curr[0] = prev[0] + 1
        for j in range(1, m + 1):
            cost = 0 if item_a == b[j - 1] else 1
            sub = prev[j - 1] + cost
            ins = curr[j - 1] + 1
            del_ = prev[j] + 1
            curr[j] = sub if sub <= ins and sub <= del_ else (ins if ins <= del_ else del_)
        prev, curr = curr, prev
    return prev[m]


# @feature F1.3  numeric_tokens - extracts normalized numeric tokens from text
# @tests   backend/tests/f1_collect/test_ocr_metrics.py
# @demo    make demo F=F1.2
def numeric_tokens(text: str) -> list[str]:
    """Extract ordered numeric tokens (including compound 90-11 or 3,5) after normalization.

    Inputs:
        text: Raw or normalized input text.

    Outputs:
        List of matched numeric token strings in reading order.

    Example:
        >>> numeric_tokens("Art. 90-11 du 21/04/1990")
        ['90-11', '21/04/1990']
    """
    return _NUMERIC_TOKEN_RE.findall(normalize_for_eval(text))


# @feature F1.3  OcrScores - character, word, and numeric OCR evaluation metrics
# @tests   backend/tests/f1_collect/test_ocr_metrics.py
# @demo    make demo F=F1.2
@dataclass(frozen=True)
class OcrScores:
    """OCR evaluation score bundle comparing hypothesis against reference text.

    Inputs:
        cer: Character error rate over normalized text.
        wer: Word error rate over whitespace-split normalized tokens.
        number_recall: Multiset recall of numeric_tokens (1.0 if reference has none).
        number_precision: Multiset precision of numeric_tokens (1.0 if hypothesis has none).
        digit_cer: Edit distance over ordered ASCII digits / max(1, ref_digits).
        n_ref_chars: Character length of normalized reference.
        n_ref_numbers: Count of numeric_tokens in reference.

    Outputs:
        Immutable OcrScores instance.

    Example:
        >>> OcrScores(0.0, 0.0, 1.0, 1.0, 0.0, 5, 0).cer
        0.0
    """

    cer: float
    wer: float
    number_recall: float
    number_precision: float
    digit_cer: float
    n_ref_chars: int
    n_ref_numbers: int


def _ascii_digits(normalized: str) -> str:
    """Return ordered ASCII digits extracted from already-normalized text."""
    return "".join(ch for ch in normalized if "0" <= ch <= "9")


# @feature F1.3  score_pair - computes OcrScores for one reference/hypothesis pair
# @tests   backend/tests/f1_collect/test_ocr_metrics.py
# @demo    make demo F=F1.2
def score_pair(reference: str, hypothesis: str) -> OcrScores:
    """Compare one hypothesis text against a ground-truth reference page.

    Inputs:
        reference: Ground-truth reference string.
        hypothesis: OCR output string to evaluate.

    Outputs:
        OcrScores with CER, WER, number recall/precision, digit CER, and reference counts.

    Example:
        >>> score_pair("Art. 1", "Art. 1").cer
        0.0
    """
    ref = normalize_for_eval(reference)
    hyp = normalize_for_eval(hypothesis)
    cer = levenshtein(ref, hyp) / max(1, len(ref))
    ref_words = ref.split()
    hyp_words = hyp.split()
    wer = levenshtein(ref_words, hyp_words) / max(1, len(ref_words))
    ref_nums = _NUMERIC_TOKEN_RE.findall(ref)
    hyp_nums = _NUMERIC_TOKEN_RE.findall(hyp)
    inter = sum((Counter(ref_nums) & Counter(hyp_nums)).values())
    recall = inter / len(ref_nums) if ref_nums else 1.0
    precision = inter / len(hyp_nums) if hyp_nums else 1.0
    ref_digits = _ascii_digits(ref)
    hyp_digits = _ascii_digits(hyp)
    digit_cer = levenshtein(ref_digits, hyp_digits) / max(1, len(ref_digits))
    return OcrScores(cer, wer, recall, precision, digit_cer, len(ref), len(ref_nums))


# @feature F1.3  mean_scores - averages OCR rates across multiple OcrScores items
# @tests   backend/tests/f1_collect/test_ocr_metrics.py
# @demo    make demo F=F1.2
def mean_scores(items: Sequence[OcrScores]) -> OcrScores:
    """Compute unweighted arithmetic mean of OCR rate metrics and sum reference counts.

    Inputs:
        items: Non-empty sequence of OcrScores.

    Outputs:
        Aggregated OcrScores instance; raises ValueError if items is empty.

    Example:
        >>> mean_scores([score_pair("a", "a")]).cer
        0.0
    """
    if not items:
        raise ValueError("mean_scores requires at least one OcrScores item")
    n = len(items)
    return OcrScores(
        cer=sum(s.cer for s in items) / n,
        wer=sum(s.wer for s in items) / n,
        number_recall=sum(s.number_recall for s in items) / n,
        number_precision=sum(s.number_precision for s in items) / n,
        digit_cer=sum(s.digit_cer for s in items) / n,
        n_ref_chars=sum(s.n_ref_chars for s in items),
        n_ref_numbers=sum(s.n_ref_numbers for s in items),
    )
