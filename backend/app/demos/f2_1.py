"""Console demo for Feature F2.1: Article Segmentation."""

import sys
from pathlib import Path

from app.f2_structure.article_segmenter import segment_pdf
from app.f2_structure.report import (
    build_report,
    check_invariants,
    write_outputs,
)

PDF_NAME = "loi90-11_1990.pdf"


def main() -> int:
    """Execute end-to-end segmentation demo on the real loi 90-11 PDF."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    repo_root = Path(__file__).resolve().parents[3]
    pdf_path = repo_root / "data" / "raw" / PDF_NAME

    if not pdf_path.is_file():
        print(f"Demo file not found: {pdf_path}", file=sys.stderr)
        return 1

    result = segment_pdf(pdf_path)
    report = build_report(result)
    violations = check_invariants(result)

    json_out = repo_root / "data" / "interim" / "loi90-11.articles.json"
    checklist_out = repo_root / "docs" / "results" / "f2_1_boundary_check.md"
    write_outputs(result, json_out, checklist_out, source_name=PDF_NAME)

    print("=== SEGMENTATION SUMMARY ===")
    print(f"Pages: {result.n_pages}")
    print(f"Articles: {len(result.articles)}")
    print(f"Preamble characters: {len(result.preamble)}")
    print(f"Closing characters: {len(result.closing)}")
    print(f"Headings detected: {len(result.headings)}")
    print(f"Rejected candidate headers: {len(result.rejected)}")
    print(f"Dehyphenations: {result.dehyphenated_count}")

    print("\n=== FLAG COUNTS ===")
    for flag, cnt in sorted(report["flag_counts"].items()):
        print(f"  {flag}: {cnt}")

    print(f"\n=== REJECTED CANDIDATES ({len(result.rejected)}) ===")
    for reason, cnt in sorted(report["rejected_count_by_reason"].items()):
        print(f"  {reason}: {cnt}")

    print("\n=== INVARIANT AUDIT ===")
    if not violations:
        print("  All invariants passed (healthy).")
    else:
        for v in violations:
            print(f"  {v}")

    print("\n=== SAMPLE ARTICLES ===")
    sample_indices = [0, 1, 2, len(result.articles) - 2, len(result.articles) - 1]
    valid_indices = [i for i in sample_indices if 0 <= i < len(result.articles)]
    for idx in sorted(set(valid_indices)):
        art = result.articles[idx]
        snippet = art.content[:160].replace("\n", " ")
        print(
            f"Article {art.number} (Pages {art.page_start}-{art.page_end}) "
            f"Path: {art.heading_path}\n  Content: {snippet}...\n"
        )

    # Exit code 1 if check_invariants returns anything that does not start with 'WARN:'
    hard_violations = [v for v in violations if not v.startswith("WARN:")]
    return 1 if hard_violations else 0


if __name__ == "__main__":
    sys.exit(main())
