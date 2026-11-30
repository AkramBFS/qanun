"""Console demo for Feature F5.1: query analysis with a scripted FAKE model."""

import json
import tempfile
from pathlib import Path

from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.migrate import db_init
from app.f5_reasoning.query_analyzer import QueryAnalyzer


def main() -> int:
    """Show how code corrects a model that invents a date and a fact."""
    model = {
        "question_language": "fr",
        "search_query_fr": "regle contrat CDD",
        "in_scope": True,
        "difficulty": "direct",
        "as_of_date": "1995-07-14",
        "date_explicit": True,
        "facts": [
            {"name": "contract", "value": "CDD", "evidence": "en CDD"},
            {"name": "age", "value": "30", "evidence": "30 ans"},
        ],
    }
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "fake.sqlite"
        db_init(path)
        backend = FakeBackend({"query_analysis": json.dumps(model)})
        analyzer = QueryAnalyzer(LLMGateway(backend=backend, db_path=path))
        for question in ("En 1995, en CDD, quelle règle ?", "En CDD, quelle règle ?"):
            result = analyzer.analyze(question, today="2026-01-15")
            facts = [fact.name for fact in result.facts]
            print(
                f"{question} -> {result.question_language} {result.difficulty} "
                f"date={result.as_of_date} facts={facts}"
            )
    print("F5.1 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
