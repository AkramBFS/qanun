"""Offline console demo for Feature F4.4: Ontology query expansion."""

import sys
from pathlib import Path

from app.f4_retrieval.ontology import OntologyService


def main(argv: list[str] | None = None) -> int:
    """Load data/ontology/concepts_fr.csv and demonstrate downward-only query expansion.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    csv_path = Path(__file__).resolve().parents[3] / "data" / "ontology" / "concepts_fr.csv"
    service = OntologyService(Path("absent.sqlite"))
    service.load_csv(csv_path)
    for query in ("règles sur le CDD", "durée des congés annuels", "licenciement abusif"):
        res = service.expand(query)
        terms = [t.term for t in res.added_terms]
        print(f"F4.4 query={query!r} -> added={terms}")
    print("F4.4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
