
import csv
from pathlib import Path

from app.f1_collect.joradp import probe_pdf
from app.f1_collect.pdf_text import extract_pages
from app.f1_collect.ocr import extract_pages_ocr
from app.f1_collect.f1_5_splitter import (
    split_gazette_f1_5 as split_gazette,
)


# Project root: qanun/
ROOT = Path(__file__).resolve().parents[2]

PDF_DIR = ROOT / "data" / "raw"
OUTPUT = ROOT / "data" / "interim" / "f1_5_candidates.csv"

# Official Gazette issues only.
# The Constitution and Loi 90-11 are reference documents,
# not Gazette issues for this splitting test.
TARGET_PDFS = [
    "A1990001.pdf",
    "A1990057.pdf",
    "A2026077.pdf",
    "A2026078.pdf",
    "F2026078.pdf",
]

FIELDS = [
    "source_pdf",
    "doc_id",
    "type",
    "type_label",
    "number",
    "title",
    "date_signed",
    "start_page",
    "end_page",
    "raw_text",
    "label",
    "justification",
]


def process_pdf(pdf_path: Path) -> list[dict]:
    print(f"\nProcessing: {pdf_path.name}")

    probe = probe_pdf(pdf_path)

    print(f"  Valid: {probe.ok}")
    print(f"  Pages: {probe.pages}")
    print(f"  Extraction method: {probe.extraction_method}")

    if not probe.ok:
        print(f"  ERROR: {probe.error}")
        return []

    # Determine language from the Gazette edition.
    lang = "fra" if pdf_path.name.upper().startswith("F") else "ara"

    # Extract page text using the appropriate method.
    if probe.extraction_method == "text_layer":
        pages = extract_pages(pdf_path)

    elif probe.extraction_method == "ocr":
        pages = extract_pages_ocr(
            pdf_path,
            lang=lang,
        )

    else:
        raise ValueError(
            f"Unsupported extraction method: "
            f"{probe.extraction_method}"
        )

    print(f"  Pages extracted: {len(pages)}")

    # Split the Gazette into independent legal enactments.
    enactments = split_gazette(pages, lang=lang)

    print(f"  Splitter candidates: {len(enactments)}")

    results = []

    for item in enactments:
        text = (item.raw_text or "").strip()

        if not text:
            continue

        results.append({
            "source_pdf": pdf_path.name,
            "doc_id": item.doc_id,
            "type": item.type_code,
            "type_label": item.type_label,
            "number": item.number,
            "title": item.title,
            "date_signed": item.date_signed,
            "start_page": item.start_page,
            "end_page": item.end_page,
            "raw_text": text,
            "label": "",
            "justification": "",
        })

    print(f"  Non-empty candidates: {len(results)}")

    return results


def main():
    if not PDF_DIR.exists():
        raise FileNotFoundError(
            f"PDF directory not found: {PDF_DIR}"
        )

    all_results = []
    missing_files = []
    failed_files = []

    for filename in TARGET_PDFS:
        pdf_path = PDF_DIR / filename

        if not pdf_path.exists():
            print(f"\nMISSING FILE: {filename}")
            missing_files.append(filename)
            continue

        try:
            results = process_pdf(pdf_path)
            all_results.extend(results)

        except Exception as exc:
            print(
                f"\nFAILED: {filename}: "
                f"{type(exc).__name__}: {exc}"
            )
            failed_files.append(filename)

    # Save candidates without modifying the original PDFs.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=FIELDS,
        )
        writer.writeheader()
        writer.writerows(all_results)

    print("\n========== SUMMARY ==========")
    print(f"PDFs selected: {len(TARGET_PDFS)}")
    print(f"PDFs missing: {len(missing_files)}")
    print(f"PDFs failed: {len(failed_files)}")
    print(f"Candidates extracted: {len(all_results)}")
    print(f"Output file: {OUTPUT}")

    if len(all_results) >= 30:
        print("At least 30 candidates extracted.")
        print("Manual validation is still required.")
    else:
        print("Fewer than 30 candidates extracted.")
        print("Additional Gazette issues may be needed.")


if __name__ == "__main__":
    main()
