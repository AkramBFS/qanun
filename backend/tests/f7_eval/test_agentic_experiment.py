"""Unit tests for Feature F7.2 stretch simple chain vs. bounded agentic loop experiment."""

from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import EvalQuestion
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_concept_synonym,
    insert_legal_text,
    rebuild_fts,
    upsert_concept,
)
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f7_eval.agentic_experiment import (
    render_chain_vs_agentic_markdown,
    run_chain_vs_agentic,
)


def test_chain_vs_agentic_runs_and_triggers_ontology_refinement(tmp_path: Path) -> None:
    """Bounded agentic loop triggers ontology expansion on weak BM25 hits and finds article."""
    db_path = tmp_path / "agentic.sqlite"
    db_init(db_path)
    with connect(db_path) as conn:
        tid = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
        a1 = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=None,
            number="41",
            base_number=41,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=a1,
            content="Le conge annuel remunere est fixe a trente jours.",
            paragraphs=["Le conge annuel remunere est fixe a trente jours."],
            valid_from="1990-04-25",
            valid_to=None,
        )
        c1 = upsert_concept(conn, concept_id=1, parent_id=None, label_fr="conge annuel")
        insert_concept_synonym(conn, concept_id=c1, term="vacances")
        rebuild_fts(conn)
        conn.commit()

    questions = [
        EvalQuestion(
            external_id="Q901",
            question="Regles des vacances ?",
            language="fr",
            level="direct",
            expected_article_refs=["fake-law#41"],
            should_refuse=False,
            split="dev",
        ),
        EvalQuestion(
            external_id="Q902",
            question="Question hors sujet",
            language="fr",
            level="out_of_scope",
            expected_article_refs=[],
            should_refuse=True,
            split="dev",
        ),
    ]
    report = run_chain_vs_agentic(
        db_path, questions, retriever=Bm25Retriever(db_path), score_threshold=10.0
    )
    assert report.chain.evaluated == 1
    assert report.chain.hit_at_1 == 0.0
    assert report.agentic.hit_at_1 == 1.0
    assert "ontology_expand" in report.deltas[0].actions

    md = render_chain_vs_agentic_markdown([report])
    assert "Simple Chain vs. Bounded Agentic Loop" in md
    assert "Q901" in md
