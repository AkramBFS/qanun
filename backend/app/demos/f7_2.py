"""Interactive demo for F7.2 EvalRunner using FAKE data and offline cache replay."""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

from app.common.db import connect
from app.common.llm_backends import CacheOnlyBackend, FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMRequest
from app.common.migrate import db_init
from app.common.models import (
    Analysis,
    ArticleVersionView,
    Claim,
    EvalQuestion,
    GeneratedAnswer,
    RuleTrace,
    RunConfig,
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
    save_qa_tests,
)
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
from app.f7_eval.runner import EvalRunner, _format_runs_list, format_run_report


class _DemoAnalyzer(QueryAnalyzer):
    """Fake Q1 analyzer classifying dev demo questions deterministically."""

    def analyze(self, question: str, *, today: str) -> Analysis:
        _ = question, today
        return Analysis(question_language="fr", in_scope=True, difficulty="direct")


class _DemoCachedGenerator(AnswerGenerator):
    """Fake Q6 generator delegating through LLMGateway for cache replay."""

    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        _ = analysis, trace, failures
        top_ref = articles[0].ref if articles else "fake-demo#1"
        req = LLMRequest(
            task="answer_generation",
            prompt=f"Q:{question}|REF:{top_ref}",
            prompt_version="answer_generation.v1",
        )
        res = self.gateway.generate_json(req, GeneratedAnswer)
        assert isinstance(res.parsed, GeneratedAnswer)
        return res.parsed


class _DemoVerifier(CitationVerifier):
    """Fake Q7 verifier validating cited ref presence."""

    def verify(
        self,
        generated: GeneratedAnswer,
        *,
        context: Sequence[ArticleVersionView],
        as_of: str,
        calc_outputs: Sequence[str] = (),
        attempt: int = 1,
    ) -> VerificationReport:
        _ = as_of, calc_outputs
        refs = {v.ref for v in context}
        ok = all(c.ref in refs for c in generated.claims)
        return VerificationReport(passed=ok, attempt=attempt)


def _seed_demo_db(tmp_dir: Path) -> tuple[Path, list[EvalQuestion]]:
    """Create temporary FAKE SQLite DB with 3 articles and 4 questions (3 dev, 1 heldout)."""
    db_path = tmp_dir / "demo_f7_2.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        with conn:
            src = get_or_create_source(conn, name="fake-demo")
            doc = insert_source_document(
                conn,
                source_id=src,
                kind="consolidated_text",
                title="Fake Demo Law",
                language="fr",
                url="https://example.invalid/demo.pdf",
                local_path="data/fixtures/demo.pdf",
                sha256="e" * 64,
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
            for idx, (num, body) in enumerate(
                [
                    ("1", "Le zorbax du matin dure trente jours."),
                    ("2", "La quelmite bleue fixe quarante heures."),
                    ("3", "Le beryl ancien autorise deux pauses."),
                ],
                start=1,
            ):
                aid = insert_article(
                    conn,
                    legal_text_id=law,
                    unit_id=unit,
                    number=num,
                    base_number=idx,
                    sub_number=None,
                    suffix=None,
                    order_idx=idx,
                )
                insert_article_version(conn, article_id=aid, content=body, paragraphs=[body])
            rebuild_fts(conn)
            questions = [
                EvalQuestion(
                    external_id="Q001",
                    question="zorbax",
                    language="fr",
                    level="direct",
                    split="dev",
                    expected_article_refs=["fake-demo#1"],
                ),
                EvalQuestion(
                    external_id="Q002",
                    question="quelmite",
                    language="fr",
                    level="combined",
                    split="dev",
                    expected_article_refs=["fake-demo#2"],
                ),
                EvalQuestion(
                    external_id="Q003",
                    question="introuvablexyz",
                    language="fr",
                    level="out_of_scope",
                    split="dev",
                    should_refuse=True,
                ),
                EvalQuestion(
                    external_id="Q004",
                    question="beryl heldout",
                    language="fr",
                    level="direct",
                    split="heldout",
                    expected_article_refs=["fake-demo#3"],
                ),
            ]
            save_qa_tests(conn, [(q, q.expected_article_refs) for q in questions])
    finally:
        conn.close()
    return db_path, questions


def main(argv: list[str] | None = None) -> int:
    """Run F7.2 demo: dev retrieval run, offline cache-replay run, list, DB compare."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path, questions = _seed_demo_db(Path(tmp_dir))
        bm25 = Bm25Retriever(db_path)

        # Seed 1 cached answer (Q001) so Q002 demonstrates offline cache-miss 'skipped'
        opts = {"reasoning_effort": "low", "native_schema": True, "include_reasoning": False}
        seed_backend = FakeBackend(
            {
                "answer_generation": GeneratedAnswer(
                    short_answer="Le zorbax dure trente jours.",
                    explanation="Selon fake-demo#1, le zorbax du matin dure trente jours.",
                    claims=[Claim(sentence="S1.", ref="fake-demo#1", quote="zorbax")],
                ).model_dump_json()
            },
            mode="real",
        )
        seed_backend.model = "openai/gpt-oss-120b"
        seed_backend.cache_options = lambda: dict(opts)  # type: ignore[method-assign]
        LLMGateway(seed_backend, db_path=db_path).generate_json(
            LLMRequest(
                task="answer_generation",
                prompt="Q:zorbax|REF:fake-demo#1",
                prompt_version="answer_generation.v1",
            ),
            GeneratedAnswer,
        )

        # Run 1: dev retrieval-only
        runner_ret = EvalRunner(db_path, {"bm25": bm25})
        rep1 = runner_ret.run_all(
            RunConfig(name="demo-bm25-retrieval", retriever="bm25", use_llm=False), questions
        )
        id1 = runner_ret.store(rep1)
        rep1 = rep1.model_copy(update={"run_id": id1})
        print("=== Run 1: Dev Retrieval-Only ===")
        dev_qs = [q for q in questions if q.split == "dev"]
        print(format_run_report(rep1, dev_qs, details=runner_ret._last_run_details))

        # Run 2: offline cache replay with quota skip on uncached Q002
        off_gw = LLMGateway(
            CacheOnlyBackend("openai/gpt-oss-120b", cache_options=opts, mode="real"),
            db_path=db_path,
            daily_requests=0,
        )
        pipe_off = AnswerPipeline(
            PipelineDeps(
                db_path=db_path,
                gateway=off_gw,
                retriever=bm25,
                version_manager=VersionManager(db_path),
                ontology=OntologyService(db_path),
                graph=GraphService(db_path),
                analyzer=_DemoAnalyzer(off_gw),
                generator=_DemoCachedGenerator(off_gw),
                verifier=_DemoVerifier(db_path),
                composer=AnswerComposer(),
                scorer=ConfidenceScorer(),
                rule_engine=RuleEngine(),
            )
        )
        runner_off = EvalRunner(db_path, {"bm25": bm25}, pipeline=pipe_off)
        rep2 = runner_off.run_all(
            RunConfig(name="demo-offline-cache", retriever="bm25", use_llm=True), questions
        )
        id2 = runner_off.store(rep2)
        print("=== Saved Runs in SQLite ===")
        print(_format_runs_list(runner_off.list_runs()))
        print("=== DB-Backed Comparison (Run #2 vs Run #1) ===")
        print(runner_off.compare_runs(id1, id2))
    print("F7.2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
