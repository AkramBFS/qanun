"""Offline console demo for Feature F1.4: Official Gazette issue splitting."""

import sys

from app.f1_collect.issue_splitter import split_gazette
from app.f1_collect.pdf_text import PageText


def main(argv: list[str] | None = None) -> int:
    """Split a synthetic two-enactment gazette page into discrete LegalEnactment items.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    pages = [
        PageText(
            number=1,
            text=(
                "Loi n° 00-91 du 5 mars 2000 relative aux jetons fictifs.\n"
                "Article 1er. — Disposition fictive alpha.\n"
                "Décret exécutif n° 00-92 du 6 mars 2000 portant application.\n"
                "Article 1er. — Disposition fictive beta.\n"
            ),
        )
    ]
    enactments = split_gazette(pages, lang="fra")
    print(f"F1.4 split {len(enactments)} enactment(s) from synthetic gazette:")
    for en in enactments:
        print(f"  [{en.type_code}] number={en.number} pages={en.start_page}-{en.end_page}")
    print("F1.4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
