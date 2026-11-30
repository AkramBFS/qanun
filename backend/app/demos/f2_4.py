"""Console demo for Feature F2.4: relations of an invented amending text."""

from app.f2_structure.relation_extractor import RelationExtractor

_PREAMBLE = "Vu la Constitution ; Vu la loi n° 00-99, notamment son article 5 ;"
_BODY = """Art. 1. — L'article 5 de la loi n° 00-99 est abrogé.
Art. 2. — L'article 6 est abrogé.
Art. 3. — Les modalités d'application de l'article 7 de la loi n° 00-98 sont fixées ici."""


def main() -> int:
    """Print the proposals of the FAKE preamble, then of the FAKE body."""
    extractor = RelationExtractor()
    found = extractor.extract_from_preamble(_PREAMBLE, main_ref_key="loi-00-01")
    found += extractor.extract_from_text(
        _BODY, source_ref_key="loi-00-01", known_ref_keys=["loi-00-99", "loi-00-98"]
    )
    for item in found:
        print(
            f"{item.relation_type:10}{item.to_ref_key}#{item.to_article_number} {item.confidence}"
        )
    print("F2.4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
