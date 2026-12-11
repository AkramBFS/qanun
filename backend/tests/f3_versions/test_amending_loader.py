"""Unit tests for Feature F3.2 amending text stub hydrator."""

from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    count_articles_for_text,
    fetch_legal_text_by_ref,
    insert_legal_text,
)
from app.f3_versions.amending_loader import hydrate_amending_texts, split_outer_articles

_AMENDING_DIR = Path(__file__).resolve().parents[3] / "data" / "amending_texts"


def test_split_outer_articles_keeps_quoted_articles_inside_parent() -> None:
    """Quoted '« Art. 87 bis' stays inside outer Article 1 instead of splitting separately."""
    raw = (_AMENDING_DIR / "decret-legislatif-94-03.txt").read_text(encoding="utf-8")
    preamble, articles = split_outer_articles(raw)
    assert "Vu la Constitution" in preamble
    assert [num for num, _ in articles] == [1, 2]
    assert "87 bis" in articles[0][1]
    assert "journal officiel" in articles[1][1].lower()


def test_hydrate_amending_texts_clears_stubs_and_is_idempotent(tmp_path: Path) -> None:
    """Hydrator populates articles for all 4 amending stubs, clears is_stub, and repeats safely."""
    db_path = tmp_path / "amending.sqlite"
    db_init(db_path)
    with connect(db_path) as conn:
        for key, kind, num in (
            ("loi-91-29", "loi", "91-29"),
            ("decret-legislatif-94-03", "decret_legislatif", "94-03"),
            ("ordonnance-96-21", "ordonnance", "96-21"),
            ("ordonnance-97-02", "ordonnance", "97-02"),
        ):
            insert_legal_text(conn, ref_key=key, kind=kind, number=num, norm_rank=2, is_stub=True)
        conn.commit()

    first = hydrate_amending_texts(db_path, _AMENDING_DIR)
    assert first.texts_hydrated == 4
    assert first.articles_inserted >= 20

    second = hydrate_amending_texts(db_path, _AMENDING_DIR)
    assert second.texts_hydrated == 4
    assert second.articles_inserted == 0

    with connect(db_path) as conn:
        for key in ("loi-91-29", "decret-legislatif-94-03", "ordonnance-96-21", "ordonnance-97-02"):
            row = fetch_legal_text_by_ref(conn, key)
            assert row is not None
            assert row["is_stub"] == 0
            assert row["jo_number"] is not None
            assert count_articles_for_text(conn, int(row["id"])) >= 2
