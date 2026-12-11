"""Database connection utilities for SQLite."""

import sqlite3
from pathlib import Path


# @feature X2  connect - creates a SQLite connection with foreign keys, Row factory and WAL mode
# @tests   backend/tests/test_db.py
# @demo    make demo F=X2
def connect(path: str | Path) -> sqlite3.Connection:
    """Create a configured SQLite connection.

    Enables foreign key enforcement, sets row_factory to sqlite3.Row for
    named column access, and enables Write-Ahead Logging (WAL) mode.

    Inputs:
        path: File system path or ':memory:' for SQLite database.

    Outputs:
        Configured sqlite3.Connection instance.

    Example:
        >>> conn = connect(":memory:")
        >>> conn.execute("SELECT 1;").fetchone()[0]
        1
    """
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


# @feature X2  begin_immediate - starts an immediate SQLite write transaction
# @tests   backend/tests/test_db.py
# @demo    make demo F=X2
def begin_immediate(conn: sqlite3.Connection) -> None:
    """Acquire an immediate SQLite write lock to start an atomic transaction.

    Inputs: open sqlite3.Connection instance.
    Outputs: None.
    Example: begin_immediate(conn)
    """
    conn.execute("BEGIN IMMEDIATE;")
