"""Tests for the /api/health endpoint (X3 and E24)."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    delete_article_embeddings,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    rebuild_fts,
    upsert_article_embedding,
)


def _seed_healthy_db(db_path: Path) -> None:
    """Create a populated SQLite database with FTS5 and embedding rows."""
    db_init(db_path)
    with closing(connect(db_path)) as conn:
        src = get_or_create_source(conn, name="TestSource", base_url="https://example.invalid")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="jo_issue",
            title="JO 01",
            language="fr",
            url=None,
            local_path=None,
            sha256="d" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        tid = insert_legal_text(
            conn, ref_key="loi-health-1", source_document_id=doc, kind="loi", title="L", norm_rank=2
        )
        aid = insert_article(
            conn,
            legal_text_id=tid,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=0,
        )
        vid = insert_article_version(
            conn, article_id=aid, content="Texte 1", paragraphs=["Texte 1"], valid_from="2025-01-01"
        )
        rebuild_fts(conn)
        upsert_article_embedding(
            conn, version_id=vid, model="fake-embed", dim=1, vector=b"\x00\x00\x80\x3f"
        )
        conn.commit()


def test_health_endpoint_returns_ok(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, client: TestClient
) -> None:
    """Verify GET /api/health returns status='ok' when DB, FTS, and embeddings are ready."""
    db_file = tmp_path / "ok.sqlite"
    _seed_healthy_db(db_file)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        response = client.get("/api/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert payload["version"] == "0.1.0"
        assert payload["db_exists"] is True
        assert payload["db_locked"] is False
        assert payload["keyword_index_ok"] is True
        assert payload["meaning_index_ok"] is True
        assert payload["warnings"] == []
    finally:
        get_settings.cache_clear()


def test_health_endpoint_reports_e24_missing_locked_and_missing_indexes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, client: TestClient
) -> None:
    """Verify E24: missing DB, locked DB, missing FTS index, and missing meaning index."""
    missing = tmp_path / "missing.sqlite"
    monkeypatch.setenv("DB_PATH", str(missing))
    get_settings.cache_clear()
    try:
        r_missing = client.get("/api/health").json()
        assert r_missing["status"] == "degraded"
        assert r_missing["db_exists"] is False
        assert "database_missing" in r_missing["warnings"]

        db_file = tmp_path / "e24.sqlite"
        _seed_healthy_db(db_file)
        monkeypatch.setenv("DB_PATH", str(db_file))
        get_settings.cache_clear()

        locker = sqlite3.connect(str(db_file))
        locker.execute("BEGIN EXCLUSIVE;")
        locker.execute("UPDATE source SET name = 'Locked';")
        try:
            r_locked = client.get("/api/health").json()
            assert r_locked["status"] == "unavailable"
            assert r_locked["db_locked"] is True
            assert "database_locked" in r_locked["warnings"]
        finally:
            locker.rollback()
            locker.close()

        with closing(connect(db_file)) as conn:
            delete_article_embeddings(conn, "fake-embed")
            conn.execute("DROP TABLE fts_article;")
            conn.commit()

        r_degraded = client.get("/api/health").json()
        assert r_degraded["status"] == "degraded"
        assert r_degraded["keyword_index_ok"] is False
        assert r_degraded["meaning_index_ok"] is False
        assert "missing_keyword_index" in r_degraded["warnings"]
        assert "missing_meaning_index" in r_degraded["warnings"]
    finally:
        get_settings.cache_clear()
