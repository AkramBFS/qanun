"""Console demo for Feature F5.1: query analysis and follow-up condensation (FAKE data)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from app.common.db import connect
from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.migrate import db_init
from app.common.models import Answer, AskRequest, Turn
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
from app.f5_reasoning.condenser import QuestionCondenser
from app.f5_reasoning.confidence import ConfidenceScorer
from app.f5_reasoning.generator import AnswerGenerator
from app.f5_reasoning.pipeline import AnswerPipeline, PipelineDeps
from app.f5_reasoning.query_analyzer import QueryAnalyzer
from app.f5_reasoning.rule_engine import RuleEngine
from app.f5_reasoning.verifier import CitationVerifier


def _build_fake_db(db_path: Path) -> None:
    """Create a minimal FAKE SQLite corpus for offline F5.1 follow-up demonstration."""
    db_init(db_path)
    conn = connect(db_path)
    try:
        tid = insert_legal_text(conn, ref_key="fake-law-99", kind="loi", norm_rank=2)
        aid = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=None,
            number="7",
            base_number=7,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=aid,
            content="Article 7 fake-law-99: regle zorbax et regle beta pour temps partiel.",
            paragraphs=["Article 7 fake-law-99: regle zorbax et regle beta pour temps partiel."],
            valid_from="2020-01-01",
        )
        rebuild_fts(conn)
        conn.commit()
    finally:
        conn.close()


def _print_case(label: str, answer: Answer) -> None:
    """Print standalone question, condensation method, and pipe-delimited stage table."""
    q0 = next((tr for tr in answer.stages if tr.stage == "Q0"), None)
    method = (q0.data.get("method") if q0 else None) or "none"
    print(f"=== {label} ===")
    print(
        f"raw={answer.question} | follow_up={answer.follow_up} | "
        f"method={method} | standalone={answer.standalone_question or answer.question}"
    )
    print("stage | name | status | ms | llm | summary")
    for tr in answer.stages:
        print(
            f"{tr.stage} | {tr.name} | {tr.status} | "
            f"{tr.duration_ms} | {tr.llm_calls} | {tr.summary}"
        )


def _demo_scripted_responses() -> dict[str, str | list[str]]:
    """Return offline scripted JSON replies for the F5.1 condensation demo."""
    condense_replies = [
        json.dumps(
            {
                "standalone_question": "Quelle est la regle zorbax pour le temps partiel ?",
                "is_follow_up": True,
                "reason": "FR follow-up on zorbax",
            }
        ),
        json.dumps(
            {
                "standalone_question": "What is the zorbax rule for part-time beta?",
                "is_follow_up": True,
                "reason": "EN follow-up on zorbax",
            }
        ),
        json.dumps(
            {
                "standalone_question": "Quelle est la regle zorbax avec 3 cycles beta ?",
                "is_follow_up": True,
                "reason": "Clarification reply merged",
            }
        ),
    ]
    analysis_reply = json.dumps(
        {
            "question_language": "fr",
            "search_query_fr": "regle zorbax beta temps partiel",
            "in_scope": True,
            "difficulty": "direct",
        }
    )
    gen_reply = json.dumps(
        {
            "short_answer": "La regle zorbax s'applique au temps partiel.",
            "explanation": "La regle zorbax s'applique au temps partiel.",
            "claims": [
                {
                    "sentence": "La regle zorbax s'applique au temps partiel.",
                    "ref": "fake-law-99#7",
                    "quote": "regle zorbax et regle beta pour temps partiel",
                }
            ],
        }
    )
    return {
        "condense_question": condense_replies,
        "query_analysis": analysis_reply,
        "answer_generation": gen_reply,
    }


def _build_demo_pipeline(db_path: Path) -> AnswerPipeline:
    """Assemble an offline FAKE pipeline with scripted LLM condensation and Q1 analysis."""
    gw = LLMGateway(backend=FakeBackend(_demo_scripted_responses()), db_path=db_path)
    deps = PipelineDeps(
        db_path=db_path,
        gateway=gw,
        retriever=Bm25Retriever(db_path),
        version_manager=VersionManager(db_path),
        ontology=OntologyService(db_path),
        graph=GraphService(db_path),
        analyzer=QueryAnalyzer(gw),
        generator=AnswerGenerator(gw),
        verifier=CitationVerifier(db_path),
        composer=AnswerComposer(),
        scorer=ConfidenceScorer(),
        rule_engine=RuleEngine(),
        condenser=QuestionCondenser(gw, use_llm=True, db_path=db_path),
    )
    return AnswerPipeline(deps)


def main() -> int:
    """Demonstrate first turn, FR/EN follow-ups, and clarification reply condensation."""
    with tempfile.TemporaryDirectory() as folder:
        db_path = Path(folder) / "fake_f5_1.sqlite"
        _build_fake_db(db_path)
        pipe = _build_demo_pipeline(db_path)

        a1 = pipe.run(AskRequest(question="Quelle est la regle zorbax ?"))
        _print_case("1. First question", a1)

        t1 = Turn(
            question=a1.question,
            language="fr",
            answer_status=a1.status,
            short_answer=a1.short_answer,
            cited_refs=[c.ref for c in a1.cited_articles],
        )
        a2 = pipe.run(AskRequest(question="Et pour le temps partiel ?", history=[t1]))
        _print_case("2a. FR follow-up", a2)

        a3 = pipe.run(AskRequest(question="What about part-time beta?", history=[t1]))
        _print_case("2b. EN follow-up", a3)

        clar_turn = Turn(
            question="Quelle est la regle zorbax dans mon cas ?",
            language="fr",
            answer_status="needs_clarification",
            clarification_question="Combien de cycles beta avez-vous ?",
        )
        a4 = pipe.run(AskRequest(question="3 cycles beta", history=[clar_turn]))
        _print_case("3. Clarification reply", a4)

    print("F5.1 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
