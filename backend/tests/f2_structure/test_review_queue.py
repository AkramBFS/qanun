import sqlite3

import pytest

from app.common.models import ReviewDecision
from app.f2_structure.review_queue import ReviewQueue


@pytest.fixture
def queue_db(tmp_path):
    path = tmp_path / "review.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript("""
    CREATE TABLE legal_text (
        id INTEGER PRIMARY KEY, ref_key TEXT NOT NULL,
        source_document_id INTEGER, page_start INTEGER, page_end INTEGER,
        notes TEXT
    );
    CREATE TABLE article (
        id INTEGER PRIMARY KEY, legal_text_id INTEGER NOT NULL,
        number TEXT NOT NULL
    );
    CREATE TABLE article_version (
        id INTEGER PRIMARY KEY, article_id INTEGER NOT NULL,
        page_start INTEGER, content TEXT
    );
    CREATE TABLE text_relation (
        id INTEGER PRIMARY KEY, from_text_id INTEGER NOT NULL,
        to_text_id INTEGER, to_article_id INTEGER,
        relation_type TEXT NOT NULL, evidence_snippet TEXT,
        status TEXT NOT NULL DEFAULT 'proposed',
        validated_by TEXT, validated_at TEXT
    );
    CREATE TABLE rule_card (
        id INTEGER PRIMARY KEY, article_version_id INTEGER NOT NULL,
        name TEXT, conditions_json TEXT, conclusion_json TEXT,
        validated INTEGER NOT NULL DEFAULT 0, validated_by TEXT, notes TEXT
    );
    CREATE TABLE concept (
        id INTEGER PRIMARY KEY, label_fr TEXT, label_ar TEXT
    );
    CREATE TABLE article_concept (
        article_id INTEGER NOT NULL, concept_id INTEGER NOT NULL,
        source TEXT, validated INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(article_id, concept_id)
    );
    """)
    migration = __import__("pathlib").Path("migrations/0003_review_queue.sql")
    conn.executescript(migration.read_text(encoding="utf-8"))
    conn.executescript("""
    INSERT INTO legal_text(id, ref_key, source_document_id, page_start, page_end)
        VALUES (1, 'LAW-1', 10, 3, 8), (2, 'LAW-2', 11, 9, 12);
    INSERT INTO article(id, legal_text_id, number) VALUES (1, 1, '5');
    INSERT INTO article_version(id, article_id, page_start, content)
        VALUES (1, 1, 3, 'Article content');
    INSERT INTO text_relation(id, from_text_id, to_text_id, relation_type, evidence_snippet)
        VALUES (1, 1, 2, 'modifies', 'sample evidence');
    INSERT INTO rule_card(id, article_version_id, name, conditions_json, conclusion_json)
        VALUES (1, 1, 'Eligibility', '{"a":1}', '{"b":2}');
    INSERT INTO concept(id, label_fr, label_ar) VALUES (1, 'Travail', 'عمل');
    INSERT INTO article_concept(article_id, concept_id, source)
        VALUES (1, 1, 'manual');
    """)
    conn.commit()
    conn.close()
    return path


def test_list_items_returns_open_items(queue_db):
    items = ReviewQueue(queue_db).list_items()
    assert len(items) == 3
    assert {item.kind for item in items} == {"relation", "rule_card", "concept_tag"}
    assert all(item.status == "open" for item in items)


def test_list_items_filters_and_boundary_is_empty(queue_db):
    queue = ReviewQueue(queue_db)
    assert len(queue.list_items(kind="relation")) == 1
    assert queue.list_items(kind="boundary") == []
    assert queue.list_items(status="accepted") == []


def test_decide_accept_updates_relation_and_is_auditable(queue_db):
    queue = ReviewQueue(queue_db)
    item = queue.decide(
        "relation", 1, ReviewDecision(decision="accept", reviewer="tester")
    )
    assert item.status == "accepted"
    progress = queue.progress()
    assert progress["accepted"] == 1
    assert progress["done"] == 1
    conn = sqlite3.connect(queue_db)
    assert conn.execute(
        "SELECT status, validated_by FROM text_relation WHERE id=1"
    ).fetchone() == ("validated", "tester")
    assert conn.execute(
        "SELECT decision, reviewer FROM review_decision WHERE kind='relation' AND item_id=1"
    ).fetchone() == ("accept", "tester")
    conn.close()


def test_decide_reject_and_edit(queue_db):
    queue = ReviewQueue(queue_db)
    rejected = queue.decide(
        "relation", 1, ReviewDecision(decision="reject", reviewer="reviewer")
    )
    assert rejected.status == "rejected"

    edited = queue.decide(
        "rule_card", 1,
        ReviewDecision(decision="edit", reviewer="reviewer", edited_text="Corrected wording"),
    )
    assert edited.status == "edited"
    conn = sqlite3.connect(queue_db)
    notes = conn.execute("SELECT notes FROM rule_card WHERE id=1").fetchone()[0]
    assert "Corrected wording" in notes
    conn.close()


def test_decide_missing_item_and_invalid_edit(queue_db):
    queue = ReviewQueue(queue_db)
    with pytest.raises(LookupError):
        queue.decide(
            "relation", 999, ReviewDecision(decision="accept", reviewer="tester")
        )
    with pytest.raises(ValueError, match="edited_text"):
        queue.decide(
            "relation", 1, ReviewDecision(decision="edit", reviewer="tester")
        )


def test_progress_includes_per_kind_and_empty_boundary(queue_db):
    progress = ReviewQueue(queue_db).progress()
    assert progress["total"] == 3
    assert progress["open"] == 3
    assert progress["done"] == 0
    assert progress["percent_done"] == 0.0
    assert progress["by_kind"]["boundary"]["total"] == 0
