"""Offline console demo for Feature F1.3: PDF text extraction and layer stats."""

import sys
import tempfile
from pathlib import Path

import pymupdf

from app.f1_collect.pdf_text import extract_pages, text_layer_stats


def main(argv: list[str] | None = None) -> int:
    """Generate a synthetic 2-page PDF, extract its text layer, and print layer stats.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        pdf_path = Path(tmp_dir) / "fake_jo.pdf"
        doc = pymupdf.open()
        p1 = doc.new_page()
        p1.insert_text((72, 72), "Article 1er. — Texte fictif de demonstration.")
        p2 = doc.new_page()
        p2.insert_text((72, 72), "Art. 2. — Deuxieme page fictive.")
        doc.save(pdf_path)
        doc.close()

        pages = extract_pages(pdf_path)
        stats = text_layer_stats(pages)
        print(f"F1.3 extracted {len(pages)} pages; stats={stats}")
        for page in pages:
            print(f"  Page {page.number}: {page.text.strip()}")
    print("F1.3 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
