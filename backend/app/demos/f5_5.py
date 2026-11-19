"""Interactive demo for F5.5 AnswerPipeline walking skeleton using FAKE data."""

import sqlite3
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from app.common.config import Settings
from app.common.db import connect
from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.migrate import db_init
from app.common.models import (
    Analysis,
    Answer,
    ArticleVersionView,
    AskRequest,
    Claim,
    GeneratedAnswer,
    RuleTrace,
    VerificationReport,
)
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
    rebuild_fts,
)
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import AnswerPipeline, PipelineDeps, build_pipeline
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier


class _DemoAnalyzer(QueryAnalyzer):
    """Fake analyzer marking the demo question in-scope."""

    def analyze(self, question: str, *, today: str) -> Analysis:
        return Analysis(question_language="fr", in_scope=True, difficulty="direct")


class _DemoGenerator(AnswerGenerator):
    """Fake generator returning a synthetic claim citing fake-demo#1."""

    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        return GeneratedAnswer(
            short_answer="Le zorbax du matin suit la règle fictive alpha.",
            explanation="Selon fake-demo#1, le zorbax du matin observe le bassin.",
            claims=[Claim(sentence="S1.", ref="fake-demo#1", quote="zorbax")],
        )


class _DemoVerifier(CitationVerifier):
    """Fake verifier accepting the demo claim."""

    def verify(
        self,
        generated: GeneratedAnswer,
        *,
        context: Sequence[ArticleVersionView],
        as_of: str,
        calc_outputs: Sequence[str] = (),
        attempt: int = 1,
    ) -> VerificationReport:
        return VerificationReport(passed=True)


def _seed_articles(conn: sqlite3.Connection, law_id: int, unit_id: int) -> None:
    """Insert 3 synthetic FAKE articles for the demo."""
    bodies = [
        ("1", "Le zorbax du matin observe le bassin tranquille."),
        ("2", "La quelmite bleue reste posée sur la table ronde."),
        ("3", "Le beryl ancien brille au bord du verger."),
    ]
    for idx, (num, body) in enumerate(bodies, start=1):
        art_id = insert_article(
            conn,
            legal_text_id=law_id,
            unit_id=unit_id,
            number=num,
            base_number=idx,
            sub_number=None,
            suffix=None,
            order_idx=idx,
        )
        insert_article_version(conn, article_id=art_id, content=body, paragraphs=[body])


def _build_demo_db(tmp_dir: Path) -> Path:
    """Build a temporary FAKE SQLite database for the F5.5 demo."""
    db_path = tmp_dir / "demo_f5_5.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        src = get_or_create_source(conn, name="fake-demo")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="consolidated_text",
            title="Fake Demo Law",
            language="fr",
            url="https://example.invalid/demo.pdf",
            local_path="data/fixtures/demo.pdf",
            sha256="d" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        law = insert_legal_text(
            conn,
            ref_key="fake-demo",
            kind="loi",
            norm_rank=2,
            source_document_id=doc,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        unit = insert_structural_unit(
            conn, legal_text_id=law, parent_id=None, level=1, label="Titre Demo", order_idx=1
        )
        _seed_articles(conn, law, unit)
        rebuild_fts(conn)
        conn.commit()
        return db_path
    finally:
        conn.close()


def _make_answered_pipeline(db_path: Path) -> AnswerPipeline:
    """Build pipeline with fake Q1/Q6/Q7 for answered demo case."""
    gw = LLMGateway(FakeBackend(), db_path=db_path)
    deps = PipelineDeps(
        db_path=db_path,
        gateway=gw,
        retriever=Bm25Retriever(db_path),
        version_manager=VersionManager(db_path),
        ontology=OntologyService(db_path),
        graph=GraphService(db_path),
        analyzer=_DemoAnalyzer(gw),
        generator=_DemoGenerator(gw),
        verifier=_DemoVerifier(db_path),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
    )
    return AnswerPipeline(deps)


def _print_case(label: str, answer: Answer) -> None:
    """Print one demo outcome and its 9-stage trace table."""
    print(f"=== {label} ===")
    print(f"Question: {answer.question}")
    print(f"Status: {answer.status} | Confidence: {answer.confidence}")
    if answer.short_answer:
        print(f"Short: {answer.short_answer}")
    if answer.explanation:
        print(f"Explanation: {answer.explanation}")
    print("stage | name | status | ms | llm | summary")
    for t in answer.stages:
        print(f"{t.stage} | {t.name} | {t.status} | {t.duration_ms} | {t.llm_calls} | {t.summary}")


def main(argv: list[str] | None = None) -> int:
    """Run F5.5 demo showing answered, refused, and retrieval-only outcomes."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = _build_demo_db(Path(tmp_dir))
        answered_pipe = _make_answered_pipeline(db_path)
        default_pipe = build_pipeline(Settings(db_path=str(db_path)))
        _print_case("1. Answered (fake Q1/Q6/Q7)", answered_pipe.run(AskRequest(question="zorbax")))
        _print_case(
            "2. Refused (no result)", default_pipe.run(AskRequest(question="introuvablexyz"))
        )
        _print_case(
            "3. Retrieval-only (stub Q6)", default_pipe.run(AskRequest(question="quelmite"))
        )
    print("F5.5 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
