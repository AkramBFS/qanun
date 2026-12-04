"""Interactive demo for F5.5 AnswerPipeline with hybrid retrieval and confidence."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from app.common.config import Settings
from app.common.db import connect
from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import QuotaExhausted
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
from app.f4_retrieval.dense import DenseRetriever, HashingEmbedder, embed_corpus
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f4_retrieval.retriever import Retriever
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import AnswerPipeline, PipelineDeps, build_pipeline
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier


class _DemoAnalyzer(QueryAnalyzer):
    """Fake analyzer marking the demo question in-scope (French or English)."""

    def analyze(self, question: str, *, today: str) -> Analysis:
        _ = today
        if "morning" in question.lower():
            return Analysis(
                question_language="en",
                search_query_fr="zorbax matin",
                in_scope=True,
                difficulty="direct",
            )
        return Analysis(question_language="fr", in_scope=True, difficulty="direct")


class _DemoGenerator(AnswerGenerator):
    """Fake generator returning scripted claims across attempts."""

    def __init__(self, gateway: LLMGateway, ref: str, quote: str) -> None:
        super().__init__(gateway)
        self._ref = ref
        self._quote = quote

    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        _ = question, articles, trace, failures
        lang = analysis.reply_language or analysis.question_language
        if lang == "en":
            return GeneratedAnswer(
                short_answer=f"Fake English answer under {self._ref}.",
                explanation=f"Fake English explanation grounded in {self._ref}.",
                claims=[Claim(sentence="S1.", ref=self._ref, quote=self._quote)],
            )
        return GeneratedAnswer(
            short_answer=f"Réponse factice selon {self._ref}.",
            explanation=f"Explication factice fondée sur {self._ref}.",
            claims=[Claim(sentence="S1.", ref=self._ref, quote=self._quote)],
        )


class _QuotaGenerator(AnswerGenerator):
    """Fake generator raising QuotaExhausted to demonstrate E12 retrieval-only fallback."""

    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        _ = question, analysis, articles, trace, failures
        raise QuotaExhausted("demo daily quota reached")


class _DemoVerifier(CitationVerifier):
    """Fake verifier accepting or failing-once-then-passing."""

    def __init__(self, db_path: Path, outcomes: Sequence[bool]) -> None:
        super().__init__(db_path)
        self._outcomes = list(outcomes)

    def verify(
        self,
        generated: GeneratedAnswer,
        *,
        context: Sequence[ArticleVersionView],
        as_of: str,
        calc_outputs: Sequence[str] = (),
        attempt: int = 1,
    ) -> VerificationReport:
        _ = generated, context, as_of, calc_outputs
        ok = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        return VerificationReport(
            passed=ok, failures=[] if ok else ["quote retry check"], attempt=attempt
        )


def _seed_articles(conn: sqlite3.Connection, law_id: int, circ_id: int) -> None:
    """Insert synthetic FAKE law and circulaire articles for the demo."""
    u_law = insert_structural_unit(
        conn, legal_text_id=law_id, parent_id=None, level=1, label="Titre Demo", order_idx=1
    )
    u_circ = insert_structural_unit(
        conn, legal_text_id=circ_id, parent_id=None, level=1, label="Circulaire Demo", order_idx=1
    )
    for idx, (num, body) in enumerate(
        [
            ("1", "Le zorbax du matin observe le bassin tranquille."),
            ("2", "La quelmite bleue reste posée sur la table ronde."),
            ("3", "Le beryl ancien brille au bord du verger."),
        ],
        start=1,
    ):
        aid = insert_article(
            conn,
            legal_text_id=law_id,
            unit_id=u_law,
            number=num,
            base_number=idx,
            sub_number=None,
            suffix=None,
            order_idx=idx,
        )
        insert_article_version(conn, article_id=aid, content=body, paragraphs=[body])
    c_aid = insert_article(
        conn,
        legal_text_id=circ_id,
        unit_id=u_circ,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    c_body = "Le mistral doré précise les horaires fictifs."
    insert_article_version(conn, article_id=c_aid, content=c_body, paragraphs=[c_body])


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
        circ = insert_legal_text(
            conn,
            ref_key="fake-circ",
            kind="circulaire",
            norm_rank=5,
            source_document_id=doc,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        _seed_articles(conn, law, circ)
        rebuild_fts(conn)
        conn.commit()
        return db_path
    finally:
        conn.close()


def _make_hybrid_pipeline(
    db_path: Path,
    retriever: Retriever,
    *,
    ref: str,
    quote: str,
    verifier_outcomes: Sequence[bool],
) -> AnswerPipeline:
    """Build AnswerPipeline with fake Q1/Q6/Q7 and provided retriever."""
    gw = LLMGateway(FakeBackend(), db_path=db_path)
    return AnswerPipeline(
        PipelineDeps(
            db_path=db_path,
            gateway=gw,
            retriever=retriever,
            version_manager=VersionManager(db_path),
            ontology=OntologyService(db_path),
            graph=GraphService(db_path),
            analyzer=_DemoAnalyzer(gw),
            generator=_DemoGenerator(gw, ref=ref, quote=quote),
            verifier=_DemoVerifier(db_path, verifier_outcomes),
            composer=AnswerComposer(),
            scorer=ConfidenceScorer(),
            rule_engine=RuleEngine(),
        )
    )


def _print_case(label: str, answer: Answer) -> None:
    """Print one demo outcome, confidence reasons, and its 9-stage trace table."""
    print(f"=== {label} ===")
    print(f"Question: {answer.question}")
    print(f"Status: {answer.status} | Confidence: {answer.confidence}")
    if answer.confidence_reasons:
        print(f"Confidence reasons: {answer.confidence_reasons}")
    if answer.short_answer:
        print(f"Short: {answer.short_answer}")
    if answer.explanation:
        print(f"Explanation: {answer.explanation}")
    if answer.limitations:
        print(f"Limitations: {answer.limitations}")
    print("stage | name | status | ms | llm | summary")
    for t in answer.stages:
        print(f"{t.stage} | {t.name} | {t.status} | {t.duration_ms} | {t.llm_calls} | {t.summary}")


def main(argv: list[str] | None = None) -> int:
    """Run F5.5 demo showing hybrid answered, retry, circulaire, fallback, and refusal."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp = Path(tmp_dir)
        db_path = _build_demo_db(tmp)
        vm = VersionManager(db_path)
        embedder = HashingEmbedder(64)
        embed_corpus(db_path, embedder)
        bm25 = Bm25Retriever(db_path, version_manager=vm)
        dense = DenseRetriever(db_path, embedder, tmp / "absent.npz", version_manager=vm)
        hybrid = HybridRetriever([bm25, dense])

        _print_case(
            "1. Hybrid answered (high confidence)",
            _make_hybrid_pipeline(
                db_path, hybrid, ref="fake-demo#1", quote="zorbax", verifier_outcomes=[True]
            ).run(AskRequest(question="zorbax")),
        )
        _print_case(
            "2. Hybrid retried (medium confidence)",
            _make_hybrid_pipeline(
                db_path, hybrid, ref="fake-demo#1", quote="zorbax", verifier_outcomes=[False, True]
            ).run(AskRequest(question="zorbax")),
        )
        _print_case(
            "3. Circulaire only (low confidence + interpretation note)",
            _make_hybrid_pipeline(
                db_path, hybrid, ref="fake-circ#1", quote="mistral", verifier_outcomes=[True]
            ).run(AskRequest(question="mistral")),
        )

        default_pipe = build_pipeline(Settings(db_path=str(db_path)))
        fallback_pipe = AnswerPipeline(
            PipelineDeps(
                db_path=default_pipe.deps.db_path,
                gateway=default_pipe.deps.gateway,
                retriever=default_pipe.deps.retriever,
                version_manager=default_pipe.deps.version_manager,
                ontology=default_pipe.deps.ontology,
                graph=default_pipe.deps.graph,
                analyzer=_DemoAnalyzer(default_pipe.deps.gateway),
                generator=_QuotaGenerator(default_pipe.deps.gateway),
                verifier=default_pipe.deps.verifier,
                composer=default_pipe.deps.composer,
                scorer=default_pipe.deps.scorer,
                rule_engine=default_pipe.deps.rule_engine,
            )
        )
        _print_case(
            "4. Default hybrid fallback to BM25 + E12 retrieval-only",
            fallback_pipe.run(AskRequest(question="quelmite")),
        )
        _print_case(
            "5. Refused (no result)",
            fallback_pipe.run(AskRequest(question="introuvablexyz")),
        )
        _print_case(
            "6. Multilingual English question -> French search query + English reply",
            _make_hybrid_pipeline(
                db_path, hybrid, ref="fake-demo#1", quote="zorbax", verifier_outcomes=[True]
            ).run(AskRequest(question="What does the morning rule say?")),
        )
    print("F5.5 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
