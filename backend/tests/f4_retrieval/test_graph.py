"""Unit tests for Feature F4.5 legal knowledge graph traversal and norm ranking."""

import json
import sqlite3
from pathlib import Path

import pytest

from app.common.migrate import apply_migrations
from app.common.models import RetrievedArticle
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_text_relation,
)
from app.f4_retrieval.graph import GraphService


def _init_test_corpus(db_path: Path) -> tuple[int, int, int, int, int]:
    """Seed test corpus with loi, decret, circulaire and relation edges."""
    migrations_dir = Path(__file__).resolve().parents[2] / "migrations"
    conn = sqlite3.connect(db_path)
    apply_migrations(conn, migrations_dir)

    t_loi = insert_legal_text(conn, ref_key="loi-90-11", kind="loi", norm_rank=2)
    t_mod = insert_legal_text(conn, ref_key="loi-91-29", kind="loi", norm_rank=2)
    t_dec = insert_legal_text(
        conn, ref_key="decret-executif-91-05", kind="decret_executif", norm_rank=3
    )
    t_circ = insert_legal_text(conn, ref_key="circulaire-1995-02", kind="circulaire", norm_rank=5)

    # Articles
    a_loi_12 = insert_article(
        conn,
        legal_text_id=t_loi,
        unit_id=None,
        number="12",
        base_number=12,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    insert_article_version(
        conn,
        article_id=a_loi_12,
        content="Le contrat de travail est conclu pour une duree indeterminee.",
        paragraphs=["Le contrat de travail est conclu pour une duree indeterminee."],
        valid_from="1990-04-21",
        valid_to=None,
    )

    a_mod_1 = insert_article(
        conn,
        legal_text_id=t_mod,
        unit_id=None,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    insert_article_version(
        conn,
        article_id=a_mod_1,
        content="L'article 12 de la loi 90-11 est modifie.",
        paragraphs=["L'article 12 de la loi 90-11 est modifie."],
        valid_from="1991-12-21",
        valid_to=None,
    )

    a_dec_2 = insert_article(
        conn,
        legal_text_id=t_dec,
        unit_id=None,
        number="2",
        base_number=2,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    insert_article_version(
        conn,
        article_id=a_dec_2,
        content="Prescriptions d'hygiene et de securite.",
        paragraphs=["Prescriptions d'hygiene et de securite."],
        valid_from="1991-01-19",
        valid_to=None,
    )

    # Relations
    # 1. loi-91-29 modifies loi-90-11#12
    insert_text_relation(
        conn,
        from_text_id=t_mod,
        to_text_id=t_loi,
        to_article_id=a_loi_12,
        relation_type="modifies",
        effective_date="1991-12-21",
        evidence_snippet="Art 1 modifie art 12",
        status="validated",
    )
    # 2. decret-executif-91-05 applies loi-90-11 (text-wide)
    insert_text_relation(
        conn,
        from_text_id=t_dec,
        to_text_id=t_loi,
        to_article_id=None,
        relation_type="applies",
        effective_date="1991-01-19",
        evidence_snippet="Pris pour l'application de la loi 90-11",
        status="validated",
    )
    # 3. Future relation (for as_of testing)
    insert_text_relation(
        conn,
        from_text_id=t_dec,
        to_text_id=t_loi,
        to_article_id=a_loi_12,
        relation_type="completes",
        effective_date="2030-01-01",
        evidence_snippet="Future modification",
        status="validated",
    )
    conn.commit()
    conn.close()
    return t_loi, t_mod, t_dec, t_circ, a_loi_12


def test_neighbors_traversal(tmp_path: Path) -> None:
    """GraphService.neighbors finds incoming and outgoing relations touching article."""
    db_file = tmp_path / "graph.sqlite"
    _init_test_corpus(db_file)

    service = GraphService(db_file)
    rels = service.neighbors("loi-90-11#12")
    assert len(rels) == 3
    # Verify canonical ref keys and text-wide incoming relation
    from_keys = {r.from_ref_key for r in rels}
    assert "loi-91-29" in from_keys
    assert "decret-executif-91-05" in from_keys
    text_wide = [r for r in rels if r.to_article_ref is None]
    assert len(text_wide) == 1
    assert text_wide[0].from_ref_key == "decret-executif-91-05"

    # Unknown article returns empty list
    assert service.neighbors("loi-90-11#9999") == []

    # Invalid ref raises ValueError
    with pytest.raises(ValueError):
        service.neighbors("invalid_ref_without_hash")


def test_graph_expand_adds_related_texts_and_respects_as_of(tmp_path: Path) -> None:
    """GraphService.expand retrieves applying/modifying texts and respects as_of cutoff."""
    db_file = tmp_path / "graph.sqlite"
    _init_test_corpus(db_file)

    service = GraphService(db_file)
    hit = RetrievedArticle(
        version_id=1,
        ref="loi-90-11#12",
        language="fr",
        rank=1,
        score=0.9,
        found_by=["bm25"],
    )

    # 1. Expansion as of 1995 includes 1991 texts but excludes future 2030 relation
    added_1995 = service.expand([hit], as_of="1995-01-01")
    added_refs = {a.ref for a in added_1995}
    assert "loi-91-29#1" in added_refs
    for a in added_1995:
        assert a.found_by == ["graph"]
        assert a.rank > hit.rank

    # 2. Expansion before 1991 (1990-05-01) excludes 1991 modifications
    added_1990 = service.expand([hit], as_of="1990-05-01")
    assert len(added_1990) == 0


def test_rank_by_norm_orders_hierarchy_and_records_conflicts(tmp_path: Path) -> None:
    """Lex superior orders higher norms first and generates explicit ConflictNotes."""
    db_file = tmp_path / "graph.sqlite"
    _init_test_corpus(db_file)

    service = GraphService(db_file)

    # Retrieved set in inverted order: circulaire (5), decret (3), loi (2)
    item_circ = RetrievedArticle(
        version_id=4,
        ref="circulaire-1995-02#1",
        language="fr",
        rank=1,
        score=0.95,
        found_by=["bm25"],
    )
    item_dec = RetrievedArticle(
        version_id=3,
        ref="decret-executif-91-05#2",
        language="fr",
        rank=2,
        score=0.85,
        found_by=["bm25"],
    )
    item_loi = RetrievedArticle(
        version_id=1,
        ref="loi-90-11#12",
        language="fr",
        rank=3,
        score=0.75,
        found_by=["bm25"],
    )

    ranked, conflicts = service.rank_by_norm([item_circ, item_dec, item_loi])

    # 1. Ranks reordered: loi (rank 1), decret (rank 2), circulaire (rank 3)
    assert [r.ref for r in ranked] == [
        "loi-90-11#12",
        "decret-executif-91-05#2",
        "circulaire-1995-02#1",
    ]
    assert [r.rank for r in ranked] == [1, 2, 3]

    # 2. Conflicts recorded
    assert len(conflicts) >= 2
    # Verify circulaire special reason
    circ_conflicts = [c for c in conflicts if c.lower_ref == "circulaire-1995-02#1"]
    assert len(circ_conflicts) >= 1
    assert "administrative interpretation only" in circ_conflicts[0].reason


def _init_fake_export_corpus(db_path: Path) -> None:
    """Seed an obviously fake toy corpus for graph export and triple export tests."""
    migrations_dir = Path(__file__).resolve().parents[2] / "migrations"
    conn = sqlite3.connect(db_path)
    apply_migrations(conn, migrations_dir)

    t_base = insert_legal_text(conn, ref_key="loi-fake-01", kind="loi", norm_rank=2)
    t_mod = insert_legal_text(conn, ref_key="loi-fake-02", kind="loi", norm_rank=2)
    t_dec = insert_legal_text(conn, ref_key="decret-fake-03", kind="decret_executif", norm_rank=3)

    a_base = insert_article(
        conn,
        legal_text_id=t_base,
        unit_id=None,
        number="1",
        base_number=1,
        sub_number=None,
        suffix=None,
        order_idx=1,
    )
    insert_article_version(
        conn,
        article_id=a_base,
        content="[FAKE] Base toy article text.",
        paragraphs=["[FAKE] Base toy article text."],
        valid_from="2000-01-01",
        valid_to=None,
    )

    insert_text_relation(
        conn,
        from_text_id=t_mod,
        to_text_id=t_base,
        to_article_id=a_base,
        relation_type="modifies",
        effective_date="2001-01-01",
        evidence_snippet="[FAKE] Toy law 02 modifies toy law 01.",
        status="validated",
    )
    insert_text_relation(
        conn,
        from_text_id=t_dec,
        to_text_id=t_base,
        to_article_id=None,
        relation_type="applies",
        effective_date="2002-01-01",
        evidence_snippet="[FAKE] Toy decree 03 applies toy law 01.",
        status="validated",
    )
    conn.commit()
    conn.close()


def test_export_resolves_all_nodes_without_dangling_stubs(tmp_path: Path) -> None:
    """GraphService._export_graph guarantees all edge endpoints exist in nodes on fake toy data."""
    db_file = tmp_path / "graph_fake.sqlite"
    _init_fake_export_corpus(db_file)

    service = GraphService(db_file)
    graph_data = service._export_graph()

    node_ids = {n.id for n in graph_data.nodes}
    assert {"loi-fake-01", "loi-fake-02", "decret-fake-03"}.issubset(node_ids)
    for edge in graph_data.edges:
        assert edge.source in node_ids, f"Dangling edge source {edge.source}"
        assert edge.target in node_ids, f"Dangling edge target {edge.target}"


def test_export_triples_returns_sourced_legal_sentences(tmp_path: Path) -> None:
    """GraphService.export_triples produces triples from fake toy DB and quarantined fixture."""
    db_file = tmp_path / "graph_fake.sqlite"
    _init_fake_export_corpus(db_file)

    service = GraphService(db_file)
    triples = service.export_triples()
    assert len(triples) == 2
    for t in triples:
        assert "subject" in t and "predicate" in t and "object" in t
        assert t["status"] == "validated"
        assert "[FAKE]" in t["evidence"]

    # Committed fixture fallback has 10 draft-unverified + 15 validated preamble triples
    empty_service = GraphService(tmp_path / "nonexistent.sqlite")
    fixture_triples = empty_service.export_triples()
    assert len(fixture_triples) == 25
    predicates = {t["predicate"] for t in fixture_triples}
    assert len(predicates) <= 6
    assert predicates.issubset({"modifies", "abrogates", "completes", "applies", "cites"})
    for t in fixture_triples:
        assert t["status"] in ("draft-unverified", "pending-student-review", "validated")
        snippet = t.get("evidence_snippet") or t.get("evidence")
        assert snippet, f"Missing evidence sentence in triple {t}"


def test_validated_triples_require_verified_corpus_provenance() -> None:
    """Validated and pending-student-review triples must match exact cited repository lines."""
    repo_root = Path(__file__).resolve().parents[3]
    fixture_path = repo_root / "data" / "fixtures" / "legal_graph_triples.json"
    assert fixture_path.is_file()

    def _norm_ws(text: str) -> str:
        return " ".join(text.split())

    visa_openers = ("بناء على", "وبمقتضى")
    triples = json.loads(fixture_path.read_text(encoding="utf-8"))
    for t in triples:
        status = t.get("status")
        assert status in ("validated", "pending-student-review", "draft", "draft-unverified")
        if status in ("validated", "pending-student-review"):
            source = t.get("source", "")
            assert source, f"{status} triple {t['subject']} -> {t['object']} lacks source"
            assert "UNVERIFIED" not in source, f"{status} triple marked with UNVERIFIED: {t}"
            parts = source.split(":line ")
            assert len(parts) == 2, f"Expected '<file>:line <num[-end]>', got {source}"
            fpath = repo_root / parts[0]
            assert fpath.is_file(), f"Referenced source file does not exist: {fpath}"
            line_spec = parts[1].strip()
            if "-" in line_spec:
                start_s, end_s = line_spec.split("-", 1)
                start_no, end_no = int(start_s), int(end_s)
            else:
                start_no = end_no = int(line_spec)
            lines = fpath.read_text(encoding="utf-8").splitlines()
            assert 1 <= start_no <= end_no <= len(lines), (
                f"Line range {start_no}-{end_no} out of bounds for {fpath}"
            )
            cited_text = _norm_ws(" ".join(lines[start_no - 1 : end_no]))
            raw_snippet = t.get("evidence_snippet") or t.get("evidence", "")
            snippet = _norm_ws(raw_snippet)
            assert snippet == cited_text, (
                f"{status} triple snippet does not match {source}: {snippet!r} != {cited_text!r}"
            )
            if status == "validated" and t.get("source_kind") == "ocr_reference_visa":
                stripped = snippet[2:] if snippet.startswith("- ") else snippet
                assert stripped.startswith(visa_openers), (
                    f"Validated visa triple {t['object']} must start with visa opener: {snippet!r}"
                )
                assert t.get("validation_rule") == "exact_line_and_visa_opener"


def test_ocr_reference_visa_triples_use_cites_predicate() -> None:
    """Every ocr_reference_visa preamble triple (validated or pending) must use 'cites'."""
    repo_root = Path(__file__).resolve().parents[3]
    fixture_path = repo_root / "data" / "fixtures" / "legal_graph_triples.json"
    triples = json.loads(fixture_path.read_text(encoding="utf-8"))
    visa_triples = [t for t in triples if t.get("source_kind") == "ocr_reference_visa"]
    assert len(visa_triples) == 15
    for t in visa_triples:
        assert t.get("predicate") == "cites", (
            f"Visa triple {t['subject']} -> {t['object']} has predicate {t.get('predicate')!r}"
        )
        assert t.get("status") in ("validated", "pending-student-review")
