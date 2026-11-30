"""Interactive demo for F5.6 structured refusals and E12 retrieval-only fallback."""

from __future__ import annotations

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
from app.common.textutil import detect_language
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


class _OutOfScopeAnalyzer(QueryAnalyzer):
    """Fake analyzer flagging the query as out of scope."""

    def analyze(self, question: str, *, today: str) -> Analysis:
        _ = question, today
        return Analysis(question_language="fr", in_scope=False, difficulty="out_of_scope")


class _InScopeAnalyzer(QueryAnalyzer):
    """Fake analyzer marking demo queries in-scope so downstream refusals and E12 run."""

    def analyze(self, question: str, *, today: str) -> Analysis:
        _ = today
        return Analysis(
            question_language=detect_language(question), in_scope=True, difficulty="direct"
        )


class _ScriptedGenerator(AnswerGenerator):
    """Fake generator returning a scripted answer or raising an exception."""

    def __init__(self, gateway: LLMGateway, outcome: GeneratedAnswer | Exception) -> None:
        super().__init__(gateway)
        self._outcome = outcome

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
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


class _FailingVerifier(CitationVerifier):
    """Fake verifier rejecting every generation attempt."""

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
        return VerificationReport(passed=False, failures=["quote not found"], attempt=attempt)


def _seed_demo_db(db_path: Path) -> None:
    """Create temporary FAKE French and Arabic SQLite DB for refusal scenarios."""
    db_init(db_path)
    conn = connect(db_path)
    try:
        src = get_or_create_source(conn, name="fake-demo")
        for tag, lang, ref_key, body in (
            ("a", "fr", "fake-demo", "Le zorbax du matin observe le bassin calme."),
            ("b", "ar", "fake-demo-ar", "تشرق شمس جميلة فوق قمر هادئ."),
        ):
            doc = insert_source_document(
                conn,
                source_id=src,
                kind="consolidated_text",
                title=f"Fake {lang}",
                language=lang,
                url=f"https://example.invalid/{lang}.pdf",
                local_path=f"data/fixtures/{lang}.pdf",
                sha256=tag * 64,
                extraction_method="text_layer",
                page_count=1,
            )
            law = insert_legal_text(
                conn,
                ref_key=ref_key,
                kind="loi",
                norm_rank=2,
                source_document_id=doc,
                is_consolidated=True,
                snapshot_not_before="1997-01-11",
            )
            unit = insert_structural_unit(
                conn, legal_text_id=law, parent_id=None, level=1, label="Titre", order_idx=1
            )
            aid = insert_article(
                conn,
                legal_text_id=law,
                unit_id=unit,
                number="1",
                base_number=1,
                sub_number=None,
                suffix=None,
                order_idx=1,
            )
            insert_article_version(conn, article_id=aid, content=body, paragraphs=[body])
        rebuild_fts(conn)
        conn.commit()
    finally:
        conn.close()


def _make_pipe(
    db_path: Path,
    *,
    analyzer: QueryAnalyzer | None = None,
    generator: AnswerGenerator | None = None,
    verifier: CitationVerifier | None = None,
    min_score: float = 0.0,
) -> AnswerPipeline:
    """Build AnswerPipeline with injectable refusal/degradation stubs."""
    gw = LLMGateway(FakeBackend(), db_path=db_path)
    pipe = AnswerPipeline(
        PipelineDeps(
            db_path=db_path,
            gateway=gw,
            retriever=Bm25Retriever(db_path, version_manager=VersionManager(db_path)),
            version_manager=VersionManager(db_path),
            ontology=OntologyService(db_path),
            graph=GraphService(db_path),
            analyzer=analyzer or _InScopeAnalyzer(gw),
            generator=generator or AnswerGenerator(gw),
            verifier=verifier or CitationVerifier(db_path),
            composer=AnswerComposer(),
            scorer=ConfidenceScorer(),
            rule_engine=RuleEngine(),
        )
    )
    pipe._settings = Settings(db_path=str(db_path), pipeline_min_top_score=min_score)
    return pipe


def _print_outcome(label: str, answer: Answer) -> None:
    """Print status, refusal_reason, explanation, and closest articles with scores."""
    print(f"=== {label} ===")
    print(
        f"status={answer.status} | confidence={answer.confidence} "
        f"| refusal_reason={answer.refusal_reason}"
    )
    print(f"explanation: {answer.explanation}")
    if not answer.closest_articles:
        print("closest_articles: none")
        return
    print("closest_articles:")
    for hit in answer.closest_articles:
        print(f"  - {hit.ref} (score={hit.score:.3f}): {hit.snippet}")


def main(argv: list[str] | None = None) -> int:
    """Run F5.6 demo showing all four refusal modes and E12 retrieval-only fallback."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "demo_f5_6.sqlite"
        _seed_demo_db(db_path)
        gw = LLMGateway(FakeBackend(), db_path=db_path)

        oos = _make_pipe(db_path, analyzer=_OutOfScopeAnalyzer(gw)).run(
            AskRequest(question="zorbax")
        )
        _print_outcome("1. Refused (out_of_scope)", oos)

        no_res = _make_pipe(db_path).run(AskRequest(question="introuvablexyz"))
        _print_outcome("2. Refused (no_result)", no_res)

        thr = _make_pipe(db_path, min_score=999.0).run(AskRequest(question="zorbax"))
        _print_outcome("3. Refused (threshold)", thr)

        bad_gen = GeneratedAnswer(
            short_answer="UNVERIFIED",
            explanation="UNVERIFIED",
            claims=[Claim(sentence="S1.", ref="fake-demo#1", quote="absent")],
        )
        unver = _make_pipe(
            db_path,
            generator=_ScriptedGenerator(gw, bad_gen),
            verifier=_FailingVerifier(db_path),
        ).run(AskRequest(question="zorbax"))
        _print_outcome("4. Refused (unverified after 2 failures)", unver)

        e12_fr = _make_pipe(
            db_path,
            generator=_ScriptedGenerator(gw, QuotaExhausted("daily quota reached")),
        ).run(AskRequest(question="zorbax"))
        _print_outcome("5. E12 Retrieval-only FR (QuotaExhausted)", e12_fr)

        e12_ar = _make_pipe(
            db_path,
            generator=_ScriptedGenerator(gw, QuotaExhausted("daily quota reached")),
        ).run(AskRequest(question="شمس قمر"))
        _print_outcome("6. E12 Retrieval-only AR (QuotaExhausted)", e12_ar)
    print("F5.6 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
