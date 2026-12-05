
"""Tests for database migration engine (Feature X2)."""

import shutil
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import (
    MigrationChecksumError,
    MigrationError,
    apply_migrations,
    current_version,
    db_init,
    default_migrations_dir,
    list_migrations,
)

EXPECTED_SCHEMA_TABLES = {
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
    "llm_call_log",
    "review_decision",
    "fts_article",
    "schema_migrations",
}


def test_fresh_db_init_and_idempotency(tmp_path: Path) -> None:
    """Verify fresh db_init applies all migrations and a second call applies nothing."""
    db_file = tmp_path / "test.sqlite"
    applied_first = db_init(db_file)

    assert applied_first == [
        "0001_initial.sql",
        "0002_llm_call_log.sql",
        "0003_review_queue.sql",
    ]

    applied_second = db_init(db_file)
    assert applied_second == []

    conn = connect(db_file)
    try:
        assert current_version(conn) == "0003"
    finally:
        conn.close()


def test_schema_table_set(tmp_path: Path) -> None:
    """Verify table set created matches expected list plus schema_migrations."""
    db_file = tmp_path / "tables.sqlite"
    db_init(db_file)

    conn = connect(db_file)
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table';"
        ).fetchall()

        all_tables = {row["name"] for row in rows}

        # Ignore FTS5 shadow tables (fts_article_*)
        user_tables = {
            table for table in all_tables
            if not table.startswith("fts_article_")
        }

        assert user_tables == EXPECTED_SCHEMA_TABLES
    finally:
        conn.close()


def test_migration_checksum_mismatch(tmp_path: Path) -> None:
    """Verify modifying an applied migration raises MigrationChecksumError."""
    mig_dir = tmp_path / "migrations"
    shutil.copytree(default_migrations_dir(), mig_dir)

    db_file = tmp_path / "checksum.sqlite"
    db_init(db_file, migrations_dir=mig_dir)

    # Append a comment line to the copied 0001 migration
    first_mig = mig_dir / "0001_initial.sql"
    with first_mig.open("a", encoding="utf-8") as f:
        f.write("\n-- modified comment\n")

    conn = connect(db_file)
    try:
        with pytest.raises(MigrationChecksumError) as exc_info:
            apply_migrations(conn, mig_dir)

        assert "never edit an applied migration" in str(exc_info.value)
    finally:
        conn.close()


def test_crlf_and_lf_checksum_equivalence(tmp_path: Path) -> None:
    """Verify CRLF line endings produce the exact same sha256 as LF."""
    dir_lf = tmp_path / "lf"
    dir_crlf = tmp_path / "crlf"
    dir_lf.mkdir()
    dir_crlf.mkdir()

    lf_file = dir_lf / "0001_init.sql"
    crlf_file = dir_crlf / "0001_init.sql"

    text = "CREATE TABLE t (id INTEGER PRIMARY KEY);\n"
    lf_file.write_bytes(text.encode("utf-8"))
    crlf_file.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))

    mf_lf = list_migrations(dir_lf)[0]
    mf_crlf = list_migrations(dir_crlf)[0]

    assert mf_lf.sha256 == mf_crlf.sha256


def test_migration_sequence_gap_raises(tmp_path: Path) -> None:
    """Verify gap in version numbering (0001 and 0003) raises MigrationError."""
    mig_dir = tmp_path / "mig_gap"
    mig_dir.mkdir()

    (mig_dir / "0001_first.sql").write_text(
        "CREATE TABLE t1 (id INT);",
        encoding="utf-8",
    )
    (mig_dir / "0003_third.sql").write_text(
        "CREATE TABLE t3 (id INT);",
        encoding="utf-8",
    )

    with pytest.raises(MigrationError) as exc_info:
        list_migrations(mig_dir)

    assert "gap or duplicate" in str(exc_info.value).lower()


def test_migration_syntax_error_rolls_back(tmp_path: Path) -> None:
    """Verify migration syntax error rolls back and records nothing."""
    mig_dir = tmp_path / "mig_rollback"
    mig_dir.mkdir()

    (mig_dir / "0001_good.sql").write_text(
        "CREATE TABLE t1 (id INT);",
        encoding="utf-8",
    )
    (mig_dir / "0002_broken.sql").write_text(
        "CREATE TABLE t2 (id INT);\nSYNTAX ERROR INVALID SQL;",
        encoding="utf-8",
    )

    db_file = tmp_path / "rollback.sqlite"
    conn = connect(db_file)

    try:
        # First migration succeeds; second migration fails.
        try:
            apply_migrations(conn, mig_dir)
        except MigrationError:
            pass

        rows = conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version;"
        ).fetchall()

        versions = [row["version"] for row in rows]
        assert versions == ["0001"]

        # t2 must not exist
        t2_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='t2';"
        ).fetchone()

        assert t2_exists is None
    finally:
        conn.close()


def test_pragma_foreign_keys_enabled() -> None:
    """Verify PRAGMA foreign_keys is 1 on a connection from connect()."""
    conn = connect(":memory:")

    try:
        row = conn.execute("PRAGMA foreign_keys;").fetchone()
        assert row[0] == 1
    finally:
        conn.close()


def test_upgrade_from_0001_to_0002_keeps_data(tmp_path: Path) -> None:
    """Verify upgrading from 0001 applies 0002 and 0003 without losing data."""
    only_first = tmp_path / "only_0001"
    only_first.mkdir()

    shutil.copy(
        default_migrations_dir() / "0001_initial.sql",
        only_first / "0001_initial.sql",
    )

    db_file = tmp_path / "upgrade.sqlite"

    # Initialize the database with migration 0001 only.
    assert db_init(db_file, migrations_dir=only_first) == [
        "0001_initial.sql"
    ]

    conn = connect(db_file)
    try:
        conn.execute(
            "INSERT INTO source (id, name) VALUES (1, 'FAKE_SOURCE');"
        )
        conn.commit()

        assert current_version(conn) == "0001"
    finally:
        conn.close()

    # Upgrade the database using the complete migrations directory.
    assert db_init(db_file) == [
        "0002_llm_call_log.sql",
        "0003_review_queue.sql",
    ]

    conn = connect(db_file)
    try:
        assert current_version(conn) == "0003"

        row = conn.execute(
            "SELECT id, name FROM source;"
        ).fetchall()

        assert [
            (item["id"], item["name"])
            for item in row
        ] == [(1, "FAKE_SOURCE")]

        assert conn.execute(
            "SELECT COUNT(*) FROM llm_call_log;"
        ).fetchone()[0] == 0
    finally:
        conn.close()
