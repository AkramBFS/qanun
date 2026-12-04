"""Tests for F4.2 embedding text, HashingEmbedder and NPZ exchange using FAKE data."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
import types
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest

from app.common.config import Settings, get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    content_hash,
    count_article_embeddings,
    fetch_version_views,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
    list_version_keys,
    load_article_embeddings,
)
from app.f4_retrieval import dense as dense_mod
from app.f4_retrieval.dense import (
    TEXT_RECIPE_VERSION,
    BgeM3Embedder,
    DenseRetriever,
    EmbedderUnavailable,
    EmbeddingsMissing,
    HashingEmbedder,
    TextEmbedder,
    dump_embeddings_npz,
    embed_corpus,
    embed_missing_versions,
    embedding_text,
    export_articles_jsonl,
    import_embeddings,
    import_embeddings_report,
    make_embedder,
)
from app.f4_retrieval.retriever import Retriever


def _insert_doc(conn: sqlite3.Connection, src_id: int, language: str, tag: str) -> int:
    """Insert one synthetic source_document row in the requested language."""
    return insert_source_document(
        conn,
        source_id=src_id,
        kind="consolidated_text",
        title=f"Fake {language} Doc",
        language=language,
        url=f"https://example.invalid/{language}.pdf",
        local_path=f"data/fixtures/fake_{language}.pdf",
        sha256=tag * 64,
        extraction_method="text_layer",
        page_count=2,
    )


def _insert_art(
    conn: sqlite3.Connection, law_id: int, unit_id: int | None, n: str, idx: int
) -> int:
    """Insert one synthetic article row and return its primary key id."""
    return insert_article(
        conn,
        legal_text_id=law_id,
        unit_id=unit_id,
        number=n,
        base_number=idx,
        sub_number=None,
        suffix=None,
        order_idx=idx,
    )


def _seed_snapshot_articles(
    conn: sqlite3.Connection, law_fr: int, u_h: int, u_p: int
) -> dict[str, int]:
    """Insert 9 consolidated snapshot French articles."""
    specs = [
        ("1", 1, u_h, "Le zorbax du matin observe le bassin zorbax."),
        ("2", 2, u_p, "Une longue note de quelmite calme au bord."),
        ("3", 3, u_p, "Durant tout l'été le jardin accueille des lanternes."),
        ("6", 6, u_p, "Les grelots sonnent identiquement dans deux salles."),
        ("7", 7, u_p, "Les grelots sonnent identiquement dans deux salles."),
        ("8", 8, u_p, "Le code fictif reste calme et stable."),
        ("9", 9, u_p, "Les rivières claires traversent le verger avec zorbax."),
        ("10", 10, u_p, "Un autre texte fantaisie avec sable et vent."),
        ("11", 11, u_p, "Encore une note sur cristal et jardin tranquille."),
    ]
    vids: dict[str, int] = {}
    for num, base, unit_id, body in specs:
        aid = _insert_art(conn, law_fr, unit_id, num, base)
        vids[f"v{num}"] = insert_article_version(
            conn, article_id=aid, content=body, paragraphs=[body]
        )
    return vids


def _seed_temporal_articles(conn: sqlite3.Connection, law_fr: int, u_p: int) -> dict[str, int]:
    """Insert a two-version article and an abrogated article."""
    a4 = _insert_art(conn, law_fr, u_p, "4", 4)
    v4_old = insert_article_version(
        conn,
        article_id=a4,
        content="Le beryl ancien repose sous les arbres.",
        paragraphs=["Le beryl ancien repose sous les arbres."],
        valid_from="1990-01-01",
        valid_to="1991-12-31",
        version_kind="original",
    )
    v4_new = insert_article_version(
        conn,
        article_id=a4,
        content="Le beryl nouveau brille sur la colline.",
        paragraphs=["Le beryl nouveau brille sur la colline."],
        valid_from="1992-01-01",
        version_kind="amendment",
    )
    a5 = _insert_art(conn, law_fr, u_p, "5", 5)
    conn.execute("UPDATE article SET abrogated_on = '2000-01-01' WHERE id = ?;", (a5,))
    v5 = insert_article_version(
        conn,
        article_id=a5,
        content="Le opalines disparaît au tournant.",
        paragraphs=["Le opalines disparaît au tournant."],
        valid_from="1995-01-01",
        version_kind="original",
    )
    return {"v4_old": v4_old, "v4_new": v4_new, "v5": v5}


def _insert_dense_units(conn: sqlite3.Connection, law_fr: int, law_ar: int) -> tuple[int, int, int]:
    """Insert structural headings for fake French and Arabic texts."""
    root = insert_structural_unit(
        conn, legal_text_id=law_fr, parent_id=None, level=1, label="Titre", order_idx=1
    )
    u_h = insert_structural_unit(
        conn,
        legal_text_id=law_fr,
        parent_id=root,
        level=2,
        label="Chapitre des Horloges",
        order_idx=2,
    )
    u_p = insert_structural_unit(
        conn,
        legal_text_id=law_fr,
        parent_id=root,
        level=2,
        label="Chapitre des Pierres",
        order_idx=3,
    )
    u_ar = insert_structural_unit(
        conn, legal_text_id=law_ar, parent_id=None, level=1, label="باب", order_idx=1
    )
    return u_h, u_p, u_ar


def _insert_fake_laws(conn: sqlite3.Connection, doc_fr: int, doc_ar: int) -> tuple[int, int]:
    """Insert consolidated French and Arabic fake legal_text rows."""
    law_fr = insert_legal_text(
        conn,
        ref_key="fake-law",
        kind="loi",
        norm_rank=2,
        source_document_id=doc_fr,
        is_consolidated=True,
        snapshot_not_before="1997-01-11",
    )
    law_ar = insert_legal_text(
        conn,
        ref_key="fake-law-ar",
        kind="loi",
        norm_rank=2,
        source_document_id=doc_ar,
        is_consolidated=True,
        snapshot_not_before="1997-01-11",
    )
    return law_fr, law_ar


def _build_fake_dense_db(
    tmp_path: Path, *, name: str = "fake_dense.sqlite", override_v1: str | None = None
) -> tuple[Path, dict[str, int]]:
    """Build a FAKE 12-article bilingual SQLite DB for dense retrieval tests."""
    db_file = tmp_path / name
    db_init(db_file)
    conn = connect(db_file)
    try:
        src_id = get_or_create_source(conn, name="fake-source")
        doc_fr, doc_ar = _insert_doc(conn, src_id, "fr", "a"), _insert_doc(conn, src_id, "ar", "b")
        law_fr, law_ar = _insert_fake_laws(conn, doc_fr, doc_ar)
        u_h, u_p, u_ar = _insert_dense_units(conn, law_fr, law_ar)
        vids = _seed_snapshot_articles(conn, law_fr, u_h, u_p)
        vids.update(_seed_temporal_articles(conn, law_fr, u_p))
        art_ar = _insert_art(conn, law_ar, u_ar, "1", 1)
        ar_body = "تشرق شمس جميلة فوق قمر هادئ."
        vids["v12"] = insert_article_version(
            conn, article_id=art_ar, content=ar_body, paragraphs=[ar_body]
        )
        if override_v1 is not None:
            conn.execute(
                "UPDATE article_version SET content = ?, content_hash = ? WHERE id = ?;",
                (override_v1, content_hash(override_v1), vids["v1"]),
            )
        conn.commit()
        return db_file, vids
    finally:
        conn.close()


@pytest.fixture
def fake_dense_db(tmp_path: Path) -> tuple[Path, dict[str, int]]:
    """Return populated FAKE 12-article corpus database and version IDs."""
    return _build_fake_dense_db(tmp_path)


def test_embedding_text_headings_whitespace_and_empty(
    fake_dense_db: tuple[Path, dict[str, int]],
) -> None:
    """Verify heading prefix, whitespace normalisation, and ValueError on empty text."""
    db_file, vids = fake_dense_db
    conn = connect(db_file)
    try:
        view = fetch_version_views(conn, [vids["v1"]])[0]
    finally:
        conn.close()
    assert (
        embedding_text(view)
        == "Chapitre des Horloges\nLe zorbax du matin observe le bassin zorbax."
    )

    spaced = view.model_copy(update={"heading_path": [], "content": "Un\n  texte\t\tlong  ici."})
    assert embedding_text(spaced) == "Un texte long ici."

    empty = view.model_copy(update={"content": "   \n\t  "})
    with pytest.raises(ValueError, match="empty"):
        embedding_text(empty)


def test_hashing_embedder_properties_and_normalisation() -> None:
    """Verify shape, float32, unit/zero norms, determinism, cosine and accent/Arabic folding."""
    emb1 = HashingEmbedder(128)
    emb2 = HashingEmbedder(128)
    assert isinstance(emb1, TextEmbedder)
    assert emb1.name == "hashing-128" and emb1.dim == 128

    mat = emb1.encode(["zorbax matin bassin", "lanternes jardin sable", "", "!!"])
    assert mat.shape == (4, 128) and mat.dtype == np.float32
    assert np.linalg.norm(mat[0]) == pytest.approx(1.0, abs=1e-5)
    assert np.linalg.norm(mat[2]) == 0.0 and np.linalg.norm(mat[3]) == 0.0
    assert np.array_equal(
        mat, emb2.encode(["zorbax matin bassin", "lanternes jardin sable", "", "!!"])
    )

    q = emb1.encode(["zorbax matin"], is_query=True)[0]
    assert float(mat[0] @ q) > float(mat[1] @ q)

    accents = emb1.encode(["Été", "ete"])
    assert np.allclose(accents[0], accents[1])

    arabic = emb1.encode(["ش\u0640\u0640م\u0652س\u064c ه\u0670ذَا", "شمس هذا"])
    assert np.allclose(arabic[0], arabic[1])


def test_export_articles_jsonl_fields_order_and_filter(
    fake_dense_db: tuple[Path, dict[str, int]], tmp_path: Path
) -> None:
    """Verify JSONL line count, sorted keys, DB content_hash match, and language filter."""
    db_file, _ = fake_dense_db
    out_all = tmp_path / "nested" / "all.jsonl"
    count = export_articles_jsonl(db_file, out_all)
    lines = out_all.read_text(encoding="utf-8").splitlines()
    assert count == 13 and len(lines) == 13

    conn = connect(db_file)
    try:
        db_keys = list_version_keys(conn)
    finally:
        conn.close()
    for line, (vid, ref, lang, c_hash) in zip(lines, db_keys, strict=True):
        obj = json.loads(line)
        assert list(obj.keys()) == ["content_hash", "language", "ref", "text", "version_id"]
        assert (obj["version_id"], obj["ref"], obj["language"], obj["content_hash"]) == (
            vid,
            ref,
            lang,
            c_hash,
        )

    out_ar = tmp_path / "ar.jsonl"
    assert export_articles_jsonl(db_file, out_ar, languages=("ar",)) == 1
    assert json.loads(out_ar.read_text(encoding="utf-8").strip())["language"] == "ar"


def test_embed_corpus_idempotent_and_progress(fake_dense_db: tuple[Path, dict[str, int]]) -> None:
    """Verify embed_corpus writes all versions, is idempotent, and calls progress callback."""
    db_file, _ = fake_dense_db
    embedder = HashingEmbedder(64)
    seen: list[tuple[int, int]] = []
    n1 = embed_corpus(db_file, embedder, batch_size=5, progress=lambda d, t: seen.append((d, t)))
    assert n1 == 13
    assert seen == [(5, 13), (10, 13), (13, 13)]

    n2 = embed_corpus(db_file, embedder, batch_size=5)
    assert n2 == 13
    conn = connect(db_file)
    try:
        assert count_article_embeddings(conn, embedder.name) == 13
    finally:
        conn.close()


def test_dump_and_import_embeddings_round_trip(
    fake_dense_db: tuple[Path, dict[str, int]], tmp_path: Path
) -> None:
    """Verify fp16 npz dump then import into a fresh DB preserves vectors within 1e-3."""
    src_db, _ = fake_dense_db
    embedder = HashingEmbedder(64)
    embed_corpus(src_db, embedder, batch_size=8)
    npz_path = tmp_path / "vecs.npz"
    assert dump_embeddings_npz(src_db, npz_path, model_name=embedder.name, max_length=512) == 13

    fresh_db, _ = _build_fake_dense_db(tmp_path / "fresh")
    rep = import_embeddings_report(fresh_db, npz_path, model_name=embedder.name)
    assert (rep.written, rep.unmatched_rows, rep.versions_without_vector, rep.total_rows) == (
        13,
        0,
        0,
        13,
    )
    assert import_embeddings(fresh_db, npz_path, model_name=embedder.name) == 13

    c1, c2 = connect(src_db), connect(fresh_db)
    try:
        rows1 = load_article_embeddings(c1, embedder.name)
        rows2 = load_article_embeddings(c2, embedder.name)
    finally:
        c1.close()
        c2.close()
    for (id1, b1), (id2, b2) in zip(rows1, rows2, strict=True):
        assert id1 == id2
        assert np.allclose(np.frombuffer(b1, np.float32), np.frombuffer(b2, np.float32), atol=1e-3)


def _save_modified_npz(src_npz: Path, dst_npz: Path, **updates: object) -> None:
    """Copy src_npz to dst_npz applying array overrides."""
    with np.load(src_npz, allow_pickle=False) as d:
        payload = {k: d[k] for k in d.files}
    payload.update(updates)
    with dst_npz.open("wb") as fh:
        np.savez_compressed(fh, **payload)


def test_import_unmatched_changed_content_and_zero_row(
    fake_dense_db: tuple[Path, dict[str, int]], tmp_path: Path
) -> None:
    """Verify changed DB content hash or zero vector row is counted unmatched."""
    src_db, _ = fake_dense_db
    embedder = HashingEmbedder(32)
    embed_corpus(src_db, embedder)
    npz_path = tmp_path / "vecs.npz"
    dump_embeddings_npz(src_db, npz_path, model_name=embedder.name)

    changed_db, _ = _build_fake_dense_db(
        tmp_path / "changed", override_v1="Contenu modifié ailleurs."
    )
    rep = import_embeddings_report(changed_db, npz_path, model_name=embedder.name)
    assert (rep.written, rep.unmatched_rows, rep.versions_without_vector, rep.total_rows) == (
        12,
        1,
        1,
        13,
    )

    with np.load(npz_path, allow_pickle=False) as d:
        vecs = np.array(d["vectors"])
    vecs[0] = 0.0
    zero_npz = tmp_path / "zero.npz"
    _save_modified_npz(npz_path, zero_npz, vectors=vecs)
    fresh_db, _ = _build_fake_dense_db(tmp_path / "zero_db")
    z_rep = import_embeddings_report(fresh_db, zero_npz, model_name=embedder.name)
    assert (z_rep.written, z_rep.unmatched_rows, z_rep.versions_without_vector) == (12, 1, 1)


def test_dump_empty_and_import_validation_errors(
    fake_dense_db: tuple[Path, dict[str, int]], tmp_path: Path
) -> None:
    """Verify ValueError on empty dump, wrong model_name, wrong recipe, wrong dim and lengths."""
    db_file, _ = fake_dense_db
    with pytest.raises(ValueError, match="No embeddings"):
        dump_embeddings_npz(db_file, tmp_path / "empty.npz", model_name="hashing-32")

    embedder = HashingEmbedder(32)
    embed_corpus(db_file, embedder)
    valid_npz = tmp_path / "valid.npz"
    dump_embeddings_npz(db_file, valid_npz, model_name=embedder.name)

    with pytest.raises(ValueError, match="model"):
        import_embeddings(db_file, valid_npz, model_name="other-model")

    bad_recipe = tmp_path / "bad_recipe.npz"
    _save_modified_npz(valid_npz, bad_recipe, recipe=np.array("v99"))
    with pytest.raises(ValueError, match="recipe"):
        import_embeddings(db_file, bad_recipe, model_name=embedder.name)

    bad_dim = tmp_path / "bad_dim.npz"
    _save_modified_npz(
        valid_npz, bad_dim, recipe=np.array(TEXT_RECIPE_VERSION), dim=np.array(64, dtype=np.int64)
    )
    with pytest.raises(ValueError, match="dim"):
        import_embeddings(db_file, bad_dim, model_name=embedder.name)

    bad_len = tmp_path / "bad_len.npz"
    with np.load(valid_npz, allow_pickle=False) as d:
        short_refs = d["refs"][:-1]
    _save_modified_npz(valid_npz, bad_len, refs=short_refs)
    with pytest.raises(ValueError, match="array lengths"):
        import_embeddings(db_file, bad_len, model_name=embedder.name)


@pytest.fixture
def dense_retriever(
    fake_dense_db: tuple[Path, dict[str, int]], tmp_path: Path
) -> tuple[DenseRetriever, dict[str, int], Path]:
    """Populate SQLite embeddings with HashingEmbedder(128) and return DenseRetriever."""
    db_file, vids = fake_dense_db
    embedder = HashingEmbedder(128)
    embed_corpus(db_file, embedder)
    return DenseRetriever(db_file, embedder, tmp_path / "absent.npz"), vids, db_file


def test_dense_retriever_ranking_scores_ties_and_k(
    dense_retriever: tuple[DenseRetriever, dict[str, int], Path],
) -> None:
    """Verify topical #1 ranking, cosine score bounds, ties, k cap, and determinism."""
    retriever, vids, _ = dense_retriever
    assert isinstance(retriever, Retriever)
    hits = retriever.search("zorbax matin bassin", as_of="2020-01-01", k=5)
    assert len(hits) == 5 and hits[0].ref == "fake-law#1"
    assert [h.rank for h in hits] == [1, 2, 3, 4, 5]
    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert all(-1.0 <= s <= 1.0 for s in scores)
    assert all(h.found_by == ["dense"] for h in hits)
    assert all(h.method_scores == {"dense": h.score} for h in hits)
    assert all(h.method_ranks == {"dense": h.rank} for h in hits)
    assert retriever.search("zorbax matin bassin", as_of="2020-01-01", k=5) == hits

    ties = retriever.search("grelots sonnent identiquement deux salles", as_of="2020-01-01", k=2)
    assert [h.version_id for h in ties] == [vids["v6"], vids["v7"]]


def test_dense_retriever_temporal_and_language_rules(
    dense_retriever: tuple[DenseRetriever, dict[str, int], Path],
) -> None:
    """Verify snapshot floor, rank-after-filter, two-version split, abrogation and languages."""
    retriever, vids, _ = dense_retriever
    pre = retriever.search("zorbax", as_of="1996-01-01")
    assert {h.version_id for h in pre} == {vids["v4_new"], vids["v5"]}
    assert [h.rank for h in pre] == [1, 2]
    assert retriever.search("zorbax", as_of="1997-01-11", k=1)[0].ref == "fake-law#1"
    assert (
        retriever.search("beryl ancien arbres", as_of="1991-12-31")[0].version_id == vids["v4_old"]
    )
    assert (
        retriever.search("beryl nouveau colline", as_of="1992-01-01")[0].version_id
        == vids["v4_new"]
    )
    assert retriever.search("opalines", as_of="1999-12-31")[0].version_id == vids["v5"]
    assert all(h.version_id != vids["v5"] for h in retriever.search("opalines", as_of="2000-01-01"))

    fr_hits = retriever.search("zorbax شمس", as_of="2020-01-01", languages=("fr",))
    ar_hits = retriever.search("zorbax شمس", as_of="2020-01-01", languages=("ar",))
    both = retriever.search("zorbax شمس", as_of="2020-01-01", languages=None, k=13)
    assert all(h.language == "fr" for h in fr_hits) and len(fr_hits) > 0
    assert [h.ref for h in ar_hits] == ["fake-law-ar#1"]
    assert {"fr", "ar"} == {h.language for h in both}
    assert [h.rank for h in both] == list(range(1, len(both) + 1))


def test_dense_snapshot_before_date_returns_empty(tmp_path: Path) -> None:
    """Verify a consolidated-snapshot-only DB returns [] prior to snapshot_not_before."""
    db_file = tmp_path / "snap_only.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        law_id = insert_legal_text(
            conn,
            ref_key="snap-law",
            kind="loi",
            norm_rank=2,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        aid = _insert_art(conn, law_id, None, "1", 1)
        insert_article_version(conn, article_id=aid, content="zorbax", paragraphs=["zorbax"])
        conn.commit()
    finally:
        conn.close()
    embedder = HashingEmbedder(32)
    embed_corpus(db_file, embedder)
    retriever = DenseRetriever(db_file, embedder, tmp_path / "absent.npz")
    assert retriever.search("zorbax", as_of="1996-01-01") == []
    assert [h.ref for h in retriever.search("zorbax", as_of="1997-01-11")] == ["snap-law#1"]


def test_dense_retriever_validation_empty_zero_and_missing(
    fake_dense_db: tuple[Path, dict[str, int]], tmp_path: Path
) -> None:
    """Verify validation errors, empty/zero queries, and EmbeddingsMissing message."""
    db_file, _ = fake_dense_db
    retriever = DenseRetriever(db_file, HashingEmbedder(128), tmp_path / "missing.npz")
    for bad_k in (0, 101, True, "5"):
        with pytest.raises(ValueError, match="k must be an int"):
            retriever.search("zorbax", k=bad_k)  # type: ignore[arg-type]
    for bad_langs in ((), ("de",)):
        with pytest.raises(ValueError, match="languages"):
            retriever.search("zorbax", languages=bad_langs)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        retriever.search("zorbax", as_of="2020-99-99")

    assert retriever.search("   ") == []
    with pytest.raises(EmbeddingsMissing) as exc_info:
        retriever.search("zorbax")
    msg = str(exc_info.value)
    assert "python tools/run.py embed" in msg and "python tools/run.py import-embeddings" in msg

    embed_corpus(db_file, HashingEmbedder(128))
    retriever.reload()
    assert retriever.search("!!") == []
    assert retriever.search("zorbax", as_of="2020-01-01", k=1)[0].ref == "fake-law#1"


def test_dense_retriever_npz_fallback_is_readonly(
    fake_dense_db: tuple[Path, dict[str, int]], tmp_path: Path
) -> None:
    """Verify npz fallback works without writing any rows into SQLite."""
    src_db, _ = fake_dense_db
    embedder = HashingEmbedder(128)
    embed_corpus(src_db, embedder)
    npz_path = tmp_path / "fallback.npz"
    dump_embeddings_npz(src_db, npz_path, model_name=embedder.name)

    empty_db, _ = _build_fake_dense_db(tmp_path / "empty_db")
    retriever = DenseRetriever(empty_db, embedder, npz_path)
    hits = retriever.search("zorbax matin bassin", as_of="2020-01-01", k=3)
    assert hits and hits[0].ref == "fake-law#1"
    conn = connect(empty_db)
    try:
        assert count_article_embeddings(conn, embedder.name) == 0
    finally:
        conn.close()


class _CountingEmbedder:
    """Thread-safe counting wrapper around a TextEmbedder."""

    def __init__(self, inner: HashingEmbedder) -> None:
        self.inner = inner
        self.name = inner.name
        self.dim = inner.dim
        self.calls = 0
        self._lock = threading.Lock()

    def encode(self, texts: Sequence[str], *, is_query: bool = False) -> np.ndarray:
        """Forward encode and count calls atomically."""
        with self._lock:
            self.calls += 1
        return self.inner.encode(texts, is_query=is_query)


def test_dense_retriever_thread_safety_loads_matrix_once(
    fake_dense_db: tuple[Path, dict[str, int]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify 4 concurrent search calls load the matrix once and return identical results."""
    db_file, _ = fake_dense_db
    base = HashingEmbedder(128)
    embed_corpus(db_file, base)
    counting = _CountingEmbedder(base)
    retriever = DenseRetriever(db_file, counting, tmp_path / "unused.npz")

    loads = 0
    load_lock = threading.Lock()
    orig_load = retriever._load_matrix

    def counted_load() -> tuple[np.ndarray, np.ndarray]:
        nonlocal loads
        with load_lock:
            loads += 1
        return orig_load()

    monkeypatch.setattr(retriever, "_load_matrix", counted_load)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(lambda _: retriever.search("zorbax", as_of="2020-01-01", k=5), range(4))
        )
    assert loads == 1
    assert counting.calls == 4
    assert all(res == results[0] for res in results[1:])


def _make_fake_st_module() -> tuple[types.ModuleType, list[dict[str, object]]]:
    """Create a stub sentence_transformers module recording init and encode calls."""
    calls: list[dict[str, object]] = []
    lock = threading.Lock()

    class _FakeSentenceTransformer:
        def __init__(self, model_name: str, *, device: str = "cpu") -> None:
            with lock:
                calls.append({"kind": "init", "model_name": model_name, "device": device})
            self.max_seq_length = 0

        def encode(self, texts: list[str], **kwargs: object) -> np.ndarray:
            with lock:
                calls.append(
                    {"kind": "encode", "texts": texts, "max_seq": self.max_seq_length, **kwargs}
                )
            out = np.zeros((len(texts), 1024), dtype=np.float64)
            for idx in range(len(texts)):
                out[idx, idx % 1024] = 1.0
            return out

    mod = types.ModuleType("sentence_transformers")
    mod.SentenceTransformer = _FakeSentenceTransformer  # type: ignore[attr-defined]
    return mod, calls


def test_bge_m3_lazy_load_args_and_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify lazy loading, env var, model args, batch_size setting and float32 shape."""
    fake_mod, calls = _make_fake_st_module()
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_mod)
    monkeypatch.delenv("HF_HUB_DISABLE_SYMLINKS_WARNING", raising=False)
    monkeypatch.setenv("EMBED_BATCH_SIZE", "16")
    get_settings.cache_clear()
    try:
        emb = BgeM3Embedder(device="cuda", max_length=512)
        assert calls == []
        out1 = emb.encode(["premier", "second"], is_query=True)
        out2 = emb.encode(["troisieme"], is_query=False)
    finally:
        get_settings.cache_clear()

    assert os.environ.get("HF_HUB_DISABLE_SYMLINKS_WARNING") == "1"
    inits = [c for c in calls if c["kind"] == "init"]
    encodes = [c for c in calls if c["kind"] == "encode"]
    assert inits == [{"kind": "init", "model_name": "BAAI/bge-m3", "device": "cuda"}]
    assert len(encodes) == 2 and encodes[0]["max_seq"] == 512
    assert encodes[0]["batch_size"] == 16 and encodes[0]["normalize_embeddings"] is True
    assert encodes[0]["convert_to_numpy"] is True and encodes[0]["show_progress_bar"] is False
    assert out1.shape == (2, 1024) and out1.dtype == np.float32
    assert out2.shape == (1, 1024) and out2.dtype == np.float32


def test_bge_m3_missing_package_and_empty_input(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify EmbedderUnavailable install hint when missing and (0, 1024) on empty input."""
    emb = BgeM3Embedder()
    assert "sentence_transformers" not in sys.modules
    empty = emb.encode([])
    assert empty.shape == (0, 1024) and empty.dtype == np.float32

    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    with pytest.raises(EmbedderUnavailable, match="backend/requirements-embed.txt"):
        emb.encode(["texte"])


def test_bge_m3_thread_safety_and_make_embedder(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify 4 threads initialize model once and make_embedder reads settings."""
    fake_mod, calls = _make_fake_st_module()
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_mod)
    emb = BgeM3Embedder()
    with ThreadPoolExecutor(max_workers=4) as pool:
        outs = list(pool.map(lambda i: emb.encode([f"q{i}"]), range(4)))
    assert len([c for c in calls if c["kind"] == "init"]) == 1
    assert all(o.shape == (1, 1024) and o.dtype == np.float32 for o in outs)

    configured = make_embedder(Settings(embed_device="cuda", embed_max_length=2048))
    assert configured.device == "cuda" and configured.max_length == 2048


def test_dense_cli_export_embed_stats(
    fake_dense_db: tuple[Path, dict[str, int]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify dense CLI export, stats, and embed (--limit and full) on FAKE DB."""
    src_db, _ = fake_dense_db
    embedder = HashingEmbedder(32)
    monkeypatch.setattr(dense_mod, "_make_embedder", lambda: embedder)
    monkeypatch.setenv("DB_PATH", str(src_db))
    get_settings.cache_clear()
    try:
        jsonl_out = tmp_path / "articles.jsonl"
        assert dense_mod.main(["export", "--out", str(jsonl_out)]) == 0
        assert "Exported 13 article(s)" in capsys.readouterr().out
        assert len(jsonl_out.read_text(encoding="utf-8").splitlines()) == 13

        assert dense_mod.main(["stats"]) == 0
        stats_empty = capsys.readouterr().out
        assert "versions=13" in stats_empty and "no embeddings stored" in stats_empty

        assert dense_mod.main(["embed", "--batch-size", "4", "--limit", "5"]) == 0
        assert "Embedded 5 article(s)" in capsys.readouterr().out
        assert dense_mod.main(["embed", "--batch-size", "8"]) == 0
        assert "Embedded 13 article(s)" in capsys.readouterr().out
    finally:
        get_settings.cache_clear()


def test_dense_cli_dump_and_import(
    fake_dense_db: tuple[Path, dict[str, int]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify dense CLI dump, stats after embed, and import into a fresh FAKE DB."""
    src_db, _ = fake_dense_db
    embedder = HashingEmbedder(32)
    monkeypatch.setattr(dense_mod, "_make_embedder", lambda: embedder)
    monkeypatch.setenv("DB_PATH", str(src_db))
    get_settings.cache_clear()
    try:
        assert dense_mod.main(["embed", "--batch-size", "8"]) == 0
        capsys.readouterr()
        npz_out = tmp_path / "vecs.npz"
        assert dense_mod.main(["dump", "--out", str(npz_out)]) == 0
        assert "Dumped 13 embedding(s)" in capsys.readouterr().out
        assert dense_mod.main(["stats"]) == 0
        assert f"model={embedder.name} | dim=32 | count=13" in capsys.readouterr().out

        fresh_db, _ = _build_fake_dense_db(tmp_path / "cli_fresh")
        monkeypatch.setenv("DB_PATH", str(fresh_db))
        get_settings.cache_clear()
        assert dense_mod.main(["import", "--in", str(npz_out)]) == 0
        imp_out = capsys.readouterr().out
        assert "written=13, unmatched_rows=0, versions_without_vector=0, total_rows=13" in imp_out
    finally:
        get_settings.cache_clear()


def test_dense_cli_missing_db_and_errors(
    fake_dense_db: tuple[Path, dict[str, int]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify dense CLI returns 2 on missing DB, empty dump, and missing import file."""
    src_db, _ = fake_dense_db
    monkeypatch.setattr(dense_mod, "_make_embedder", lambda: HashingEmbedder(32))
    monkeypatch.setenv("DB_PATH", str(src_db))
    get_settings.cache_clear()
    try:
        assert dense_mod.main(["dump", "--out", str(tmp_path / "no.npz")]) == 2
        assert "No embeddings" in capsys.readouterr().out
        assert dense_mod.main(["import", "--in", str(tmp_path / "absent.npz")]) == 2
        assert "not found" in capsys.readouterr().out
        assert dense_mod.main(["embed", "--batch-size", "0"]) == 2
        assert "batch_size" in capsys.readouterr().out
    finally:
        get_settings.cache_clear()

    monkeypatch.setenv("DB_PATH", str(tmp_path / "nope.sqlite"))
    get_settings.cache_clear()
    try:
        assert dense_mod.main(["stats"]) == 2
        assert "database not found" in capsys.readouterr().out
    finally:
        get_settings.cache_clear()


def test_embed_missing_versions_skips_existing(
    fake_dense_db: tuple[Path, dict[str, int]],
) -> None:
    """Verify embed_missing_versions encodes only versions without stored vectors."""
    db_file, vids = fake_dense_db
    embedder = HashingEmbedder(32)
    assert embed_corpus(db_file, embedder) == 13
    target_vid = next(iter(vids.values()))
    with connect(db_file) as conn:
        conn.execute(
            "DELETE FROM article_embedding WHERE article_version_id = ?;",
            (target_vid,),
        )
        conn.commit()
    assert embed_missing_versions(db_file, embedder) == 1
    assert embed_missing_versions(db_file, embedder) == 0
    with connect(db_file) as conn:
        assert count_article_embeddings(conn, embedder.name) == 13
