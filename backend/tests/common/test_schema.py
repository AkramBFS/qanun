"""Tests for SQLite schema constraints, cascades, and FTS5 (Feature X2)."""

import sqlite3
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init


@pytest.fixture
def fresh_db(tmp_path: Path) -> sqlite3.Connection:
    """Fixture providing a fresh database with initial migration applied."""
    db_file = tmp_path / "schema_test.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    yield conn
    conn.close()


def test_insert_valid_row_in_every_table(fresh_db: sqlite3.Connection) -> None:
    """Verify inserting one valid row into every schema table with FAKE data."""
    # 1. source
    fresh_db.execute(
        "INSERT INTO source (id, name, base_url, licence, robots_allowed, notes) "
        "VALUES (1, 'FAKE_SOURCE', 'http://fake.org', 'Public', 1, 'Fake source');"
    )
    # 2. source_document
    fresh_db.execute(
        "INSERT INTO source_document (id, source_id, kind, title, jo_year, jo_number, "
        "language, url, local_path, sha256, extraction_method, page_count) "
        "VALUES (1, 1, 'consolidated_text', 'Fake Doc', 1990, '01', 'fr', "
        "'http://fake.org/doc.pdf', 'data/raw/fake.pdf', 'sha256fake1', 'text_layer', 10);"
    )
    # 3. legal_text
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, source_document_id, kind, number, "
        "date_signed, title, norm_rank, is_interpretation, is_consolidated, "
        "snapshot_not_before, is_stub, preamble, closing, raw_text, notes) "
        "VALUES (1, 'fake-law-90', 1, 'loi', '90-01', '1990-01-01', 'Fake Law', "
        "2, 0, 1, '1995-01-01', 0, 'Preamble', 'Closing', 'Raw', 'Notes');"
    )
    # 4. structural_unit
    fresh_db.execute(
        "INSERT INTO structural_unit (id, legal_text_id, parent_id, level, label, order_idx) "
        "VALUES (1, 1, NULL, 1, 'TITRE I - FAKE', 1);"
    )
    # 5. article
    fresh_db.execute(
        "INSERT INTO article (id, legal_text_id, unit_id, number, base_number, sub_number, "
        "suffix, order_idx, abrogated_on, abrogated_by_text_id) "
        "VALUES (1, 1, 1, '1', 1, NULL, NULL, 1, NULL, NULL);"
    )
    # 6. article_version
    fresh_db.execute(
        "INSERT INTO article_version (id, article_id, introduced_by_text_id, version_kind, "
        "content, paragraphs_json, valid_from, valid_to, content_hash, page_start, page_end) "
        "VALUES (1, 1, 1, 'original', 'Fake content of article 1', '[\"Fake\"]', "
        "'1990-01-01', NULL, 'hashfake1', 1, 1);"
    )
    # 7. text_relation (referencing legal_text 1 and article 1)
    fresh_db.execute(
        "INSERT INTO text_relation (id, from_text_id, to_text_id, to_article_id, "
        "relation_type, effective_date, evidence_snippet, status) "
        "VALUES (1, 1, 1, 1, 'modifies', '1991-01-01', 'Fake snippet', 'validated');"
    )
    # 8. concept
    fresh_db.execute(
        "INSERT INTO concept (id, parent_id, label_fr, label_ar) "
        "VALUES (1, NULL, 'Contrat de travail', 'عقد العمل');"
    )
    # 9. concept_synonym
    fresh_db.execute(
        "INSERT INTO concept_synonym (id, concept_id, term) "
        "VALUES (1, 1, 'Engagement professionnel');"
    )
    # 10. article_concept
    fresh_db.execute(
        "INSERT INTO article_concept (article_id, concept_id, source, validated) "
        "VALUES (1, 1, 'manual', 1);"
    )
    # 11. rule_card
    fresh_db.execute(
        "INSERT INTO rule_card (id, article_version_id, name, conditions_json, conclusion_json) "
        "VALUES (1, 1, 'rule_trial_period', '{\"cond\": 1}', '{\"concl\": 1}');"
    )
    # 12. article_embedding
    fresh_db.execute(
        "INSERT INTO article_embedding (article_version_id, model, dim, vector) "
        "VALUES (1, 'fake-model', 4, X'01020304');"
    )
    # 13. qa_test
    fresh_db.execute(
        "INSERT INTO qa_test (id, external_id, question, level, split, expected_answer, "
        "expected_article_refs_json, as_of_date, should_refuse) "
        "VALUES (1, 'QA-001', 'What is fake?', 'direct', 'dev', 'Fake answer', "
        "'[\"fake-law-90#1\"]', '1990-01-01', 0);"
    )
    # 14. qa_run
    fresh_db.execute(
        "INSERT INTO qa_run (id, config_json, split, llm_calls) VALUES (1, '{}', 'dev', 0);"
    )
    # 15. qa_result
    fresh_db.execute(
        "INSERT INTO qa_result (id, run_id, test_id, retrieved_refs_json, rank_of_expected, "
        "answer_json, citation_valid, refused, status, score) "
        "VALUES (1, 1, 1, '[\"fake-law-90#1\"]', 1, '{\"ans\": \"ok\"}', 1, 0, 'ok', 1.0);"
    )
    # 16. llm_cache
    fresh_db.execute(
        "INSERT INTO llm_cache (cache_key, model, prompt_hash, response, tokens_in, tokens_out) "
        "VALUES ('cachekey1', 'fake-model', 'prompthash1', 'response text', 10, 20);"
    )
    # 17. fts_article (explicit rowid)
    fresh_db.execute(
        "INSERT INTO fts_article (rowid, body, headings) "
        "VALUES (1, 'Fake content body', 'TITRE I - FAKE');"
    )
    fresh_db.commit()

    # Verify counts
    tables = [
        "source",
        "source_document",
        "legal_text",
        "structural_unit",
        "article",
        "article_version",
        "text_relation",
        "concept",
        "concept_synonym",
        "article_concept",
        "rule_card",
        "article_embedding",
        "qa_test",
        "qa_run",
        "qa_result",
        "llm_cache",
        "fts_article",
    ]
    for table in tables:
        count = fresh_db.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
        assert count == 1, f"Expected 1 row in table {table}, got {count}"


def test_constraint_date_signed_format(fresh_db: sqlite3.Connection) -> None:
    """Verify non-ISO date_signed like '1990-4-21' is rejected."""
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO legal_text (id, ref_key, kind, date_signed, norm_rank) "
            "VALUES (1, 'law-invalid-date', 'loi', '1990-4-21', 2);"
        )


def test_constraint_norm_rank_range(fresh_db: sqlite3.Connection) -> None:
    """Verify norm_rank outside 1..5 (0 and 6) is rejected."""
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO legal_text (id, ref_key, kind, norm_rank) "
            "VALUES (1, 'law-rank-0', 'loi', 0);"
        )
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO legal_text (id, ref_key, kind, norm_rank) "
            "VALUES (2, 'law-rank-6', 'loi', 6);"
        )


def test_constraint_legal_text_kind(fresh_db: sqlite3.Connection) -> None:
    """Verify invalid legal_text kind 'bogus' is rejected."""
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO legal_text (id, ref_key, kind, norm_rank) "
            "VALUES (1, 'law-bogus', 'bogus', 2);"
        )


def test_constraint_article_sub_number_and_suffix(fresh_db: sqlite3.Connection) -> None:
    """Verify article with sub_number and suffix both set is rejected."""
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, kind, norm_rank) "
        "VALUES (1, 'law-art-test', 'loi', 2);"
    )
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO article (id, legal_text_id, number, base_number, "
            "sub_number, suffix, order_idx) "
            "VALUES (1, 1, '73-1 bis', 73, 1, 'bis', 1);"
        )


def test_constraint_duplicate_article_number(fresh_db: sqlite3.Connection) -> None:
    """Verify duplicate (legal_text_id, number) is rejected."""
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, kind, norm_rank) VALUES (1, 'law-dup-art', 'loi', 2);"
    )
    fresh_db.execute(
        "INSERT INTO article (id, legal_text_id, number, base_number, order_idx) "
        "VALUES (1, 1, '1', 1, 1);"
    )
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO article (id, legal_text_id, number, base_number, order_idx) "
            "VALUES (2, 1, '1', 1, 2);"
        )


def test_constraint_duplicate_ref_key(fresh_db: sqlite3.Connection) -> None:
    """Verify duplicate legal_text ref_key is rejected."""
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, kind, norm_rank) VALUES (1, 'dup-law', 'loi', 2);"
    )
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO legal_text (id, ref_key, kind, norm_rank) VALUES (2, 'dup-law', 'loi', 2);"
        )


def test_constraint_ref_key_format(fresh_db: sqlite3.Connection) -> None:
    """Verify invalid ref_key 'Loi_90' (uppercase and underscore) is rejected."""
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO legal_text (id, ref_key, kind, norm_rank) VALUES (1, 'Loi_90', 'loi', 2);"
        )


def test_constraint_text_relation_target(fresh_db: sqlite3.Connection) -> None:
    """Verify proposed relation without target fails, while E07 unresolved relation succeeds."""
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, kind, norm_rank) VALUES (1, 'from-law', 'loi', 2);"
    )
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO text_relation (id, from_text_id, relation_type) VALUES (1, 1, 'modifies');"
        )
    fresh_db.execute(
        "INSERT INTO text_relation (id, from_text_id, relation_type, status, evidence_snippet) "
        "VALUES (2, 1, 'modifies', 'unresolved', 'Unresolved amending citation');"
    )
    assert (
        fresh_db.execute("SELECT status FROM text_relation WHERE id = 2;").fetchone()["status"]
        == "unresolved"
    )


def test_migration_0004_columns_and_boundary_review(fresh_db: sqlite3.Connection) -> None:
    """Verify migration 0004 adds publication_date, language, parallel_of_id, jo_number."""
    fresh_db.execute("INSERT INTO source (id, name) VALUES (1, 'JORADP');")
    fresh_db.execute(
        "INSERT INTO source_document (id, source_id, kind, sha256, extraction_method, "
        "publication_date) VALUES (1, 1, 'jo_issue', 'sha_pub', 'text_layer', '1990-04-25');"
    )
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, source_document_id, kind, norm_rank, "
        "language, jo_number) VALUES (1, 'loi-fr', 1, 'loi', 2, 'fr', '17');"
    )
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, source_document_id, kind, norm_rank, "
        "language, parallel_of_id, jo_number) VALUES (2, 'loi-ar', 1, 'loi', 2, 'ar', 1, '17');"
    )
    fresh_db.execute(
        "INSERT INTO boundary_review (source_document_id, legal_text_id, page_start, page_end, "
        "summary, evidence_snippet) VALUES (1, 1, 2, 3, 'Split check', 'Heading ambiguous');"
    )
    fresh_db.execute(
        "INSERT INTO review_decision (kind, item_id, decision, reviewer) "
        "VALUES ('boundary', 1, 'accept', 'akram');"
    )
    fresh_db.commit()
    assert fresh_db.execute("SELECT COUNT(*) FROM boundary_review;").fetchone()[0] == 1


def test_constraint_article_version_dates(fresh_db: sqlite3.Connection) -> None:
    """Verify article_version with valid_to < valid_from is rejected."""
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, kind, norm_rank) VALUES (1, 'v-law', 'loi', 2);"
    )
    fresh_db.execute(
        "INSERT INTO article (id, legal_text_id, number, base_number, order_idx) "
        "VALUES (1, 1, '1', 1, 1);"
    )
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO article_version (id, article_id, content, valid_from, "
            "valid_to, content_hash) "
            "VALUES (1, 1, 'Content', '1995-01-01', '1990-01-01', 'hash1');"
        )


def test_constraint_qa_test_level(fresh_db: sqlite3.Connection) -> None:
    """Verify qa_test with level 'bogus' is rejected."""
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO qa_test (id, external_id, question, level) "
            "VALUES (1, 'Q-1', 'Question?', 'bogus');"
        )


def test_constraint_foreign_key_article_text(fresh_db: sqlite3.Connection) -> None:
    """Verify article with non-existent legal_text_id fails foreign key constraint."""
    with pytest.raises(sqlite3.IntegrityError):
        fresh_db.execute(
            "INSERT INTO article (id, legal_text_id, number, base_number, order_idx) "
            "VALUES (1, 9999, '1', 1, 1);"
        )


def test_cascade_delete_legal_text(fresh_db: sqlite3.Connection) -> None:
    """Verify deleting legal_text cascades to structural_units, articles, versions, relations."""
    fresh_db.execute(
        "INSERT INTO legal_text (id, ref_key, kind, norm_rank) VALUES (1, 'cascade-law', 'loi', 2);"
    )
    fresh_db.execute(
        "INSERT INTO structural_unit (id, legal_text_id, level, label, order_idx) "
        "VALUES (1, 1, 1, 'T1', 1);"
    )
    fresh_db.execute(
        "INSERT INTO article (id, legal_text_id, unit_id, number, base_number, order_idx) "
        "VALUES (1, 1, 1, '1', 1, 1);"
    )
    fresh_db.execute(
        "INSERT INTO article_version (id, article_id, content, content_hash) "
        "VALUES (1, 1, 'Text', 'hash1');"
    )
    fresh_db.execute(
        "INSERT INTO text_relation (id, from_text_id, to_article_id, relation_type) "
        "VALUES (1, 1, 1, 'cites');"
    )
    fresh_db.commit()

    # Delete legal_text
    fresh_db.execute("DELETE FROM legal_text WHERE id = 1;")
    fresh_db.commit()

    assert fresh_db.execute("SELECT COUNT(*) FROM structural_unit;").fetchone()[0] == 0
    assert fresh_db.execute("SELECT COUNT(*) FROM article;").fetchone()[0] == 0
    assert fresh_db.execute("SELECT COUNT(*) FROM article_version;").fetchone()[0] == 0
    assert fresh_db.execute("SELECT COUNT(*) FROM text_relation;").fetchone()[0] == 0


def test_fts_accents_and_search(fresh_db: sqlite3.Connection) -> None:
    """Verify FTS5 matches with accents stripped and rejects non-matching terms."""
    fresh_db.execute(
        "INSERT INTO fts_article (rowid, body, headings) "
        "VALUES (1, 'La période d’essai est fixée', 'TITRE I');"
    )
    fresh_db.commit()

    # 'periode' matches 'période'
    res_match = fresh_db.execute(
        "SELECT rowid FROM fts_article WHERE fts_article MATCH 'periode';"
    ).fetchall()
    assert len(res_match) == 1
    assert res_match[0]["rowid"] == 1

    # 'employeur' does not match
    res_nomatch = fresh_db.execute(
        "SELECT rowid FROM fts_article WHERE fts_article MATCH 'employeur';"
    ).fetchall()
    assert len(res_nomatch) == 0
