"""Verification report, invariant checks, and output serialization (Feature F2.1)."""

import json
import statistics
from collections import Counter
from pathlib import Path

from app.common.models import ArticleDraft
from app.f2_structure.models import SegmentationResult
from app.f2_structure.patterns import ARTICLE_HEADER_RE, match_heading


# @feature F2.1 build_report - compute comprehensive segmentation statistics
# @tests   backend/tests/f2_structure/test_report.py
# @demo    make demo F=F2.1
def build_report(result: SegmentationResult) -> dict:
    """Generate structured summary dictionary of segmentation metrics and anomalies.

    Inputs:
        result: SegmentationResult object from document segmentation.

    Outputs:
        Deterministic, JSON-serializable dictionary with segmentation statistics.

    Example:
        >>> res = SegmentationResult()
        >>> rep = build_report(res)
        >>> rep["n_articles"]
        0
    """
    articles = result.articles
    bases = [a.base_number for a in articles]
    base_min = min(bases) if bases else 0
    base_max = max(bases) if bases else 0
    base_set = set(bases)
    missing = [b for b in range(1, base_max + 1) if b not in base_set]

    number_counts = Counter(a.number for a in articles)
    duplicates = [num for num, cnt in number_counts.items() if cnt > 1]
    suffix_articles = [a.number for a in articles if a.suffix is not None]

    flag_counts: dict[str, int] = {}
    for a in articles:
        for f in a.flags:
            flag_counts[f] = flag_counts.get(f, 0) + 1

    rejected_reasons = Counter(r.reason for r in result.rejected)
    rejected_30 = [
        {
            "page": r.page,
            "line_text": r.line_text,
            "reason": r.reason,
            "context": r.context,
        }
        for r in result.rejected[:30]
    ]

    # Group removed lines by (text, reason)
    removed_grouped: dict[tuple[str, str], list[int]] = {}
    for r in result.removed_lines:
        removed_grouped.setdefault((r.text, r.reason), []).append(r.page)
    removed_summary = [
        {
            "text": text,
            "reason": reason,
            "count": len(pages),
            "pages_sample": sorted(set(pages))[:5],
        }
        for (text, reason), pages in removed_grouped.items()
    ]

    heading_levels = Counter(h.level for h in result.headings)
    headings_first_60 = [
        {"level": h.level, "label": h.label, "page": h.page} for h in result.headings[:60]
    ]
    long_headings = [
        {
            "label": h.label,
            "page": h.page,
            "title_line_count": h.title_line_count,
        }
        for h in result.headings
        if h.title_line_count > 3
    ]

    lengths = [len(a.content) for a in articles]
    content_len = {
        "min": min(lengths) if lengths else 0,
        "median": float(statistics.median(lengths)) if lengths else 0.0,
        "max": max(lengths) if lengths else 0,
    }

    total_paras = sum(len(a.paragraphs) for a in articles)
    avg_paras = round(total_paras / len(articles), 2) if articles else 0.0

    all_text = result.preamble + result.closing + "".join(a.content for a in articles)
    replacement_count = all_text.count("\ufffd")

    sorted_by_len = sorted(articles, key=lambda a: len(a.content))
    shortest_10 = [{"number": a.number, "length": len(a.content)} for a in sorted_by_len[:10]]
    longest_10 = [{"number": a.number, "length": len(a.content)} for a in sorted_by_len[-10:][::-1]]

    return {
        "n_pages": result.n_pages,
        "n_articles": len(articles),
        "base_min": base_min,
        "base_max": base_max,
        "missing_base_numbers": missing,
        "duplicate_numbers": duplicates,
        "articles_with_suffix": suffix_articles,
        "flag_counts": flag_counts,
        "rejected_count_by_reason": dict(rejected_reasons),
        "rejected_first_30": rejected_30,
        "removed_lines_summary": removed_summary,
        "headings_by_level": {str(lvl): cnt for lvl, cnt in heading_levels.items()},
        "headings_first_60": headings_first_60,
        "long_headings": long_headings,
        "content_length": content_len,
        "avg_paragraphs_per_article": avg_paras,
        "dehyphenated_count": result.dehyphenated_count,
        "replacement_char_count": replacement_count,
        "outliers": {
            "shortest_10": shortest_10,
            "longest_10": longest_10,
        },
        "preamble_chars": len(result.preamble),
        "closing_chars": len(result.closing),
    }


# @feature F2.1 check_invariants - verify structural invariants on segmentation result
# @tests   backend/tests/f2_structure/test_report.py
# @demo    make demo F=F2.1
def check_invariants(result: SegmentationResult) -> list[str]:
    """Audit structural integrity and invariant guarantees of segmented text.

    Inputs:
        result: SegmentationResult instance to evaluate.

    Outputs:
        List of human-readable violation strings; empty list indicates full compliance.

    Example:
        >>> res = SegmentationResult()
        >>> isinstance(check_invariants(res), list)
        True
    """
    violations: list[str] = []
    articles = result.articles

    # (a) base numbers contiguous from 1 to maximum
    if not articles:
        violations.append("No articles found")
    else:
        bases = [a.base_number for a in articles]
        base_set = set(bases)
        max_base = max(bases)
        min_base = min(bases)
        if min_base > 1:
            violations.append(f"Base numbers do not start at 1 (starts at {min_base})")
        missing = [b for b in range(1, max_base + 1) if b not in base_set]
        if missing:
            violations.append(f"Base numbers not contiguous: missing {missing}")

    # (b) no duplicate (base, suffix)
    seen_pairs: set[tuple[int, str | None]] = set()
    dup_pairs: set[tuple[int, str | None]] = set()
    for a in articles:
        pair = (a.base_number, a.suffix)
        if pair in seen_pairs:
            dup_pairs.add(pair)
        seen_pairs.add(pair)
    if dup_pairs:
        violations.append(f"Duplicate article numbers found: {sorted(dup_pairs)}")

    # (c) no article content contains line matching ARTICLE_HEADER_RE
    # (d) no article content contains line matching match_heading
    for a in articles:
        for line in a.content.splitlines():
            s = line.strip()
            if ARTICLE_HEADER_RE.match(s):
                violations.append(f"Article {a.number} contains embedded article header: {s!r}")
            if match_heading(s) is not None:
                violations.append(f"Article {a.number} contains embedded heading: {s!r}")

    # (e) no U+FFFD anywhere
    all_text = result.preamble + result.closing + "".join(a.content for a in articles)
    if "\ufffd" in all_text:
        violations.append("Found U+FFFD replacement characters in text")

    # (f) empty content warning unless abrogated
    for a in articles:
        if not a.content.strip():
            if not a.is_abrogated_marker and "abrogated_marker" not in a.flags:
                violations.append(f"WARN: Article {a.number} has empty content")

    # (g) preamble is non-empty
    if not result.preamble.strip():
        violations.append("Preamble is empty")

    # (h) closing is non-empty or last article has no_closing_marker (then WARN)
    if not result.closing.strip():
        if articles and "no_closing_marker" in articles[-1].flags:
            violations.append("WARN: Closing formula is empty (flagged with no_closing_marker)")
        else:
            violations.append(
                "Closing formula is empty and last article has no no_closing_marker flag"
            )

    return violations


# @feature F2.1 select_checklist - select representative articles for human review
# @tests   backend/tests/f2_structure/test_report.py
# @demo    make demo F=F2.1
def select_checklist(result: SegmentationResult, minimum: int = 40) -> list[ArticleDraft]:
    """Select boundary, flagged, outlier, and evenly sampled articles for verification.

    Inputs:
        result: SegmentationResult object containing all segmented articles.
        minimum: Minimum target number of articles to select.

    Outputs:
        Sublist of ArticleDraft instances ordered by appearance.

    Example:
        >>> res = SegmentationResult()
        >>> select_checklist(res)
        []
    """
    articles = result.articles
    n = len(articles)
    if n == 0:
        return []
    if n <= minimum:
        return list(articles)

    selected: set[int] = set()
    # 1. First and last
    selected.add(0)
    selected.add(n - 1)

    # 2. Every flagged article and every article with a suffix
    for i, a in enumerate(articles):
        if a.flags or a.suffix is not None:
            selected.add(i)

    # 3. 5 shortest and 5 longest
    sorted_indices = sorted(range(n), key=lambda i: len(articles[i].content))
    for i in sorted_indices[:5]:
        selected.add(i)
    for i in sorted_indices[-5:]:
        selected.add(i)

    # 4. Evenly spaced articles until target reached
    target = min(minimum, n)
    step = max(1, n // target)
    for i in range(0, n, step):
        if len(selected) >= target:
            break
        selected.add(i)

    # If still below target, fill with sequential indices
    if len(selected) < target:
        for i in range(n):
            selected.add(i)
            if len(selected) >= target:
                break

    return [articles[i] for i in sorted(selected)]


# @feature F2.1 write_outputs - serialize JSON report and Markdown checklist
# @tests   backend/tests/f2_structure/test_report.py
# @demo    make demo F=F2.1
def write_outputs(
    result: SegmentationResult,
    json_path: Path,
    checklist_path: Path,
    source_name: str = "",
) -> None:
    """Write machine-readable JSON dataset and human-auditable markdown boundary checklist.

    Inputs:
        result: Completed SegmentationResult instance.
        json_path: Output file path for JSON export.
        checklist_path: Output file path for Markdown checklist.
        source_name: Optional name identifier for source document.

    Outputs:
        None (writes files to disk).

    Example:
        >>> res = SegmentationResult()
        >>> write_outputs(res, Path("out.json"), Path("check.md"))
    """
    json_path.parent.mkdir(parents=True, exist_ok=True)
    checklist_path.parent.mkdir(parents=True, exist_ok=True)

    report_dict = build_report(result)
    export_payload = {
        "source_file": source_name,
        "report": report_dict,
        "preamble": result.preamble,
        "closing": result.closing,
        "articles": [a.model_dump() for a in result.articles],
    }

    with json_path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(export_payload, f, indent=2, ensure_ascii=False)

    checklist_items = select_checklist(result)
    checklist_msg = (
        "Generated by F2.1. A human compares each row with the PDF page and ticks it. "
        "Do not edit the text."
    )
    lines: list[str] = [
        checklist_msg,
        "",
        "| Article | PDF page | Starts with | Ends with | Boundary OK? |",
        "| --- | --- | --- | --- | --- |",
    ]

    for a in checklist_items:
        page_str = (
            str(a.page_start) if a.page_start == a.page_end else f"{a.page_start}-{a.page_end}"
        )
        content_norm = " ".join(a.content.split())
        start_txt = content_norm[:100].replace("|", "\\|")
        end_txt = content_norm[-100:].replace("|", "\\|") if len(content_norm) > 100 else start_txt
        lines.append(f"| {a.number} | {page_str} | {start_txt} | {end_txt} | [ ] |")

    with checklist_path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
