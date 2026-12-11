"""Tests for F3.3 VersionManager on a FAKE database (invented texts, never real law)."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
)
from app.f3_versions import version_manager as vm_module
from app.f3_versions.version_manager import VersionManager

SNAPSHOT = "1997-01-11"


class FakeDb:
    """Small helper inserting FAKE articles and versions."""

    def __init__(self, path: Path, conn: sqlite3.Connection) -> None:
        self.path = path
        self.conn = conn
        self.source = get_or_create_source(conn, name="fake-source")
        self.laws = {"fake-law": self.law("fake-law", "fr"), "fake-ar": self.law("fake-ar", "ar")}
        self.vm = VersionManager(path)

    def law(self, ref_key: str, language: str) -> int:
        """Insert a FAKE consolidated law and its source document."""
        doc = insert_source_document(
            self.conn,
            source_id=self.source,
            kind="consolidated_text",
            title=f"Fake {ref_key}",
            language=language,
            url=f"https://example.invalid/{ref_key}.pdf",
            local_path=f"data/fixtures/{ref_key}.pdf",
            sha256=("a" if language == "fr" else "b") * 64,
            extraction_method="text_layer",
            page_count=1,
        )
        return insert_legal_text(
            self.conn,
            ref_key=ref_key,
            kind="loi",
            norm_rank=2,
            source_document_id=doc,
            is_consolidated=True,
            snapshot_not_before=SNAPSHOT,
        )

    def article(self, number: int, law: str = "fake-law") -> int:
        """Insert a FAKE article identity."""
        return insert_article(
            self.conn,
            legal_text_id=self.laws[law],
            unit_id=None,
            number=str(number),
            base_number=number,
            sub_number=None,
            suffix=None,
            order_idx=number,
        )

    def version(
        self,
        article_id: int,
        start: str | None = None,
        end: str | None = None,
        kind: str = "consolidated_snapshot",
    ) -> int:
        """Insert one FAKE version and commit so VersionManager can read it."""
        body = f"Texte fictif {article_id} {start} {end}."
        version_id = insert_article_version(
            self.conn,
            article_id=article_id,
            content=body,
            paragraphs=[body],
            valid_from=start,
            valid_to=end,
            version_kind=kind,
        )
        self.conn.commit()
        return version_id

    def abrogate(self, article_id: int, date: str, by_text_id: int | None) -> None:
        """Mark a FAKE article as abrogated."""
        self.conn.execute(
            "UPDATE article SET abrogated_on = ?, abrogated_by_text_id = ? WHERE id = ?",
            (date, by_text_id, article_id),
        )
        self.conn.commit()


@pytest.fixture
def db(tmp_path: Path) -> Iterator[FakeDb]:
    """Provide an initialised FAKE database."""
    path = tmp_path / "fake.sqlite"
    db_init(path)
    conn = connect(path)
    try:
        fake = FakeDb(path, conn)
        conn.commit()
        yield fake
    finally:
        conn.close()


@pytest.fixture
def timeline(db: FakeDb) -> tuple[FakeDb, int, int]:
    """Provide article 4 with two versions; the first closes the day before the second."""
    article = db.article(4)
    new = db.version(article, "1992-01-01", None, "amendment")
    old = db.version(article, "1990-01-01", "1991-12-31", "original")
    return db, old, new


def _ids(db: FakeDb, number: int) -> list[int]:
    return [view.version_id for view in db.vm.list_versions(f"fake-law#{number}")]


def test_list_versions_orders_null_first_then_date_then_id(db: FakeDb) -> None:
    article = db.article(1)
    late = db.version(article, "2000-01-01", None, "amendment")
    early = db.version(article, "1990-01-01", "1990-12-31", "original")
    snap_a = db.version(article)
    snap_b = db.version(article, None, "1999-12-31")
    assert _ids(db, 1) == [snap_a, snap_b, early, late]


def test_list_versions_excludes_other_articles(db: FakeDb) -> None:
    one = db.version(db.article(1))
    db.version(db.article(2))
    db.version(db.article(1, "fake-ar"))
    assert _ids(db, 1) == [one]


@pytest.mark.parametrize("ref", ["fake-law#99", "other#1", "no-hash", "", "fake-law#"])
def test_unknown_article(db: FakeDb, ref: str) -> None:
    assert db.vm.list_versions(ref) == []
    lookup = db.vm.as_of(ref, "2025-01-01")
    assert (lookup.status, lookup.reliable, lookup.version) == ("not_found", True, None)
    assert "unknown article" in lookup.reason


def test_article_without_versions_is_not_found_unreliably(db: FakeDb) -> None:
    db.article(1)
    db.conn.commit()
    lookup = db.vm.as_of("fake-law#1", "2025-01-01")
    assert (lookup.status, lookup.reliable) == ("not_found", False)


def test_snapshot_in_force_from_the_snapshot_date(db: FakeDb) -> None:
    snap = db.version(db.article(1))
    lookup = db.vm.as_of("fake-law#1", SNAPSHOT)
    assert (lookup.status, lookup.reliable, lookup.reason) == ("in_force", True, "in force")
    assert lookup.version is not None and lookup.version.version_id == snap
    assert lookup.later_version_ids == []
    assert lookup.superseded_by_version_id is None


def test_before_snapshot_returns_the_version_as_unreliable(db: FakeDb) -> None:
    snap = db.version(db.article(1))
    lookup = db.vm.as_of("fake-law#1", "1997-01-10")
    assert (lookup.status, lookup.reliable) == ("before_snapshot", False)
    assert lookup.version is not None and lookup.version.version_id == snap
    assert f"wording before {SNAPSHOT} is unknown" in lookup.reason


@pytest.mark.parametrize(
    ("on", "which"),
    [("1990-01-01", "old"), ("1991-12-31", "old"), ("1992-01-01", "new"), ("2025-01-01", "new")],
)
def test_two_versions_boundaries(timeline: tuple[FakeDb, int, int], on: str, which: str) -> None:
    db, old, new = timeline
    lookup = db.vm.as_of("fake-law#4", on)
    assert (lookup.status, lookup.reliable) == ("in_force", True)
    assert lookup.version is not None
    assert lookup.version.version_id == (old if which == "old" else new)
    assert lookup.later_version_ids == ([new] if which == "old" else [])
    assert lookup.superseded_by_version_id == (new if which == "old" else None)


def test_before_first_version_is_not_yet_existing(timeline: tuple[FakeDb, int, int]) -> None:
    db, old, new = timeline
    lookup = db.vm.as_of("fake-law#4", "1989-12-31")
    assert (lookup.status, lookup.reliable, lookup.version) == ("not_yet_existing", True, None)
    assert lookup.later_version_ids == [old, new]
    assert lookup.superseded_by_version_id is None
    assert "1990-01-01" in lookup.reason


def test_original_closed_then_snapshot(db: FakeDb) -> None:
    """Between the known original and the snapshot, the wording stays unknown."""
    article = db.article(1)
    original = db.version(article, "1990-01-01", "1991-12-31", "original")
    snap = db.version(article)
    found = {
        on: db.vm.as_of("fake-law#1", on)
        for on in ("1989-01-01", "1991-01-01", "1994-01-01", "2000-01-01")
    }
    assert [found[on].status for on in found] == [
        "not_yet_existing",
        "in_force",
        "before_snapshot",
        "in_force",
    ]
    assert found["1991-01-01"].version.version_id == original
    assert found["2000-01-01"].version.version_id == snap


def test_old_date_with_snapshot_and_later_amendment_is_before_snapshot(db: FakeDb) -> None:
    """An amendment date does not prove that the article did not exist before."""
    article = db.article(1)
    snap = db.version(article, None, "2004-12-31")
    new = db.version(article, "2005-01-01", None, "amendment")
    lookup = db.vm.as_of("fake-law#1", "1980-01-01")
    assert lookup.status == "before_snapshot"
    assert lookup.version is not None and lookup.version.version_id == snap
    assert lookup.superseded_by_version_id == new


@pytest.mark.parametrize(
    ("on", "status"),
    [("1999-12-31", "in_force"), ("2000-01-01", "abrogated"), ("2025-01-01", "abrogated")],
)
def test_abrogation_boundaries(db: FakeDb, on: str, status: str) -> None:
    article = db.article(5)
    db.version(article, "1995-01-01", None, "original")
    db.abrogate(article, "2000-01-01", db.laws["fake-ar"])
    lookup = db.vm.as_of("fake-law#5", on)
    assert (lookup.status, lookup.reliable) == (status, True)
    if status == "abrogated":
        assert lookup.version is None
        assert (lookup.abrogated_on, lookup.abrogated_by) == ("2000-01-01", "fake-ar")
        assert lookup.later_version_ids == []
    else:
        assert (lookup.abrogated_on, lookup.abrogated_by) == (None, None)


def test_abrogated_by_unknown_text(db: FakeDb) -> None:
    article = db.article(5)
    db.version(article, "1995-01-01", None, "original")
    db.abrogate(article, "2000-01-01", None)
    lookup = db.vm.as_of("fake-law#5", "2001-01-01")
    assert (lookup.status, lookup.abrogated_by) == ("abrogated", None)


@pytest.mark.parametrize("on", ["1992-06-01", "2006-01-01"])
def test_gap_and_expired_version_are_not_found_unreliably(db: FakeDb, on: str) -> None:
    article = db.article(1)
    db.version(article, "1990-01-01", "1991-12-31", "original")
    db.version(article, "1994-01-01", "2005-12-31", "amendment")
    lookup = db.vm.as_of("fake-law#1", on)
    assert (lookup.status, lookup.reliable, lookup.version) == ("not_found", False, None)
    assert "no known version" in lookup.reason


def test_overlapping_versions_are_flagged_unreliable(db: FakeDb) -> None:
    article = db.article(1)
    db.version(article, "1990-01-01", None, "original")
    new = db.version(article, "1992-01-01", None, "amendment")
    lookup = db.vm.as_of("fake-law#1", "2000-01-01")
    assert (lookup.status, lookup.reliable) == ("in_force", False)
    assert lookup.version is not None and lookup.version.version_id == new
    assert "overlap" in lookup.reason


def test_as_of_defaults_to_today(
    timeline: tuple[FakeDb, int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    db, old, _ = timeline
    monkeypatch.setattr(vm_module, "today_iso", lambda: "1991-06-01")
    lookup = db.vm.as_of("fake-law#4")
    assert lookup.as_of_date == "1991-06-01"
    assert lookup.version is not None and lookup.version.version_id == old


@pytest.mark.parametrize("bad", ["", "2025-13-01", "01/01/2025"])
def test_malformed_date_raises_even_when_nothing_matches(db: FakeDb, bad: str) -> None:
    with pytest.raises(ValueError, match="(?i)date|month"):
        db.vm.as_of("fake-law#99", bad)
    with pytest.raises(ValueError, match="(?i)date|month"):
        db.vm.versions_in_force(bad)


def test_versions_in_force_over_time_and_language(timeline: tuple[FakeDb, int, int]) -> None:
    db, old, new = timeline
    snap = db.version(db.article(1))
    arabic = db.version(db.article(1, "fake-ar"))
    gone = db.article(5)
    db.version(gone, "1990-01-01", None, "original")
    db.abrogate(gone, "1990-06-01", None)
    assert db.vm.versions_in_force("1991-01-01") == {old}
    assert db.vm.versions_in_force("1996-01-01") == {new}
    assert db.vm.versions_in_force("2025-01-01") == {new, snap, arabic}
    assert db.vm.versions_in_force("2025-01-01", languages=("fr",)) == {new, snap}
    assert db.vm.versions_in_force("2025-01-01", languages=("ar",)) == {arabic}
    assert db.vm.versions_in_force("1980-01-01") == set()


def test_versions_in_force_agrees_with_as_of(timeline: tuple[FakeDb, int, int]) -> None:
    db, _, _ = timeline
    db.version(db.article(1))
    for on in ("1989-01-01", "1991-12-31", "1992-01-01", SNAPSHOT, "2025-01-01"):
        lookups = [db.vm.as_of(f"fake-law#{number}", on) for number in (1, 4)]
        expected = {x.version.version_id for x in lookups if x.status == "in_force" and x.reliable}
        assert db.vm.versions_in_force(on) == expected


def test_empty_language_filter_raises(db: FakeDb) -> None:
    with pytest.raises(ValueError, match="languages"):
        db.vm.versions_in_force("2025-01-01", languages=())


def test_missing_database_is_reported_and_not_created(tmp_path: Path) -> None:
    path = tmp_path / "missing.sqlite"
    manager = VersionManager(path)
    for call in (
        lambda: manager.list_versions("fake-law#1"),
        lambda: manager.as_of("fake-law#1", "2025-01-01"),
        lambda: manager.versions_in_force("2025-01-01"),
    ):
        with pytest.raises(FileNotFoundError, match="missing.sqlite"):
            call()
    assert not path.exists()


def test_article_inserted_by_an_amendment_does_not_exist_before_it(db: FakeDb) -> None:
    db.version(db.article(1), "1996-01-01", None, "amendment")
    lookup = db.vm.as_of("fake-law#1", "1995-12-31")
    assert (lookup.status, lookup.reliable) == ("not_yet_existing", True)


def test_abrogated_article_never_lists_later_versions(db: FakeDb) -> None:
    article = db.article(1)
    db.version(article, "1990-01-01", "2004-12-31", "original")
    db.version(article, "2005-01-01", None, "amendment")
    db.abrogate(article, "2000-01-01", None)
    lookup = db.vm.as_of("fake-law#1", "2001-01-01")
    assert (lookup.status, lookup.later_version_ids) == ("abrogated", [])


def test_same_day_jo_tiebreak_prefers_higher_jo_number_as_of(db: FakeDb) -> None:
    """E08: two same-day versions where the first closed on that day resolve reliably."""
    article = db.article(7)
    t1 = insert_legal_text(db.conn, ref_key="fake-am-1", kind="loi", norm_rank=2, jo_number="12")
    t2 = insert_legal_text(db.conn, ref_key="fake-am-2", kind="loi", norm_rank=2, jo_number="15")
    v1 = insert_article_version(
        db.conn,
        article_id=article,
        content="Version JO 12.",
        paragraphs=["Version JO 12."],
        valid_from="1995-05-01",
        valid_to="1995-05-01",
        version_kind="amendment",
        introduced_by_text_id=t1,
    )
    v2 = insert_article_version(
        db.conn,
        article_id=article,
        content="Version JO 15.",
        paragraphs=["Version JO 15."],
        valid_from="1995-05-01",
        valid_to=None,
        version_kind="amendment",
        introduced_by_text_id=t2,
    )
    db.conn.commit()
    assert v1 != v2
    lookup = db.vm.as_of("fake-law#7", "1995-05-01")
    assert (lookup.status, lookup.reliable) == ("in_force", True)
    assert lookup.version is not None and lookup.version.version_id == v2
