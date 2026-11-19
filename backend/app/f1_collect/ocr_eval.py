"""Arabic OCR evaluation harness over hand-typed reference pages (Feature F1.3)."""

from __future__ import annotations

import argparse
import importlib
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.common.config import get_settings
from app.f1_collect.ocr import (
    PREPROCESSORS,
    OcrUnavailable,
    OcrVariant,
    default_variants,
    ocr_page,
    variant_name,
)
from app.f1_collect.ocr_metrics import (
    OcrScores,
    mean_scores,
    normalize_for_eval,
    numeric_tokens,
    score_pair,
)

_REF_FILE_RE = re.compile(r"^(.+)_p(\d{3})\.txt$")


# @feature F1.3  ReferencePage - one hand-typed reference page paired with its PDF
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
@dataclass(frozen=True)
class ReferencePage:
    """Hand-typed ground-truth OCR reference for one PDF page.

    Inputs:
        pdf_path: Path to the corresponding PDF file in raw_dir.
        page_number: 1-based page number.
        text: Hand-typed UTF-8 reference text.
        source_file: Path to the reference .txt file.

    Outputs:
        Immutable ReferencePage instance.

    Example:
        >>> # ReferencePage(Path("A1990017.pdf"), 3, "text", Path("A1990017_p003.txt"))
        >>> True
        True
    """

    pdf_path: Path
    page_number: int
    text: str
    source_file: Path


# @feature F1.3  load_reference_pages - loads <stem>_p<NNN>.txt reference pages
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
def load_reference_pages(reference_dir: Path, raw_dir: Path) -> list[ReferencePage]:
    """Load and validate all hand-typed reference pages matching <stem>_p<NNN>.txt.

    Inputs:
        reference_dir: Directory containing reference .txt files.
        raw_dir: Directory containing source <stem>.pdf files.

    Outputs:
        Sorted list of ReferencePage objects; raises ValueError on missing PDF or empty text.

    Example:
        >>> load_reference_pages(Path("missing_dir"), Path("raw"))
        []
    """
    if not reference_dir.is_dir():
        return []
    pages: list[ReferencePage] = []
    for file_path in sorted(reference_dir.iterdir(), key=lambda p: p.name):
        if not file_path.is_file():
            continue
        match = _REF_FILE_RE.fullmatch(file_path.name)
        if match is None:
            continue
        stem, page_str = match.groups()
        page_num = int(page_str)
        pdf_path = raw_dir / f"{stem}.pdf"
        if page_num < 1 or not pdf_path.is_file():
            raise ValueError(f"Missing PDF {pdf_path} for reference {file_path.name}")
        text = file_path.read_text(encoding="utf-8")
        if not text.strip():
            raise ValueError(f"Empty reference text in {file_path.name}")
        pages.append(ReferencePage(pdf_path, page_num, text, file_path))
    return pages


# @feature F1.3  VariantResult - evaluated metrics and hypotheses for one OcrVariant
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
@dataclass
class VariantResult:
    """Aggregated evaluation result for one OcrVariant across reference pages.

    Inputs:
        variant: Evaluated OcrVariant.
        per_page: Per-page OcrScores in the same order as reference pages.
        mean: Mean OcrScores across pages.
        seconds: Elapsed OCR duration in seconds.
        hypotheses: Raw OCR strings produced for each reference page.

    Outputs:
        VariantResult instance.

    Example:
        >>> # VariantResult(OcrVariant(300, "raw", 3), [], mean, 0.1, [])
        >>> True
        True
    """

    variant: OcrVariant
    per_page: list[OcrScores]
    mean: OcrScores
    seconds: float
    hypotheses: list[str]


def _evaluate_one_variant(
    pages: Sequence[ReferencePage],
    variant: OcrVariant,
    cache: dict[tuple[Path, int, OcrVariant], str],
    ocr_fn: Callable[[ReferencePage, OcrVariant], str],
    clock: Callable[[], float],
) -> VariantResult:
    """Evaluate one OcrVariant over pages using the shared per-run cache."""
    t0 = clock()
    hyps: list[str] = []
    scores: list[OcrScores] = []
    for page in pages:
        key = (page.pdf_path, page.page_number, variant)
        if key not in cache:
            cache[key] = ocr_fn(page, variant)
        hyp = cache[key]
        hyps.append(hyp)
        scores.append(score_pair(page.text, hyp))
    return VariantResult(variant, scores, mean_scores(scores), clock() - t0, hyps)


# @feature F1.3  evaluate_variants - evaluates OCR variants over reference pages with caching
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
def evaluate_variants(
    pages: Sequence[ReferencePage],
    variants: Sequence[OcrVariant],
    *,
    ocr_fn: Callable[[ReferencePage, OcrVariant], str],
    clock: Callable[[], float] = time.perf_counter,
) -> list[VariantResult]:
    """Run and score every OcrVariant over pages, caching (pdf, page, variant) pairs.

    Inputs: non-empty pages and variants, ocr_fn(page, variant), timer clock.
    Outputs: List of VariantResult objects in variant order.
    Example: results = evaluate_variants(pages, variants, ocr_fn=...)
    """
    if not pages or not variants:
        raise ValueError("pages and variants must not be empty")
    cache: dict[tuple[Path, int, OcrVariant], str] = {}
    return [_evaluate_one_variant(pages, variant, cache, ocr_fn, clock) for variant in variants]


# @feature F1.3  variant_sort_key - ranking key prioritizing number recall and digit CER
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
def variant_sort_key(r: VariantResult) -> tuple[float, float, float, float]:
    """Return sort key so the best OCR variant sorts first.

    Inputs: VariantResult instance.
    Outputs: Tuple (-number_recall, digit_cer, cer, seconds).
    Example: sorted(results, key=variant_sort_key)[0]
    """
    return (-r.mean.number_recall, r.mean.digit_cer, r.mean.cer, r.seconds)


# @feature F1.3  choose_variant - selects the top-ranked VariantResult
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
def choose_variant(results: Sequence[VariantResult]) -> VariantResult:
    """Return the best VariantResult according to variant_sort_key.

    Inputs: Non-empty sequence of VariantResult objects.
    Outputs: Winning VariantResult; raises ValueError if results is empty.
    Example: winner = choose_variant(results)
    """
    if not results:
        raise ValueError("Cannot choose variant from empty results")
    return min(results, key=variant_sort_key)


def _setup_section(pages: Sequence[ReferencePage], tesseract_version: str) -> list[str]:
    """Render the Markdown Setup section including small-sample warning if applicable."""
    lines = [
        "## Setup",
        "",
        f"- Tesseract version: {tesseract_version}",
        f"- Reference pages: {len(pages)}",
        "",
        "| File | Page | Chars | Numeric tokens |",
        "| --- | --- | --- | --- |",
    ]
    total_chars = 0
    total_nums = 0
    for page in pages:
        n_chars = len(normalize_for_eval(page.text))
        n_nums = len(numeric_tokens(page.text))
        total_chars += n_chars
        total_nums += n_nums
        lines.append(f"| {page.source_file.name} | {page.page_number} | {n_chars} | {n_nums} |")
    lines.append(f"| **Total** | - | {total_chars} | {total_nums} |")
    if len(pages) < 2 or total_nums < 30:
        lines.extend(
            [
                "",
                "Warning: reference set is too small to choose a preprocessing with confidence "
                "(need at least 2 pages and 30 numeric tokens).",
            ]
        )
    lines.append("")
    return lines


def _ranking_section(ranked: Sequence[VariantResult]) -> list[str]:
    """Render the Markdown Ranking table sorted by variant_sort_key."""
    lines = [
        "## Ranking",
        "",
        "| Variant | CER | WER | Number recall | Number precision | Digit CER | Seconds |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in ranked:
        m = r.mean
        lines.append(
            f"| {variant_name(r.variant)} | {m.cer:.3f} | {m.wer:.3f} | "
            f"{m.number_recall:.3f} | {m.number_precision:.3f} | "
            f"{m.digit_cer:.3f} | {r.seconds:.2f} |"
        )
    lines.append("")
    return lines


def _best_per_page_section(
    pages: Sequence[ReferencePage], ranked: Sequence[VariantResult]
) -> list[str]:
    """Render the Markdown Best variant per page table."""
    lines = [
        "## Best variant per page",
        "",
        "| Page | Best variant | CER | WER | Number recall | Digit CER |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for idx, page in enumerate(pages):
        best_r = min(
            ranked,
            key=lambda r: (
                -r.per_page[idx].number_recall,
                r.per_page[idx].digit_cer,
                r.per_page[idx].cer,
                r.seconds,
            ),
        )
        s = best_r.per_page[idx]
        lines.append(
            f"| {page.source_file.name} | {variant_name(best_r.variant)} | "
            f"{s.cer:.3f} | {s.wer:.3f} | {s.number_recall:.3f} | {s.digit_cer:.3f} |"
        )
    lines.append("")
    return lines


def _token_statuses(ref_tokens: Sequence[str], hyp_text: str) -> list[str]:
    """Return OK or MISSING for each reference numeric token against hyp_text multiset."""
    counts = Counter(numeric_tokens(hyp_text))
    statuses: list[str] = []
    for tok in ref_tokens:
        if counts[tok] > 0:
            counts[tok] -= 1
            statuses.append("OK")
        else:
            statuses.append("MISSING")
    return statuses


def _numeric_tokens_section(
    pages: Sequence[ReferencePage], best: VariantResult, baseline: VariantResult | None
) -> list[str]:
    """Render per-token OK/MISSING comparison for best variant and optional baseline."""
    header = "| Page | Pos | Token | Best |"
    sep = "| --- | --- | --- | --- |"
    if baseline is not None:
        header += " Baseline |"
        sep += " --- |"
    lines = ["## Numeric tokens", "", header, sep]
    for idx, page in enumerate(pages):
        ref_toks = numeric_tokens(page.text)
        best_st = _token_statuses(ref_toks, best.hypotheses[idx])
        base_st = _token_statuses(ref_toks, baseline.hypotheses[idx]) if baseline else []
        for pos, tok in enumerate(ref_toks, start=1):
            row = f"| {page.source_file.name} | {pos} | {tok} | {best_st[pos - 1]} |"
            if baseline is not None:
                row += f" {base_st[pos - 1]} |"
            lines.append(row)
    lines.append("")
    return lines


# @feature F1.3  render_report - formats deterministic Markdown OCR evaluation report
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
def render_report(
    pages: Sequence[ReferencePage],
    results: Sequence[VariantResult],
    *,
    baseline_name: str = "d300_raw_psm3",
    tesseract_version: str = "unknown",
) -> str:
    """Render a deterministic Markdown evaluation report comparing OCR variants.

    Inputs: reference pages, VariantResults, baseline variant name, tesseract version.
    Outputs: Full Markdown report string with LF line endings.
    Example: md = render_report(pages, results)
    """
    ranked = sorted(results, key=variant_sort_key)
    best = ranked[0]
    baseline = next((r for r in ranked if variant_name(r.variant) == baseline_name), None)
    lines = [
        "Generated by ocr-eval. References are typed by hand; "
        "the OCR output is compared with them.",
        "",
        *_setup_section(pages, tesseract_version),
        *_ranking_section(ranked),
        *_best_per_page_section(pages, ranked),
        *_numeric_tokens_section(pages, best, baseline),
        "## Chosen preprocessing",
        "",
        f"Chosen preprocessing: `{variant_name(best.variant)}` "
        "(rule: highest number recall, then lowest digit CER, then lowest CER, then fastest).",
        "",
    ]
    return "\n".join(lines)


# @feature F1.3  chosen_payload - builds JSON-serializable chosen variant dictionary
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
def chosen_payload(result: VariantResult, pages: Sequence[ReferencePage]) -> dict[str, Any]:
    """Build JSON dictionary describing the winning OCR variant and metrics.

    Inputs: winning VariantResult and evaluated ReferencePages.
    Outputs: Dict with variant, dpi, preprocess, psm, metrics, reference_pages.
    Example: payload = chosen_payload(best, pages)
    """
    m = result.mean
    return {
        "dpi": result.variant.dpi,
        "metrics": {
            "cer": round(m.cer, 6),
            "digit_cer": round(m.digit_cer, 6),
            "number_precision": round(m.number_precision, 6),
            "number_recall": round(m.number_recall, 6),
            "seconds": round(result.seconds, 3),
            "wer": round(m.wer, 6),
        },
        "preprocess": result.variant.preprocess,
        "psm": result.variant.psm,
        "reference_pages": [p.source_file.name for p in pages],
        "variant": variant_name(result.variant),
    }


def _ocr_for(
    page: ReferencePage, variant: OcrVariant, *, lang: str = "ara", tesseract_cmd: str = ""
) -> str:
    """Module-level OCR hook delegating to ocr_page (monkeypatched in tests)."""
    return ocr_page(
        page.pdf_path, page.page_number, variant, lang=lang, tesseract_cmd=tesseract_cmd
    )


def _tesseract_version(tesseract_cmd: str) -> str:
    """Return Tesseract version string when available, else 'unknown'."""
    try:
        pytess: Any = importlib.import_module("pytesseract")
        if tesseract_cmd.strip():
            pytess.pytesseract.tesseract_cmd = tesseract_cmd.strip()
        return str(pytess.get_tesseract_version())
    except Exception:
        return "unknown"


def _parse_int_csv(raw: str) -> list[int]:
    """Parse comma-separated integers from CLI options like --dpis 200,300."""
    vals = [p.strip() for p in raw.split(",") if p.strip()]
    if not vals or not all(v.isdigit() for v in vals):
        raise ValueError(f"Expected comma-separated positive integers, got {raw!r}")
    return [int(v) for v in vals]


def _write_eval_outputs(
    pages: Sequence[ReferencePage],
    results: Sequence[VariantResult],
    report_text: str,
    out_path: Path,
    texts_dir: Path,
) -> None:
    """Save Markdown report and per-(page, variant) hypothesis text files."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report_text, encoding="utf-8", newline="\n")
    texts_dir.mkdir(parents=True, exist_ok=True)
    for r in results:
        v_name = variant_name(r.variant)
        for page, hyp in zip(pages, r.hypotheses, strict=True):
            fname = f"{page.pdf_path.stem}_p{page.page_number:03d}.{v_name}.txt"
            (texts_dir / fname).write_text(hyp, encoding="utf-8", newline="\n")


def _build_eval_parser() -> argparse.ArgumentParser:
    """Build argument parser for python -m app.f1_collect.ocr_eval."""
    parser = argparse.ArgumentParser(description="Evaluate OCR preprocessing variants.")
    parser.add_argument("--reference", type=Path, default=Path("data/ocr_reference"))
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--lang", default="ara")
    parser.add_argument("--dpis", default="200,300")
    parser.add_argument("--psms", default="3")
    parser.add_argument("--preprocess", default=None)
    parser.add_argument("--out", type=Path, default=Path("docs/results/ocr_arabic_eval.md"))
    parser.add_argument("--texts-dir", type=Path, default=Path("data/interim/ocr_eval"))
    parser.add_argument("--write-chosen", action="store_true")
    return parser


def _chosen_manifest_path(repo_root: Path) -> Path:
    """Return path to data/manifests/ocr.chosen.json (monkeypatched in tests)."""
    return repo_root / "data" / "manifests" / "ocr.chosen.json"


def _write_chosen_manifest(
    repo_root: Path, best: VariantResult, pages: Sequence[ReferencePage]
) -> None:
    """Persist winning variant payload to ocr.chosen.json."""
    chosen_path = _chosen_manifest_path(repo_root)
    chosen_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(chosen_payload(best, pages), sort_keys=True, indent=2, ensure_ascii=False)
    chosen_path.write_text(text + "\n", encoding="utf-8", newline="\n")


def _run_eval_cli(args: argparse.Namespace, repo_root: Path) -> int:
    """Execute ocr-eval flow and return exit code."""
    ref_dir = args.reference if args.reference.is_absolute() else repo_root / args.reference
    raw_dir = args.raw if args.raw.is_absolute() else repo_root / args.raw
    out_path = args.out if args.out.is_absolute() else repo_root / args.out
    texts_dir = args.texts_dir if args.texts_dir.is_absolute() else repo_root / args.texts_dir
    pages = load_reference_pages(ref_dir, raw_dir)
    if not pages:
        print(
            f"no reference pages in {ref_dir}: "
            "type at least 2 pages by hand first (see data/ocr_reference/README.md)"
        )
        return 2
    preps = (
        [p.strip() for p in args.preprocess.split(",") if p.strip()]
        if args.preprocess
        else list(PREPROCESSORS)
    )
    variants = default_variants(_parse_int_csv(args.dpis), preps, _parse_int_csv(args.psms))
    cmd = get_settings().tesseract_cmd
    results = evaluate_variants(
        pages, variants, ocr_fn=lambda pg, var: _ocr_for(pg, var, lang=args.lang, tesseract_cmd=cmd)
    )
    report_text = render_report(pages, results, tesseract_version=_tesseract_version(cmd))
    _write_eval_outputs(pages, results, report_text, out_path, texts_dir)
    ranked = sorted(results, key=variant_sort_key)
    print("\n".join(_ranking_section(ranked)))
    print(f"Chosen variant: {variant_name(ranked[0].variant)}")
    if args.write_chosen:
        _write_chosen_manifest(repo_root, ranked[0], pages)
    return 0


# @feature F1.3  main - CLI entrypoint for OCR variant evaluation
# @tests   backend/tests/f1_collect/test_ocr_eval.py
# @demo    make demo F=F1.2
def main(argv: list[str] | None = None) -> int:
    """Run OCR evaluation against hand-typed references and write report.

    Inputs: optional argv list (defaults to sys.argv[1:]).
    Outputs: exit code 0 on success, 2 when references/Tesseract/args are missing.
    Example: main(["--reference", "data/ocr_reference"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[3]
    args = _build_eval_parser().parse_args(argv if argv is not None else sys.argv[1:])
    try:
        return _run_eval_cli(args, repo_root)
    except (OcrUnavailable, ValueError) as exc:
        print(f"Error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
