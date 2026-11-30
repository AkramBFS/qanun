"""Tests for unified retrieval search CLI (Feature F4.1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import Language, RetrievedArticle
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    upsert_article_embedding,
)
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval import search_cli
from app.f4_retrieval.dense import BgeM3Embedder, EmbedderUnavailable, EmbeddingsMissing
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.retriever import Retriever


def _seed_cli_db(tmp_path: Path) -> tuple[Path, int]:
    """Create a tiny FAKE SQLite DB with one French article version."""
    db_file = tmp_path / "cli_fake.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        src_id = get_or_create_source(conn, name="fake-src")
        doc_id = insert_source_document(
            conn,
            source_id=src_id,
            kind="consolidated_text",
            title="Fake",
            language="fr",
            url=None,
            local_path=None,
            sha256="f" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        law_id = insert_legal_text(
            conn, ref_key="fake-law", kind="loi", norm_rank=2, source_document_id=doc_id
        )
        art_id = insert_article(
            conn,
            legal_text_id=law_id,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        vid = insert_article_version(
            conn, article_id=art_id, content="Contenu test cli", paragraphs=["Contenu test cli"]
        )
        conn.commit()
        return db_file, vid
    finally:
        conn.close()


class _FakeCliRetriever:
    """Stub retriever returning preconfigured hits or raising an error."""

    def __init__(
        self,
        name: str,
        hits: list[RetrievedArticle] | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self.name = name
        self._hits = hits or []
        self._error = error

    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Return fixed hits (empty when query is 'none') or raise configured error."""
        del as_of, k, languages
        if self._error is not None:
            raise self._error
        if query == "none":
            return []
        return list(self._hits)


def _hit(method: str, vid: int, score: float) -> RetrievedArticle:
    """Build a synthetic RetrievedArticle for CLI formatting tests."""
    return RetrievedArticle(
        version_id=vid,
        ref="fake-law#1",
        language="fr",
        rank=1,
        score=score,
        found_by=[method],
        method_scores={method: score},
        method_ranks={method: 1},
        heading_path=["Chapitre Test"],
        snippet="Extrait factice court",
    )


def _install_fake_factory(
    monkeypatch: pytest.MonkeyPatch, vid: int, *, dense_missing: bool
) -> None:
    """Monkeypatch search_cli._build_retrievers with FAKE retrievers."""

    def _factory(db_path: Path) -> dict[str, Retriever]:
        del db_path
        bm25 = _FakeCliRetriever("bm25", [_hit("bm25", vid, 1.25)])
        dense = _FakeCliRetriever(
            "dense",
            [] if dense_missing else [_hit("dense", vid, 0.88)],
            error=EmbeddingsMissing("run embed") if dense_missing else None,
        )
        hybrid = HybridRetriever([bm25, dense])
        return {"bm25": bm25, "dense": dense, "hybrid": hybrid}

    monkeypatch.setattr(search_cli, "_build_retrievers", _factory)


def test_search_cli_methods_and_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify output format for bm25, dense, hybrid (with found_by), and 'no result'."""
    db_file, vid = _seed_cli_db(tmp_path)
    _install_fake_factory(monkeypatch, vid, dense_missing=False)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        assert search_cli.main(["zorbax", "--method", "bm25"]) == 0
        out_bm25 = capsys.readouterr().out.strip()
        assert out_bm25 == "1 | 1.250 | fake-law#1 | Chapitre Test | Extrait factice court"

        assert search_cli.main(["zorbax", "--method", "dense"]) == 0
        assert capsys.readouterr().out.strip() == (
            "1 | 0.880 | fake-law#1 | Chapitre Test | Extrait factice court"
        )

        assert search_cli.main(["zorbax", "--method", "hybrid"]) == 0
        out_hybrid = capsys.readouterr().out.strip()
        assert out_hybrid.endswith("| Extrait factice court | bm25,dense")

        assert search_cli.main(["none", "--method", "bm25"]) == 0
        assert capsys.readouterr().out.strip() == "no result"
    finally:
        get_settings.cache_clear()


def test_search_cli_default_fallback_and_explicit_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify default switches between bm25/hybrid by DB embeddings and explicit dense fails."""
    db_file, vid = _seed_cli_db(tmp_path)
    _install_fake_factory(monkeypatch, vid, dense_missing=True)
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setattr(search_cli, "DEFAULT_VECTORS_PATH", tmp_path / "missing.npz")
    get_settings.cache_clear()
    try:
        assert search_cli.main(["zorbax"]) == 0
        cap = capsys.readouterr()
        assert "dense embeddings not found: using bm25" in cap.err
        assert "1.250 | fake-law#1" in cap.out

        assert search_cli.main(["zorbax", "--method", "dense"]) == 2
        assert "run embed" in capsys.readouterr().out

        assert search_cli.main(["zorbax", "--method", "hybrid"]) == 2
        assert "dense embeddings not found" in capsys.readouterr().out

        conn = connect(db_file)
        try:
            upsert_article_embedding(
                conn, version_id=vid, model=BgeM3Embedder.name, dim=2, vector=b"\x00" * 8
            )
            conn.commit()
        finally:
            conn.close()
        _install_fake_factory(monkeypatch, vid, dense_missing=False)
        assert search_cli.main(["zorbax"]) == 0
        assert capsys.readouterr().out.strip().endswith("| bm25,dense")
    finally:
        get_settings.cache_clear()


def test_search_cli_missing_db_and_bad_args(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify exit code 2 on missing database, invalid k, invalid --as-of, or bad --method."""
    db_file, _ = _seed_cli_db(tmp_path)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        assert search_cli.main(["zorbax", "--k", "0"]) == 2
        assert "k must be an int" in capsys.readouterr().out
        assert search_cli.main(["zorbax", "--as-of", "bad-date"]) == 2
        assert "ISO" in capsys.readouterr().out
        with pytest.raises(SystemExit) as exc_info:
            search_cli.main(["zorbax", "--method", "unknown"])
        assert exc_info.value.code == 2
    finally:
        get_settings.cache_clear()

    monkeypatch.setenv("DB_PATH", str(tmp_path / "missing.sqlite"))
    get_settings.cache_clear()
    try:
        assert search_cli.main(["zorbax"]) == 2
        assert "database not found" in capsys.readouterr().out
    finally:
        get_settings.cache_clear()


def test_search_cli_auto_hybrid_embedder_unavailable_fallback_and_vm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify auto-picked hybrid falls back to BM25 on EmbedderUnavailable and injects VM."""
    db_file, vid = _seed_cli_db(tmp_path)
    built = search_cli._build_retrievers(db_file)
    assert isinstance(getattr(built["bm25"], "version_manager", None), VersionManager)
    assert isinstance(getattr(built["dense"], "version_manager", None), VersionManager)

    conn = connect(db_file)
    try:
        upsert_article_embedding(
            conn, version_id=vid, model=BgeM3Embedder.name, dim=2, vector=b"\x00" * 8
        )
        conn.commit()
    finally:
        conn.close()

    def _factory_unavailable(_db: Path) -> dict[str, Retriever]:
        bm25 = _FakeCliRetriever("bm25", [_hit("bm25", vid, 1.25)])
        dense = _FakeCliRetriever("dense", error=EmbedderUnavailable("missing st"))
        return {"bm25": bm25, "dense": dense, "hybrid": HybridRetriever([bm25, dense])}

    monkeypatch.setattr(search_cli, "_build_retrievers", _factory_unavailable)
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        assert search_cli.main(["zorbax"]) == 0
        cap = capsys.readouterr()
        assert "EmbedderUnavailable" in cap.err and "using bm25" in cap.err
        assert "0.016 | fake-law#1" in cap.out and "| bm25" in cap.out
        assert search_cli.main(["zorbax", "--method", "hybrid"]) == 2
        assert "EmbedderUnavailable" in capsys.readouterr().out
    finally:
        get_settings.cache_clear()
