"""Unit tests for Feature F2.1 verified Arabic loi-90-11 loader."""

from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import insert_article, insert_article_version, insert_legal_text
from app.f2_structure.arabic_loader import load_arabic_loi_90_11, parse_arabic_articles
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever

_REF_FILE = Path(__file__).resolve().parents[3] / "data" / "ocr_reference" / "A1990017_p005.txt"


def test_parse_arabic_articles_reads_verified_reference_file() -> None:
    """Verified A1990017_p005.txt parses into all 14 Arabic articles 20..33."""
    parsed = parse_arabic_articles(_REF_FILE.read_text(encoding="utf-8"))
    assert [num for num, _ in parsed] == [str(n) for n in range(20, 34)]
    assert "44" in dict(parsed)["22"]
    assert "50 %" in dict(parsed)["32"]


def test_load_arabic_loi_90_11_idempotent_parallel_and_temporal(tmp_path: Path) -> None:
    """Loader inserts Arts. 20-33, links parallel_of_id, applies D-036 abrogation, idempotently."""
    db_path = tmp_path / "ar.sqlite"
    db_init(db_path)
    with connect(db_path) as conn:
        fr_id = insert_legal_text(conn, ref_key="loi-90-11", kind="loi", norm_rank=2)
        insert_legal_text(conn, ref_key="ordonnance-97-03", kind="ordonnance", norm_rank=2)
        art27 = insert_article(
            conn,
            legal_text_id=fr_id,
            unit_id=None,
            number="27",
            base_number=27,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=art27,
            content="Est considéré comme travail de nuit tout travail exécuté entre 21h et 5h.",
            paragraphs=["Est considéré comme travail de nuit."],
            valid_from="1990-04-25",
            valid_to=None,
        )
        conn.commit()

    first = load_arabic_loi_90_11(db_path, _REF_FILE)
    assert first.articles_inserted == 14
    assert first.abrogated_marked == 5
    assert first.skipped is False

    second = load_arabic_loi_90_11(db_path, _REF_FILE)
    assert second.skipped is True
    assert second.articles_inserted == 0

    vm = VersionManager(db_path)
    # Art. 22 was in force before 1997-03-12 and abrogated by ordonnance-97-03 after.
    before = vm.as_of("loi-90-11-ar#22", "1995-01-01")
    after = vm.as_of("loi-90-11-ar#22", "2025-01-01")
    assert before.status == "in_force" and before.version is not None
    assert after.status == "abrogated" and after.abrogated_by == "ordonnance-97-03"

    # Parallel link resolves cleanly in both directions.
    ar27 = vm.as_of("loi-90-11-ar#27", "2025-01-01")
    fr27 = vm.as_of("loi-90-11#27", "2025-01-01")
    assert ar27.version is not None and ar27.version.parallel_ref == "loi-90-11#27"
    assert fr27.version is not None and fr27.version.parallel_ref == "loi-90-11-ar#27"

    # BM25 retrieves Arabic articles in force.
    hits = Bm25Retriever(db_path).search("العمل الليلي", k=5, as_of="2025-01-01")
    assert any(h.ref.startswith("loi-90-11-ar#") for h in hits)
