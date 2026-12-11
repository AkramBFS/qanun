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
        import tempfile

        import pymupdf

        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_pdf = Path(tmp_dir) / "fake_loi.pdf"
            doc_pdf = pymupdf.open()
            page = doc_pdf.new_page()
            page.insert_text((72, 72), "TITRE I - Demo\nArticle 1er. — Texte fictif.")
            doc_pdf.save(fake_pdf)
            doc_pdf.close()
            fake_doc = segment_pdf(fake_pdf)
            print(f"F2.1 synthetic fallback articles={len(fake_doc.main.articles)}")
            return 0

    doc = segment_pdf(pdf_path)
    report = build_report(doc)
    violations = check_invariants(doc)

    json_out = repo_root / "data" / "interim" / "loi90-11.articles.json"
    checklist_out = repo_root / "docs" / "results" / "f2_1_boundary_check.md"
    if checklist_out.is_file():
        checklist_out = repo_root / "data" / "interim" / "f2_1_boundary_check.preview.md"
    write_outputs(doc, json_out, checklist_out, source_name=PDF_NAME)

    print("=== SEGMENTATION SUMMARY ===")
    units = [("front", doc.front), ("main", doc.main)]
    for uname, ures in units:
        if ures is None:
            continue
        urep = report[uname]
        print(f"\n--- UNIT: {uname.upper()} ---")
        print(f"Pages: {ures.n_pages}")
        print(f"Articles: {len(ures.articles)}")
        print(f"Preamble characters: {len(ures.preamble)}")
        print(f"Closing characters: {len(ures.closing)}")
        print(f"Headings detected: {len(ures.headings)}")
        print(f"Rejected candidate headers: {len(ures.rejected)}")
        print(f"Dehyphenations: {ures.dehyphenated_count}")
        sub_arts = urep.get("sub_articles", [])
        print(f"Sub-articles: {len(sub_arts)} -> {sub_arts}")
        print(f"Bare marker removals: {urep.get('bare_marker_removals', 0)}")
        furniture = urep.get("leftover_furniture", [])
        print(f"Leftover furniture warnings: {len(furniture)}")
        for art_num, line_txt, reason in furniture:
            print(f"  Suspicious (Art. {art_num}, {reason}): {line_txt!r}")

        print("Flag counts:")
        for flag, cnt in sorted(urep["flag_counts"].items()):
            print(f"  {flag}: {cnt}")

    print("\n=== INVARIANT AUDIT ===")
    if not violations:
        print("  All invariants passed (healthy).")
    else:
        for v in violations:
            print(f"  {v}")

    print("\n=== SAMPLE ARTICLES (MAIN) ===")
    main_arts = doc.main.articles
    sample_indices = [0, 1, 2, len(main_arts) - 2, len(main_arts) - 1]
    valid_indices = [i for i in sample_indices if 0 <= i < len(main_arts)]
    for idx in sorted(set(valid_indices)):
        art = main_arts[idx]
        snippet = art.content[:160].replace("\n", " ")
        print(
            f"Article {art.number} (Pages {art.page_start}-{art.page_end}) "
            f"Path: {art.heading_path}\n  Content: {snippet}...\n"
        )

    hard_violations = [v for v in violations if not v.startswith("WARN:")]
    return 1 if hard_violations else 0


if __name__ == "__main__":
    sys.exit(main())
