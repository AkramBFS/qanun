"""Tests for F5.5 AnswerPipeline and build_pipeline using synthetic FAKE data."""

from collections.abc import Sequence
from pathlib import Path

import pytest

from app.common.config import Settings, get_settings
from app.common.db import connect
from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import (
    BackendUnavailable,
    DailyBudgetExceeded,
    InvalidModelOutput,
    LLMConfigError,
    LLMRequest,
    PromptTooLarge,
    QuotaExhausted,
)
from app.common.migrate import db_init
from app.common.models import (
    Analysis,
    Answer,
    ArticleVersionView,
    AskRequest,
    Claim,
    Conclusion,
    Condition,
    ConflictNote,
    DerivationStep,
    ExpandedTerm,
    ExpansionResult,
    Fact,
    FiredRule,
    GeneratedAnswer,
    Language,
    RetrievedArticle,
    RuleCard,
    RuleTrace,
    VerificationReport,
    VersionLookup,
)
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    rebuild_fts,
)
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import DenseRetriever, HashingEmbedder, embed_corpus
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import STAGES, AnswerPipeline, PipelineDeps, build_pipeline
from app.f5_reasoning.pipeline import main as pipeline_main
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier
from tests.f4_retrieval.test_bm25 import _build_fake_bm25_db

_REAL_ANALYZE = QueryAnalyzer.analyze
_REAL_GENERATE = AnswerGenerator.generate


class _FakeClock:
    """Deterministic monotonic step clock for pipeline timing tests."""

    def __init__(self, step: float = 0.01) -> None:
        self._now = 100.0
        self._step = step

    def __call__(self) -> float:
        val = self._now
        self._now += self._step
        return val


class _FakeAnalyzer(QueryAnalyzer):
    """Fake Q1 analyzer returning a preset Analysis and optionally calling gateway."""

    def __init__(self, gateway: LLMGateway, analysis: Analysis, *, call_gw: bool = False) -> None:
        super().__init__(gateway)
        self._analysis = analysis
        self._call_gw = call_gw
        self.calls: list[tuple[str, str]] = []

    def analyze(self, question: str, *, today: str) -> Analysis:
        self.calls.append((question, today))
        if self._call_gw:
            self.gateway.generate_text(
                LLMRequest(task="query_analysis", prompt=f"analyze:{question}")
            )
        return self._analysis


class _FakeOntology(OntologyService):
    """Fake Q2 ontology service appending synthetic expansion terms."""

    def __init__(self, db_path: Path, terms: list[str]) -> None:
        super().__init__(db_path)
        self._terms = terms

    def expand(
        self, query: str, *, language: Language = "fr", max_terms: int = 8
    ) -> ExpansionResult:
        added = [
            ExpandedTerm(term=t, concept="c", relation="synonym") for t in self._terms[:max_terms]
        ]
        return ExpansionResult(original=query, added_terms=added)


class _FakeGraph(GraphService):
    """Fake Q4 graph service returning extra hits without mutating context."""

    def __init__(self, db_path: Path, additions: list[RetrievedArticle]) -> None:
        super().__init__(db_path)
        self._additions = additions

    def expand(
        self, items: Sequence[RetrievedArticle], *, as_of: str | None = None
    ) -> list[RetrievedArticle]:
        return list(self._additions)


class _FakeGenerator(AnswerGenerator):
    """Fake Q6 generator consuming scripted replies or exceptions."""

    def __init__(
        self,
        gateway: LLMGateway,
        outcomes: Sequence[GeneratedAnswer | Exception],
        *,
        call_gw: bool = False,
    ) -> None:
        super().__init__(gateway)
        self._outcomes = list(outcomes)
        self._call_gw = call_gw
        self.calls: list[tuple[int, tuple[str, ...]]] = []

    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        self.calls.append((len(articles), tuple(failures)))
        if self._call_gw:
            self.gateway.generate_text(
                LLMRequest(task="answer_generation", prompt=f"generate:{question}")
            )
        item = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        if isinstance(item, Exception):
            raise item
        return item


class _FakeVerifier(CitationVerifier):
    """Fake Q7 verifier consuming scripted VerificationReport outcomes."""

    def __init__(self, db_path: Path, reports: Sequence[VerificationReport]) -> None:
        super().__init__(db_path)
        self._reports = list(reports)
        self.calls: list[tuple[int, str]] = []

    def verify(
        self,
        generated: GeneratedAnswer,
        *,
        context: Sequence[ArticleVersionView],
        as_of: str,
        calc_outputs: Sequence[str] = (),
        attempt: int = 1,
    ) -> VerificationReport:
        self.calls.append((attempt, as_of))
        return self._reports.pop(0) if len(self._reports) > 1 else self._reports[0]


class _UnimplementedVerifier(CitationVerifier):
    """Fake Q7 verifier that behaves like a stub, whatever the real one implements."""

    def verify(self, *args: object, **kwargs: object) -> VerificationReport:
        raise NotImplementedError("fake unimplemented verifier")


def _not_implemented(*args: object, **kwargs: object) -> None:
    """Behave like a stub stage."""
    raise NotImplementedError("fake unimplemented stage")


@pytest.fixture(autouse=True)
def _stub_model_stages(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep Q1 and Q6 as stubs unless a test injects its own fake: these tests are about F5.5."""
    monkeypatch.setattr(QueryAnalyzer, "analyze", _not_implemented)
    monkeypatch.setattr(AnswerGenerator, "generate", _not_implemented)


class _FailingRetriever:
    """Fake retriever that records calls or raises RuntimeError."""

    name = "bm25"

    def __init__(self, error: Exception | None = None) -> None:
        self._error = error
        self.queries: list[tuple[str, str | None]] = []

    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        self.queries.append((query, as_of))
        if self._error is not None:
            raise self._error
        return []


def _make_pipe(
    db_file: Path,
    *,
    gateway: LLMGateway | None = None,
    retriever: object | None = None,
    ontology: OntologyService | None = None,
    graph: GraphService | None = None,
    analyzer: QueryAnalyzer | None = None,
    generator: AnswerGenerator | None = None,
    verifier: CitationVerifier | None = None,
    settings: Settings | None = None,
) -> AnswerPipeline:
    """Build an AnswerPipeline with real BM25 and optional fake components."""
    gw = gateway or LLMGateway(FakeBackend(), db_path=db_file)
    deps = PipelineDeps(
        db_path=db_file,
        gateway=gw,
        retriever=retriever or Bm25Retriever(db_file),  # type: ignore[arg-type]
        version_manager=VersionManager(db_file),
        ontology=ontology or OntologyService(db_file),
        graph=graph or GraphService(db_file),
        analyzer=analyzer or QueryAnalyzer(gw),
        generator=generator or AnswerGenerator(gw),
        verifier=verifier or CitationVerifier(db_file),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
    )
    pipe = AnswerPipeline(deps)
    pipe._settings = settings or Settings(db_path=str(db_file))
    pipe.clock = _FakeClock()
    return pipe


@pytest.fixture
def fake_db(tmp_path: Path) -> Path:
    """Build populated synthetic FAKE BM25 SQLite database."""
    db_file, _ = _build_fake_bm25_db(tmp_path)
    return db_file


def test_pipeline_always_emits_9_ordered_traces_and_retrieval_only(fake_db: Path) -> None:
    """Verify all 9 ordered StageTraces when optional teammate stages are stubs."""
    pipe = _make_pipe(fake_db)
    ans = pipe.run(AskRequest(question="   zorbax   matin  "), today="2020-01-01")
    assert isinstance(ans, Answer)
    assert ans.question == "zorbax matin"
    assert ans.status == "retrieval_only"
    assert ans.confidence == "insufficient"
    assert ans.llm_calls == 0
    assert ans.elapsed_ms > 0
    assert [s.stage for s in ans.stages] == [entry[0] for entry in STAGES]
    assert ans.closest_articles and ans.closest_articles[0].ref == "fake-law#1"
    statuses = {s.stage: s.status for s in ans.stages}
    assert statuses["Q0"] == "ok" and statuses["Q3"] == "ok" and statuses["Q8"] == "ok"
    assert statuses["Q1"] == "skipped" and statuses["Q6"] == "skipped"


def test_pipeline_no_result_out_of_scope_and_threshold_refusals(fake_db: Path) -> None:
    """Verify post-Q3 refusals: no_result, out_of_scope, and score threshold."""
    pipe = _make_pipe(fake_db)
    no_res = pipe.run(AskRequest(question="xyzzynotfound"))
    assert no_res.status == "refused" and no_res.refusal_reason == "no_result"
    assert no_res.closest_articles == []
    assert [s.stage for s in no_res.stages] == [e[0] for e in STAGES]

    oos_an = Analysis(question_language="fr", in_scope=False, difficulty="out_of_scope")
    pipe_oos = _make_pipe(
        fake_db, analyzer=_FakeAnalyzer(LLMGateway(FakeBackend(), db_path=fake_db), oos_an)
    )
    oos = pipe_oos.run(AskRequest(question="zorbax"))
    assert oos.status == "refused" and oos.refusal_reason == "out_of_scope"
    assert len(oos.closest_articles) >= 1

    pipe_thr = _make_pipe(
        fake_db, settings=Settings(db_path=str(fake_db), pipeline_min_top_score=999.0)
    )
    thr = pipe_thr.run(AskRequest(question="zorbax"))
    assert thr.status == "refused" and thr.refusal_reason == "threshold"
    assert len(thr.closest_articles) >= 1


def test_top_relevance_score_prefers_dense_similarity_over_rrf() -> None:
    """RRF scores live in [0.014, 0.033]; threshold uses dense cosine similarity when present."""
    hybrid_hit = RetrievedArticle(
        version_id=1,
        ref="fake-law#1",
        language="fr",
        rank=1,
        score=0.0328,
        found_by=["bm25", "dense"],
        method_scores={"bm25": 4.2, "dense": 0.64},
    )
    bm25_only = RetrievedArticle(
        version_id=2,
        ref="fake-law#2",
        language="fr",
        rank=1,
        score=3.5,
        found_by=["bm25"],
        method_scores={"bm25": 3.5},
    )
    assert AnswerPipeline._top_relevance_score(hybrid_hit) == pytest.approx(0.64)
    assert AnswerPipeline._top_relevance_score(bm25_only) == pytest.approx(3.5)


def test_pipeline_scope_ref_keys_filters_q3_hits(fake_db: Path) -> None:
    """AskRequest.scope_ref_keys restricts Q3 retrieval hits to selected legal texts."""
    pipe = _make_pipe(fake_db)
    matching = pipe.run(AskRequest(question="zorbax", scope_ref_keys=["fake-law"]))
    q3_match = next(s for s in matching.stages if s.stage == "Q3")
    assert q3_match.data["count"] >= 1
    assert q3_match.data["scope_ref_keys"] == ["fake-law"]

    excluded = pipe.run(AskRequest(question="zorbax", scope_ref_keys=["other-law"]))
    assert excluded.status == "refused" and excluded.refusal_reason == "no_result"
    q3_excl = next(s for s in excluded.stages if s.stage == "Q3")
    assert q3_excl.data["count"] == 0


def test_pipeline_successful_answer_restricts_cited_and_q2_q4(fake_db: Path) -> None:
    """Verify full answered path restricts citations to used claims and runs Q2/Q4 safely."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    gen_ans = GeneratedAnswer(
        short_answer="Zorbax ok.",
        explanation="Detailed fake explanation.",
        claims=[Claim(sentence="S1.", ref="fake-law#1", quote="zorbax")],
    )
    extra = RetrievedArticle(
        version_id=99, ref="fake-law#99", language="fr", rank=1, score=0.1, found_by=["graph"]
    )
    pipe = _make_pipe(
        fake_db,
        gateway=gw,
        ontology=_FakeOntology(fake_db, ["jardin"]),
        graph=_FakeGraph(fake_db, [extra]),
        generator=_FakeGenerator(gw, [gen_ans]),
        verifier=_FakeVerifier(fake_db, [VerificationReport(passed=True)]),
    )
    ans = pipe.run(AskRequest(question="zorbax"))
    assert ans.status == "answered"
    assert ans.confidence in {"medium", "high"}
    assert [c.ref for c in ans.cited_articles] == ["fake-law#1"]
    tr4 = next(s for s in ans.stages if s.stage == "Q4")
    assert tr4.status == "ok" and len(tr4.data["graph_additions"]) == 1


def test_pipeline_retry_once_passes_medium_confidence(fake_db: Path) -> None:
    """Verify verifier fail-then-pass yields retried medium confidence and 2 attempts."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    gen_ans = GeneratedAnswer(
        short_answer="OK_TXT",
        explanation="OK_EXPL",
        claims=[Claim(sentence="S1.", ref="fake-law#1", quote="zorbax")],
    )
    gen = _FakeGenerator(gw, [gen_ans, gen_ans])
    ver = _FakeVerifier(
        fake_db,
        [
            VerificationReport(passed=False, failures=["bad quote"]),
            VerificationReport(passed=True, attempt=2),
        ],
    )
    ans = _make_pipe(fake_db, gateway=gw, generator=gen, verifier=ver).run(
        AskRequest(question="zorbax")
    )
    assert ans.status == "answered" and ans.confidence == "medium"
    assert "first generation failed verification" in ans.confidence_reasons
    assert gen.calls[1][1] == ("bad quote",) and [c[0] for c in ver.calls] == [1, 2]
    assert "retry" in next(s for s in ans.stages if s.stage == "Q6").summary
    assert "2 attempts" in next(s for s in ans.stages if s.stage == "Q7").summary


def test_pipeline_two_verification_failures_refuse(fake_db: Path) -> None:
    """Verify two verification failures call generator twice and refuse unverified."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    gen_ans = GeneratedAnswer(
        short_answer="SECRET_TXT",
        explanation="SECRET_EXPL",
        claims=[Claim(sentence="S1.", ref="fake-law#1", quote="zorbax")],
    )
    gen = _FakeGenerator(gw, [gen_ans, gen_ans])
    ver = _FakeVerifier(
        fake_db,
        [
            VerificationReport(passed=False, failures=["err1"]),
            VerificationReport(passed=False, failures=["err2"], attempt=2),
        ],
    )
    ref = _make_pipe(fake_db, gateway=gw, generator=gen, verifier=ver).run(
        AskRequest(question="zorbax")
    )
    assert ref.status == "refused" and ref.refusal_reason == "unverified"
    assert len(gen.calls) == 2 and "SECRET_TXT" not in ref.model_dump_json()


@pytest.mark.parametrize(
    "exc",
    [
        QuotaExhausted("quota limit hit"),
        DailyBudgetExceeded("daily budget hit"),
        InvalidModelOutput(raw_text="{", reason="invalid json"),
    ],
)
def test_pipeline_generator_llm_errors_degrade_to_retrieval_only(
    fake_db: Path, exc: Exception
) -> None:
    """Verify QuotaExhausted, DailyBudgetExceeded, and InvalidModelOutput return retrieval_only."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    pipe = _make_pipe(fake_db, gateway=gw, generator=_FakeGenerator(gw, [exc]))
    ans = pipe.run(AskRequest(question="zorbax"))
    assert ans.status == "retrieval_only"
    assert str(exc) in ans.explanation
    assert ans.closest_articles
    tr6 = next(s for s in ans.stages if s.stage == "Q6")
    assert tr6.status == "failed" and tr6.data["error_type"] == type(exc).__name__


def test_pipeline_prompt_too_large_shrinks_context_once(fake_db: Path) -> None:
    """Verify PromptTooLarge retries once with halved context (minimum 1)."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    gen_ans = GeneratedAnswer(
        short_answer="Ok",
        explanation="Shrunk ok",
        claims=[Claim(sentence="S", ref="fake-law#3", quote="jardin")],
    )
    gen = _FakeGenerator(gw, [PromptTooLarge("too big"), gen_ans])
    pipe = _make_pipe(
        fake_db,
        gateway=gw,
        generator=gen,
        verifier=_FakeVerifier(fake_db, [VerificationReport(passed=True)]),
    )
    ans = pipe.run(AskRequest(question="jardin"))
    assert ans.status == "answered"
    assert len(gen.calls) == 2 and gen.calls[1][0] == max(1, gen.calls[0][0] // 2)


def test_pipeline_unimplemented_verifier_never_shows_generated_text(fake_db: Path) -> None:
    """Verify skipped Q7 verifier withholds generated text and returns retrieval_only."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    gen_ans = GeneratedAnswer(
        short_answer="DO_NOT_LEAK_SHORT",
        explanation="DO_NOT_LEAK_EXPL",
        claims=[Claim(sentence="S", ref="fake-law#1", quote="zorbax")],
    )
    ans = _make_pipe(
        fake_db,
        gateway=gw,
        generator=_FakeGenerator(gw, [gen_ans]),
        verifier=_UnimplementedVerifier(fake_db),
    ).run(AskRequest(question="zorbax"))
    assert ans.status == "retrieval_only"
    assert ans.refusal_reason == "unverified"
    assert "DO_NOT_LEAK" not in ans.model_dump_json()


def test_pipeline_clarification_skips_retrieval(fake_db: Path) -> None:
    """Verify needs_clarification returns early without calling retriever."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    ret = _FailingRetriever(RuntimeError("must not run"))
    an = Analysis(
        question_language="fr",
        in_scope=True,
        difficulty="practical",
        needs_clarification=True,
        clarification_question="Quelle date ?",
    )
    ans = _make_pipe(fake_db, gateway=gw, retriever=ret, analyzer=_FakeAnalyzer(gw, an)).run(
        AskRequest(question="zorbax")
    )
    assert ans.status == "needs_clarification"
    assert ans.clarification_question == "Quelle date ?"
    assert ret.queries == []
    assert next(s for s in ans.stages if s.stage == "Q3").status == "skipped"


def test_pipeline_retriever_exception_returns_error_without_leaking_question(
    fake_db: Path,
) -> None:
    """Verify retriever failure ends run with status 'error' and class name summary."""
    ret = _FailingRetriever(RuntimeError("SECRET_QUESTION_LEAK"))
    ans = _make_pipe(fake_db, retriever=ret).run(AskRequest(question="SECRET_QUESTION_LEAK"))
    assert ans.status == "error"
    assert ans.confidence == "insufficient"
    assert ans.refusal_reason == "RuntimeError"
    assert "SECRET_QUESTION_LEAK" not in (ans.refusal_reason or "")


def test_pipeline_as_of_precedence_arabic_and_gateway_call_counts(fake_db: Path) -> None:
    """Verify request as_of overrides analysis, Arabic uses Arabic texts, and llm_calls matches."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    an = Analysis(
        question_language="ar",
        in_scope=True,
        difficulty="dated",
        as_of_date="2005-06-15",
        date_explicit=True,
    )
    gen_ans = GeneratedAnswer(
        short_answer="جواب",
        explanation="توضيح",
        claims=[Claim(sentence="ج", ref="fake-law-ar#1", quote="شمس")],
    )
    pipe = _make_pipe(
        fake_db,
        gateway=gw,
        analyzer=_FakeAnalyzer(gw, an, call_gw=True),
        generator=_FakeGenerator(gw, [gen_ans], call_gw=True),
        verifier=_FakeVerifier(fake_db, [VerificationReport(passed=True)]),
    )
    before = gw.stats()["backend_calls"]
    ans = pipe.run(AskRequest(question="شمس قمر", as_of_date="2020-05-01"))
    delta = gw.stats()["backend_calls"] - before
    assert ans.language == "ar" and ans.as_of_date == "2020-05-01"
    assert ans.llm_calls == delta == 2
    assert "هذه معلومات وليست استشارة قانونية." in ans.limitations

    ans_from_an = pipe.run(AskRequest(question="شمس قمر"))
    assert ans_from_an.as_of_date == "2005-06-15" and ans_from_an.cached_calls == 2


def test_build_pipeline_reads_settings_and_runs(
    fake_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify build_pipeline wires default concrete components from Settings."""
    monkeypatch.setenv("DB_PATH", str(fake_db))
    get_settings.cache_clear()
    try:
        pipe = build_pipeline(Settings(db_path=str(fake_db), pipeline_context_articles=2))
        ans = pipe.run(AskRequest(question="zorbax"))
        assert ans.status == "retrieval_only"
        assert len(ans.stages) == 9
    finally:
        get_settings.cache_clear()
    db_empty = fake_db.parent / "empty.sqlite"
    db_init(db_empty)
    assert build_pipeline(Settings(db_path=str(db_empty))).deps.db_path == db_empty


def test_cli_ask_outputs_and_debug(
    fake_db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify pipeline CLI prints status, closest hits, limitations, and stage table."""
    monkeypatch.setenv("DB_PATH", str(fake_db))
    get_settings.cache_clear()
    try:
        rc = pipeline_main(["zorbax", "--as-of", "2020-01-01", "--debug"])
        out = capsys.readouterr().out
        assert rc == 0
        assert "status=retrieval_only" in out
        assert "fake-law#1" in out
        assert "stage | name | status | ms | llm | summary" in out
        assert "Q0 | normalize | ok |" in out
        assert "data:" in out
    finally:
        get_settings.cache_clear()


def test_cli_ask_missing_db_and_bad_args(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify pipeline CLI returns 2 on missing database or invalid input."""
    assert pipeline_main(["zorbax", "--as-of", "bad-date"]) == 2
    assert "ISO" in capsys.readouterr().out

    monkeypatch.setenv("DB_PATH", str(tmp_path / "missing.sqlite"))
    get_settings.cache_clear()
    try:
        rc = pipeline_main(["zorbax"])
        out = capsys.readouterr().out
        assert rc == 2 and "database not found" in out
    finally:
        get_settings.cache_clear()


def test_cli_ask_answered_prints_cited_refs(
    fake_db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify pipeline CLI prints short answer and cited article text prefix."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    gen_ans = GeneratedAnswer(
        short_answer="Short CLI.",
        explanation="Expl CLI.",
        claims=[Claim(sentence="S.", ref="fake-law#1", quote="zorbax")],
    )
    pipe = _make_pipe(
        fake_db,
        gateway=gw,
        generator=_FakeGenerator(gw, [gen_ans]),
        verifier=_FakeVerifier(fake_db, [VerificationReport(passed=True)]),
    )
    monkeypatch.setenv("DB_PATH", str(fake_db))
    monkeypatch.setattr("app.f5_reasoning.pipeline.build_pipeline", lambda: pipe)
    get_settings.cache_clear()
    try:
        rc = pipeline_main(["zorbax"])
        out = capsys.readouterr().out
        assert rc == 0
        assert "short_answer: Short CLI." in out
        assert "cited_articles:" in out
        assert "- fake-law#1: Le zorbax du matin" in out
    finally:
        get_settings.cache_clear()


def test_build_pipeline_hybrid_default_fallback_and_switcher(
    fake_db: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify build_pipeline defaults to hybrid+VM, falls back cleanly, and switches retriever."""
    pipe_hyb = build_pipeline(Settings(db_path=str(fake_db)))
    assert isinstance(pipe_hyb.deps.retriever, HybridRetriever)
    assert isinstance(pipe_hyb.deps.version_manager, VersionManager)
    ans = pipe_hyb.run(AskRequest(question="zorbax"))
    tr3 = next(s for s in ans.stages if s.stage == "Q3")
    assert tr3.status == "ok" and tr3.data["fallback"] is True
    assert tr3.data["effective_method"] == "bm25"
    assert "fallback from hybrid" in tr3.summary
    assert all("not wired yet" not in (s.summary or "") for s in ans.stages)

    pipe_bm25 = build_pipeline(Settings(db_path=str(fake_db), pipeline_retriever="bm25"))
    assert isinstance(pipe_bm25.deps.retriever, Bm25Retriever)
    assert isinstance(pipe_bm25.deps.retriever.version_manager, VersionManager)

    pipe_dense = build_pipeline(Settings(db_path=str(fake_db), pipeline_retriever="dense"))
    assert isinstance(pipe_dense.deps.retriever, DenseRetriever)
    assert isinstance(pipe_dense.deps.retriever.version_manager, VersionManager)

    embedder = HashingEmbedder(64)
    embed_corpus(fake_db, embedder)
    dense_real = DenseRetriever(
        fake_db, embedder, tmp_path / "none.npz", version_manager=pipe_hyb.deps.version_manager
    )
    bm25_real = Bm25Retriever(fake_db, version_manager=pipe_hyb.deps.version_manager)
    hyb_ok = _make_pipe(fake_db, retriever=HybridRetriever([bm25_real, dense_real]))
    ans_ok = hyb_ok.run(AskRequest(question="zorbax"))
    tr3_ok = next(s for s in ans_ok.stages if s.stage == "Q3")
    assert tr3_ok.data["fallback"] is False and tr3_ok.data["effective_method"] == "hybrid"

    monkeypatch.setenv("DB_PATH", str(fake_db))
    get_settings.cache_clear()
    try:
        assert pipeline_main(["zorbax", "--retriever", "bm25", "--debug"]) == 0
    finally:
        get_settings.cache_clear()


class _FakeNormGraph(GraphService):
    """Fake Q4 graph returning additions and norm ranking with a ConflictNote."""

    def __init__(self, db_path: Path, additions: list[RetrievedArticle]) -> None:
        super().__init__(db_path)
        self._additions = additions

    def expand(
        self, items: Sequence[RetrievedArticle], *, as_of: str | None = None
    ) -> list[RetrievedArticle]:
        del items, as_of
        return list(self._additions)

    def rank_by_norm(
        self, items: Sequence[RetrievedArticle]
    ) -> tuple[list[RetrievedArticle], list[ConflictNote]]:
        ranked = sorted(items, key=lambda hit: (hit.norm_rank, hit.rank))
        note = ConflictNote(
            higher_ref="fake-law#1", lower_ref="fake-circ#1", reason="loi beats circulaire"
        )
        return ranked, [note]


class _FakeRuleEngine(RuleEngine):
    """Fake Q5 rule engine returning a deterministic RuleTrace."""

    def __init__(self, rtrace: RuleTrace) -> None:
        self._rtrace = rtrace
        self.seen_facts: dict[str, object] = {}

    def forward_chain(
        self,
        facts: dict[str, object],
        rules: Sequence[RuleCard],  # type: ignore[override]
    ) -> RuleTrace:
        del rules
        self.seen_facts = dict(facts)
        return self._rtrace


def test_pipeline_wires_q4_rank_by_norm_and_q5_rules_to_q6_q7_q8(
    fake_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify Q4 rank_by_norm and Q5 load_rule_cards/RuleEngine wire into Q6, Q7, and Q8."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    rule = RuleCard(
        id=1,
        article_version_id=1,
        name="r1",
        conditions=[Condition(field="months", op=">=", value=12)],
        conclusion=Conclusion(field="days", value=30),
        validated=True,
    )
    step = DerivationStep(kind="result", label="days", output="30")
    rtrace = RuleTrace(
        facts_before={"months": 12},
        facts_after={"months": 12, "days": 30},
        fired=[FiredRule(rule=rule, matched_facts={"months": 12})],
        steps=[step],
    )
    monkeypatch.setattr(
        "app.f5_reasoning.pipeline.load_rule_cards", lambda _db, _ids, validated_only=True: [rule]
    )
    seen_calc: list[tuple[str, ...]] = []

    class _CapturingVerifier(_FakeVerifier):
        def verify(
            self,
            generated: GeneratedAnswer,
            *,
            context: Sequence[ArticleVersionView],
            as_of: str,
            calc_outputs: Sequence[str] = (),
            attempt: int = 1,
        ) -> VerificationReport:
            seen_calc.append(tuple(calc_outputs))
            return super().verify(
                generated, context=context, as_of=as_of, calc_outputs=calc_outputs, attempt=attempt
            )

    seen_trace: list[RuleTrace | None] = []

    class _CapturingGenerator(_FakeGenerator):
        def generate(
            self,
            question: str,
            analysis: Analysis,
            articles: Sequence[ArticleVersionView],
            *,
            trace: RuleTrace | None = None,
            failures: Sequence[str] = (),
        ) -> GeneratedAnswer:
            seen_trace.append(trace)
            return super().generate(question, analysis, articles, trace=trace, failures=failures)

    an = Analysis(
        question_language="fr",
        in_scope=True,
        difficulty="practical",
        facts=[Fact(name="months", value="12")],
    )
    gen_ans = GeneratedAnswer(
        short_answer="30 jours.",
        explanation="Selon fake-law#1, 30 jours.",
        claims=[Claim(sentence="S1.", ref="fake-law#1", quote="zorbax")],
    )
    engine = _FakeRuleEngine(rtrace)
    pipe = _make_pipe(
        fake_db,
        gateway=gw,
        graph=_FakeNormGraph(fake_db, []),
        analyzer=_FakeAnalyzer(gw, an),
        generator=_CapturingGenerator(gw, [gen_ans]),
        verifier=_CapturingVerifier(fake_db, [VerificationReport(passed=True)]),
    )
    pipe = AnswerPipeline(
        PipelineDeps(
            db_path=pipe.deps.db_path,
            gateway=pipe.deps.gateway,
            retriever=pipe.deps.retriever,
            version_manager=pipe.deps.version_manager,
            ontology=pipe.deps.ontology,
            graph=pipe.deps.graph,
            analyzer=pipe.deps.analyzer,
            generator=pipe.deps.generator,
            verifier=pipe.deps.verifier,
            composer=pipe.deps.composer,
            scorer=pipe.deps.scorer,
            rule_engine=engine,
        )
    )
    ans = pipe.run(AskRequest(question="zorbax"))
    assert ans.status == "answered"
    assert engine.seen_facts == {"months": 12}
    assert seen_trace == [rtrace] and seen_calc == [("30",)]
    assert ans.derivation == [step]
    assert "deterministic calculation applied" in ans.confidence_reasons
    assert any("fake-law#1 prévaut sur fake-circ#1" in note for note in ans.limitations)
    tr4 = next(s for s in ans.stages if s.stage == "Q4")
    tr5 = next(s for s in ans.stages if s.stage == "Q5")
    assert tr4.status == "ok" and tr4.data["rank_by_norm"] == "ok"
    assert tr5.status == "ok" and tr5.data["fired"] == 1

    # Missing facts from Q5 trigger clarification before Q6
    missing_trace = RuleTrace(facts_before={}, facts_after={}, missing_facts=["seniority_months"])
    monkeypatch.setattr(engine, "forward_chain", lambda _f, _r: missing_trace)
    clar = pipe.run(AskRequest(question="zorbax"))
    assert clar.status == "needs_clarification"
    assert "seniority_months" in (clar.clarification_question or "")


def test_pipeline_real_signals_outside_snapshot_interpretation_and_margin(
    tmp_path: Path,
) -> None:
    """Verify real outside_snapshot, interpretation_only, and underlying hybrid score_margin."""
    db_file = tmp_path / "signals.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        src = get_or_create_source(conn, name="fake-src")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="consolidated_text",
            title="Fake Circulaire",
            language="fr",
            url=None,
            local_path=None,
            sha256="a" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        law = insert_legal_text(
            conn,
            ref_key="fake-circ",
            kind="circulaire",
            norm_rank=5,
            source_document_id=doc,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        aid1 = insert_article(
            conn,
            legal_text_id=law,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        aid2 = insert_article(
            conn,
            legal_text_id=law,
            unit_id=None,
            number="2",
            base_number=2,
            sub_number=None,
            suffix=None,
            order_idx=2,
        )
        insert_article_version(
            conn, article_id=aid1, content="zorbax alpha", paragraphs=["zorbax alpha"]
        )
        insert_article_version(
            conn, article_id=aid2, content="zorbax beta", paragraphs=["zorbax beta"]
        )
        rebuild_fts(conn)
        conn.commit()
    finally:
        conn.close()

    class _FakeStaticHybRetriever:
        name = "hybrid"
        skipped: list[str] = []
        skip_reasons: dict[str, str] = {}

        def __init__(self, margin_wide: bool) -> None:
            self._wide = margin_wide

        def search(
            self,
            query: str,
            *,
            as_of: str | None = None,
            k: int = 10,
            languages: tuple[Language, ...] | None = None,
        ) -> list[RetrievedArticle]:
            del query, as_of, k, languages
            d1 = 0.80 if self._wide else 0.70
            d2 = 0.50 if self._wide else 0.65
            return [
                RetrievedArticle(
                    version_id=1,
                    ref="fake-circ#1",
                    language="fr",
                    rank=1,
                    score=0.032,
                    found_by=["bm25", "dense"],
                    method_scores={"bm25": 10.0, "dense": d1},
                ),
                RetrievedArticle(
                    version_id=2,
                    ref="fake-circ#2",
                    language="fr",
                    rank=2,
                    score=0.031,
                    found_by=["bm25", "dense"],
                    method_scores={"bm25": 5.0, "dense": d2},
                ),
            ]

    class _SnapVM(VersionManager):
        def as_of(self, article_ref: str, on: str | None = None) -> VersionLookup:
            return VersionLookup(
                status="before_snapshot",
                article_ref=article_ref,
                as_of_date=on or "1995-01-01",
                reliable=False,
                reason="before snapshot",
            )

    gw = LLMGateway(FakeBackend(), db_path=db_file)
    gen_ans = GeneratedAnswer(
        short_answer="Circulaire.",
        explanation="Selon fake-circ#1.",
        claims=[Claim(sentence="S1.", ref="fake-circ#1", quote="zorbax alpha")],
    )
    pipe_low = AnswerPipeline(
        PipelineDeps(
            db_path=db_file,
            gateway=gw,
            retriever=_FakeStaticHybRetriever(margin_wide=True),  # type: ignore[arg-type]
            version_manager=_SnapVM(db_file),
            ontology=OntologyService(db_file),
            graph=GraphService(db_file),
            analyzer=QueryAnalyzer(gw),
            generator=_FakeGenerator(gw, [gen_ans]),
            verifier=_FakeVerifier(db_file, [VerificationReport(passed=True)]),
            composer=AnswerComposer(),
            scorer=ConfidenceScorer(),
            rule_engine=RuleEngine(),
        )
    )
    pipe_low._settings = Settings(db_path=str(db_file))
    ans_low = pipe_low.run(AskRequest(question="zorbax", as_of_date="1995-01-01"))
    assert ans_low.status == "answered"
    assert ans_low.confidence == "low"
    assert "date outside the reliable snapshot" in ans_low.confidence_reasons
    assert "only an interpretation (circulaire) supports the answer" in ans_low.confidence_reasons
    assert "top results are close" not in ans_low.confidence_reasons
    assert any("interprétation" in note for note in ans_low.limitations)

    # Clear margin vs close margin on underlying method_scores
    pipe_close = AnswerPipeline(
        PipelineDeps(
            db_path=db_file,
            gateway=gw,
            retriever=_FakeStaticHybRetriever(margin_wide=False),  # type: ignore[arg-type]
            version_manager=_SnapVM(db_file),
            ontology=OntologyService(db_file),
            graph=GraphService(db_file),
            analyzer=QueryAnalyzer(gw),
            generator=_FakeGenerator(gw, [gen_ans]),
            verifier=_FakeVerifier(db_file, [VerificationReport(passed=True)]),
            composer=AnswerComposer(),
            scorer=ConfidenceScorer(),
            rule_engine=RuleEngine(),
        )
    )
    pipe_close._settings = Settings(db_path=str(db_file))
    ans_close = pipe_close.run(AskRequest(question="zorbax", as_of_date="2020-01-01"))
    assert "top results are close" in ans_close.confidence_reasons

    # Stub VersionManager (NotImplementedError) still detects snapshot date floor
    pipe_stub_vm = AnswerPipeline(
        PipelineDeps(
            db_path=db_file,
            gateway=gw,
            retriever=_FakeStaticHybRetriever(margin_wide=True),  # type: ignore[arg-type]
            version_manager=VersionManager(db_file),
            ontology=OntologyService(db_file),
            graph=GraphService(db_file),
            analyzer=QueryAnalyzer(gw),
            generator=_FakeGenerator(gw, [gen_ans]),
            verifier=_FakeVerifier(db_file, [VerificationReport(passed=True)]),
            composer=AnswerComposer(),
            scorer=ConfidenceScorer(),
            rule_engine=RuleEngine(),
        )
    )
    pipe_stub_vm._settings = Settings(db_path=str(db_file))
    ans_snap_fb = pipe_stub_vm.run(AskRequest(question="zorbax", as_of_date="1995-01-01"))
    assert "date outside the reliable snapshot" in ans_snap_fb.confidence_reasons


def test_pipeline_oos_beats_clarification_and_e12_all_llm_errors(fake_db: Path) -> None:
    """Verify out_of_scope overrides needs_clarification and E12 catches BackendUnavailable."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    oos_clar = Analysis(
        question_language="fr",
        in_scope=False,
        difficulty="out_of_scope",
        needs_clarification=True,
        clarification_question="Ignore me",
    )
    pipe = _make_pipe(fake_db, gateway=gw, analyzer=_FakeAnalyzer(gw, oos_clar))
    ans = pipe.run(AskRequest(question="zorbax"))
    assert ans.status == "refused" and ans.refusal_reason == "out_of_scope"
    assert len(ans.closest_articles) >= 1 and ans.closest_articles[0].score > 0

    for exc in (BackendUnavailable("provider 503"), LLMConfigError("missing key")):
        degraded = _make_pipe(fake_db, gateway=gw, generator=_FakeGenerator(gw, [exc])).run(
            AskRequest(question="zorbax")
        )
        assert degraded.status == "retrieval_only"
        assert str(exc) in degraded.explanation
        assert degraded.closest_articles


def test_pipeline_emits_b002_telemetry_on_q1_and_q6_and_aggregates_retry(
    fake_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify Q1/Q6 traces record B-002 telemetry on miss, cache hit, and Q6 retry."""
    import json

    from app.common.llm_backends import FAKE_MODEL_NAME
    from app.f5_reasoning.pipeline import _merge_traces

    monkeypatch.setattr(QueryAnalyzer, "analyze", _REAL_ANALYZE)
    monkeypatch.setattr(AnswerGenerator, "generate", _REAL_GENERATE)

    q1_payload = {
        "question_language": "fr",
        "in_scope": True,
        "difficulty": "direct",
        "as_of_date": None,
        "date_explicit": False,
        "facts": [],
        "missing_facts": [],
        "concepts": ["zorbax"],
        "needs_clarification": False,
        "clarification_question": None,
    }
    q6_valid = {
        "short_answer": "Zorbax est défini.",
        "explanation": "L'article 1 définit zorbax.",
        "claims": [
            {
                "statement": "Zorbax est défini dans l'article 1.",
                "citations": [
                    {
                        "ref": "fake-law#1",
                        "version_id": 1,
                        "quote": "zorbax",
                    }
                ],
            }
        ],
        "cannot_answer": False,
        "cannot_answer_reason": None,
    }
    backend = FakeBackend(
        scripted={
            "query_analysis": [json.dumps(q1_payload)],
            "answer_generation": ["{not-json"],
            "answer_generation_repair": [json.dumps(q6_valid)],
        }
    )
    gw = LLMGateway(backend, db_path=fake_db)
    pipe = _make_pipe(
        fake_db,
        gateway=gw,
        analyzer=QueryAnalyzer(gw),
        generator=AnswerGenerator(gw),
        verifier=_FakeVerifier(fake_db, [VerificationReport(passed=True)]),
    )

    first = pipe.run(AskRequest(question="Quelle est la durée zorbax ?"))
    q1 = next(t for t in first.stages if t.stage == "Q1")
    q6 = next(t for t in first.stages if t.stage == "Q6")
    assert q1.data["model_name"] == FAKE_MODEL_NAME
    assert q1.data["cache_hit"] is False
    assert q1.data["prompt_file"] == "prompts/query_analysis.v2.txt"
    assert q1.data["schema_name"] == "Analysis"
    assert q1.data["repair_attempts"] == 0
    assert q6.data["model_name"] == FAKE_MODEL_NAME
    assert q6.data["cache_hit"] is False
    assert q6.data["prompt_file"] == "prompts/answer_generation.v2.txt"
    assert q6.data["schema_name"] == "GeneratedAnswer"
    assert q6.data["repair_attempts"] == 1

    second = pipe.run(AskRequest(question="Quelle est la durée zorbax ?"))
    q1_cached = next(t for t in second.stages if t.stage == "Q1")
    q6_cached = next(t for t in second.stages if t.stage == "Q6")
    assert q1_cached.data["cache_hit"] is True and q1_cached.data["repair_attempts"] == 0
    assert q6_cached.data["cache_hit"] is True and q6_cached.data["repair_attempts"] == 1

    merged = _merge_traces(q6, q6_cached, "2 attempts")
    assert merged.data["repair_attempts"] == 2
    assert merged.data["cache_hit"] is False
    assert merged.data["schema_name"] == "GeneratedAnswer"


def test_pipeline_stateless_multilingual_turns_en_ar_fr_and_precedence(tmp_path: Path) -> None:
    """Stateless EN -> AR -> FR turns, non-corpus translation, and reply-language precedence."""
    db = tmp_path / "fr_only.sqlite"
    db_init(db)
    conn = connect(db)
    try:
        src = get_or_create_source(conn, name="fake-src")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="jo_issue",
            title="FR doc",
            language="fr",
            url=None,
            local_path=None,
            sha256="a" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        tid = insert_legal_text(
            conn, ref_key="fake-fr", source_document_id=doc, kind="loi", norm_rank=2
        )
        aid = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=aid,
            content="Le travailleur bénéficie du zorbax légal.",
            paragraphs=["Le travailleur bénéficie du zorbax légal."],
            valid_from="2020-01-01",
        )
        rebuild_fts(conn)
        conn.commit()
    finally:
        conn.close()

    class _DynamicAnalyzer(QueryAnalyzer):
        def analyze(self, question: str, *, today: str) -> Analysis:
            _ = today
            low = question.lower()
            if "answer in spanish" in low:
                return Analysis(
                    question_language="en",
                    reply_language="es",
                    search_query_fr="zorbax",
                    in_scope=True,
                    difficulty="direct",
                )
            if "what is" in low:
                return Analysis(
                    question_language="en",
                    search_query_fr="zorbax",
                    in_scope=True,
                    difficulty="direct",
                )
            if "ما هي" in question or "wach" in low:
                return Analysis(
                    question_language="ar",
                    search_query_fr="zorbax",
                    in_scope=True,
                    difficulty="direct",
                )
            return Analysis(
                question_language="fr",
                search_query_fr="autre terme",
                in_scope=True,
                difficulty="direct",
            )

    seen_gen_langs: list[tuple[str, str, str | None]] = []

    class _EchoGenerator(AnswerGenerator):
        def generate(self, question, analysis, articles, *, trace=None, failures=()):
            _ = articles, trace, failures
            seen_gen_langs.append((question, analysis.question_language, analysis.reply_language))
            return GeneratedAnswer(
                short_answer="S1.",
                explanation="",
                claims=[Claim(sentence="S1.", ref="fake-fr#1", quote="zorbax légal")],
            )

    gw = LLMGateway(FakeBackend(), db_path=db)
    pipe = _make_pipe(
        db,
        gateway=gw,
        retriever=Bm25Retriever(db),
        analyzer=_DynamicAnalyzer(gw),
        generator=_EchoGenerator(gw),
        verifier=_FakeVerifier(db, [VerificationReport(passed=True)]),
    )

    # Turn 1: English -> translated to French 'zorbax' for retrieval, original question kept.
    ans_en = pipe.run(AskRequest(question="What is the legal rule?"))
    q3_en = next(s for s in ans_en.stages if s.stage == "Q3")
    assert ans_en.status == "answered" and ans_en.language == "en"
    assert ans_en.question == "What is the legal rule?"
    assert q3_en.data["translated"] is True and q3_en.data["search_query"] == "zorbax"
    assert "Information only, not legal advice." in ans_en.limitations

    # Turn 2: Arabic on French-only corpus -> translated, reply in Arabic (no EN leakage).
    ans_ar = pipe.run(AskRequest(question="ما هي قاعدة فترة التجربة؟"))
    q3_ar = next(s for s in ans_ar.stages if s.stage == "Q3")
    assert ans_ar.status == "answered" and ans_ar.language == "ar"
    assert q3_ar.data["translated"] is True and q3_ar.data["search_query"] == "zorbax"
    assert "هذه معلومات وليست استشارة قانونية." in ans_ar.limitations

    # Turn 3: French always uses raw question (never translated).
    ans_fr = pipe.run(AskRequest(question="Quelle règle sur le zorbax ?"))
    q3_fr = next(s for s in ans_fr.stages if s.stage == "Q3")
    assert ans_fr.status == "answered" and ans_fr.language == "fr"
    assert q3_fr.data["translated"] is False
    assert q3_fr.data["search_query"] == "Quelle règle sur le zorbax ?"

    # Turn 4: Arabizi mixed message -> detected 'ar', translated.
    ans_arabizi = pipe.run(AskRequest(question="wach 3andi 7a9 f zorbax?"))
    assert ans_arabizi.status == "answered" and ans_arabizi.language == "ar"

    # Turn 5: In-message reply language override ('en' question -> 'es' reply).
    ans_es = pipe.run(AskRequest(question="What is the rule? Answer in Spanish."))
    q1_es = next(s for s in ans_es.stages if s.stage == "Q1")
    assert ans_es.language == "es" and q1_es.data["question_language"] == "en"
    assert q1_es.data["reply_language"] == "es"

    # Turn 6: Explicit request.language ('de') beats question_language and reply_language.
    ans_de = pipe.run(AskRequest(question="What is the rule? Answer in Spanish.", language="de"))
    q3_de = next(s for s in ans_de.stages if s.stage == "Q3")
    assert ans_de.language == "de" and q3_de.data["translated"] is True
    assert seen_gen_langs[-1] == ("What is the rule? Answer in Spanish.", "en", "de")


def test_pipeline_multilingual_refusal_invariance_and_llm_unavailable_fallback(
    fake_db: Path,
) -> None:
    """Out-of-scope stays refused after translation; LLM outage uses offline guess and raw query."""
    gw = LLMGateway(FakeBackend(), db_path=fake_db)
    oos_en = Analysis(
        question_language="en",
        search_query_fr="zorbax",
        in_scope=False,
        difficulty="out_of_scope",
    )
    pipe_oos = _make_pipe(fake_db, gateway=gw, analyzer=_FakeAnalyzer(gw, oos_en))
    ref = pipe_oos.run(AskRequest(question="What is the tax rate in France?"))
    assert ref.status == "refused" and ref.refusal_reason == "out_of_scope"
    assert ref.language == "en"
    assert "outside the scope" in ref.explanation.lower()

    class _QuotaAnalyzer(QueryAnalyzer):
        def analyze(self, question: str, *, today: str) -> Analysis:
            _ = question, today
            raise QuotaExhausted("quota reached")

    pipe_down = _make_pipe(
        fake_db,
        gateway=gw,
        analyzer=_QuotaAnalyzer(gw),
        generator=_FakeGenerator(gw, [QuotaExhausted("quota reached")]),
    )
    fb = pipe_down.run(AskRequest(question="What is the maximum probation period under labor law?"))
    q1 = next(s for s in fb.stages if s.stage == "Q1")
    q3 = next(s for s in fb.stages if s.stage == "Q3")
    assert fb.status in ("retrieval_only", "refused")
    assert fb.language == "en"
    assert q1.data["language_fallback"] is True
    assert q3.data["translated"] is False and q3.data["translation_fallback"] is True
    assert q3.data["search_query"] == "What is the maximum probation period under labor law?"


def test_norm_ranking_dedup_and_unapplied_amendment_notice(tmp_path: Path) -> None:
    """Verify norm ranking pairs are deduplicated and unapplied amending laws emit a notice."""
    from contextlib import closing

    from app.common.models import ConflictNote
    from app.common.repository import insert_legal_text, insert_text_relation
    from app.f5_reasoning.pipeline import (
        _provenance_and_unapplied_notes,
        _select_relevant_norm_pairs,
    )

    conflicts = [
        ConflictNote(
            higher_ref="constitution-1996-extract#57",
            lower_ref=f"loi-90-11#{i}",
            reason="Lex superior",
        )
        for i in range(1, 15)
    ] + [
        ConflictNote(
            higher_ref="constitution-1996-extract#54",
            lower_ref="loi-90-11#1",
            reason="Lex superior",
        )
    ]
    dedup = _select_relevant_norm_pairs(
        conflicts, focus_refs=["constitution-1996-extract#57"], limit=3
    )
    assert len(dedup) == 1
    assert dedup[0].higher_ref == "constitution-1996-extract#57"

    db_file = tmp_path / "unapplied.sqlite"
    db_init(db_file)
    with closing(connect(db_file)) as conn:
        with conn:
            t_main = insert_legal_text(conn, ref_key="loi-90-11", kind="loi", norm_rank=2)
            t_amd = insert_legal_text(
                conn,
                ref_key="loi-22-16",
                kind="loi",
                norm_rank=2,
                date_signed="2022-07-20",
                is_stub=False,
            )
            insert_text_relation(
                conn,
                from_text_id=t_amd,
                to_text_id=t_main,
                relation_type="completes",
                status="proposed",
            )
    notes = _provenance_and_unapplied_notes(
        db_file, ["constitution-1996-extract#57", "loi-90-11#64"], "fr"
    )
    assert any("origine non vérifiée" in n for n in notes)
    assert any("loi-22-16 -> loi-90-11" in n for n in notes)
