"""Tests for F4.6 retrieval comparison CLI using FAKE DB and FAKE retrievers."""

from __future__ import annotations

import json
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
)
from app.f4_retrieval import compare
from app.f4_retrieval.dense import EmbedderUnavailable, EmbeddingsMissing
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.retriever import Retriever


def _insert_five_versions(conn, law_id: int) -> list[int]:
    """Insert 5 synthetic article versions into law_id."""
    vids: list[int] = []
    for idx in range(1, 6):
        aid = insert_article(
            conn,
            legal_text_id=law_id,
            unit_id=None,
            number=str(idx),
            base_number=idx,
            sub_number=None,
            suffix=None,
            order_idx=idx,
        )
        vids.append(
            insert_article_version(
                conn, article_id=aid, content=f"Texte {idx}", paragraphs=[f"Texte {idx}"]
            )
        )
    return vids


def _seed_compare_db(tmp_path: Path) -> tuple[Path, list[int]]:
    """Create a FAKE SQLite DB with 5 synthetic French articles and return version IDs."""
    db_file = tmp_path / "compare_fake.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        doc_id = insert_source_document(
            conn,
            source_id=get_or_create_source(conn, name="fake-src"),
            kind="consolidated_text",
            title="Fake Doc",
            language="fr",
            url=None,
            local_path=None,
            sha256="e" * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        law_id = insert_legal_text(
            conn, ref_key="fake-law", kind="loi", norm_rank=2, source_document_id=doc_id
        )
        vids = _insert_five_versions(conn, law_id)
        conn.commit()
        return db_file, vids
    finally:
        conn.close()


def _hit(method: str, vid: int, rank: int) -> RetrievedArticle:
    """Construct a FAKE RetrievedArticle for a given version_id and rank."""
    return RetrievedArticle(
        version_id=vid,
        ref=f"fake-law#{vid}",
        language="fr",
        rank=rank,
        score=1.0 / rank,
        found_by=[method],
        method_scores={method: 1.0 / rank},
        method_ranks={method: rank},
        snippet=f"Texte {vid}",
    )


class _MappingFakeRetriever:
    """FAKE retriever mapping question text to fixed RetrievedArticle lists or error."""

    def __init__(
        self,
        name: str,
        mapping: dict[str, list[int]] | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self.name = name
        self.mapping = mapping or {}
        self.error = error

    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Return fixed hits for query or raise configured error."""
        del as_of, languages
        if self.error is not None:
            raise self.error
        ids = self.mapping.get(query, [])[:k]
        return [_hit(self.name, vid, pos) for pos, vid in enumerate(ids, start=1)]


def _q(
    qid: int,
    question: str,
    level: str,
    expected: list[int],
    *,
    as_of_date: str | None = None,
    should_refuse: bool = False,
) -> dict[str, object]:
    """Build one testset dictionary matching f7_3_testset schema."""
    return {
        "id": qid,
        "question": question,
        "level": level,
        "expected_version_ids": expected,
        "as_of_date": as_of_date,
        "should_refuse": should_refuse,
    }


def _write_fake_questions(path: Path, vids: list[int]) -> None:
    """Write 4 scorable French questions plus 1 Arabic, 1 dated and 1 refusal question."""
    v1, v2, v3, v4, _ = vids
    items = [
        _q(1, "q1?", "direct", [v1]),
        _q(2, "q2?", "direct", [v2]),
        _q(3, "q3?", "combined", [v3]),
        _q(4, "q4?", "practical", [v4]),
        _q(5, "ما هي شمس قمر؟", "direct", [v1]),
        _q(6, "dated?", "direct", [v1], as_of_date="1995-01-01"),
        _q(7, "refuse?", "practical", [], should_refuse=True),
    ]
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")


def _fake_compare_factory(vids: list[int]):
    """Build fake retriever factory for compare CLI verification."""
    v1, v2, v3, v4, v5 = vids
    bm25_map = {"q1?": [v1, v2, v3], "q2?": [v1, v3, v2], "q3?": [v1, v2, v4], "q4?": [v1, v4, v2]}
    hyb_map = {
        "q1?": [v1, v2, v3],
        "q2?": [v2, v1, v3],
        "q3?": [v1, v2, v4, v5, v3],
        "q4?": [v1, v2, v3],
    }

    def _factory(_db: Path) -> dict[str, Retriever]:
        return {
            "bm25": _MappingFakeRetriever("bm25", bm25_map),
            "dense": _MappingFakeRetriever("dense", error=EmbeddingsMissing("missing")),
            "hybrid": _MappingFakeRetriever("hybrid", hyb_map),
        }

    return _factory


def test_compare_metrics_skipped_unavailable_and_determinism(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify hand-computed Hit@k/MRR, skipped reasons, unavailable method, and determinism."""
    db_file, vids = _seed_compare_db(tmp_path)
    q_file = tmp_path / "questions.json"
    _write_fake_questions(q_file, vids)
    monkeypatch.setattr(compare, "_build_retrievers", _fake_compare_factory(vids))
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        out1, out2 = tmp_path / "out1.md", tmp_path / "out2.md"
        assert compare.main(["--questions", str(q_file), "--k", "10", "--out", str(out1)]) == 0
        stdout1 = capsys.readouterr().out
        assert compare.main(["--questions", str(q_file), "--k", "10", "--out", str(out2)]) == 0
        capsys.readouterr()
    finally:
        get_settings.cache_clear()
    md = out1.read_text(encoding="utf-8")
    assert md == out2.read_text(encoding="utf-8") and stdout1 == md
    assert md.startswith("Generated by retrieval compare.")
    for heading in (
        "## Overall Metrics",
        "## Metrics by Level",
        "## Skipped Questions",
        "## Per-Question Appendix",
    ):
        assert heading in md
    assert "| bm25 | 4 | 0.250 | 0.750 | 0.750 | 0.458 |" in md
    assert "| dense | 0 | unavailable (embeddings missing) | - | - | - |" in md
    assert "| hybrid | 4 | 0.500 | 0.500 | 0.750 | 0.550 |" in md
    assert "| 5 | direct | not ingested yet |" in md
    assert "| 6 | direct | needs F3 |" in md
    assert "| 7 | practical | should_refuse |" in md


def test_compare_missing_questions_file_returns_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify missing --questions file prints 'no question file: ...' and returns 2."""
    missing = tmp_path / "does_not_exist.json"
    rc = compare.main(["--questions", str(missing), "--out", str(tmp_path / "r.md")])
    assert rc == 2
    assert f"no question file: {missing}" in capsys.readouterr().out


def test_compare_hybrid_reports_embedder_unavailable() -> None:
    """Verify _run_method classifies hybrid skip due to EmbedderUnavailable."""
    bm25 = _MappingFakeRetriever("bm25", {"q1?": [1]})
    dense = _MappingFakeRetriever("dense", error=EmbedderUnavailable("missing st"))
    hybrid = HybridRetriever([bm25, dense])
    run = compare._run_method("hybrid", hybrid, [_q(1, "q1?", "direct", [1])], k=5)
    assert run.status == "unavailable (embedder unavailable)"


def test_compare_skips_unverified_constitution_extract() -> None:
    """Verify questions targeting constitution-1996-extract are excluded from scoring."""
    qs = [
        _q(1, "Droit au congé ?", "direct", [10]),
        _q(2, "Droit au travail ?", "direct", [20]),
    ]
    ref_map = {10: "loi-90-11#39", 20: "constitution-1996-extract#55"}
    scorable, skipped = compare._classify_questions(qs, ref_map=ref_map)
    assert [q["id"] for q in scorable] == [1]
    assert skipped == [(2, "direct", "unverified_origin")]
