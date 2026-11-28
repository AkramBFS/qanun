"""Console demo for Feature F3.1: amendment parsing on an invented text."""

from app.f3_versions.amendment_parser import parse_amendment_text

_TEXT = """Art. 1. — L'article 5 de la loi n° 00-99 est modifié comme suit :
« Art. 5. — Il reçoit cinq jetons. »
Art. 2. — L'article 6 de la loi n° 00-99 est modifié comme suit : « Art. 6. — ...... Fin. »
Art. 3. — La loi n° 00-99 est complétée par un article 7 bis : « Art. 7 bis. — Texte neuf. »
Art. 4. — L'alinéa 2 de l'article 8 de la loi n° 00-99 est abrogé.
Art. 5. — Les articles 9 et 10 de la loi n° 00-99 sont abrogés.
Art. 6. — La présente loi prend effet à compter du 1er mai 2001."""


def main() -> int:
    """Print every operation found in the FAKE amending text."""
    for op in parse_amendment_text(_TEXT, target_ref_key="loi-00-99"):
        print(
            f"{op.kind:9}{op.target_number:7}{op.effective_date}  {op.confidence}  {op.new_content}"
        )
    print("F3.1 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
