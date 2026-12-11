"""Offline console demo for Feature F1.5: Labour-law relevance filter."""

import sys

from app.f1_collect.relevance import RelevanceFilter


def main(argv: list[str] | None = None) -> int:
    """Classify sample in-scope and out-of-scope enactments offline with RelevanceFilter.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    filt = RelevanceFilter(gateway=None)
    samples = [
        (
            "Loi modifiant la loi n° 90-11 relative aux relations de travail",
            "Vu la loi n° 90-11 relative aux relations de travail et la durée légale du travail.",
        ),
        (
            "Décret portant création d'une réserve naturelle maritime",
            "Le présent décret crée une aire marine protégée pour la faune côtière.",
        ),
    ]
    for title, body in samples:
        res = filt.classify(body, title=title)
        print(f"F1.5 relevant={res.relevant} band={res.band} | {title}")
    print("F1.5 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
