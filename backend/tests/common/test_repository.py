"""Tests for data-access repository layer (Feature X2)."""

import sqlite3
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import EvalQuestion
from app.common.repository import (
    article_ref,
    content_hash,
    count_article_embeddings,
    count_embeddings_by_model,
    count_rows,
    delete_article_embeddings,
    delete_source_document,
    fetch_article_versions,
    fetch_qa_results,
    fetch_qa_run,
    fetch_text_relations_for_article,
    fetch_version_views,
    find_legal_text_id,
    find_source_document_by_sha,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_qa_results,
    insert_qa_run,
    insert_source_document,
    insert_structural_unit,
    insert_text_relation,
    list_corpus_languages,
    list_qa_runs,
    list_qa_tests,
    list_version_ids,
    list_version_keys,
    llm_cache_all,
    llm_cache_get,
    llm_cache_insert_if_absent,
    llm_cache_put,
    llm_call_log_insert,
    llm_call_stats,
    llm_real_call_total,
    llm_usage_since,
    load_article_embeddings,
    rebuild_fts,
    resolve_article_ref,
    resolve_qa_test_ids,
    save_qa_tests,
    upsert_article_embedding,
)


@pytest.fixture
def repo_db(tmp_path: Path) -> sqlite3.Connection:
    """Fixture providing initialized database with migrations applied."""
    db_file = tmp_path / "repo_test.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    yield conn
    conn.close()


def test_content_hash_normalization() -> None:
    """Verify content_hash handles whitespace normalization."""
    h1 = content_hash("a  b\n c")
    h2 = content_hash("a b c")
    h3 = content_hash("a b d")
    assert h1 == h2
    assert h1 != h3


def test_insert_and_fetch_round_trip_all_entities(repo_db: sqlite3.Connection) -> None:
    """Verify insert and fetch round trip for every entity insert function."""
    # 1. source
    src_id1 = get_or_create_source(repo_db, name="SOURCE_1", base_url="http://src1.org")
    src_id2 = get_or_create_source(repo_db, name="SOURCE_1")
    assert src_id1 == src_id2

    # 2. source_document
    doc_id = insert_source_document(
        repo_db,
        source_id=src_id1,
        kind="consolidated_text",
        title="Doc Title",
        language="fr",
        url="http://src1.org/doc.pdf",
        local_path=Path("data/raw/doc.pdf"),
        sha256="sha256dummy",
        extraction_method="text_layer",
        page_count=5,
    )
    assert find_source_document_by_sha(repo_db, "sha256dummy") == doc_id
    assert find_source_document_by_sha(repo_db, "nonexistent") is None

    # 3. legal_text
    lt_id = insert_legal_text(
        repo_db,
        ref_key="loi-fake-90",
        kind="loi",
        norm_rank=2,
        number="90-99",
        date_signed="1990-05-01",
        title="Loi Fake",
        source_document_id=doc_id,
        is_consolidated=True,
    )
    assert find_legal_text_id(repo_db, "loi-fake-90") == lt_id
    assert find_legal_text_id(repo_db, "unknown-ref") is None

    # 4. structural_unit
    unit_id = insert_structural_unit(
        repo_db,
        legal_text_id=lt_id,
        parent_id=None,
        level=1,
        label="TITRE I - FAKE HEADING",
        order_idx=1,
    )
    assert unit_id > 0

    # 5. article
    art_id = insert_article(
        repo_db,
        legal_text_id=lt_id,
        unit_id=unit_id,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    assert art_id > 0

    # 6. article_version
    ver_id = insert_article_version(
        repo_db,
        article_id=art_id,
        content="La période d’essai est obligatoire.",
        paragraphs=["La période d’essai est obligatoire."],
        valid_from="1990-05-01",
    )
    assert ver_id > 0

    # 7. text_relation
    rel_id = insert_text_relation(
        repo_db,
        from_text_id=lt_id,
        to_article_id=art_id,
        relation_type="cites",
        effective_date="1990-05-01",
        evidence_snippet="Art 1 cite",
        status="validated",
    )
    assert rel_id > 0

    # 8. delete_source_document cascades
    delete_source_document(repo_db, doc_id)
    assert find_source_document_by_sha(repo_db, "sha256dummy") is None
    assert find_legal_text_id(repo_db, "loi-fake-90") is None


def test_article_ref_round_trip_varieties(repo_db: sqlite3.Connection) -> None:
    """Verify article_ref and resolve_article_ref round trip for 33, 33 bis, 73-1."""
    lt_id = insert_legal_text(
        repo_db,
        ref_key="loi-90-11",
        kind="loi",
        norm_rank=2,
    )
    cases = [
        ("33", 33, None, None, 1),
        ("33 bis", 33, None, "bis", 2),
        ("73-1", 73, 1, None, 3),
    ]
    for num, base, sub, sfx, o_idx in cases:
        aid = insert_article(
            repo_db,
            legal_text_id=lt_id,
            unit_id=None,
            number=num,
            base_number=base,
            sub_number=sub,
            suffix=sfx,
            order_idx=o_idx,
        )
        formatted_ref = article_ref(repo_db, aid)
        assert formatted_ref == f"loi-90-11#{num}"
        resolved_id = resolve_article_ref(repo_db, formatted_ref)
        assert resolved_id == aid

    # Non-existent or malformed refs
    assert resolve_article_ref(repo_db, "loi-90-11#999") is None
    assert resolve_article_ref(repo_db, "unknown-law#1") is None
    assert resolve_article_ref(repo_db, "nokey#") is None
    assert resolve_article_ref(repo_db, "#nonumber") is None
    assert resolve_article_ref(repo_db, "garbage_without_hash") is None
    assert article_ref(repo_db, 9999) is None


def test_count_rows_allowlist_and_injection(repo_db: sqlite3.Connection) -> None:
    """Verify count_rows rejects non-allowlisted tables or SQL injection attempts."""
    assert count_rows(repo_db, "source") == 0
    with pytest.raises(ValueError):
        count_rows(repo_db, "article; DROP TABLE article;")
    with pytest.raises(ValueError):
        count_rows(repo_db, "nonexistent_table")


def test_rebuild_fts_and_hierarchy_matching(repo_db: sqlite3.Connection) -> None:
    """Verify FTS rebuild, searchability of heading words, accent removal, duplicate check."""
    lt_id = insert_legal_text(repo_db, ref_key="test-law", kind="loi", norm_rank=2)
    # Tree: Titre I -> Chapitre II
    t1_id = insert_structural_unit(
        repo_db, legal_text_id=lt_id, parent_id=None, level=1, label="TITRE PREMIER", order_idx=1
    )
    c2_id = insert_structural_unit(
        repo_db,
        legal_text_id=lt_id,
        parent_id=t1_id,
        level=2,
        label="CHAPITRE DEUXIEME DES CONGES",
        order_idx=2,
    )

    a1_id = insert_article(
        repo_db,
        legal_text_id=lt_id,
        unit_id=c2_id,
        number="10",
        base_number=10,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    insert_article_version(
        repo_db,
        article_id=a1_id,
        content="Le travailleur bénéficie d’un congé annuel payé.",
        paragraphs=["Le travailleur bénéficie d’un congé annuel payé."],
    )

    # First rebuild
    n1 = rebuild_fts(repo_db)
    assert n1 == 1

    # Second rebuild gives same count, no duplicates
    n2 = rebuild_fts(repo_db)
    assert n2 == 1
    assert count_rows(repo_db, "fts_article") == 1

    # Search word in body without accent
    match_body = repo_db.execute(
        "SELECT rowid FROM fts_article WHERE fts_article MATCH 'conge';"
    ).fetchall()
    assert len(match_body) == 1

    # Search word in heading only ('DEUXIEME')
    match_heading = repo_db.execute(
        "SELECT rowid FROM fts_article WHERE fts_article MATCH 'deuxieme';"
    ).fetchall()
    assert len(match_heading) == 1

    # Deleting article and rebuilding removes it
    repo_db.execute("DELETE FROM article WHERE id = ?;", (a1_id,))
    repo_db.execute("DELETE FROM article_version;")
    rebuild_fts(repo_db)
    assert count_rows(repo_db, "fts_article") == 0


def test_fetch_article_versions_ordering(repo_db: sqlite3.Connection) -> None:
    """Verify fetch_article_versions orders NULL valid_from first, then ascending dates."""
    lt_id = insert_legal_text(repo_db, ref_key="hist-law", kind="loi", norm_rank=2)
    aid = insert_article(
        repo_db,
        legal_text_id=lt_id,
        unit_id=None,
        number="5",
        base_number=5,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )

    # Insert out of order: 1995, NULL, 1991
    v_1995 = insert_article_version(
        repo_db,
        article_id=aid,
        content="V3",
        paragraphs=["V3"],
        valid_from="1995-01-01",
    )
    v_null = insert_article_version(
        repo_db,
        article_id=aid,
        content="V1",
        paragraphs=["V1"],
        valid_from=None,
    )
    v_1991 = insert_article_version(
        repo_db,
        article_id=aid,
        content="V2",
        paragraphs=["V2"],
        valid_from="1991-01-01",
    )

    versions = fetch_article_versions(repo_db, aid)
    v_ids = [v["id"] for v in versions]
    assert v_ids == [v_null, v_1991, v_1995]


def test_validation_invalid_date_and_ref_key(repo_db: sqlite3.Connection) -> None:
    """Verify invalid dates and ref_key format raise ValueError."""
    # Invalid ref_key
    with pytest.raises(ValueError):
        insert_legal_text(repo_db, ref_key="Invalid_Key", kind="loi", norm_rank=2)

    with pytest.raises(ValueError):
        insert_legal_text(repo_db, ref_key="-leading-hyphen", kind="loi", norm_rank=2)

    # Invalid dates
    with pytest.raises(ValueError):
        insert_legal_text(
            repo_db,
            ref_key="valid-key",
            kind="loi",
            norm_rank=2,
            date_signed="1990-13-45",
        )

    with pytest.raises(ValueError):
        insert_article_version(
            repo_db,
            article_id=1,
            content="Text",
            paragraphs=["Text"],
            valid_from="1990-4-21",
        )


def _mk_text(conn: sqlite3.Connection, ref_key: str, *, stub: bool, doc_id: int | None) -> int:
    """Insert a minimal legal_text row for stub-cleanup tests."""
    return insert_legal_text(
        conn,
        ref_key=ref_key,
        kind="loi",
        norm_rank=2,
        source_document_id=doc_id,
        is_stub=stub,
    )


def _mk_doc(conn: sqlite3.Connection) -> int:
    """Insert a minimal source_document row for stub-cleanup tests."""
    return insert_source_document(
        conn,
        source_id=None,
        kind="consolidated_text",
        title="FAKE",
        language="fr",
        url=None,
        local_path=None,
        sha256="sha_stub_cleanup",
        extraction_method="text_layer",
        page_count=1,
    )


def test_delete_document_removes_unreferenced_stub(repo_db: sqlite3.Connection) -> None:
    """(a) A stub no row points at is deleted together with its document."""
    doc_id = _mk_doc(repo_db)
    _mk_text(repo_db, "loi-fake-main", stub=False, doc_id=doc_id)
    _mk_text(repo_db, "loi-fake-stub", stub=True, doc_id=None)

    delete_source_document(repo_db, doc_id)

    assert find_legal_text_id(repo_db, "loi-fake-main") is None
    assert find_legal_text_id(repo_db, "loi-fake-stub") is None


def test_delete_document_keeps_stub_referenced_by_other_text(
    repo_db: sqlite3.Connection,
) -> None:
    """(b) A stub still referenced by a relation from another text survives, relation too."""
    doc_id = _mk_doc(repo_db)
    _mk_text(repo_db, "loi-fake-main", stub=False, doc_id=doc_id)
    stub_id = _mk_text(repo_db, "loi-fake-stub", stub=True, doc_id=None)
    other_id = _mk_text(repo_db, "loi-fake-other", stub=False, doc_id=None)
    insert_text_relation(
        repo_db,
        from_text_id=other_id,
        to_text_id=stub_id,
        relation_type="modifies",
        effective_date=None,
        evidence_snippet="FAKE evidence",
        status="proposed",
    )

    delete_source_document(repo_db, doc_id)

    assert find_legal_text_id(repo_db, "loi-fake-stub") == stub_id
    assert count_rows(repo_db, "text_relation") == 1


def test_delete_document_never_deletes_non_stub(repo_db: sqlite3.Connection) -> None:
    """(c) A legal_text with is_stub = 0 is never removed by the stub cleanup."""
    doc_id = _mk_doc(repo_db)
    _mk_text(repo_db, "loi-fake-main", stub=False, doc_id=doc_id)
    keep_id = _mk_text(repo_db, "loi-fake-orphan", stub=False, doc_id=None)

    delete_source_document(repo_db, doc_id)

    assert find_legal_text_id(repo_db, "loi-fake-orphan") == keep_id


def _mk_doc_with_version(conn: sqlite3.Connection, sha: str, ref_key: str, text: str) -> int:
    """Insert a FAKE document with one text, article and version; return the version id."""
    doc_id = insert_source_document(
        conn,
        source_id=None,
        kind="consolidated_text",
        title="FAKE",
        language="fr",
        url=None,
        local_path=None,
        sha256=sha,
        extraction_method="text_layer",
        page_count=1,
    )
    lt_id = insert_legal_text(
        conn, ref_key=ref_key, kind="loi", norm_rank=2, source_document_id=doc_id
    )
    art_id = insert_article(
        conn,
        legal_text_id=lt_id,
        unit_id=None,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    return insert_article_version(conn, article_id=art_id, content=text, paragraphs=[text])


def test_delete_document_removes_its_fts_rows_only(repo_db: sqlite3.Connection) -> None:
    """Deleting a document removes the FTS rows of its versions and keeps other rows."""
    v1 = _mk_doc_with_version(repo_db, "sha_fts_1", "loi-fake-one", "alpha bravo")
    v2 = _mk_doc_with_version(repo_db, "sha_fts_2", "loi-fake-two", "charlie delta")
    rebuild_fts(repo_db)
    assert count_rows(repo_db, "fts_article") == 2

    delete_source_document(repo_db, find_source_document_by_sha(repo_db, "sha_fts_1"))

    left = [r[0] for r in repo_db.execute("SELECT rowid FROM fts_article ORDER BY rowid")]
    assert left == [v2]
    assert v1 not in left
    assert count_rows(repo_db, "article_version") == 1


def _put(conn: sqlite3.Connection, key: str, response: str, tokens_in: int | None = 1) -> None:
    """Store a FAKE cache entry."""
    llm_cache_put(
        conn,
        cache_key=key,
        model="fake-model",
        prompt_hash="h",
        response=response,
        tokens_in=tokens_in,
        tokens_out=2,
    )


def test_llm_cache_round_trip_and_overwrite(repo_db: sqlite3.Connection) -> None:
    """Cache put/get round trip; a second put with the same key overwrites; unknown is None."""
    assert llm_cache_get(repo_db, "unknown") is None
    _put(repo_db, "k1", "first")
    assert llm_cache_get(repo_db, "k1") == {
        "response": "first",
        "model": "fake-model",
        "tokens_in": 1,
        "tokens_out": 2,
    }
    _put(repo_db, "k1", "second", tokens_in=None)
    got = llm_cache_get(repo_db, "k1")
    assert got["response"] == "second"
    assert got["tokens_in"] is None
    assert count_rows(repo_db, "llm_cache") == 1


def _log(
    conn: sqlite3.Connection,
    task: str,
    mode: str,
    *,
    hit: bool,
    calls: int,
    tin: int | None,
    tout: int | None,
    status: str = "ok",
) -> int:
    """Insert one FAKE call-log row."""
    return llm_call_log_insert(
        conn,
        task=task,
        model="fake-model",
        mode=mode,
        cache_hit=hit,
        backend_calls=calls,
        tokens_in=tin,
        tokens_out=tout,
        latency_ms=5,
        status=status,
        error=None if status == "ok" else "boom",
    )


def test_llm_call_stats_aggregation(repo_db: sqlite3.Connection) -> None:
    """Stats sum every column per (mode, task) and treat NULL tokens as 0."""
    assert llm_call_stats(repo_db) == []
    assert llm_real_call_total(repo_db) == 0
    _log(repo_db, "alpha", "fake", hit=False, calls=1, tin=10, tout=20)
    _log(repo_db, "alpha", "fake", hit=True, calls=0, tin=None, tout=None)
    _log(repo_db, "beta", "fake", hit=False, calls=2, tin=5, tout=None, status="failed")
    _log(repo_db, "alpha", "real", hit=False, calls=3, tin=7, tout=8)
    _log(repo_db, "alpha", "real", hit=False, calls=1, tin=1, tout=1)

    stats = llm_call_stats(repo_db)
    assert [(s["mode"], s["task"]) for s in stats] == [
        ("fake", "alpha"),
        ("fake", "beta"),
        ("real", "alpha"),
    ]
    assert stats[0] == {
        "mode": "fake",
        "task": "alpha",
        "requests": 2,
        "cache_hits": 1,
        "backend_calls": 1,
        "failures": 0,
        "tokens_in": 10,
        "tokens_out": 20,
    }
    assert stats[1]["failures"] == 1
    assert stats[1]["backend_calls"] == 2
    assert stats[1]["tokens_in"] == 5
    assert stats[1]["tokens_out"] == 0
    assert stats[2]["requests"] == 2
    assert stats[2]["backend_calls"] == 4
    assert stats[2]["tokens_in"] == 8
    assert stats[2]["tokens_out"] == 9
    assert llm_real_call_total(repo_db) == 4


def test_llm_call_log_check_constraints(repo_db: sqlite3.Connection) -> None:
    """CHECK constraints reject an unknown mode and an unknown status."""
    with pytest.raises(sqlite3.IntegrityError):
        _log(repo_db, "alpha", "bogus", hit=False, calls=1, tin=None, tout=None)
    with pytest.raises(sqlite3.IntegrityError):
        _log(repo_db, "alpha", "fake", hit=False, calls=1, tin=None, tout=None, status="bogus")


def _raw_log(
    conn: sqlite3.Connection, mode: str, age: str, calls: int, tin: int | None, tout: int | None
) -> None:
    """Insert a call-log row with an explicit created_at (SQLite datetime modifier)."""
    conn.execute(
        "INSERT INTO llm_call_log (created_at, task, model, mode, cache_hit, backend_calls, "
        "tokens_in, tokens_out, latency_ms, status, error) "
        "VALUES (datetime('now', ?), 't', 'm', ?, 0, ?, ?, ?, 1, 'ok', NULL);",
        (age, mode, calls, tin, tout),
    )
    conn.commit()


def test_llm_usage_since_window_and_mode(repo_db: sqlite3.Connection) -> None:
    """Usage sums calls and tokens inside the window, for one mode only."""
    assert llm_usage_since(repo_db, hours=24, mode="real") == {"requests": 0, "tokens": 0}
    _raw_log(repo_db, "real", "-1 hours", 2, 100, 50)
    _raw_log(repo_db, "real", "-23 hours", 1, 10, None)
    _raw_log(repo_db, "real", "-25 hours", 5, 1000, 1000)  # outside the window
    _raw_log(repo_db, "fake", "-1 hours", 7, 70, 70)  # other mode
    assert llm_usage_since(repo_db, hours=24, mode="real") == {"requests": 3, "tokens": 160}
    assert llm_usage_since(repo_db, hours=24, mode="fake") == {"requests": 7, "tokens": 140}
    assert llm_usage_since(repo_db, hours=48, mode="real") == {"requests": 8, "tokens": 2160}


def _cache_row(key: str, response: str = "r") -> dict[str, object]:
    """Build the keyword arguments of one FAKE cache row."""
    return {
        "cache_key": key,
        "model": "m",
        "prompt_hash": "h",
        "response": response,
        "tokens_in": 1,
        "tokens_out": None,
    }


def test_llm_cache_all_is_ordered_by_key(repo_db: sqlite3.Connection) -> None:
    """llm_cache_all returns rows ordered by cache_key with the six columns."""
    for key in ("b", "c", "a"):
        llm_cache_put(repo_db, **_cache_row(key))
    rows = llm_cache_all(repo_db)
    assert [r["cache_key"] for r in rows] == ["a", "b", "c"]
    assert set(rows[0]) == {
        "cache_key",
        "model",
        "prompt_hash",
        "response",
        "tokens_in",
        "tokens_out",
    }


def test_llm_cache_insert_if_absent_never_overwrites(repo_db: sqlite3.Connection) -> None:
    """The first insert returns True, the second False and the old response stays."""
    assert llm_cache_insert_if_absent(repo_db, **_cache_row("k", "first")) is True
    assert llm_cache_insert_if_absent(repo_db, **_cache_row("k", "second")) is False
    repo_db.commit()
    assert llm_cache_get(repo_db, "k")["response"] == "first"


def _seed_tree_and_art(conn: sqlite3.Connection, lt_id: int) -> tuple[int, dict[str, int]]:
    """Insert a 3-level structural tree and articles 33 and 33 bis."""
    u1 = insert_structural_unit(
        conn, legal_text_id=lt_id, parent_id=None, level=1, label="T1", order_idx=1
    )
    u2 = insert_structural_unit(
        conn, legal_text_id=lt_id, parent_id=u1, level=2, label="C1", order_idx=2
    )
    u3 = insert_structural_unit(
        conn, legal_text_id=lt_id, parent_id=u2, level=3, label="S1", order_idx=3
    )
    a33 = insert_article(
        conn,
        legal_text_id=lt_id,
        unit_id=u3,
        number="33",
        base_number=33,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    a33b = insert_article(
        conn,
        legal_text_id=lt_id,
        unit_id=None,
        number="33 bis",
        base_number=33,
        sub_number=None,
        suffix="bis",
        order_idx=2,
    )
    v1 = insert_article_version(
        conn, article_id=a33, content="v33", paragraphs=["p1", "p2"], valid_from="2020-01-01"
    )
    v2 = insert_article_version(conn, article_id=a33b, content="v33bis", paragraphs=["q1"])
    return lt_id, {"33": v1, "33 bis": v2}


def _seed_ar_fake_law(conn: sqlite3.Connection) -> tuple[int, dict[str, int]]:
    """Insert a fake Arabic source document and delegate tree/article seeding."""
    doc_id = insert_source_document(
        conn,
        source_id=None,
        kind="jo_issue",
        title="FAKE JO AR",
        language="ar",
        url=None,
        local_path=None,
        sha256="fake-ar-sha",
        extraction_method="manual",
        page_count=4,
    )
    lt_id = insert_legal_text(
        conn, ref_key="fake-ar-law", kind="loi", norm_rank=2, source_document_id=doc_id
    )
    _, ver_map = _seed_tree_and_art(conn, lt_id)
    return doc_id, ver_map


def _seed_fr_default_law(conn: sqlite3.Connection) -> dict[str, int]:
    """Insert a fake legal text without source_document and an article with two versions."""
    lt_id = insert_legal_text(
        conn,
        ref_key="fake-law",
        kind="loi",
        norm_rank=2,
        is_consolidated=True,
        snapshot_not_before="2022-01-01",
    )
    a73 = insert_article(
        conn,
        legal_text_id=lt_id,
        unit_id=None,
        number="73-1",
        base_number=73,
        sub_number=1,
        suffix=None,
        order_idx=1,
    )
    v1 = insert_article_version(
        conn,
        article_id=a73,
        content="old",
        paragraphs=["old"],
        valid_from="2020-01-01",
        valid_to="2021-12-31",
    )
    v2 = insert_article_version(
        conn, article_id=a73, content="new", paragraphs=["new1", "new2"], valid_from="2022-01-01"
    )
    return {"v1": v1, "v2": v2}


def test_fetch_version_views_order_duplicates_and_fields(db_path: Path) -> None:
    """Verify field joins, heading_path tree, default fr language, order, and duplicates."""
    conn = connect(db_path)
    try:
        doc_id, ar_ids = _seed_ar_fake_law(conn)
        fr_ids = _seed_fr_default_law(conn)
        conn.commit()
        req = [fr_ids["v2"], ar_ids["33"], 999999, ar_ids["33"], ar_ids["33 bis"]]
        views = fetch_version_views(conn, req)
        assert [v.version_id for v in views] == [
            fr_ids["v2"],
            ar_ids["33"],
            ar_ids["33"],
            ar_ids["33 bis"],
        ]
        assert (views[0].ref, views[0].language, views[0].heading_path) == (
            "fake-law#73-1",
            "fr",
            [],
        )
        assert (views[0].paragraphs, views[0].snapshot_not_before) == (
            ["new1", "new2"],
            "2022-01-01",
        )
        assert (views[1].ref, views[1].language, views[1].source_document_id) == (
            "fake-ar-law#33",
            "ar",
            doc_id,
        )
        assert (views[1].heading_path, views[1].paragraphs, views[1].parallel_ref) == (
            ["T1", "C1", "S1"],
            ["p1", "p2"],
            None,
        )
        assert views[0].abrogated_on is None and views[1].abrogated_on is None
        assert views[3].ref == "fake-ar-law#33 bis"
        assert fetch_version_views(conn, []) == []
    finally:
        conn.close()


def test_fetch_version_views_abrogated_on(db_path: Path) -> None:
    """Verify abrogated_on is None normally and reflects article.abrogated_on when set."""
    conn = connect(db_path)
    try:
        fr_ids = _seed_fr_default_law(conn)
        conn.commit()
        before = fetch_version_views(conn, [fr_ids["v2"]])
        assert before[0].abrogated_on is None
        conn.execute(
            "UPDATE article SET abrogated_on = '2024-05-01' WHERE id = ?;",
            (before[0].article_id,),
        )
        conn.commit()
        after = fetch_version_views(conn, [fr_ids["v2"]])
        assert after[0].abrogated_on == "2024-05-01"
    finally:
        conn.close()


def test_list_version_ids_ordering_filters_and_empty_error(db_path: Path) -> None:
    """Verify ordering, language and ref_key filters, and ValueError on empty filters."""
    conn = connect(db_path)
    try:
        _, ar_ids = _seed_ar_fake_law(conn)
        fr_ids = _seed_fr_default_law(conn)
        conn.commit()
        assert list_version_ids(conn) == [
            ar_ids["33"],
            ar_ids["33 bis"],
            fr_ids["v1"],
            fr_ids["v2"],
        ]
        assert list_version_ids(conn, languages=["ar"]) == [ar_ids["33"], ar_ids["33 bis"]]
        assert list_version_ids(conn, languages=["fr"]) == [fr_ids["v1"], fr_ids["v2"]]
        assert list_version_ids(conn, ref_keys=["fake-law"]) == [fr_ids["v1"], fr_ids["v2"]]
        assert list_version_ids(conn, languages=["ar"], ref_keys=["fake-law"]) == []
        with pytest.raises(ValueError):
            list_version_ids(conn, languages=[])
        with pytest.raises(ValueError):
            list_version_ids(conn, ref_keys=())
    finally:
        conn.close()


def test_fetch_version_views_batching_over_600_ids(db_path: Path) -> None:
    """Verify queries with 600 version ids cross batch boundaries without losing order."""
    conn = connect(db_path)
    try:
        lt_id = insert_legal_text(conn, ref_key="fake-batch", kind="loi", norm_rank=2)
        vids: list[int] = []
        for idx in range(1, 601):
            aid = insert_article(
                conn,
                legal_text_id=lt_id,
                unit_id=None,
                number=str(idx),
                base_number=idx,
                sub_number=None,
                suffix=None,
                order_idx=idx,
            )
            vids.append(
                insert_article_version(
                    conn, article_id=aid, content=f"B{idx}", paragraphs=[f"B{idx}"]
                )
            )
        conn.commit()
        reversed_ids = list(reversed(vids))
        views = fetch_version_views(conn, reversed_ids)
        assert [v.version_id for v in views] == reversed_ids
    finally:
        conn.close()


def _seed_rel_articles(conn: sqlite3.Connection) -> tuple[int, int, int, int, int]:
    """Insert synthetic legal texts and two articles for relation filtering tests."""
    src_t = insert_legal_text(conn, ref_key="fake-mod", kind="loi", norm_rank=2)
    tgt_t = insert_legal_text(conn, ref_key="fake-base", kind="loi", norm_rank=2)
    oth_t = insert_legal_text(conn, ref_key="fake-other", kind="decret_executif", norm_rank=3)
    a1 = insert_article(
        conn,
        legal_text_id=tgt_t,
        unit_id=None,
        number="10",
        base_number=10,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    a2 = insert_article(
        conn,
        legal_text_id=tgt_t,
        unit_id=None,
        number="11",
        base_number=11,
        sub_number=None,
        suffix=None,
        order_idx=2,
    )
    return src_t, tgt_t, oth_t, a1, a2


def _seed_rel_edges(
    conn: sqlite3.Connection, src_t: int, tgt_t: int, oth_t: int, a1: int, a2: int
) -> tuple[int, int]:
    """Insert matching and non-matching text_relation rows for a1."""
    specs = [
        (src_t, None, a1, "modifies", "2021-01-01", "Art 10 mod", "validated"),
        (oth_t, tgt_t, None, "applies", None, "Text wide", "proposed"),
        (src_t, tgt_t, a2, "cites", None, None, "proposed"),
        (src_t, oth_t, None, "applies", None, None, "proposed"),
    ]
    ids = [
        insert_text_relation(
            conn,
            from_text_id=f_id,
            to_text_id=t_id,
            to_article_id=art_id,
            relation_type=rtype,
            effective_date=edate,
            evidence_snippet=snip,
            status=status,
        )
        for f_id, t_id, art_id, rtype, edate, snip, status in specs
    ]
    conn.commit()
    return ids[0], ids[1]


def test_fetch_text_relations_for_article_filters_joins_and_orders(
    repo_db: sqlite3.Connection,
) -> None:
    """Verify article-targeted and text-wide incoming relations are joined and ordered."""
    src_t, tgt_t, oth_t, a1, a2 = _seed_rel_articles(repo_db)
    r1, r2 = _seed_rel_edges(repo_db, src_t, tgt_t, oth_t, a1, a2)
    rels = fetch_text_relations_for_article(repo_db, a1)
    assert [r.id for r in rels] == [r1, r2]
    assert rels[0].from_ref_key == "fake-mod" and rels[0].to_ref_key == "fake-base"
    assert rels[0].to_article_ref == "fake-base#10" and rels[0].status == "validated"
    assert rels[1].from_ref_key == "fake-other" and rels[1].to_ref_key == "fake-base"
    assert rels[1].to_article_ref is None
    assert fetch_text_relations_for_article(repo_db, 999999) == []


def test_list_version_keys_order_filters_and_hash(db_path: Path) -> None:
    """Verify list_version_keys returns (vid, ref, lang, hash) in order and validates filters."""
    conn = connect(db_path)
    try:
        _, ar_ids = _seed_ar_fake_law(conn)
        fr_ids = _seed_fr_default_law(conn)
        conn.commit()
        all_keys = list_version_keys(conn)
        assert all_keys == [
            (ar_ids["33"], "fake-ar-law#33", "ar", content_hash("v33")),
            (ar_ids["33 bis"], "fake-ar-law#33 bis", "ar", content_hash("v33bis")),
            (fr_ids["v1"], "fake-law#73-1", "fr", content_hash("old")),
            (fr_ids["v2"], "fake-law#73-1", "fr", content_hash("new")),
        ]
        assert list_version_keys(conn, languages=["fr"]) == all_keys[2:]
        assert list_version_keys(conn, languages=("ar",)) == all_keys[:2]
        with pytest.raises(ValueError, match="languages"):
            list_version_keys(conn, languages=[])
    finally:
        conn.close()


def test_article_embedding_crud(db_path: Path) -> None:
    """Verify upsert, overwrite, load order, count and delete on article_embedding."""
    conn = connect(db_path)
    try:
        fr_ids = _seed_fr_default_law(conn)
        _, ar_ids = _seed_ar_fake_law(conn)
        conn.commit()
        v1, v2, v_ar = fr_ids["v1"], fr_ids["v2"], ar_ids["33"]
        assert count_article_embeddings(conn, "fake-m") == 0
        assert load_article_embeddings(conn, "fake-m") == []
        assert count_embeddings_by_model(conn) == []
        b1, b2, b_ar = b"\x01" * 16, b"\x02" * 16, b"\x03" * 16
        upsert_article_embedding(conn, version_id=v2, model="fake-m", dim=4, vector=b2)
        upsert_article_embedding(conn, version_id=v1, model="fake-m", dim=4, vector=b1)
        upsert_article_embedding(conn, version_id=v_ar, model="other-m", dim=2, vector=b"\x04" * 8)
        conn.commit()
        assert count_article_embeddings(conn, "fake-m") == 2
        assert load_article_embeddings(conn, "fake-m") == sorted([(v1, b1), (v2, b2)])
        assert count_embeddings_by_model(conn) == [("fake-m", 4, 2), ("other-m", 2, 1)]
        upsert_article_embedding(conn, version_id=v1, model="fake-m", dim=4, vector=b_ar)
        conn.commit()
        assert dict(load_article_embeddings(conn, "fake-m"))[v1] == b_ar
        assert delete_article_embeddings(conn, "fake-m") == 2
        conn.commit()
        assert count_article_embeddings(conn, "fake-m") == 0
        assert count_article_embeddings(conn, "other-m") == 1
    finally:
        conn.close()


def test_article_embedding_validation(db_path: Path) -> None:
    """Verify upsert_article_embedding rejects mismatched byte length and non-positive dim."""
    conn = connect(db_path)
    try:
        v1 = _seed_fr_default_law(conn)["v1"]
        conn.commit()
        with pytest.raises(ValueError, match="dim \\* 4"):
            upsert_article_embedding(
                conn, version_id=v1, model="fake-m", dim=4, vector=b"\x00" * 12
            )
        with pytest.raises(ValueError, match="positive integer"):
            upsert_article_embedding(conn, version_id=v1, model="fake-m", dim=0, vector=b"")
    finally:
        conn.close()


def test_qa_test_list_and_resolve_ids(repo_db: sqlite3.Connection) -> None:
    """Verify list_qa_tests split filtering, Arabic detection, and resolve_qa_test_ids."""
    import json

    q1 = EvalQuestion(
        external_id="Q001",
        question="Fake French question?",
        language="fr",
        level="direct",
        split="dev",
        expected_article_refs=["fake-law#1"],
    )
    q2 = EvalQuestion(
        external_id="Q002",
        question="سؤال تجريبي؟",
        language="ar",
        level="direct",
        split="heldout",
        expected_article_refs=["fake-ar#1"],
    )
    q3 = EvalQuestion(
        external_id="Q003",
        question="Fake refusal?",
        language="fr",
        level="out_of_scope",
        split="dev",
        should_refuse=True,
    )
    save_qa_tests(
        repo_db,
        [
            (q1, q1.expected_article_refs),
            (q2, q2.expected_article_refs),
            (q3, []),
        ],
    )
    repo_db.commit()

    all_qs = list_qa_tests(repo_db)
    assert [q.external_id for q in all_qs] == ["Q001", "Q002", "Q003"]
    assert all_qs[1].language == "ar"
    assert [q.external_id for q in list_qa_tests(repo_db, split="dev")] == ["Q001", "Q003"]
    assert [q.external_id for q in list_qa_tests(repo_db, split="heldout")] == ["Q002"]
    with pytest.raises(ValueError, match="Invalid split"):
        list_qa_tests(repo_db, split="all")

    id_map = resolve_qa_test_ids(repo_db, ["Q003", "Q001", "MISSING"])
    assert set(id_map) == {"Q001", "Q003"}
    assert resolve_qa_test_ids(repo_db, []) == {}
    assert json.loads('["fake-law#1"]') == all_qs[0].expected_article_refs


def test_qa_run_and_qa_result_round_trip(repo_db: sqlite3.Connection) -> None:
    """Verify insert_qa_run, insert_qa_results, list_qa_runs, fetch_qa_run, and fetch_qa_results."""
    import json

    q1 = EvalQuestion(
        external_id="Q001",
        question="Fake French?",
        language="fr",
        level="direct",
        split="dev",
        expected_article_refs=["fake-law#1"],
    )
    q2 = EvalQuestion(
        external_id="Q002",
        question="Fake refusal?",
        language="fr",
        level="out_of_scope",
        split="dev",
        should_refuse=True,
    )
    q3 = EvalQuestion(
        external_id="Q003",
        question="Fake heldout?",
        language="fr",
        level="direct",
        split="heldout",
        expected_article_refs=["fake-law#2"],
    )
    save_qa_tests(repo_db, [(q1, q1.expected_article_refs), (q2, []), (q3, ["fake-law#2"])])
    repo_db.commit()
    ids = resolve_qa_test_ids(repo_db, ["Q001", "Q002", "Q003"])

    run1 = insert_qa_run(
        repo_db,
        config_json=json.dumps({"name": "dev-bm25", "retriever": "bm25", "split": "dev"}),
        split="dev",
        llm_calls=0,
        notes="baseline",
    )
    inserted = insert_qa_results(
        repo_db,
        run1,
        [
            {
                "test_id": ids["Q001"],
                "retrieved_refs": ["fake-law#1", "fake-law#2"],
                "rank_of_expected": 1,
                "answer_json": json.dumps({"answer_status": "retrieval_only", "llm_calls": 0}),
                "citation_valid": None,
                "refused": False,
                "status": "ok",
                "score": 1.0,
            },
            {
                "test_id": ids["Q002"],
                "retrieved_refs": [],
                "rank_of_expected": None,
                "answer_json": json.dumps({"answer_status": "refused", "llm_calls": 0}),
                "citation_valid": True,
                "refused": True,
                "status": "skipped",
                "score": None,
            },
        ],
    )
    assert inserted == 2
    assert insert_qa_results(repo_db, run1, []) == 0

    run2 = insert_qa_run(
        repo_db,
        config_json=json.dumps({"name": "all-hybrid", "retriever": "hybrid", "split": "all"}),
        split=None,
        llm_calls=3,
    )
    repo_db.commit()

    runs = list_qa_runs(repo_db)
    assert [r["id"] for r in runs] == [run2, run1]
    assert runs[0]["split"] is None and runs[0]["total_questions"] == 0
    assert runs[1]["ok_count"] == 1 and runs[1]["skipped_count"] == 1
    assert runs[1]["failed_count"] == 0 and runs[1]["notes"] == "baseline"
    assert len(list_qa_runs(repo_db, split="dev")) == 1

    fetched_run = fetch_qa_run(repo_db, run1)
    assert fetched_run is not None and fetched_run["config"]["retriever"] == "bm25"
    assert fetch_qa_run(repo_db, 999999) is None

    res = fetch_qa_results(repo_db, run1)
    assert [r["external_id"] for r in res] == ["Q001", "Q002"]
    assert res[0]["retrieved_refs"] == ["fake-law#1", "fake-law#2"]
    assert res[0]["citation_valid"] is None and res[0]["refused"] is False
    assert res[1]["citation_valid"] is True and res[1]["refused"] is True
    assert res[1]["status"] == "skipped" and res[1]["should_refuse"] is True

    with pytest.raises(ValueError, match="Invalid split"):
        insert_qa_run(repo_db, config_json="{}", split="all", llm_calls=0)
    with pytest.raises(ValueError, match="non-negative"):
        insert_qa_run(repo_db, config_json="{}", split="dev", llm_calls=-1)
    with pytest.raises(ValueError, match="positive integer"):
        list_qa_runs(repo_db, limit=0)


def test_library_and_corpus_read_helpers(repo_db: sqlite3.Connection) -> None:
    """Verify library/corpus helpers: sources, texts, units, articles, stats and relations."""
    from app.common.repository import (
        fetch_corpus_stats,
        fetch_legal_text_by_ref,
        fetch_source_document,
        fetch_text_relations_for_text,
        list_articles_for_text,
        list_legal_texts,
        list_sources,
        list_structural_units,
    )

    src_id = get_or_create_source(repo_db, name="JORADP", base_url="https://www.joradp.dz")
    doc_fr = insert_source_document(
        repo_db,
        source_id=src_id,
        kind="jo_issue",
        title="JO FR",
        language="fr",
        url=None,
        local_path=None,
        sha256="a" * 64,
        jo_year=2025,
        jo_number="01",
        extraction_method="text_layer",
        page_count=1,
    )
    doc_ar = insert_source_document(
        repo_db,
        source_id=src_id,
        kind="jo_issue",
        title="JO AR",
        language="ar",
        url=None,
        local_path=None,
        sha256="b" * 64,
        extraction_method="text_layer",
        page_count=1,
    )
    t_loi = insert_legal_text(
        repo_db,
        ref_key="loi-fake-01",
        source_document_id=doc_fr,
        kind="loi",
        number="01-01",
        date_signed="2025-01-01",
        title="Fake Labour Act",
        norm_rank=2,
    )
    t_dec = insert_legal_text(
        repo_db,
        ref_key="dec-fake-02",
        source_document_id=doc_ar,
        kind="decret_executif",
        number="02-02",
        date_signed="2025-02-01",
        title="Fake Decree",
        norm_rank=3,
    )
    chap = insert_structural_unit(
        repo_db,
        legal_text_id=t_loi,
        parent_id=None,
        level=1,
        label="Chapitre I",
        order_idx=0,
    )
    art10 = insert_article(
        repo_db,
        legal_text_id=t_loi,
        unit_id=chap,
        number="10",
        base_number=10,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    art2 = insert_article(
        repo_db,
        legal_text_id=t_loi,
        unit_id=chap,
        number="2",
        base_number=2,
        sub_number=None,
        suffix=None,
        order_idx=0,
    )
    v2 = insert_article_version(
        repo_db,
        article_id=art2,
        content="Article 2",
        paragraphs=["Article 2"],
        valid_from="2025-01-01",
    )
    insert_article_version(
        repo_db,
        article_id=art10,
        content="Article 10",
        paragraphs=["Article 10"],
        valid_from="2025-01-01",
    )
    insert_text_relation(
        repo_db,
        from_text_id=t_dec,
        to_article_id=art2,
        relation_type="applies",
        status="validated",
    )
    rebuild_fts(repo_db)
    upsert_article_embedding(
        repo_db, version_id=v2, model="fake-embed", vector=b"\x00\x00\x80\x3f", dim=1
    )
    repo_db.commit()

    sources = list_sources(repo_db)
    assert sources[0]["name"] == "JORADP" and sources[0]["document_count"] == 2
    sdoc = fetch_source_document(repo_db, doc_fr)
    assert sdoc is not None and sdoc["source_name"] == "JORADP"
    assert fetch_source_document(repo_db, 999999) is None

    items, total = list_legal_texts(repo_db, kind="loi", language="fr")
    assert total == 1 and items[0]["ref_key"] == "loi-fake-01" and items[0]["article_count"] == 2
    all_items, all_total = list_legal_texts(repo_db, limit=1, offset=1)
    assert all_total == 2 and len(all_items) == 1
    with pytest.raises(ValueError):
        list_legal_texts(repo_db, limit=0)
    with pytest.raises(ValueError):
        list_legal_texts(repo_db, language="es")

    detail = fetch_legal_text_by_ref(repo_db, "loi-fake-01")
    assert detail is not None and detail["sha256"] == "a" * 64 and detail["is_stub"] is False
    assert fetch_legal_text_by_ref(repo_db, "missing-key") is None

    units = list_structural_units(repo_db, t_loi)
    assert len(units) == 1 and units[0]["label"] == "Chapitre I"
    arts = list_articles_for_text(repo_db, t_loi)
    assert [a["number"] for a in arts] == ["2", "10"]
    assert arts[0]["heading_path"] == ["Chapitre I"]

    rels = fetch_text_relations_for_text(repo_db, t_loi)
    assert len(rels) == 1 and rels[0].to_article_ref == "loi-fake-01#2"

    stats = fetch_corpus_stats(repo_db)
    assert stats["legal_texts"] == 2 and stats["articles"] == 2
    assert stats["fts_rows"] == 2 and stats["embedding_models"] == {"fake-embed": 1}


def test_inspect_db_health_states(tmp_path: Path) -> None:
    """Verify inspect_db_health reports missing, healthy, missing FTS/embeddings and locked DB."""
    from contextlib import closing

    from app.common.repository import inspect_db_health

    missing = tmp_path / "nope.sqlite"
    res_missing = inspect_db_health(missing)
    assert res_missing["db_exists"] is False and res_missing["keyword_index_ok"] is False

    db_path = tmp_path / "health.sqlite"
    db_init(db_path)
    with closing(connect(db_path)) as conn:
        src = get_or_create_source(conn, name="S", base_url="https://example.invalid")
        doc = insert_source_document(
            conn,
            source_id=src,
            kind="jo_issue",
            title="D",
            language="fr",
            url=None,
            local_path=None,
            sha256="c" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        tid = insert_legal_text(
            conn, ref_key="loi-h-1", source_document_id=doc, kind="loi", title="L", norm_rank=2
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
            conn, article_id=aid, content="Text", paragraphs=["Text"], valid_from="2025-01-01"
        )
        rebuild_fts(conn)
        upsert_article_embedding(conn, version_id=vid, model="m", vector=b"\x01\x02\x03\x04", dim=1)
        conn.commit()

    ok = inspect_db_health(db_path)
    assert ok["db_exists"] is True and ok["db_locked"] is False
    assert ok["keyword_index_ok"] is True and ok["meaning_index_ok"] is True

    locker = sqlite3.connect(str(db_path))
    locker.execute("BEGIN EXCLUSIVE;")
    locker.execute("UPDATE source SET name = 'S2';")
    locked = inspect_db_health(db_path)
    locker.rollback()
    locker.close()
    assert locked["db_exists"] is True and locked["db_locked"] is True

    with closing(connect(db_path)) as conn:
        delete_article_embeddings(conn, "m")
        conn.execute("DROP TABLE fts_article;")
        conn.commit()

    degraded = inspect_db_health(db_path)
    assert degraded["keyword_index_ok"] is False and degraded["meaning_index_ok"] is False


def test_list_corpus_languages_and_multilingual_qa_tests(repo_db: sqlite3.Connection) -> None:
    """Verify list_corpus_languages reflects indexed editions and list_qa_tests infers 'en'."""
    assert list_corpus_languages(repo_db) == set()
    src = get_or_create_source(repo_db, name="fake-src")
    doc_fr = insert_source_document(
        repo_db,
        source_id=src,
        kind="jo_issue",
        language="fr",
        title="Doc FR",
        url=None,
        local_path=None,
        sha256="1" * 64,
        extraction_method="text_layer",
        page_count=1,
    )
    lt_fr = insert_legal_text(
        repo_db, ref_key="fake-fr", source_document_id=doc_fr, kind="loi", norm_rank=2
    )
    a_fr = insert_article(
        repo_db,
        legal_text_id=lt_fr,
        unit_id=None,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    insert_article_version(repo_db, article_id=a_fr, content="Texte", paragraphs=["Texte"])
    assert list_corpus_languages(repo_db) == {"fr"}

    doc_ar = insert_source_document(
        repo_db,
        source_id=src,
        kind="jo_issue",
        language="ar",
        title="Doc AR",
        url=None,
        local_path=None,
        sha256="2" * 64,
        extraction_method="ocr",
        page_count=1,
    )
    lt_ar = insert_legal_text(
        repo_db, ref_key="fake-ar", source_document_id=doc_ar, kind="loi", norm_rank=2
    )
    a_ar = insert_article(
        repo_db,
        legal_text_id=lt_ar,
        unit_id=None,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    insert_article_version(repo_db, article_id=a_ar, content="نص", paragraphs=["نص"])
    assert list_corpus_languages(repo_db) == {"fr", "ar"}

    q_en = EvalQuestion(
        external_id="QEN1",
        question="What is the maximum probation period under labor law?",
        language="en",
        level="direct",
        split="dev",
        expected_article_refs=["fake-fr#1"],
    )
    save_qa_tests(repo_db, [(q_en, q_en.expected_article_refs)])
    repo_db.commit()
    loaded = list_qa_tests(repo_db, split="dev")
    assert loaded[0].external_id == "QEN1"
    assert loaded[0].language == "en"
