"""Offline console demo for Feature F2.3: Legal metadata and visa extraction."""

import sys

from app.f2_structure.metadata import extract_document_metadata


def main(argv: list[str] | None = None) -> int:
    """Extract statutory metadata, dates, and visas from a synthetic French preamble.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    lines = [
        "Loi n° 00-99 du 12 mars 2000 relative aux relations fictives.",
        "Le Président de la République,",
        "Vu la Constitution ;",
        "Vu la loi n° 00-10 du 1er janvier 2000 ;",
        "Promulgue la loi dont la teneur suit :",
    ]
    meta = extract_document_metadata(lines, lang="fra")
    print(f"F2.3 kind={meta.doc_type} number={meta.number} date={meta.date_signed}")
    print(f"F2.3 visas={len(meta.visas)} -> {meta.visas}")
    print("F2.3 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
