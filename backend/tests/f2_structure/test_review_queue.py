"""Unit tests for SQLite-backed human review queue (Feature F2.6)."""

import sqlite3
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import ReviewDecision
from app.f2_structure.review_queue import ReviewQueue


@pytest.fixture
def queue_db(tmp_path: Path) -> Path:
    """Create a migrated SQLite database seeded with one item per review kind."""
    path = tmp_path / "review.sqlite"
    db_init(path)
    conn = connect(path)
    try:
        conn.executescript(
            """
            INSERT INTO source (id, name) VALUES (1, 'FAKE_SRC');
            INSERT INTO source_document
                (id, source_id, kind, title, sha256, extraction_method)
            VALUES (10, 1, 'jo_issue', 'JO 1', 'sha10', 'text_layer'),
                   (11, 1, 'jo_issue', 'JO 2', 'sha11', 'text_layer');
            INSERT INTO legal_text
                (id, ref_key, source_document_id, kind, norm_rank, page_start, page_end)
            VALUES (1, 'law-1', 10, 'loi', 2, 3, 8),
                   (2, 'law-2', 11, 'loi', 2, 9, 12);
            INSERT INTO article (id, legal_text_id, number, base_number, order_idx)
            VALUES (1, 1, '5', 5, 1);
            INSERT INTO article_version
                (id, article_id, content, content_hash, page_start)
            VALUES (1, 1, 'Article content', 'hash1', 3);
            INSERT INTO text_relation
                (id, from_text_id, to_text_id, relation_type, evidence_snippet)
            VALUES (1, 1, 2, 'modifies', 'sample evidence');
            INSERT INTO rule_card
                (id, article_version_id, name, conditions_json, conclusion_json)
            VALUES (1, 1, 'Eligibility', '{"a":1}', '{"b":2}');
            INSERT INTO concept (id, label_fr, label_ar) VALUES (1, 'Travail', 'عمل');
            INSERT INTO article_concept (article_id, concept_id, source)
            VALUES (1, 1, 'manual');
            """
        )
        conn.commit()
    finally:
        conn.close()
    return path


def test_list_items_returns_open_items(queue_db: Path) -> None:
    """List open items across relation, rule_card, and concept_tag."""
    items = ReviewQueue(queue_db).list_items()
    assert len(items) == 3
    assert {item.kind for item in items} == {"relation", "rule_card", "concept_tag"}
    assert all(item.status == "open" for item in items)


def test_list_items_filters_and_boundary_is_empty(queue_db: Path) -> None:
    """Verify kind/status filters including status='all' and empty boundary queue."""
    queue = ReviewQueue(queue_db)
    assert len(queue.list_items(kind="relation")) == 1
    assert len(queue.list_items(status="all")) == 3
    assert queue.list_items(kind="boundary") == []
    assert queue.list_items(status="accepted") == []


def test_decide_accept_updates_relation_and_is_auditable(queue_db: Path) -> None:
    """Accepting a relation updates text_relation, review_decision, and progress."""
    queue = ReviewQueue(queue_db)
    item = queue.decide("relation", 1, ReviewDecision(decision="accept", reviewer="tester"))
    assert item.status == "accepted"
    progress = queue.progress()
    assert progress["relation"]["accepted"] == 1
    assert progress["relation"]["open"] == 0
    assert progress["relation"]["total"] == 1
    conn = sqlite3.connect(queue_db)
    try:
        assert conn.execute(
            "SELECT status, validated_by FROM text_relation WHERE id=1"
        ).fetchone() == ("validated", "tester")
        assert conn.execute(
            "SELECT decision, reviewer FROM review_decision WHERE kind='relation' AND item_id=1"
        ).fetchone() == ("accept", "tester")
    finally:
        conn.close()


def test_decide_reject_and_edit(queue_db: Path) -> None:
    """Rejecting and editing propagate cleanly to source tables and notes."""
    queue = ReviewQueue(queue_db)
    rejected = queue.decide("relation", 1, ReviewDecision(decision="reject", reviewer="reviewer"))
    assert rejected.status == "rejected"

    edited = queue.decide(
        "rule_card",
        1,
        ReviewDecision(decision="edit", reviewer="reviewer", edited_text="Corrected wording"),
    )
    assert edited.status == "edited"
    conn = sqlite3.connect(queue_db)
    try:
        notes = conn.execute("SELECT notes FROM rule_card WHERE id=1").fetchone()[0]
        assert "Corrected wording" in notes
    finally:
        conn.close()


def test_decide_missing_item_and_invalid_edit(queue_db: Path) -> None:
    """Missing items raise LookupError and edit without edited_text raises ValueError."""
    queue = ReviewQueue(queue_db)
    with pytest.raises(LookupError):
        queue.decide("relation", 999, ReviewDecision(decision="accept", reviewer="tester"))
    with pytest.raises(ValueError, match="edited_text"):
        queue.decide("relation", 1, ReviewDecision(decision="edit", reviewer="tester"))


def test_progress_includes_per_kind_and_empty_boundary(queue_db: Path) -> None:
    """Progress returns per-kind status counts matching ReviewItemsResponse schema."""
    progress = ReviewQueue(queue_db).progress()
    assert progress["relation"] == {
        "open": 1,
        "accepted": 0,
        "rejected": 0,
        "edited": 0,
        "total": 1,
    }
    assert progress["rule_card"] == {
        "open": 1,
        "accepted": 0,
        "rejected": 0,
        "edited": 0,
        "total": 1,
    }
    assert progress["concept_tag"] == {
        "open": 1,
        "accepted": 0,
        "rejected": 0,
        "edited": 0,
        "total": 1,
    }
    assert progress["boundary"] == {
        "open": 0,
        "accepted": 0,
        "rejected": 0,
        "edited": 0,
        "total": 0,
    }
