"""Tests for SQLite database connection utility (Feature X2)."""

import sqlite3
from pathlib import Path

from app.common.db import connect


def test_connect_in_memory() -> None:
    """Verify that connect creates a functional in-memory SQLite connection."""
    conn = connect(":memory:")
    assert isinstance(conn, sqlite3.Connection)
    assert conn.row_factory is sqlite3.Row

    cursor = conn.execute("PRAGMA foreign_keys;")
    foreign_keys = cursor.fetchone()[0]
    assert foreign_keys == 1
    conn.close()


def test_connect_file_wal_mode(tmp_path: Path) -> None:
    """Verify that connect creates file-based SQLite database with WAL mode."""
    db_file = tmp_path / "test.db"
    conn = connect(db_file)

    cursor = conn.execute("PRAGMA journal_mode;")
    mode = cursor.fetchone()[0]
    assert str(mode).lower() == "wal"

    conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, name TEXT);")
    conn.execute("INSERT INTO sample (name) VALUES ('test');")
    conn.commit()

    row = conn.execute("SELECT name FROM sample WHERE id = 1;").fetchone()
    assert row["name"] == "test"
    conn.close()
