"""Unit and integration tests for Feature X4 logging, redaction, and call counter."""

from __future__ import annotations

import io
import logging
import re
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_pipeline
from app.common.app_logging import (
    CallCounterSnapshot,
    RedactingFilter,
    configure_logging,
    format_call_counter,
    get_logger,
    read_call_counter,
    sanitize_log_text,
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


def _fake_groq_key() -> str:
    """Build a synthetic Groq-shaped secret via concatenation so hooks stay clean."""
    return "gsk" + "_" + "FakeUnitTestSecretKey123456"


def _fake_google_key() -> str:
    """Build a synthetic Google-shaped secret via concatenation so hooks stay clean."""
    return "AIza" + "SyFakeUnitTestSecretKey12345678901234"


def test_sanitize_log_text_masks_secrets_and_personal_data() -> None:
    """Verify API keys, Bearer tokens, emails, phones, and long IDs are redacted."""
    groq = _fake_groq_key()
    google = _fake_google_key()
    custom = "ultra-secret-runtime-token"
    raw = (
        f"groq={groq} google={google} auth=Bearer tok_abc123456789 "
        f"custom={custom} email=karim.test@example.dz "
        "phone=+213 550 12 34 56 id=1234567890123456"
    )
    cleaned = sanitize_log_text(raw, secrets=(custom,))
    for forbidden in (
        groq,
        google,
        "tok_abc123456789",
        custom,
        "karim.test@example.dz",
        "550 12 34 56",
        "1234567890123456",
    ):
        assert forbidden not in cleaned
    assert "[REDACTED]" in cleaned
    assert "[REDACTED_KEY]" in cleaned
    assert "Bearer [REDACTED]" in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_PHONE]" in cleaned
    assert "[REDACTED_ID]" in cleaned


def test_configure_logging_format_idempotent_and_redacts() -> None:
    """Verify UTC format, idempotent handler replacement, and RedactingFilter execution."""
    buf = io.StringIO()
    secret = _fake_groq_key()
    root = configure_logging("INFO", stream=buf, secrets=(secret,))
    configure_logging("INFO", stream=buf, secrets=(secret,))

    managed = [h for h in root.handlers if getattr(h, "_jurideazor_managed", False)]
    assert len(managed) == 1

    log = get_logger("cli")
    log.info("cli test key=%s mail=%s phone=%s", secret, "alice@example.dz", "0550112233")
    output = buf.getvalue().strip()

    assert re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z INFO jurideazor\.cli ", output)
    assert secret not in output
    assert "alice@example.dz" not in output
    assert "0550112233" not in output
    assert "[REDACTED]" in output or "[REDACTED_KEY]" in output
    assert "[REDACTED_EMAIL]" in output
    assert "[REDACTED_PHONE]" in output

    with pytest.raises(ValueError, match="Unsupported log level"):
        configure_logging("VERBOSE")


def test_redacting_filter_cleans_exception_text() -> None:
    """Verify RedactingFilter also redacts cached traceback text."""
    flt = RedactingFilter(secrets=("secret-pass",))
    rec = logging.LogRecord("jurideazor.test", logging.ERROR, "", 1, "boom %s", ("a@b.dz",), None)
    rec.exc_text = "ValueError: failed with secret-pass and 0550998877"
    assert flt.filter(rec) is True
    assert rec.getMessage() == "boom [REDACTED_EMAIL]"
    assert "secret-pass" not in rec.exc_text
    assert "0550998877" not in rec.exc_text


def test_api_middleware_logs_request_without_pii() -> None:
    """Verify FastAPI middleware logs method/path/status/duration and never logs PII or body."""

    class _StubPipeline:
        def run(self, request: AskRequest, *, today: str | None = None) -> Answer:
            _ = today
            return Answer(
                question=request.question,
                language="fr",
                status="retrieval_only",
                confidence="insufficient",
                explanation="Fake",
                stages=[StageTrace(stage="Q0", name="normalize", feature="F5.1", status="ok")],
            )

    app = create_app()
    buf = io.StringIO()
    configure_logging("INFO", stream=buf)
    app.dependency_overrides[get_pipeline] = lambda: _StubPipeline()
    try:
        tc = TestClient(app)
        secret_email = "private.user@example.dz"
        resp = tc.post(
            "/api/ask?trace_note=private.query@example.dz",
            json={"question": f"My email is {secret_email} and phone 0550 11 22 33?"},
        )
        assert resp.status_code == 200
    finally:
        app.dependency_overrides.clear()

    logs = buf.getvalue()
    assert "jurideazor.api http method=POST path=/api/ask status=200 duration_ms=" in logs
    assert secret_email not in logs
    assert "private.query@example.dz" not in logs
    assert "0550 11 22 33" not in logs


def test_pipeline_logs_safe_summary_without_question_text(tmp_path: Path) -> None:
    """Verify AnswerPipeline logs structured completion metadata and never logs raw question."""
    db_path = tmp_path / "pipe_log.sqlite"
    db_init(db_path)
    gw = LLMGateway(FakeBackend(), db_path=db_path)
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
    buf = io.StringIO()
    configure_logging("INFO", stream=buf)
    unique_pii = "secret.client@example.dz"
    pipe.run(AskRequest(question=f"Question confidentielle de {unique_pii} 0550123456"))

    logs = buf.getvalue()
    assert "jurideazor.pipeline pipeline status=" in logs
    assert "llm_calls=" in logs
    assert unique_pii not in logs
    assert "Question confidentielle" not in logs
    assert "0550123456" not in logs


def test_read_and_format_call_counter_empty_and_populated(tmp_path: Path) -> None:
    """Verify read_call_counter and format_call_counter aggregate real, fake, and cache stats."""
    db_path = tmp_path / "counter.sqlite"
    db_init(db_path)
    cfg = Settings(llm_daily_requests=900, llm_daily_tokens=180000)

    empty = read_call_counter(db_path, settings=cfg)
    assert empty == CallCounterSnapshot(
        real_calls_total=0,
        real_calls_24h=0,
        real_tokens_24h=0,
        daily_requests_limit=900,
        daily_tokens_limit=180000,
        fake_calls_total=0,
        cache_hits_total=0,
        failures_total=0,
        by_mode_task=(),
    )
    empty_text = format_call_counter(empty)
    assert "Real backend calls total: 0" in empty_text
    assert "0 / 900 requests | 0 / 180000 tokens" in empty_text
    assert "No LLM calls recorded yet." in empty_text

    # Record fake miss + fake cache hit through gateway, plus one real row via repository.
    gw = LLMGateway(FakeBackend({"demo_task": "synthetic reply"}), db_path=db_path)
    req = LLMRequest(task="demo_task", prompt="fake prompt")
    gw.generate_text(req)
    gw.generate_text(req)
    with closing(connect(db_path)) as conn:
        llm_call_log_insert(
            conn,
            task="query_analysis",
            model="openai/gpt-oss-120b",
            mode="real",
            cache_hit=False,
            backend_calls=2,
            tokens_in=300,
            tokens_out=120,
            latency_ms=410,
            status="ok",
            error=None,
        )

    snap = read_call_counter(db_path, settings=cfg)
    assert snap.real_calls_total == 2
    assert snap.real_calls_24h == 2
    assert snap.real_tokens_24h == 420
    assert snap.fake_calls_total == 1
    assert snap.cache_hits_total == 1
    assert snap.failures_total == 0

    rendered = format_call_counter(snap)
    assert "Real backend calls total: 2" in rendered
    assert "2 / 900 requests | 420 / 180000 tokens" in rendered
    assert "Cache hits total:         1 | Fake backend calls: 1 | Failures: 0" in rendered
    assert (
        "mode=real task=query_analysis requests=1 hits=0 calls=2 failures=0 in=300 out=120"
        in rendered
    )
    assert "mode=fake task=demo_task requests=2 hits=1 calls=1 failures=0" in rendered
