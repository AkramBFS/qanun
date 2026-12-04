"""Unit and integration tests for F5.1 follow-up condensation and stateless Q0 history."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_pipeline
from app.common.config import Settings, get_settings
from app.common.db import connect
from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import InvalidModelOutput, QuotaExhausted
from app.common.migrate import db_init
from app.common.models import (
    Analysis,
    ArticleVersionView,
    AskRequest,
    Claim,
    GeneratedAnswer,
    RetrievedArticle,
    RuleTrace,
    Turn,
    VerificationReport,
)
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    rebuild_fts,
)
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f5_reasoning.composer import AnswerComposer
from app.f5_reasoning.condenser import (
    CondensedQuestion,
    QuestionCondenser,
    detect_follow_up_signal,
    history_block,
)
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import AnswerPipeline, PipelineDeps
from app.f5_reasoning.pipeline import main as pipeline_main
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier
from app.main import create_app


def _make_fake_db(tmp_path: Path) -> Path:
    """Create a tiny FAKE SQLite DB with fake-law-88#12 for ref resolution and BM25."""
    db_path = tmp_path / "condenser_fake.sqlite"
    db_init(db_path)
    conn = connect(db_path)
    try:
        tid = insert_legal_text(conn, ref_key="fake-law-88", kind="loi", norm_rank=2)
        aid = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=None,
            number="12",
            base_number=12,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=aid,
            content="Article 12 fake-law-88: zorbax beta omega rule applies for alpha.",
            paragraphs=["Article 12 fake-law-88: zorbax beta omega rule applies for alpha."],
            valid_from="2020-01-01",
        )
        rebuild_fts(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _sample_turn(
    question: str = "Quelle est la regle zorbax ?",
    *,
    status: str = "answered",
    short_answer: str = "La regle zorbax vise alpha.",
    clarification: str | None = None,
    cited_refs: list[str] | None = None,
    as_of_date: str | None = None,
    language: str | None = "fr",
    standalone: str | None = None,
) -> Turn:
    """Build a FAKE Turn fixture for follow-up unit and pipeline tests."""
    return Turn(
        question=question,
        language=language,
        answer_status=status,  # type: ignore[arg-type]
        short_answer=short_answer,
        clarification_question=clarification,
        cited_refs=cited_refs or [],
        as_of_date=as_of_date,
        standalone_question=standalone,
    )


class _RecordingAnalyzer(QueryAnalyzer):
    """Fake analyzer recording every question sent to Q1."""

    def __init__(self, gateway: LLMGateway, analysis: Analysis | Exception) -> None:
        super().__init__(gateway)
        self._analysis = analysis
        self.questions: list[str] = []

    def analyze(self, question: str, *, today: str) -> Analysis:
        self.questions.append(question)
        if isinstance(self._analysis, Exception):
            raise self._analysis
        return self._analysis


class _RecordingRetriever:
    """Fake retriever recording every query and as_of passed to Q3."""

    name = "hybrid"

    def __init__(self, hits: list[RetrievedArticle]) -> None:
        self._hits = hits
        self.calls: list[tuple[str, str | None]] = []

    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[str, ...] | None = None,
    ) -> list[RetrievedArticle]:
        _ = k, languages
        self.calls.append((query, as_of))
        return list(self._hits)


class _RecordingGenerator(AnswerGenerator):
    """Fake Q6 generator capturing its exact question and article inputs."""

    def __init__(self, gateway: LLMGateway, answer: GeneratedAnswer) -> None:
        super().__init__(gateway)
        self._answer = answer
        self.received_questions: list[str] = []
        self.received_article_texts: list[str] = []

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
        self.received_questions.append(question)
        self.received_article_texts.extend(a.content for a in articles)
        return self._answer


class _PassingVerifier(CitationVerifier):
    """Fake Q7 verifier returning a passing VerificationReport."""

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
        return VerificationReport(passed=True, attempt=attempt)


def _wire_pipeline(
    db_path: Path,
    *,
    gateway: LLMGateway,
    analyzer: QueryAnalyzer,
    retriever: object,
    generator: AnswerGenerator | None = None,
    verifier: CitationVerifier | None = None,
    condenser: QuestionCondenser | None = None,
) -> AnswerPipeline:
    """Construct an offline AnswerPipeline wired with test doubles."""
    deps = PipelineDeps(
        db_path=db_path,
        gateway=gateway,
        retriever=retriever,  # type: ignore[arg-type]
        version_manager=VersionManager(db_path),
        ontology=OntologyService(db_path),
        graph=GraphService(db_path),
        analyzer=analyzer,
        generator=generator or AnswerGenerator(gateway),
        verifier=verifier or _PassingVerifier(db_path),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
        condenser=condenser,
    )
    pipe = AnswerPipeline(deps)
    pipe._settings = Settings(db_path=str(db_path), llm_mode="fake")
    return pipe


def test_condensed_question_schema_is_compact() -> None:
    """CondensedQuestion JSON Schema stays flat and <= 800 compact characters."""
    compact = json.dumps(CondensedQuestion.model_json_schema(), separators=(",", ":"))
    assert len(compact) <= 800
    assert "$defs" not in compact


@pytest.mark.parametrize(
    "msg",
    [
        "Et pour beta ?",
        "Mais dans ce cas précis ?",
        "Qu'en est-il du statut alpha ?",
        "وماذا عن حالة بيتا؟",
        "ماذا عن النظام الخاص؟",
        "What about moral integrity?",
        "And for part-time workers?",
        "How about that rule?",
        "Y si el caso cambia?",
        "Pero en ese caso especial?",
    ],
)
def test_strong_markers_and_phrases_multilingual(msg: str) -> None:
    """FR, AR, EN, and ES follow-up markers and phrases trigger strong signal."""
    assert detect_follow_up_signal(msg, [_sample_turn()]) == "strong"


def test_signal_strength_weak_none_empty_and_clarification() -> None:
    """Empty history is none; <=8 tokens is weak; >8 is none; clarification forces strong."""
    assert detect_follow_up_signal("Et pour beta ?", []) == "none"
    assert detect_follow_up_signal("Regle beta alpha ?", [_sample_turn()]) == "weak"
    long_new = (
        "Expliquez completement la procedure generale applicable aux contrats "
        "speciaux dans le secteur beta"
    )
    assert detect_follow_up_signal(long_new, [_sample_turn()]) == "none"
    clar = _sample_turn(status="needs_clarification", clarification="Quel niveau ?")
    assert detect_follow_up_signal(
        "Niveau alpha complet avec neuf mots differents ici", [clar]
    ) == ("strong")


def test_offline_deterministic_merge_only_on_strong_and_zero_llm_calls(tmp_path: Path) -> None:
    """use_llm=False makes zero calls, merges strong only, and leaves weak unchanged."""
    db = _make_fake_db(tmp_path)
    backend = FakeBackend()
    gw = LLMGateway(backend=backend, db_path=db)
    cond = QuestionCondenser(gw, use_llm=False, db_path=db)
    hist = [_sample_turn("Quelle est la regle zorbax ?")]

    strong_res = cond.condense("Et pour beta ?", hist)
    assert strong_res.follow_up is True
    assert strong_res.method == "deterministic"
    assert strong_res.standalone_question == "Quelle est la regle zorbax ? Et pour beta ?"

    weak_res = cond.condense("Regle beta ?", hist)
    assert weak_res.follow_up is False
    assert weak_res.method == "none"
    assert weak_res.standalone_question == "Regle beta ?"
    assert "weak signal" in weak_res.note
    assert backend.calls == []


def test_deterministic_merge_cut_400_and_clarification_excludes_prompt(tmp_path: Path) -> None:
    """Deterministic merge cuts at a space <= 400 chars and omits clarification_question."""
    db = _make_fake_db(tmp_path)
    cond = QuestionCondenser(None, use_llm=False, db_path=db)
    long_prev = _sample_turn(" ".join(["zorbax"] * 70))
    res = cond.condense("Et pour beta ?", [long_prev])
    assert len(res.standalone_question) <= 400
    assert not res.standalone_question.endswith(" ")

    clar_turn = _sample_turn(
        question="Quelle regle zorbax s'applique ?",
        status="needs_clarification",
        clarification="SECRET_CLARIFICATION_PROMPT_TEXT",
    )
    clar_res = cond.condense("categorie beta", [clar_turn])
    assert clar_res.method == "deterministic"
    assert clar_res.standalone_question == "Quelle regle zorbax s'applique ? categorie beta"
    assert "SECRET_CLARIFICATION_PROMPT_TEXT" not in clar_res.standalone_question


def test_history_block_oldest_first_budget_and_keeps_last() -> None:
    """history_block formats oldest-first, drops oldest over budget, and keeps last turn."""
    turns = [
        _sample_turn("First question alpha?", short_answer="A" * 280, cited_refs=["fake#1"]),
        _sample_turn("Second question beta?", short_answer="B" * 280),
        _sample_turn(
            "Third question gamma?",
            status="needs_clarification",
            clarification="Which group?",
            short_answer="C" * 500,
            cited_refs=["fake#2"],
        ),
    ]
    full = history_block(turns, max_tokens=2000)
    assert full.index("First question alpha?") < full.index("Third question gamma?")
    assert "Demande de précision : Which group?" in full
    assert "Refs : fake#2" in full
    assert "C" * 301 not in full

    tight = history_block(turns, max_tokens=60)
    assert "Third question gamma?" in tight
    assert "First question alpha?" not in tight


def test_llm_condense_valid_and_standalone_false(tmp_path: Path) -> None:
    """LLM path accepts valid rewrite and keeps original when is_follow_up is False."""
    db = _make_fake_db(tmp_path)
    backend = FakeBackend(
        {
            "condense_question": [
                json.dumps(
                    {
                        "standalone_question": "Quelle est la regle zorbax pour beta ?",
                        "is_follow_up": True,
                        "reason": "linked",
                    }
                ),
                json.dumps(
                    {
                        "standalone_question": "Nouveau sujet omega",
                        "is_follow_up": False,
                        "reason": "topic shift",
                    }
                ),
            ]
        }
    )
    gw = LLMGateway(backend=backend, db_path=db)
    cond = QuestionCondenser(gw, use_llm=True, db_path=db)
    hist = [_sample_turn("Quelle est la regle zorbax ?")]

    r1 = cond.condense("Et pour beta ?", hist)
    assert r1.follow_up is True and r1.method == "llm"
    assert r1.standalone_question == "Quelle est la regle zorbax pour beta ?"

    r2 = cond.condense("Regle omega ?", hist)
    assert r2.follow_up is False and r2.method == "llm"
    assert r2.standalone_question == "Regle omega ?"


@pytest.mark.parametrize(
    "bad_rewrite",
    [
        "Quelle regle zorbax pour 42 cycles ?",
        "ما قاعدة زورباكس لمدة ٤٢ دورة؟",
        "Quelle regle zorbax pendant quinze cycles ?",
        "What zorbax rule applies for fifteen cycles?",
    ],
)
def test_invented_number_guard_ascii_arabic_and_spelled(tmp_path: Path, bad_rewrite: str) -> None:
    """Invented ASCII, Arabic-Indic, and spelled-out numbers trigger fallback."""
    db = _make_fake_db(tmp_path)
    backend = FakeBackend(
        {
            "condense_question": json.dumps(
                {"standalone_question": bad_rewrite, "is_follow_up": True}
            )
        }
    )
    gw = LLMGateway(backend=backend, db_path=db)
    cond = QuestionCondenser(gw, use_llm=True, db_path=db)
    res = cond.condense("Et pour beta ?", [_sample_turn("Quelle regle zorbax ?")])
    assert res.method == "deterministic"
    assert "invented numbers" in res.note


def _condense_with_reply(db: Path, message: str, hist: list[Turn], rewrite: str) -> object:
    """Helper running QuestionCondenser in LLM mode with one scripted rewrite."""
    payload = json.dumps({"standalone_question": rewrite, "is_follow_up": True})
    gw = LLMGateway(backend=FakeBackend({"condense_question": payload}), db_path=db)
    return QuestionCondenser(gw, use_llm=True, db_path=db).condense(message, hist)


def test_number_from_answer_rejected_but_resolvable_cited_ref_accepted(tmp_path: Path) -> None:
    """Numbers from short_answer/clarification fail; resolvable DB cited_ref passes."""
    db = _make_fake_db(tmp_path)
    hist = [
        _sample_turn(
            "Quelle regle zorbax ?",
            short_answer="Le plafond est 77 unites.",
            clarification="Avez-vous plus de 66 unites ?",
            cited_refs=["fake-law-88#12", "fake-forged-99#55"],
        )
    ]
    for msg, leaked in (
        ("Et pour cas alpha ?", "Quelle regle zorbax pour 77 unites ?"),
        ("Et pour cas beta ?", "Quelle regle zorbax pour 66 unites ?"),
        ("Et pour cas gamma ?", "Quelle regle fake-forged-99 article 55 ?"),
    ):
        res = _condense_with_reply(db, msg, hist, leaked)
        assert res.method == "deterministic" and "invented numbers" in res.note  # type: ignore[attr-defined]
    ok = _condense_with_reply(
        db, "Et pour delta ?", hist, "Que dit fake-law-88 article 12 pour delta ?"
    )
    assert ok.method == "llm" and ok.follow_up is True  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("bad_text", "expected_note"),
    [
        ("", "empty"),
        ("Line one\nLine two", "multiline"),
        ("a" * 405, "400"),
    ],
)
def test_invalid_rewrite_shape_falls_back(
    tmp_path: Path, bad_text: str, expected_note: str
) -> None:
    """Empty, multi-line, or overlong LLM rewrites fall back with reason in note."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(
        backend=FakeBackend(
            {
                "condense_question": json.dumps(
                    {"standalone_question": bad_text, "is_follow_up": True}
                )
            }
        ),
        db_path=db,
    )
    res = QuestionCondenser(gw, use_llm=True, db_path=db).condense(
        "Et pour beta ?", [_sample_turn()]
    )
    assert res.method == "deterministic"
    assert expected_note in res.note


@pytest.mark.parametrize(
    ("exc", "exc_name"),
    [
        (QuotaExhausted("quota"), "QuotaExhausted"),
        (InvalidModelOutput("{bad", "invalid json"), "InvalidModelOutput"),
        (RuntimeError("boom"), "RuntimeError"),
    ],
)
def test_gateway_exceptions_fall_back_without_raising(
    tmp_path: Path, exc: Exception, exc_name: str
) -> None:
    """QuotaExhausted, InvalidModelOutput, and RuntimeError never escape condense()."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db)

    def _boom(*_args: object, **_kwargs: object) -> object:
        raise exc

    gw.generate_json = _boom  # type: ignore[method-assign]
    res = QuestionCondenser(gw, use_llm=True, db_path=db).condense(
        "Et pour beta ?", [_sample_turn()]
    )
    assert res.method == "deterministic"
    assert res.note == exc_name


def _make_followup_e2e_harness(
    tmp_path: Path,
) -> tuple[AnswerPipeline, _RecordingAnalyzer, _RecordingRetriever, _RecordingGenerator]:
    """Build an end-to-end follow-up pipeline harness with recording Q1/Q3/Q6 doubles."""
    db = _make_fake_db(tmp_path)
    reply = json.dumps(
        {"standalone_question": "Quelle est la regle zorbax pour beta ?", "is_follow_up": True}
    )
    gw = LLMGateway(backend=FakeBackend({"condense_question": reply}), db_path=db)
    analyzer = _RecordingAnalyzer(
        gw, Analysis(question_language="fr", in_scope=True, difficulty="direct")
    )
    hit = RetrievedArticle(
        version_id=1, ref="fake-law-88#12", language="fr", rank=1, score=0.9, found_by=["bm25"]
    )
    retriever = _RecordingRetriever([hit])
    gen = _RecordingGenerator(
        gw,
        GeneratedAnswer(
            short_answer="Regle zorbax beta.",
            explanation="Regle zorbax beta.",
            claims=[
                Claim(sentence="Regle zorbax beta.", ref="fake-law-88#12", quote="zorbax beta")
            ],
        ),
    )
    pipe = _wire_pipeline(
        db,
        gateway=gw,
        analyzer=analyzer,
        retriever=retriever,
        generator=gen,
        condenser=QuestionCondenser(gw, use_llm=True, db_path=db),
    )
    return pipe, analyzer, retriever, gen


def test_pipeline_no_history_and_follow_up_end_to_end(tmp_path: Path) -> None:
    """First turn leaves follow_up False; follow-up condenses, counts calls, hides history."""
    pipe, analyzer, retriever, gen = _make_followup_e2e_harness(tmp_path)
    first = pipe.run(AskRequest(question="Quelle est la regle zorbax ?"))
    assert first.follow_up is False and first.standalone_question is None
    assert first.question == "Quelle est la regle zorbax ?" and first.stages[0].llm_calls == 0

    prev = _sample_turn(
        "SECRET_PREV_QUESTION", short_answer="SECRET_PREV_SHORT_ANSWER", as_of_date="2022-05-01"
    )
    follow = pipe.run(AskRequest(question="Et pour beta ?", history=[prev]))
    expected_q = "Quelle est la regle zorbax pour beta ?"
    assert follow.follow_up is True and follow.question == "Et pour beta ?"
    assert follow.standalone_question == expected_q and follow.as_of_date == "2022-05-01"
    assert analyzer.questions[-1] == expected_q
    assert retriever.calls[-1] == (expected_q, "2022-05-01")
    q0 = follow.stages[0]
    assert q0.summary == "lang=fr follow_up=True method=llm"
    assert q0.data["as_of_inherited"] is True and q0.data["history_turns_used"] == 1
    assert q0.data["standalone"] == expected_q
    assert q0.llm_calls == 1 and follow.llm_calls == 1
    assert gen.received_questions[-1] == expected_q
    assert all("SECRET_PREV_SHORT_ANSWER" not in q for q in gen.received_questions)
    assert all("SECRET_PREV_QUESTION" not in q for q in gen.received_questions)


def test_pipeline_as_of_not_inherited_when_date_named_and_clarification_merged(
    tmp_path: Path,
) -> None:
    """Naming a date suppresses as_of inheritance; clarification reply merges into Q1."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db)
    analyzer = _RecordingAnalyzer(
        gw, Analysis(question_language="fr", in_scope=True, difficulty="direct")
    )
    retriever = _RecordingRetriever([])
    pipe = _wire_pipeline(
        db,
        gateway=gw,
        analyzer=analyzer,
        retriever=retriever,
        condenser=QuestionCondenser(gw, use_llm=False, db_path=db),
    )
    dated_turn = _sample_turn("Regle zorbax ?", as_of_date="2020-01-01")
    ans_date = pipe.run(AskRequest(question="Et en 2023 ?", history=[dated_turn]))
    assert ans_date.stages[0].data["as_of_inherited"] is False
    assert ans_date.as_of_date is None

    clar_turn = _sample_turn(
        "Regle zorbax cas pratique ?",
        status="needs_clarification",
        clarification="Quel groupe ?",
    )
    ans_clar = pipe.run(AskRequest(question="groupe alpha", history=[clar_turn]))
    assert ans_clar.follow_up is True
    assert ans_clar.standalone_question == "Regle zorbax cas pratique ? groupe alpha"
    assert analyzer.questions[-1] == "Regle zorbax cas pratique ? groupe alpha"


def test_pipeline_out_of_scope_refusal_and_scope_conflict_signal(tmp_path: Path) -> None:
    """History never rescues out_of_scope; bm25+dense top hit sets scope_conflict=True."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db)
    an = Analysis(
        question_language="en",
        search_query_fr="integrite morale zorbax",
        in_scope=False,
        difficulty="out_of_scope",
    )
    hit = RetrievedArticle(
        version_id=1,
        ref="fake-law-88#12",
        language="fr",
        rank=1,
        score=0.95,
        found_by=["bm25", "dense"],
    )
    pipe = _wire_pipeline(
        db,
        gateway=gw,
        analyzer=_RecordingAnalyzer(gw, an),
        retriever=_RecordingRetriever([hit]),
        condenser=QuestionCondenser(gw, use_llm=False, db_path=db),
    )
    prev = _sample_turn("What are fundamental rights?", language="en")
    ans = pipe.run(AskRequest(question="What about moral integrity?", history=[prev]))
    assert ans.status == "refused" and ans.refusal_reason == "out_of_scope"
    assert [c.ref for c in ans.closest_articles] == ["fake-law-88#12"]
    q3 = next(s for s in ans.stages if s.stage == "Q3")
    q8 = next(s for s in ans.stages if s.stage == "Q8")
    assert q3.data.get("scope_conflict") is True and q8.data.get("scope_conflict") is True


def test_pipeline_short_q1_fallback_language(tmp_path: Path) -> None:
    """Q1 failure on a <4-word follow-up inherits history[-1].language."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db)
    pipe = _wire_pipeline(
        db,
        gateway=gw,
        analyzer=_RecordingAnalyzer(gw, QuotaExhausted("quota")),
        retriever=_RecordingRetriever([]),
        condenser=QuestionCondenser(gw, use_llm=False, db_path=db),
    )
    prev = _sample_turn("Fake alpha rule?", language="en")
    assert pipe.run(AskRequest(question="And beta?", history=[prev])).language == "en"


def test_pipeline_arabic_followup_end_to_end(tmp_path: Path) -> None:
    """Arabic follow-up condenses and preserves Arabic reply language."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db)
    an = Analysis(
        question_language="ar",
        search_query_fr="regle zorbax beta",
        in_scope=True,
        difficulty="direct",
    )
    pipe = _wire_pipeline(
        db,
        gateway=gw,
        analyzer=_RecordingAnalyzer(gw, an),
        retriever=_RecordingRetriever([]),
        condenser=QuestionCondenser(gw, use_llm=False, db_path=db),
    )
    prev = _sample_turn("ما هي قاعدة زورباكس؟", language="ar")
    ans = pipe.run(AskRequest(question="وماذا عن بيتا؟", history=[prev]))
    assert ans.follow_up is True and ans.language == "ar"


def test_cli_history_file_prints_follow_up_and_method(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """CLI --history-file parses Turns and prints standalone_question, follow_up, method."""
    db = _make_fake_db(tmp_path)
    hist_file = tmp_path / "hist.json"
    hist_file.write_text(
        json.dumps([_sample_turn("Quelle regle zorbax ?").model_dump()]), encoding="utf-8"
    )
    monkeypatch.setenv("DB_PATH", str(db))
    monkeypatch.setenv("LLM_MODE", "fake")
    get_settings.cache_clear()
    try:
        rc = pipeline_main(
            ["Et pour beta ?", "--retriever", "bm25", "--history-file", str(hist_file)]
        )
        assert rc == 0
        out = capsys.readouterr().out
        assert "follow_up=True" in out
        assert "method=deterministic" in out
        assert "standalone_question=Quelle regle zorbax ? Et pour beta ?" in out
    finally:
        get_settings.cache_clear()


def test_api_ask_history_validation_422_and_trim(tmp_path: Path) -> None:
    """POST /api/ask rejects 7 history turns and invalid conversation_id with 422."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db)
    an = Analysis(question_language="fr", in_scope=True, difficulty="direct")
    pipe = _wire_pipeline(
        db,
        gateway=gw,
        analyzer=_RecordingAnalyzer(gw, an),
        retriever=Bm25Retriever(db),
        condenser=QuestionCondenser(gw, use_llm=False, db_path=db),
    )
    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: pipe
    try:
        tc = TestClient(app)
        turns_7 = [_sample_turn(f"Q{i}?").model_dump() for i in range(7)]
        r7 = tc.post("/api/ask", json={"question": "Et beta?", "history": turns_7})
        r_bad = tc.post("/api/ask", json={"question": "Valid?", "conversation_id": "bad id!"})
        assert r7.status_code == 422 and r_bad.status_code == 422
        assert len(AskRequest(question="Et?", history=turns_7[:5]).history) == 3
    finally:
        app.dependency_overrides.clear()


def test_api_ask_history_pii_and_public_q0_trace(tmp_path: Path) -> None:
    """POST /api/ask scans history questions for PII and exposes public Q0 follow-up keys."""
    db = _make_fake_db(tmp_path)
    gw = LLMGateway(backend=FakeBackend(), db_path=db)
    an = Analysis(question_language="fr", in_scope=True, difficulty="direct")
    pipe = _wire_pipeline(
        db,
        gateway=gw,
        analyzer=_RecordingAnalyzer(gw, an),
        retriever=Bm25Retriever(db),
        condenser=QuestionCondenser(gw, use_llm=False, db_path=db),
    )
    app = create_app()
    app.dependency_overrides[get_pipeline] = lambda: pipe
    try:
        tc = TestClient(app)
        turns = [_sample_turn(f"Q{i}?").model_dump() for i in range(5)]
        turns[-1]["question"] = "Contact me at fake.user@example.dz about zorbax?"
        resp = tc.post(
            "/api/ask",
            json={
                "question": "Et pour beta ?",
                "history": turns,
                "conversation_id": "conv_abc-123",
                "debug": False,
            },
        )
        assert resp.status_code == 200
        assert resp.headers["X-Personal-Data-Warning"] == "true"
        assert "email" in resp.headers["X-Personal-Data-Categories"]
        q0_data = resp.json()["stages"][0]["data"]
        assert q0_data["follow_up"] is True and q0_data["method"] == "deterministic"
        assert "standalone" in q0_data and "history_turns_used" not in q0_data
    finally:
        app.dependency_overrides.clear()
