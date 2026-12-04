"""Tests for F7.2 EvalRunner, cache replay, DB storage, comparison, and CLI."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.llm_backends import CacheOnlyBackend, FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import DailyBudgetExceeded, LLMRequest, QuotaExhausted
from app.common.migrate import db_init
from app.common.models import (
    Analysis,
    ArticleVersionView,
    Claim,
    EvalQuestion,
    GeneratedAnswer,
    Language,
    RetrievedArticle,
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
    list_qa_tests,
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
from app.f7_eval.runner import EvalRunner, build_runner, format_run_report, main


class _StaticRetriever:
    """Fake deterministic retriever returning preconfigured hits per query substring."""

    def __init__(self, name: str, hits_by_key: dict[str, list[RetrievedArticle]]) -> None:
        self.name = name
        self._hits_by_key = hits_by_key
        self.skipped: list[str] = []

    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        _ = as_of, languages
        for key, hits in self._hits_by_key.items():
            if key in query:
                return hits[:k]
        return []


class _FakeAnalyzer(QueryAnalyzer):
    """Fake analyzer marking questions in scope (or out of scope for 'impossible')."""

    def analyze(self, question: str, *, today: str) -> Analysis:
        _ = today
        oos = "impossible" in question.lower()
        return Analysis(
            question_language="fr",
            in_scope=not oos,
            difficulty="out_of_scope" if oos else "direct",
        )


class _CachingGenerator(AnswerGenerator):
    """Fake generator calling gateway.generate_json so llm_cache & QuotaExhausted work."""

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
        top_ref = articles[0].ref if articles else "fake-law#1"
        req = LLMRequest(
            task="answer_generation",
            prompt=f"Q:{question}|REF:{top_ref}",
            prompt_version="answer_generation.v1",
        )
        res = self.gateway.generate_json(req, GeneratedAnswer)
        assert isinstance(res.parsed, GeneratedAnswer)
        return res.parsed


class _QuotaAfterFirstGenerator(AnswerGenerator):
    """Fake generator using cache via gateway, raising QuotaExhausted on uncached."""

    def __init__(self, gateway: LLMGateway, *, fail_on_substring: str) -> None:
        super().__init__(gateway)
        self._fail_on = fail_on_substring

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
        top_ref = articles[0].ref if articles else "fake-law#1"
        req = LLMRequest(
            task="answer_generation",
            prompt=f"Q:{question}|REF:{top_ref}",
            prompt_version="answer_generation.v1",
        )
        if self._fail_on in question and isinstance(self.gateway._backend, FakeBackend):
            raise QuotaExhausted("simulated daily quota exhaustion")
        res = self.gateway.generate_json(req, GeneratedAnswer)
        assert isinstance(res.parsed, GeneratedAnswer)
        return res.parsed


class _FakeVerifier(CitationVerifier):
    """Fake verifier accepting claims whose ref is in context."""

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


def _seed_fake_eval_db(tmp_path: Path) -> tuple[Path, list[EvalQuestion]]:
    """Build a temporary FAKE SQLite DB with 3 articles and 4 dev + 1 heldout questions."""
    db_file = tmp_path / "eval_fake.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        with conn:
            src = get_or_create_source(conn, name="fake-src")
            doc = insert_source_document(
                conn,
                source_id=src,
                kind="consolidated_text",
                title="Fake Law",
                language="fr",
                url="https://example.invalid/fake.pdf",
                local_path="data/fixtures/fake.pdf",
                sha256="f" * 64,
                extraction_method="text_layer",
                page_count=1,
            )
            law = insert_legal_text(
                conn,
                ref_key="fake-law",
                kind="loi",
                norm_rank=2,
                source_document_id=doc,
                is_consolidated=True,
                snapshot_not_before="1997-01-11",
            )
            unit = insert_structural_unit(
                conn, legal_text_id=law, parent_id=None, level=1, label="Titre Fake", order_idx=1
            )
            articles = [
                ("1", "Le zorbax matinal exige trente jours."),
                ("2", "La quelmite bleue dure quarante heures."),
                ("3", "Le beryl ancien autorise deux pauses."),
            ]
            for idx, (num, body) in enumerate(articles, start=1):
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
                    expected_article_refs=["fake-law#1"],
                ),
                EvalQuestion(
                    external_id="Q002",
                    question="quelmite",
                    language="fr",
                    level="combined",
                    split="dev",
                    expected_article_refs=["fake-law#2"],
                ),
                EvalQuestion(
                    external_id="Q003",
                    question="beryl",
                    language="fr",
                    level="practical",
                    split="dev",
                    expected_article_refs=["fake-law#3"],
                ),
                EvalQuestion(
                    external_id="Q004",
                    question="introuvablexyz",
                    language="fr",
                    level="out_of_scope",
                    split="dev",
                    should_refuse=True,
                ),
                EvalQuestion(
                    external_id="Q005",
                    question="zorbax heldout",
                    language="fr",
                    level="direct",
                    split="heldout",
                    expected_article_refs=["fake-law#1"],
                ),
            ]
            save_qa_tests(conn, [(q, q.expected_article_refs) for q in questions])
    finally:
        conn.close()
    return db_file, questions


def _make_llm_pipeline(
    db_file: Path,
    gateway: LLMGateway,
    *,
    generator: AnswerGenerator | None = None,
) -> AnswerPipeline:
    """Build AnswerPipeline with fake Q1/Q6/Q7 wired to gateway."""
    deps = PipelineDeps(
        db_path=db_file,
        gateway=gateway,
        retriever=Bm25Retriever(db_file),
        version_manager=VersionManager(db_file),
        ontology=OntologyService(db_file),
        graph=GraphService(db_file),
        analyzer=_FakeAnalyzer(gateway),
        generator=generator or _CachingGenerator(gateway),
        verifier=_FakeVerifier(db_file),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
    )
    return AnswerPipeline(deps)


def test_run_all_retrieval_only_metrics_and_not_computable(tmp_path: Path) -> None:
    """Verify dev-only retrieval run computes Recall/MRR and marks unavailable metrics."""
    db_file, questions = _seed_fake_eval_db(tmp_path)
    runner = EvalRunner(db_file, {"bm25": Bm25Retriever(db_file)})
    report = runner.run_all(RunConfig(name="dev-bm25", retriever="bm25"), questions)

    assert len(report.outcomes) == 4  # Q005 heldout excluded
    assert all(o.status == "ok" for o in report.outcomes)
    assert report.summary.n == 3
    assert report.summary.hit_at_1 == pytest.approx(1.0)
    assert report.summary.mrr == pytest.approx(1.0)
    assert report.summary.citation_validity is None
    assert report.summary.refusal_accuracy == pytest.approx(1.0)
    assert report.llm_calls == 0
    assert set(report.by_language) == {"fr"}
    assert set(report.by_level) == {"direct", "combined", "practical", "out_of_scope"}

    md = format_run_report(report, [q for q in questions if q.split == "dev"])
    assert "held-out NOT evaluated" in md
    assert "not computable (use_llm=False (retrieval-only))" in md
    assert "not computable (F5.4 rules/calculator waiting on F5.4)" in md
    assert "Q005" not in md


def test_run_all_with_llm_answered_and_verified(tmp_path: Path) -> None:
    """Verify end-to-end LLM run computes citation_validity, refusal_accuracy and llm_calls."""
    db_file, questions = _seed_fake_eval_db(tmp_path)
    replies = {
        "answer_generation": lambda req: GeneratedAnswer(
            short_answer="OK",
            explanation="Grounded.",
            claims=[
                Claim(
                    sentence="S1.",
                    ref=req.prompt.split("|REF:")[1],
                    quote="a",
                )
            ],
        ).model_dump_json()
    }
    gw = LLMGateway(FakeBackend(replies), db_path=db_file)
    pipe = _make_llm_pipeline(db_file, gw)
    runner = EvalRunner(db_file, {"bm25": Bm25Retriever(db_file)}, pipeline=pipe)

    report = runner.run_all(RunConfig(name="dev-llm", retriever="bm25", use_llm=True), questions)
    assert report.summary.citation_validity == pytest.approx(1.0)
    assert report.summary.refusal_accuracy == pytest.approx(1.0)
    assert report.llm_calls == 3  # 3 answerable dev questions; Q004 refused post-Q3 without Q6


def test_quota_exhausted_marks_skipped_and_replays_cached_questions(tmp_path: Path) -> None:
    """Verify QuotaExhausted marks uncached question skipped while cached questions stay ok."""
    db_file, questions = _seed_fake_eval_db(tmp_path)
    dev_qs = [q for q in questions if q.split == "dev"]

    opts = {"reasoning_effort": "low", "native_schema": True, "include_reasoning": False}
    seed_backend = FakeBackend(
        {
            "answer_generation": lambda req: GeneratedAnswer(
                short_answer="Cached",
                explanation="From cache.",
                claims=[Claim(sentence="S1.", ref=req.prompt.split("|REF:")[1], quote="a")],
            ).model_dump_json()
        },
        mode="real",
    )
    seed_backend.model = "openai/gpt-oss-120b"
    seed_backend.cache_options = lambda: dict(opts)  # type: ignore[method-assign]
    seed_gw = LLMGateway(seed_backend, db_path=db_file)
    # Seed Q001 and Q003 in cache; leave Q002 uncached
    for q_text, ref in (("zorbax", "fake-law#1"), ("beryl", "fake-law#3")):
        seed_gw.generate_json(
            LLMRequest(
                task="answer_generation",
                prompt=f"Q:{q_text}|REF:{ref}",
                prompt_version="answer_generation.v1",
            ),
            GeneratedAnswer,
        )

    live_backend = FakeBackend(mode="real")
    live_backend.model = "openai/gpt-oss-120b"
    live_backend.cache_options = lambda: dict(opts)  # type: ignore[method-assign]
    gw = LLMGateway(live_backend, db_path=db_file)
    gen = _QuotaAfterFirstGenerator(gw, fail_on_substring="quelmite")
    pipe = _make_llm_pipeline(db_file, gw, generator=gen)
    runner = EvalRunner(db_file, {"bm25": Bm25Retriever(db_file)}, pipeline=pipe)

    report = runner.run_all(RunConfig(name="dev-quota", retriever="bm25", use_llm=True), dev_qs)
    by_id = {o.external_id: o for o in report.outcomes}
    assert by_id["Q001"].status == "ok" and by_id["Q001"].citation_valid is True
    assert by_id["Q002"].status == "skipped"  # NEVER 'failed'
    assert by_id["Q003"].status == "ok" and by_id["Q003"].citation_valid is True
    assert by_id["Q004"].status == "ok" and by_id["Q004"].refused is True
    assert report.summary.skipped == 1
    assert report.llm_calls == 0

    md = format_run_report(report, dev_qs, details=runner._last_run_details)
    assert "Skipped questions | 1 (" in md


def test_offline_full_cache_replay_zero_backend_calls(tmp_path: Path) -> None:
    """Verify CacheOnlyBackend replays a full run offline with zero backend calls."""
    db_file, questions = _seed_fake_eval_db(tmp_path)
    dev_qs = [q for q in questions if q.split == "dev"]
    opts = {"reasoning_effort": "low", "native_schema": True, "include_reasoning": False}
    seed_backend = FakeBackend(
        {
            "answer_generation": lambda req: GeneratedAnswer(
                short_answer="Cached",
                explanation="Replay.",
                claims=[Claim(sentence="S1.", ref=req.prompt.split("|REF:")[1], quote="a")],
            ).model_dump_json()
        },
        mode="real",
    )
    seed_backend.model = "openai/gpt-oss-120b"
    seed_backend.cache_options = lambda: dict(opts)  # type: ignore[method-assign]
    seed_gw = LLMGateway(seed_backend, db_path=db_file)
    for q_text, ref in (
        ("zorbax", "fake-law#1"),
        ("quelmite", "fake-law#2"),
        ("beryl", "fake-law#3"),
    ):
        seed_gw.generate_json(
            LLMRequest(
                task="answer_generation",
                prompt=f"Q:{q_text}|REF:{ref}",
                prompt_version="answer_generation.v1",
            ),
            GeneratedAnswer,
        )

    offline_gw = LLMGateway(
        CacheOnlyBackend("openai/gpt-oss-120b", cache_options=opts, mode="real"),
        db_path=db_file,
        daily_requests=0,
    )
    pipe = _make_llm_pipeline(db_file, offline_gw)
    runner = EvalRunner(db_file, {"bm25": Bm25Retriever(db_file)}, pipeline=pipe)
    cfg = RunConfig(name="offline-replay", retriever="bm25", use_llm=True)
    report = runner.run_all(cfg, dev_qs)
    assert report.llm_calls == 0
    assert report.summary.skipped == 0
    assert report.summary.citation_validity == pytest.approx(1.0)
    assert all(o.status == "ok" for o in report.outcomes)

    with pytest.raises(DailyBudgetExceeded):
        offline_gw.generate_text(LLMRequest(task="ping", prompt="not cached"))


def test_dev_and_heldout_separation_and_cli_guard(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify dev and held-out are never pooled and heldout CLI requires --allow-heldout."""
    db_file, questions = _seed_fake_eval_db(tmp_path)
    runner = EvalRunner(db_file, {"bm25": Bm25Retriever(db_file)})
    all_rep = runner.run_all(RunConfig(name="both", retriever="bm25", split="all"), questions)
    md = format_run_report(all_rep, questions, details=runner._last_run_details)
    assert "DEV AND HELD-OUT SHOWN SEPARATELY" in md
    assert "## Dev Split" in md
    assert "## [HELD-OUT] Held-out Split" in md

    held_rep = runner.run_all(
        RunConfig(name="final-heldout", retriever="bm25", split="heldout"), questions
    )
    assert [o.external_id for o in held_rep.outcomes] == ["Q005"]
    held_md = format_run_report(held_rep, questions, details=runner._last_run_details)
    assert "HELD-OUT EVALUATION REPORT" in held_md

    rc = main(["--db", str(db_file), "--split", "heldout"])
    err = capsys.readouterr().err
    assert rc == 2 and "--allow-heldout" in err


def test_store_list_load_and_compare_runs_from_db(tmp_path: Path) -> None:
    """Verify transactional store, list_runs, load_run and DB-backed compare_runs."""
    db_file, questions = _seed_fake_eval_db(tmp_path)
    h1 = RetrievedArticle(
        version_id=1, ref="fake-law#1", language="fr", rank=1, score=1.0, found_by=["bm25"]
    )
    h2 = RetrievedArticle(
        version_id=2, ref="fake-law#2", language="fr", rank=1, score=1.0, found_by=["bm25"]
    )
    h3 = RetrievedArticle(
        version_id=3, ref="fake-law#3", language="fr", rank=1, score=1.0, found_by=["bm25"]
    )

    weak = _StaticRetriever(
        "bm25",
        {"zorbax": [h2, h1], "quelmite": [h1, h2], "beryl": [h1, h2]},
    )
    strong = _StaticRetriever(
        "hybrid",
        {"zorbax": [h1], "quelmite": [h2], "beryl": [h3]},
    )
    runner = EvalRunner(db_file, {"bm25": weak, "hybrid": strong})
    rep_b = runner.run_all(RunConfig(name="before", retriever="bm25"), questions)
    id_b = runner.store(rep_b)
    rep_a = runner.run_all(RunConfig(name="after", retriever="hybrid"), questions)
    id_a = runner.store(rep_a)

    runs = runner.list_runs()
    assert [r["id"] for r in runs] == [id_a, id_b]
    loaded_a = runner.load_run(id_a)
    assert loaded_a.run_id == id_a and loaded_a.summary.hit_at_1 == pytest.approx(1.0)

    comp = runner.compare_runs(id_b, id_a)
    assert f"| Delta (run#{id_a}:after - run#{id_b}:before) |" in comp
    assert "## End-to-End Metrics" in comp
    assert "not computable (use_llm=False (retrieval-only))" in comp

    held_rep = runner.run_all(RunConfig(name="held", retriever="bm25", split="heldout"), questions)
    id_held = runner.store(held_rep)
    with pytest.raises(ValueError, match="different splits"):
        runner.compare_runs(id_b, id_held)
    with pytest.raises(KeyError):
        runner.load_run(999999)

    bad_rep = rep_b.model_copy(
        update={"outcomes": [rep_b.outcomes[0].model_copy(update={"external_id": "NOPE"})]}
    )
    with pytest.raises(ValueError, match="Unknown qa_test"):
        runner.store(bad_rep)


def test_cli_eval_run_list_show_compare(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify runner CLI end-to-end: eval, --list, --show, --compare, --out, missing DB."""
    db_file, _ = _seed_fake_eval_db(tmp_path)
    out_md = tmp_path / "comp.md"
    assert main(["--db", str(tmp_path / "missing.sqlite")]) == 2
    assert main(["--db", str(db_file), "--retriever", "bm25", "--name", "cli-1"]) == 0
    assert main(["--db", str(db_file), "--retriever", "bm25", "--name", "cli-2"]) == 0
    assert main(["--db", str(db_file), "--list"]) == 0
    list_out = capsys.readouterr().out
    assert "cli-1" in list_out and "cli-2" in list_out

    assert main(["--db", str(db_file), "--show", "1"]) == 0
    assert "cli-1" in capsys.readouterr().out
    assert main(["--db", str(db_file), "--show", "999"]) == 2
    assert main(["--db", str(db_file), "--compare", "1", "2", "--out", str(out_md)]) == 0
    assert out_md.is_file() and "End-to-End Metrics" in out_md.read_text(encoding="utf-8")

    conn = connect(db_file)
    try:
        assert len(list_qa_tests(conn)) == 5
    finally:
        conn.close()
    assert isinstance(build_runner(db_file, offline=True), EvalRunner)


def test_runner_skips_unverified_constitution_extract(tmp_path: Path) -> None:
    """Questions targeting constitution-1996-extract are marked skipped and excluded from n."""
    db_file, questions = _seed_fake_eval_db(tmp_path)
    const_q = EvalQuestion(
        external_id="Q-CONST-1",
        question="Droit au travail ?",
        language="fr",
        level="direct",
        split="dev",
        expected_article_refs=["constitution-1996-extract#55"],
    )
    h1 = RetrievedArticle(
        version_id=1, ref="fake-law#1", language="fr", rank=1, score=1.0, found_by=["bm25"]
    )
    runner = EvalRunner(db_file, {"bm25": _StaticRetriever("bm25", {"zorbax": [h1]})})
    rep = runner.run_all(RunConfig(name="skip-const", retriever="bm25"), [questions[0], const_q])
    by_id = {o.external_id: o for o in rep.outcomes}
    assert by_id["Q-CONST-1"].status == "skipped"
    assert rep.summary.n == 1
    assert rep.summary.skipped == 1
