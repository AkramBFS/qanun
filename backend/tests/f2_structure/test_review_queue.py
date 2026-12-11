"""Unit tests for SQLite-backed human review queue across all 4 ReviewKinds (F2.6)."""

import sqlite3
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import ReviewDecision
from app.common.repository import insert_boundary_review
from app.f2_structure import review_queue as rq_mod
from app.f2_structure.review_queue import ReviewQueue
from app.f3_versions.version_manager import VersionManager


@pytest.fixture
def queue_db(tmp_path: Path) -> Path:
    """Create a migrated SQLite database seeded with one item for each of the 4 ReviewKinds."""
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
                (id, article_id, content, content_hash, valid_from, version_kind, page_start)
            VALUES (1, 1, 'Initial text.', 'hash1', '1990-04-25', 'original', 3);
            INSERT INTO text_relation
                (id, from_text_id, to_text_id, to_article_id, relation_type,
                 effective_date, evidence_snippet)
            VALUES (1, 2, 1, 1, 'abrogates', '1997-03-12', "L'article 5 est abrogé.");
            INSERT INTO rule_card
                (id, article_version_id, name, conditions_json, conclusion_json)
            VALUES (1, 1, 'Eligibility', '{"a":1}', '{"b":2}');
            INSERT INTO concept (id, label_fr, label_ar) VALUES (1, 'Travail', 'عمل');
            INSERT INTO article_concept (article_id, concept_id, source)
            VALUES (1, 1, 'manual');
            """
        )
        insert_boundary_review(
            conn,
            source_document_id=10,
            legal_text_id=1,
            page_start=3,
            page_end=4,
            summary="Ambiguous heading boundary pp. 3-4",
            evidence_snippet="Décret ... (truncated)",
        )
        conn.commit()
    finally:
        conn.close()
    return path


def test_list_items_returns_all_four_kinds(queue_db: Path) -> None:
    """List open items across relation, rule_card, concept_tag, and boundary."""
    items = ReviewQueue(queue_db).list_items()
    assert len(items) == 4
    assert [item.kind for item in items] == ["relation", "rule_card", "concept_tag", "boundary"]
    assert all(item.status == "open" for item in items)


def test_list_items_filters_and_status_all(queue_db: Path) -> None:
    """Verify kind/status filters including status='all' and boundary kind."""
    queue = ReviewQueue(queue_db)
    assert len(queue.list_items(kind="relation")) == 1
    assert len(queue.list_items(kind="boundary")) == 1
    assert len(queue.list_items(status="all")) == 4
    assert queue.list_items(status="accepted") == []


def test_decide_accept_relation_triggers_s8_to_s6_timeline(queue_db: Path) -> None:
    """Accepting a validated abrogating relation updates DB, audit log, and applies timeline."""
    queue = ReviewQueue(queue_db)
    item = queue.decide("relation", 1, ReviewDecision(decision="accept", reviewer="tester"))
    assert item.status == "accepted"

    # Verify S8 -> S6 timeline trigger closed version 1 and marked article 5 abrogated
    lookup_before = VersionManager(queue_db).as_of("law-1#5", on="1995-01-01")
    lookup_after = VersionManager(queue_db).as_of("law-1#5", on="2000-01-01")
    assert lookup_before.status == "in_force"
    assert lookup_after.status == "abrogated"

    progress = queue.progress()
    assert progress["relation"] == {
        "open": 0,
        "accepted": 1,
        "rejected": 0,
        "edited": 0,
        "total": 1,
    }


def test_decide_timeline_conflict_does_not_lose_review_decision(queue_db: Path) -> None:
    """If VersionManager.apply_relation raises TimelineConflict, review decision stays persisted."""
    conn = connect(queue_db)
    try:
        with conn:
            conn.execute(
                "INSERT INTO text_relation (id, from_text_id, to_text_id, relation_type, "
                "effective_date, evidence_snippet) VALUES (2, 2, 1, 'modifies', '1995-01-01', "
                "'Not parseable as full amendment wording');"
            )
    finally:
        conn.close()

    queue = ReviewQueue(queue_db)
    item = queue.decide("relation", 2, ReviewDecision(decision="accept", reviewer="tester"))
    assert item.status == "accepted"


def test_decide_reject_edit_and_boundary_and_concept_tag(queue_db: Path) -> None:
    """Reject and edit propagate across rule_card, concept_tag, and boundary_review."""
    queue = ReviewQueue(queue_db)
    edited_rule = queue.decide(
        "rule_card",
        1,
        ReviewDecision(decision="edit", reviewer="rev1", edited_text="Corrected wording"),
    )
    assert edited_rule.status == "edited"

    accepted_tag = queue.decide(
        "concept_tag", 1, ReviewDecision(decision="accept", reviewer="rev2")
    )
    assert accepted_tag.status == "accepted"

    edited_boundary = queue.decide(
        "boundary",
        1,
        ReviewDecision(decision="edit", reviewer="rev3", edited_text="Starts on page 4"),
    )
    assert edited_boundary.status == "edited"

    conn = sqlite3.connect(queue_db)
    try:
        assert (
            "Corrected wording"
            in conn.execute("SELECT notes FROM rule_card WHERE id=1").fetchone()[0]
        )
        assert conn.execute(
            "SELECT validated, validated_by FROM article_concept WHERE rowid=1"
        ).fetchone() == (1, "rev2")
        assert conn.execute(
            "SELECT status, edited_text, reviewed_by FROM boundary_review WHERE id=1"
        ).fetchone() == ("edited", "Starts on page 4", "rev3")
    finally:
        conn.close()


def test_decide_missing_item_and_validation_errors(queue_db: Path) -> None:
    """Missing items raise LookupError; empty edited_text or bad status raise ValueError."""
    queue = ReviewQueue(queue_db)
    with pytest.raises(LookupError):
        queue.decide("relation", 999, ReviewDecision(decision="accept", reviewer="tester"))
    with pytest.raises(ValueError, match="edited_text"):
        queue.decide("relation", 1, ReviewDecision(decision="edit", reviewer="tester"))
    with pytest.raises(ValueError, match="unknown review status"):
        queue.list_items(status="bogus")


def test_decide_retries_transient_sqlite_lock(
    queue_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """E24 lock contention retries briefly before succeeding."""
    real_apply = rq_mod.apply_review_decision
    attempts = {"n": 0}

    def flaky_apply(*args, **kwargs):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise sqlite3.OperationalError("database is locked")
        return real_apply(*args, **kwargs)

    monkeypatch.setattr(rq_mod, "apply_review_decision", flaky_apply)
    item = ReviewQueue(queue_db).decide(
        "boundary", 1, ReviewDecision(decision="accept", reviewer="akram")
    )
    assert item.status == "accepted"
    assert attempts["n"] == 2
