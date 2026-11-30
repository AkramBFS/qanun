"""Database migration engine and runner for SQLite."""

import argparse
import hashlib
import re
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

from app.common.app_logging import configure_logging, get_logger
from app.common.config import get_settings, resolve_db_path
from app.common.db import connect

MIGRATION_PATTERN = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")
_logger = get_logger("migrate")


# @feature X2  MigrationError - base exception for database migration errors
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
class MigrationError(Exception):
    """Base exception for database migration errors.

    Inputs:
        message: Descriptive error text.

    Outputs:
        MigrationError instance.

    Example:
        >>> raise MigrationError("Migration failed")
    """


# @feature X2  MigrationChecksumError - checksum mismatch indicating modified migration
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
class MigrationChecksumError(MigrationError):
    """Raised when an applied migration file hash differs from recorded state.

    Inputs:
        message: Descriptive error text explaining checksum mismatch.

    Outputs:
        MigrationChecksumError instance.

    Example:
        >>> raise MigrationChecksumError("Checksum mismatch")
    """


# @feature X2  MigrationFile - metadata and checksum for a migration file
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
@dataclass(frozen=True)
class MigrationFile:
    """Metadata container for a single schema migration file.

    Inputs:
        version: 4-digit version string, e.g. '0001'.
        name: Full file name, e.g. '0001_initial.sql'.
        path: Absolute Path to the migration script on disk.
        sha256: Hexadecimal SHA-256 digest of normalized script text.

    Outputs:
        MigrationFile instance.

    Example:
        >>> mf = MigrationFile("0001", "0001_initial.sql", Path("0001_initial.sql"), "abc")
        >>> mf.version
        '0001'
    """

    version: str
    name: str
    path: Path
    sha256: str


def _compute_sha256(path: Path) -> str:
    """Compute normalized SHA-256 over migration file with LF newlines."""
    content = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


# @feature X2  default_migrations_dir - returns path to backend migrations directory
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
def default_migrations_dir() -> Path:
    """Return the default repository migrations directory path.

    Outputs:
        Path to 'backend/migrations' resolved relative to this module.

    Example:
        >>> d = default_migrations_dir()
        >>> d.name
        'migrations'
    """
    return Path(__file__).resolve().parents[2] / "migrations"


# @feature X2  list_migrations - lists and validates migration files in order
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
def list_migrations(migrations_dir: Path) -> list[MigrationFile]:
    """List and validate numbered migration files in sequential order.

    Inputs:
        migrations_dir: Path to directory containing migration SQL files.

    Outputs:
        List of MigrationFile objects sorted strictly from 0001 upwards.

    Example:
        >>> mfs = list_migrations(Path("backend/migrations"))
        >>> len(mfs) >= 1
        True
    """
    if not migrations_dir.is_dir():
        raise MigrationError(f"Migrations directory not found: {migrations_dir}")

    sql_files = [p for p in migrations_dir.iterdir() if p.is_file() and p.name.endswith(".sql")]
    sql_files.sort(key=lambda p: p.name)

    migrations: list[MigrationFile] = []
    for idx, path in enumerate(sql_files, start=1):
        match = MIGRATION_PATTERN.match(path.name)
        if not match:
            msg = (
                f"Invalid migration file name '{path.name}', "
                "must match ^(\\d{4})_([a-z0-9_]+)\\.sql$"
            )
            raise MigrationError(msg)
        version_str = match.group(1)
        expected_str = f"{idx:04d}"
        if version_str != expected_str:
            raise MigrationError(
                f"Migration version sequence gap or duplicate at '{path.name}': "
                f"expected {expected_str}, found {version_str}"
            )
        sha = _compute_sha256(path)
        migrations.append(
            MigrationFile(
                version=version_str,
                name=path.name,
                path=path,
                sha256=sha,
            )
        )
    return migrations


# @feature X2  apply_migrations - applies pending migrations inside transactions
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
def apply_migrations(conn: sqlite3.Connection, migrations_dir: Path) -> list[str]:
    """Apply pending database migrations in sequential order.

    Inputs:
        conn: Open SQLite connection.
        migrations_dir: Path to directory containing migration SQL files.

    Outputs:
        List of migration file names successfully applied in this execution.

    Example:
        >>> applied = apply_migrations(conn, Path("backend/migrations"))
        >>> isinstance(applied, list)
        True
    """
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version TEXT PRIMARY KEY, "
        "name TEXT NOT NULL, "
        "sha256 TEXT NOT NULL, "
        "applied_at TEXT NOT NULL DEFAULT (datetime('now'))"
        ");"
    )
    rows = conn.execute(
        "SELECT version, name, sha256 FROM schema_migrations ORDER BY version"
    ).fetchall()
    recorded = {row["version"]: (row["name"], row["sha256"]) for row in rows}

    migrations = list_migrations(migrations_dir)
    disk_versions = {mf.version: mf for mf in migrations}

    for rec_version in recorded:
        if rec_version not in disk_versions:
            msg = (
                f"Recorded migration version '{rec_version}' has no "
                f"corresponding file in {migrations_dir}"
            )
            raise MigrationError(msg)

    applied: list[str] = []
    for mf in migrations:
        if mf.version in recorded:
            _, recorded_sha = recorded[mf.version]
            if recorded_sha != mf.sha256:
                raise MigrationChecksumError(
                    f"Checksum mismatch for migration '{mf.name}': "
                    "never edit an applied migration, add a new numbered file."
                )
        else:
            sql = mf.path.read_text(encoding="utf-8").replace("\r\n", "\n")
            script = (
                f"BEGIN;\n"
                f"{sql}\n"
                f"INSERT INTO schema_migrations (version, name, sha256) "
                f"VALUES ('{mf.version}', '{mf.name}', '{mf.sha256}');\n"
                f"COMMIT;"
            )
            try:
                conn.executescript(script)
            except Exception as e:
                if conn.in_transaction:
                    conn.execute("ROLLBACK;")
                raise MigrationError(f"Failed to apply migration file '{mf.name}': {e}") from e
            applied.append(mf.name)
    return applied


# @feature X2  current_version - returns latest recorded migration version
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
def current_version(conn: sqlite3.Connection) -> str | None:
    """Return the most recently applied migration version string.

    Inputs:
        conn: Open SQLite connection.

    Outputs:
        Latest 4-digit version string like '0001', or None if no migrations recorded.

    Example:
        >>> current_version(conn)
        '0001'
    """
    try:
        row = conn.execute(
            "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1"
        ).fetchone()
        if row:
            return str(row["version"])
    except sqlite3.OperationalError:
        return None
    return None


# @feature X2  db_init - initializes database file and applies all migrations
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
def db_init(db_path: Path, migrations_dir: Path | None = None) -> list[str]:
    """Create database directory, connect, apply migrations, and close.

    Inputs:
        db_path: Target path to the SQLite database file.
        migrations_dir: Optional custom migrations folder; defaults to backend/migrations.

    Outputs:
        List of migration file names applied during initialization.

    Example:
        >>> applied = db_init(Path("data/db/test.sqlite"))
        >>> isinstance(applied, list)
        True
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    target_dir = migrations_dir if migrations_dir is not None else default_migrations_dir()
    conn = connect(db_path)
    try:
        applied = apply_migrations(conn, target_dir)
    finally:
        conn.close()
    return applied


# @feature X2  main - CLI entrypoint for database migration runner
# @tests   backend/tests/common/test_migrate.py
# @demo    make demo F=X2
def main(argv: list[str] | None = None) -> int:
    """CLI runner applying migrations to the active database.

    Inputs:
        argv: Optional list of command line arguments, defaults to sys.argv[1:].

    Outputs:
        Exit code (0 on success).

    Example:
        >>> main(["--db", "data/db/test.sqlite"])
        0
    """
    parser = argparse.ArgumentParser(description="Apply database migrations.")
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Path to SQLite database file",
    )
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    configure_logging()
    settings = get_settings()
    db_p = args.db if args.db is not None else resolve_db_path(settings)
    applied = db_init(db_p)
    _logger.info("db_init db=%s applied=%d", db_p.name, len(applied))
    if applied:
        for name in applied:
            print(f"Applied migration: {name}")
    else:
        print("database already up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
