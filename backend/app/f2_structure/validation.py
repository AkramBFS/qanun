"""Quality validation for structured legal texts: numbering, duplicates, pages (Feature F2.6)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from app.common.models import ArticleDraft


# @feature F2.6  ValidationReport - comprehensive quality validation metrics for structured text
# @tests   backend/tests/f2_structure/test_validation.py
# @demo    make demo F=F2.6
@dataclass(frozen=True)
class ValidationReport:
    """Diagnostic report summarizing article sequence continuity, anomalies, and coverage.

    Inputs:
        total_articles: Count of structured article objects.
        missing_numbers: Base article numbers missing from continuous sequence.
        duplicate_numbers: Article numbers appearing more than once.
        articles_per_page: Mapping of page numbers to count of contained articles.
        anomaly_flags: List of validation warnings or structural defects.

    Outputs:
        Immutable ValidationReport instance.

    Example:
        >>> rep = ValidationReport(158, [], [], {1: 3}, [])
        >>> rep.is_valid
        True
    """

    total_articles: int
    missing_numbers: list[int]
    duplicate_numbers: list[str]
    articles_per_page: dict[int, int]
    anomaly_flags: list[str]

    # @feature F2.6  ValidationReport.is_valid - True if no missing or duplicate articles exist
    # @tests   backend/tests/f2_structure/test_validation.py
    # @demo    make demo F=F2.6
    @property
    def is_valid(self) -> bool:
        """Return True when both missing and duplicate number collections are empty."""
        return len(self.missing_numbers) == 0 and len(self.duplicate_numbers) == 0

    # @feature F2.6  ValidationReport.to_dict - serializes validation metrics into dictionary
    # @tests   backend/tests/f2_structure/test_validation.py
    # @demo    make demo F=F2.6
    def to_dict(self) -> dict[str, Any]:
        """Convert validation report into JSON-serializable dictionary."""
        return {
            "total_articles": self.total_articles,
            "missing_numbers": self.missing_numbers,
            "duplicate_numbers": self.duplicate_numbers,
            "articles_per_page": self.articles_per_page,
            "anomaly_flags": self.anomaly_flags,
            "is_valid": self.is_valid,
        }


# @feature F2.6  validate_articles - verifies article number sequence, gaps, and page distribution
# @tests   backend/tests/f2_structure/test_validation.py
# @demo    make demo F=F2.6
def validate_articles(
    articles: Sequence[ArticleDraft],
    *,
    expected_count: int | None = None,
) -> ValidationReport:
    """Analyze segmented article drafts for numbering continuity and integrity.

    Inputs:
        articles: Sequence of extracted ArticleDraft objects.
        expected_count: Optional maximum expected article base number (e.g. 158 for Loi 90-11).

    Outputs:
        ValidationReport instance summarizing detected defects.

    Example:
        >>> rep = validate_articles([])
        >>> rep.total_articles
        0
    """
    if not articles:
        return ValidationReport(
            total_articles=0,
            missing_numbers=[],
            duplicate_numbers=[],
            articles_per_page={},
            anomaly_flags=["empty_articles_list"],
        )

    seen_numbers: set[str] = set()
    duplicate_numbers: list[str] = []
    base_numbers: set[int] = set()
    page_counts: dict[int, int] = defaultdict(int)
    anomalies: list[str] = []

    for a in articles:
        num = a.number.strip()
        if num in seen_numbers:
            duplicate_numbers.append(num)
        seen_numbers.add(num)

        base_numbers.add(a.base_number)
        page_counts[a.page_start] += 1

        if not a.content.strip():
            anomalies.append(f"article_{num}_empty_content")
        if a.flags:
            anomalies.extend([f"article_{num}_{flg}" for flg in a.flags])

    max_base = (
        expected_count if expected_count is not None else (max(base_numbers) if base_numbers else 0)
    )
    missing: list[int] = []
    for expected in range(1, max_base + 1):
        if expected not in base_numbers:
            missing.append(expected)

    return ValidationReport(
        total_articles=len(articles),
        missing_numbers=missing,
        duplicate_numbers=sorted(set(duplicate_numbers)),
        articles_per_page=dict(sorted(page_counts.items())),
        anomaly_flags=anomalies,
    )


# @feature F2.6  export_validation_reports - writes validation JSON and page distribution CSV
# @tests   backend/tests/f2_structure/test_validation.py
# @demo    make demo F=F2.6
def export_validation_reports(
    report: ValidationReport,
    out_dir: Path,
) -> tuple[Path, Path]:
    """Persist validation report to JSON and articles-per-page distribution to CSV.

    Inputs:
        report: ValidationReport instance to serialize.
        out_dir: Target directory path.

    Outputs:
        Tuple of (json_path, csv_path).

    Example:
        >>> rep = ValidationReport(1, [], [], {1: 1}, [])
        >>> # j_p, c_p = export_validation_reports(rep, Path("out"))
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "validation_report.json"
    csv_path = out_dir / "articles_per_page.csv"

    json_path.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["page", "article_count"])
        for p, count in sorted(report.articles_per_page.items()):
            writer.writerow([p, count])

    return json_path, csv_path


def _build_parser() -> argparse.ArgumentParser:
    """Create CLI parser for article validation."""
    parser = argparse.ArgumentParser(description="Validate structured legal articles.")
    parser.add_argument("--json", type=Path, required=True, help="Structured law JSON file")
    parser.add_argument("--expected-max", type=int, default=158, help="Expected max article number")
    parser.add_argument(
        "--out-dir", type=Path, default=Path("data/interim/validation"), help="Output directory"
    )
    return parser


def _parse_base_number(num_str: str, fallback: int) -> int:
    """Extract leading integer base_number from strings like '33 bis' or '73-1'."""
    head = num_str.strip().split("-")[0].split()[0] if num_str.strip() else ""
    return int(head) if head.isdigit() else fallback


def _collect_tree_articles(node: Any) -> list[dict[str, Any]]:
    """Flatten nested tree JSON nodes of type 'article' into raw article dicts."""
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if node.get("type") == "article" or "article_number" in node:
            found.append(node)
        for child in node.get("children", []):
            found.extend(_collect_tree_articles(child))
    return found


def _load_articles_from_json(json_path: Path) -> list[ArticleDraft]:
    """Load ArticleDraft objects from structured law JSON formats."""
    data = json.loads(json_path.read_text(encoding="utf-8"))
    raw_articles = (
        data.get("main", {}).get("articles")
        or data.get("structure", {}).get("articles")
        or data.get("articles")
        or []
    )
    if not raw_articles and "tree" in data:
        raw_articles = _collect_tree_articles(data["tree"])

    articles: list[ArticleDraft] = []
    for idx, a in enumerate(raw_articles, start=1):
        num_str = str(a.get("number") or a.get("article_number") or idx)
        raw_base = a.get("base_number")
        base = int(raw_base) if raw_base is not None else _parse_base_number(num_str, idx)
        content = str(a.get("text") or a.get("content") or "")
        pages = a.get("pages") or [a.get("page_start") or a.get("page") or 1]
        articles.append(
            ArticleDraft(
                number=num_str,
                base_number=base,
                content=content,
                paragraphs=a.get("paragraphs") or [content],
                heading_path=a.get("heading_path") or [],
                page_start=int(pages[0]) if pages else 1,
                page_end=int(a.get("page_end") or (pages[-1] if pages else 1)),
            )
        )
    return articles


# @feature F2.6  main - CLI entrypoint for structured legal document validation
# @tests   backend/tests/f2_structure/test_validation.py
# @demo    make demo F=F2.6
def main(argv: list[str] | None = None) -> int:
    """Validate structured article file and export diagnostics.

    Inputs:
        argv: Optional arguments list.

    Outputs:
        0 on success, non-zero on failure.

    Example:
        >>> main(["--json", "data/interim/structured_fr/01_law_90_11.json"])
        0
    """
    args = _build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    json_path = args.json
    if not json_path.is_file():
        print(f"File not found: {json_path}")
        return 1

    try:
        articles = _load_articles_from_json(json_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Invalid JSON file {json_path}: {exc}")
        return 2

    report = validate_articles(articles, expected_count=args.expected_max)
    j_p, c_p = export_validation_reports(report, args.out_dir)
    print(f"Validated {report.total_articles} articles: valid={report.is_valid}")
    print(f"Missing base numbers ({len(report.missing_numbers)}): {report.missing_numbers}")
    print(f"Wrote reports: {j_p.name}, {c_p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
