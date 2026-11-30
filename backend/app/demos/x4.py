"""Console demo for Feature X4: consistent logging, redaction, and LLM call counter."""

from __future__ import annotations

import io
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.deps import get_pipeline
from app.common.app_logging import (
    configure_logging,
    format_call_counter,
    get_logger,
    read_call_counter,
)
from app.common.config import Settings
from app.common.db import connect
from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMRequest
from app.common.migrate import db_init
from app.common.models import Answer, AskRequest, StageTrace
from app.common.repository import llm_call_log_insert
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import AnswerPipeline, PipelineDeps
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier
from app.main import create_app


class _StubApiPipeline:
    """Minimal offline pipeline for demonstrating safe HTTP API access logs."""

    def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
        _ = today
        return Answer(
            question=request.question,
            language="fr",
            status="retrieval_only",
            confidence="insufficient",
            explanation="Fake demo answer.",
            stages=[StageTrace(stage="Q0", name="normalize", feature="F5.1", status="ok")],
        )


def main(argv: list[str] | None = None) -> int:
    """Demonstrate unified X4 logging across CLI, pipeline, API, redaction, and call counter."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("=== [Jurideazor] Feature X4 Demo: Logging & Call Counter ===")
    log_buffer = io.StringIO()
    fake_secret = "gsk" + "_" + "FakeDemoKeyNeverReal123456"
    configure_logging("INFO", stream=log_buffer, secrets=(fake_secret,))

    cli_log = get_logger("cli")
    cli_log.info(
        "redaction_check secret=%s email=%s phone=%s id=%s",
        fake_secret,
        "fake.user@example.dz",
        "+213 550 12 34 56",
        "1234567890123456",
    )

    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "demo_x4.sqlite"
        db_init(db_path)

        # 1. Gateway + pipeline logs (fake miss + cache hit)
        gw = LLMGateway(FakeBackend({"demo_x4": "synthetic text"}), db_path=db_path)
        req = LLMRequest(task="demo_x4", prompt="fake legal query")
        gw.generate_text(req)
        gw.generate_text(req)

        with closing(connect(db_path)) as conn:
            llm_call_log_insert(
                conn,
                task="query_analysis",
                model="openai/gpt-oss-120b",
                mode="real",
                cache_hit=False,
                backend_calls=1,
                tokens_in=250,
                tokens_out=80,
                latency_ms=320,
                status="ok",
                error=None,
            )

        pipe = AnswerPipeline(
            PipelineDeps(
                db_path=db_path,
                gateway=gw,
                retriever=Bm25Retriever(db_path, version_manager=VersionManager(db_path)),
                version_manager=VersionManager(db_path),
                ontology=OntologyService(db_path),
                graph=GraphService(db_path),
                analyzer=QueryAnalyzer(gw),
                generator=AnswerGenerator(gw),
                verifier=CitationVerifier(db_path),
                composer=AnswerComposer(),
                scorer=ConfidenceScorer(),
                rule_engine=RuleEngine(),
            )
        )
        pipe.run(AskRequest(question="Fake question from fake.user@example.dz"))

        # 2. API request log (safe path/status/duration, no PII)
        app = create_app()
        configure_logging("INFO", stream=log_buffer, secrets=(fake_secret,))
        app.dependency_overrides[get_pipeline] = lambda: _StubApiPipeline()
        try:
            TestClient(app).post(
                "/api/ask",
                json={"question": "Fake API call by fake.user@example.dz 0550112233"},
            )
        finally:
            app.dependency_overrides.clear()

        # 3. Easy-to-read LLM call counter summary
        snapshot = read_call_counter(
            db_path, settings=Settings(llm_daily_requests=900, llm_daily_tokens=180000)
        )

    print("\n1) Unified UTC log lines (CLI + LLM + Pipeline + API, secrets/PII redacted):")
    for line in log_buffer.getvalue().strip().splitlines():
        print(f"  {line}")

    print("\n2) Easy-to-read LLM call counter:")
    print(format_call_counter(snapshot))
    print("\nX4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
