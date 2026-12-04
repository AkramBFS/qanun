"""Score frozen OCR output against hand-checked number lists (Feature F1.3, held-out pages).

A number list has one printed number per line, in reading order. The OCR output
was produced once with the already chosen variant and is never tuned on these pages.

Usage:
    python tools/ocr_holdout_score.py            # score every page in data/ocr_reference/holdout
"""

from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.f1_collect.ocr_metrics import numeric_tokens, score_pair

HOLDOUT_DIR = REPO_ROOT / "data" / "ocr_reference" / "holdout"
LANGS: tuple[str, ...] = ("ara", "ara_best")


@dataclass(frozen=True)
class NumberScore:
    """Number-level result for one page and one Tesseract model.

    Example: NumberScore("A1990001_p004", "ara", 43, 36, 0.84, 0.92, 0.18, ["12"])
    """

    page: str
    lang: str
    n_numbers: int
    n_found: int
    recall: float
    precision: float
    digit_cer: float
    missing: list[str]


def score_numbers(page: str, lang: str, numbers: str, ocr: str) -> NumberScore:
    """Compare a number list with OCR text.

    Inputs: page and lang labels, the number list (one per line) and the OCR text.
    Output: a NumberScore; each repeated number counts once per occurrence.
    Raises ValueError if the list still holds an unresolved '?'.
    Example: score_numbers("p", "ara", "31\\n20", "1 20").n_found == 1
    """
    if "?" in numbers:
        raise ValueError("unresolved '?' in the number list: resolve it before scoring")
    scores = score_pair(numbers, ocr)
    missing = Counter(numeric_tokens(numbers)) - Counter(numeric_tokens(ocr))
    return NumberScore(
        page=page,
        lang=lang,
        n_numbers=scores.n_ref_numbers,
        n_found=scores.n_ref_numbers - sum(missing.values()),
        recall=scores.number_recall,
        precision=scores.number_precision,
        digit_cer=scores.digit_cer,
        missing=sorted(missing.elements()),
    )


def score_folder(folder: Path = HOLDOUT_DIR) -> list[NumberScore]:
    """Score every `<page>.numbers.txt` against `<page>.<lang>.ocr.txt` in a folder.

    Input: the folder. Output: one NumberScore per page and language, sorted.
    Example: score_folder()[0].page == "A1990001_p004"
    """
    results = []
    for numbers_file in sorted(folder.glob("*.numbers.txt")):
        page = numbers_file.name.removesuffix(".numbers.txt")
        numbers = numbers_file.read_text(encoding="utf-8")
        for lang in LANGS:
            ocr = (folder / f"{page}.{lang}.ocr.txt").read_text(encoding="utf-8")
            results.append(score_numbers(page, lang, numbers, ocr))
    return results


def to_markdown(results: list[NumberScore]) -> str:
    """Render the results as a Markdown table.

    Input: list of NumberScore. Output: Markdown text with one row per result.
    Example: to_markdown([]) starts with "| page |"
    """
    lines = [
        "| page | model | numbers | found | recall | precision | digit CER | missing |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in results:
        lines.append(
            f"| {r.page} | {r.lang} | {r.n_numbers} | {r.n_found} | {r.recall:.3f} "
            f"| {r.precision:.3f} | {r.digit_cer:.3f} | {', '.join(r.missing)} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    print(to_markdown(score_folder()))
