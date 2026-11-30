"""Console demo for Feature F6.5: Under the hood Q0-Q8 stage trace and B-002 telemetry."""

from __future__ import annotations

import sys

from fastapi.testclient import TestClient

from app.api.deps import get_pipeline
from app.common.models import Answer, AskRequest, StageTrace
from app.main import create_app


class _TracePipeline:
    """Fake pipeline emitting Q0-Q8 StageTraces with B-002 telemetry and debug data."""

    def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
        _ = today
        traces = [
            StageTrace(
                stage="Q0",
                name="normalize",
                feature="F5.1",
                status="ok",
                duration_ms=1,
                summary="lang=fr",
                data={"internal_tokens": ["zorbax"]},
            ),
            StageTrace(
                stage="Q1",
                name="query_analysis",
                feature="F5.1",
                status="ok",
                duration_ms=18,
                summary="in_scope=True, difficulty=direct",
                llm_calls=0,
                cached_calls=1,
                data={
                    "model_name": "openai/gpt-oss-120b",
                    "cache_hit": True,
                    "prompt_file": "prompts/query_analysis.v1.txt",
                    "schema_name": "Analysis",
                    "repair_attempts": 0,
                    "raw_prompt_internal": "stripped unless debug=true",
                },
            ),
            StageTrace(
                stage="Q3",
                name="hybrid_retrieval",
                feature="F4.3",
                status="ok",
                duration_ms=9,
                summary="method=hybrid, 3 hit(s), top=0.033",
                data={"effective_method": "hybrid"},
            ),
            StageTrace(
                stage="Q6",
                name="generation",
                feature="F5.2",
                status="ok",
                duration_ms=42,
                summary="1 claim(s)",
                llm_calls=1,
                cached_calls=0,
                data={
                    "model_name": "openai/gpt-oss-120b",
                    "cache_hit": False,
                    "prompt_file": "prompts/answer_generation.v1.txt",
                    "schema_name": "GeneratedAnswer",
                    "repair_attempts": 0,
                },
            ),
            StageTrace(
                stage="Q7",
                name="verification",
                feature="F5.3",
                status="ok",
                duration_ms=2,
                summary="attempt 1: passed",
            ),
            StageTrace(
                stage="Q8",
                name="composition",
                feature="F5.5",
                status="ok",
                duration_ms=1,
                summary="status=answered, confidence=high",
            ),
        ]
        return Answer(
            question=request.question,
            language="fr",
            status="answered",
            confidence="high",
            short_answer="Réponse factice vérifiée.",
            explanation="Explication factice.",
            stages=traces,
            llm_calls=1,
            cached_calls=1,
            elapsed_ms=73,
        )


def main(argv: list[str] | None = None) -> int:
    """Demonstrate F6.5 public B-002 telemetry (debug=False) and full traces (debug=True)."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("=== [Jurideazor] Feature F6.5 Demo: Under the Hood (Q0-Q8 Trace) ===")

    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: _TracePipeline()
    try:
        tc = TestClient(app)
        pub = tc.post("/api/ask", json={"question": "Règle du zorbax ?", "debug": False}).json()
        dbg = tc.post("/api/ask", json={"question": "Règle du zorbax ?", "debug": True}).json()
    finally:
        app.dependency_overrides.clear()

    print(
        f"1) debug=False: llm_calls={pub['llm_calls']} cached_calls={pub['cached_calls']} "
        f"elapsed_ms={pub['elapsed_ms']}"
    )
    for st in pub["stages"]:
        print(f"   {st['stage']} | {st['name']} | {st['status']} | data={st['data']}")

    q1_dbg = next(st for st in dbg["stages"] if st["stage"] == "Q1")
    print(f"2) debug=True Q1 keys: {sorted(q1_dbg['data'].keys())}")
    print("UI surface: inline WorkLog ('Worked for ...') on http://localhost:5173/")
    print("F6.5 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
