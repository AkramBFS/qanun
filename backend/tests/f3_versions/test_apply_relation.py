"""Tests for F3.2 timeline application (invented laws and wordings, never real law)."""

import itertools
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    fetch_legal_text,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_structural_unit,
    insert_text_relation,
    rebuild_fts,
)
from app.f3_versions.timeline import TimelineConflict, _check_no_overlap
from app.f3_versions.version_manager import VersionManager

LAW = "loi-00-99"
SNAPSHOT = "1997-01-11"


class Db:
    """Helper around a FAKE database with one law and its amending texts."""

    def __init__(self, path: Path, conn: sqlite3.Connection) -> None:
        self.path, self.conn, self.vm = path, conn, VersionManager(path)
        self.laws: dict[str, int] = {}
        self.law(LAW, snapshot=SNAPSHOT)

    def law(self, key: str, snapshot: str | None = None, signed: str | None = None) -> int:
        """Insert a FAKE legal text once."""
        if key not in self.laws:
            self.laws[key] = insert_legal_text(
                self.conn,
                ref_key=key,
                kind="loi",
                norm_rank=2,
                is_consolidated=snapshot is not None,
                snapshot_not_before=snapshot,
                date_signed=signed,
            )
        return self.laws[key]

    def article(self, number: int, order: int | None = None, unit: int | None = None) -> int:
        """Insert a FAKE article."""
        return insert_article(
            self.conn,
            legal_text_id=self.laws[LAW],
            unit_id=unit,
            number=str(number),
            base_number=number,
            sub_number=None,
            suffix=None,
            order_idx=order or number,
        )

    def version(
        self, article: int, body: str, start: str | None, end: str | None = None, kind: str = ""
    ) -> int:
        """Insert a FAKE version; without a start date it is the consolidated snapshot."""
        return insert_article_version(
            self.conn,
            article_id=article,
            content=body,
            paragraphs=[body],
            valid_from=start,
            valid_to=end,
            version_kind=kind or ("original" if start else "consolidated_snapshot"),
        )

    def relation(
        self,
        evidence: str | None,
        kind: str = "modifies",
        date: str | None = "1992-01-01",
        *,
        by: str = "loi-00-01",
        signed: str | None = None,
        article: int | None = None,
        status: str = "validated",
        text: bool = True,
    ) -> int:
        """Insert a FAKE relation and commit."""
        relation = insert_text_relation(
            self.conn,
            from_text_id=self.law(by, signed=signed),
            relation_type=kind,
            to_text_id=self.laws[LAW] if text else None,
            to_article_id=article,
            effective_date=date,
            evidence_snippet=evidence,
            status=status,
        )
        self.conn.commit()
        return relation

    def apply(self, evidence: str | None, kind: str = "modifies", **options: object) -> list[int]:
        """Insert a relation and apply it."""
        return self.vm.apply_relation(self.relation(evidence, kind, **options))

    def timeline(self, number: str = "5") -> list[tuple[str | None, str | None, str]]:
        """Return (start, end, content) of every version."""
        views = self.vm.list_versions(f"{LAW}#{number}")
        return [(view.valid_from, view.valid_to, view.content) for view in views]

    def dump(self) -> list[str]:
        """Return the whole database content, to prove that nothing changed."""
        return list(self.conn.iterdump())


@pytest.fixture
def db(tmp_path: Path) -> Iterator[Db]:
    """Provide an empty FAKE database."""
    path = tmp_path / "fake.sqlite"
    db_init(path)
    conn = connect(path)
    try:
        yield Db(path, conn)
    finally:
        conn.close()


@pytest.fixture
def plain(db: Db) -> Db:
    """Article 5 with its original wording only (version 1), and no snapshot."""
    db.version(db.article(5), "Ancien.", "1990-05-01")
    db.conn.commit()
    return db


@pytest.fixture
def consolidated(db: Db) -> Db:
    """Article 5 with its original wording (version 1) and the snapshot (version 2)."""
    article = db.article(5)
    db.version(article, "Ancien.", "1990-05-01")
    db.version(article, "Consolidé.", None)
    db.conn.commit()
    return db


def modify(body: str = "Nouveau.", number: str = "5") -> str:
    """Write a FAKE amending provision."""
    lead = f"L'article {number} de la loi n° 00-99 est modifié comme suit :"
    return f"{lead} « Art. {number}. — {body} »"


ABROGATE = "L'article 5 de la loi n° 00-99 est abrogé."
COMPLETE = "L'article 5 de la loi n° 00-99 est complété par un alinéa : « Ajout. »"
INSERT = "La loi n° 00-99 est complétée par un article 5 bis : « Art. 5 bis. — Neuf. »"


def refuse(db: Db, message: str, evidence: str | None, kind: str = "modifies", **options) -> None:  # noqa: ANN003
    """Check that applying raises and leaves the database untouched."""
    relation = db.relation(evidence, kind, **options)
    before = db.dump()
    with pytest.raises(TimelineConflict, match=message):
        db.vm.apply_relation(relation)
    assert db.dump() == before


# --- modify without snapshot


def test_modify_closes_and_inserts(plain: Db) -> None:
    assert plain.apply(modify()) == [1, 2]
    assert plain.timeline() == [
        ("1990-05-01", "1991-12-31", "Ancien."),
        ("1992-01-01", None, "Nouveau."),
    ]
    row = plain.conn.execute("SELECT * FROM article_version WHERE id = 2").fetchone()
    assert (row["version_kind"], row["introduced_by_text_id"]) == ("amendment", 2)


@pytest.mark.parametrize(
    ("on", "body"),
    [("1990-05-01", "Ancien."), ("1991-12-31", "Ancien."), ("1992-01-01", "Nouveau.")],
)
def test_as_of_after_a_modification(plain: Db, on: str, body: str) -> None:
    plain.apply(modify())
    found = plain.vm.as_of(f"{LAW}#5", on)
    assert (found.status, found.reliable) == ("in_force", True)
    assert found.version is not None and found.version.content == body


@pytest.mark.parametrize("date", ["1992-03-01", "2000-03-01", "2001-01-01", "2024-03-01"])
def test_previous_version_ends_the_day_before(plain: Db, date: str) -> None:
    plain.apply(modify(), date=date)
    end, start = plain.timeline()[0][1], plain.timeline()[1][0]
    expected = {
        "1992-03-01": "1992-02-29",
        "2000-03-01": "2000-02-29",
        "2001-01-01": "2000-12-31",
        "2024-03-01": "2024-02-29",
    }
    assert (end, start) == (expected[date], date)


def test_three_amendments_give_the_same_timeline_in_any_order(tmp_path: Path) -> None:
    steps = [("1992-01-01", "Deux."), ("1994-01-01", "Trois."), ("1996-01-01", "Quatre.")]
    results = []
    for index, order in enumerate(itertools.permutations(steps)):
        path = tmp_path / f"{index}.sqlite"
        db_init(path)
        conn = connect(path)
        db = Db(path, conn)
        db.version(db.article(5), "Un.", "1990-05-01")
        for date, body in order:
            db.apply(modify(body), date=date, by=f"loi-00-{date[2:4]}")
        results.append(db.timeline())
        conn.close()
    assert results[0] == [
        ("1990-05-01", "1991-12-31", "Un."),
        ("1992-01-01", "1993-12-31", "Deux."),
        ("1994-01-01", "1995-12-31", "Trois."),
        ("1996-01-01", None, "Quatre."),
    ]
    assert all(result == results[0] for result in results)


def test_applying_twice_changes_nothing(plain: Db) -> None:
    relation = plain.relation(modify())
    assert plain.vm.apply_relation(relation) == [1, 2]
    before = plain.dump()
    assert plain.vm.apply_relation(relation) == []
    assert plain.dump() == before


def test_one_relation_can_change_several_articles(plain: Db) -> None:
    plain.version(plain.article(6), "Six.", "1990-05-01")
    evidence = (
        "Les articles 5 et 6 de la loi n° 00-99 sont modifiés comme suit : "
        "« Art. 5. — A.\nArt. 6. — B. »"
    )
    assert plain.apply(evidence) == [1, 3, 2, 4]
    assert plain.timeline("6")[1] == ("1992-01-01", None, "B.")


def test_relation_on_one_article_leaves_the_others(plain: Db) -> None:
    six = plain.article(6)
    plain.version(six, "Six.", "1990-05-01")
    evidence = (
        "Les articles 5 et 6 de la loi n° 00-99 sont modifiés comme suit : "
        "« Art. 5. — A.\nArt. 6. — B. »"
    )
    assert plain.apply(evidence, article=six, text=False) == [2, 3]
    assert len(plain.timeline("5")) == 1


def test_date_of_the_text_is_used_when_the_relation_has_none(plain: Db) -> None:
    evidence = modify() + "\nLa présente loi prend effet à compter du 1er mai 1993."
    plain.apply(evidence, date=None)
    assert plain.timeline()[1][0] == "1993-05-01"


def test_multi_paragraph_wording_is_stored_by_paragraph(plain: Db) -> None:
    plain.apply(modify("Il reçoit :\n- un,\n- deux."))
    assert plain.vm.list_versions(f"{LAW}#5")[1].paragraphs == ["Il reçoit :", "- un,", "- deux."]


def test_search_index_contains_the_new_version(plain: Db) -> None:
    rebuild_fts(plain.conn)
    plain.apply(modify("Zorbax unique."))
    rows = plain.conn.execute("SELECT rowid FROM fts_article WHERE fts_article MATCH 'zorbax'")
    assert [row[0] for row in rows] == [2]


# --- the consolidated snapshot


def test_old_amendment_never_shows_the_snapshot_as_the_old_wording(consolidated: Db) -> None:
    """The naive rule would close the snapshot in 1991 and present it as the 1990 wording."""
    consolidated.apply(modify(), signed="1991-12-21")
    assert consolidated.timeline() == [
        (None, None, "Consolidé."),
        ("1990-05-01", "1991-12-31", "Ancien."),
        ("1992-01-01", "1997-01-10", "Nouveau."),
    ]
    found = {
        on: consolidated.vm.as_of(f"{LAW}#5", on)
        for on in ("1989-01-01", "1991-12-31", "1992-01-01", "1997-01-10", SNAPSHOT, "2020-01-01")
    }
    assert [f.status for f in found.values()] == ["not_yet_existing"] + ["in_force"] * 5
    contents = [f.version.content for f in found.values() if f.version]
    assert contents == ["Ancien.", "Nouveau.", "Nouveau.", "Consolidé.", "Consolidé."]
    assert all(f.reliable for f in found.values())


def test_amendment_equal_to_the_snapshot_gives_it_its_start_date(consolidated: Db) -> None:
    assert consolidated.apply(modify(" Consolidé. "), signed="1991-12-21") == [1, 2]
    assert consolidated.timeline() == [
        ("1990-05-01", "1991-12-31", "Ancien."),
        ("1992-01-01", None, "Consolidé."),
    ]


def test_two_amendments_then_the_snapshot_wording_in_any_order(tmp_path: Path) -> None:
    steps = [("1992-01-01", "Deux."), ("1996-07-10", "Consolidé.")]
    for index, order in enumerate((steps, steps[::-1])):
        path = tmp_path / f"{index}.sqlite"
        db_init(path)
        conn = connect(path)
        db = Db(path, conn)
        article = db.article(5)
        db.version(article, "Ancien.", "1990-05-01")
        db.version(article, "Consolidé.", None)
        for date, body in order:
            db.apply(modify(body), date=date, by=f"loi-00-{date[2:4]}", signed=date)
        assert db.timeline() == [
            ("1990-05-01", "1991-12-31", "Ancien."),
            ("1992-01-01", "1996-07-09", "Deux."),
            ("1996-07-10", None, "Consolidé."),
        ]
        conn.close()


def test_text_signed_before_the_snapshot_but_effective_after_it(consolidated: Db) -> None:
    """The last listed text is signed on the snapshot date and takes effect a day later."""
    consolidated.apply(modify("Consolidé."), date="1997-01-12", signed=SNAPSHOT)
    assert consolidated.timeline() == [
        ("1990-05-01", "1997-01-11", "Ancien."),
        ("1997-01-12", None, "Consolidé."),
    ]


def test_contradiction_with_the_snapshot_is_refused(consolidated: Db) -> None:
    refuse(consolidated, "should contain", modify(), date="1997-01-12", signed=SNAPSHOT)


def test_amendment_after_the_snapshot_closes_it(db: Db) -> None:
    db.version(db.article(5), "Consolidé.", None)
    assert db.apply(modify(), date="2022-01-01", signed="2021-12-01") == [1, 2]
    assert db.timeline() == [
        (None, "2021-12-31", "Consolidé."),
        ("2022-01-01", None, "Nouveau."),
    ]
    assert db.vm.as_of(f"{LAW}#5", "1990-01-01").status == "before_snapshot"


def test_old_amendment_without_the_original_wording_is_refused(db: Db) -> None:
    """Otherwise as_of would answer 'not_yet_existing' for an article that existed."""
    db.version(db.article(5), "Consolidé.", None)
    refuse(db, "not loaded", modify("Consolidé."), signed="1991-12-21")


def test_snapshot_without_date_is_refused(db: Db) -> None:
    db.version(db.article(5), "Consolidé.", None)
    db.conn.execute("UPDATE legal_text SET snapshot_not_before = NULL")
    refuse(db, "snapshot has no date", modify())


def test_snapshot_wording_followed_by_another_version_is_refused(consolidated: Db) -> None:
    consolidated.apply(modify("Autre."), date="1995-01-01", by="loi-00-95", signed="1994-12-01")
    refuse(consolidated, "returns", modify("Consolidé."), date="1992-01-01", signed="1991-12-01")


# --- complete


def test_complete_appends_a_paragraph(plain: Db) -> None:
    plain.apply(COMPLETE, "completes")
    assert plain.timeline()[1] == ("1992-01-01", None, "Ancien.\nAjout.")
    assert plain.vm.list_versions(f"{LAW}#5")[1].paragraphs == ["Ancien.", "Ajout."]


def test_complete_under_a_modifies_relation(plain: Db) -> None:
    assert plain.apply(COMPLETE) == [1, 2]


def test_complete_before_a_later_version_is_refused(plain: Db) -> None:
    plain.apply(modify(), date="1995-01-01", by="loi-00-95")
    refuse(plain, "later versions", COMPLETE, "completes")


# --- insert


def test_insert_creates_the_article_at_its_place(db: Db) -> None:
    unit = insert_structural_unit(
        db.conn, legal_text_id=1, parent_id=None, level=1, label="Titre", order_idx=1
    )
    for number in (4, 5, 6):
        db.version(db.article(number, unit=unit), f"T{number}.", "1990-05-01")
    assert db.apply(INSERT, "completes", date="2001-01-01") == [4]
    rows = db.conn.execute("SELECT * FROM article ORDER BY order_idx").fetchall()
    assert [row["number"] for row in rows] == ["4", "5", "5 bis", "6"]
    created = rows[2]
    assert (created["base_number"], created["sub_number"], created["suffix"]) == (5, None, "bis")
    assert created["unit_id"] == unit
    assert db.timeline("5 bis") == [("2001-01-01", None, "Neuf.")]
    assert db.vm.as_of(f"{LAW}#5 bis", "2000-12-31").status == "not_yet_existing"


@pytest.mark.parametrize(
    ("number", "order"),
    [("1", ["1", "4", "6"]), ("5-1", ["4", "5-1", "6"]), ("9", ["4", "6", "9"])],
)
def test_insert_position(db: Db, number: str, order: list[str]) -> None:
    for existing in (4, 6):
        db.version(db.article(existing), "T.", "1990-05-01")
    evidence = INSERT.replace("5 bis", number)
    db.apply(evidence, "completes", date="2001-01-01")
    rows = db.conn.execute("SELECT number, unit_id FROM article ORDER BY order_idx").fetchall()
    assert [row["number"] for row in rows] == order


def test_insert_between_two_chapters_has_no_chapter(db: Db) -> None:
    units = [
        insert_structural_unit(
            db.conn, legal_text_id=1, parent_id=None, level=1, label=f"T{i}", order_idx=i
        )
        for i in (1, 2)
    ]
    db.article(5, unit=units[0])
    db.article(6, unit=units[1])
    db.apply(INSERT, "completes", date="2001-01-01")
    row = db.conn.execute("SELECT unit_id FROM article WHERE number = '5 bis'").fetchone()
    assert row["unit_id"] is None


def test_insert_found_in_the_snapshot_gives_it_its_start_date(db: Db) -> None:
    article = insert_article(
        db.conn,
        legal_text_id=1,
        unit_id=None,
        number="5 bis",
        base_number=5,
        sub_number=None,
        suffix="bis",
        order_idx=1,
    )
    db.version(article, "Neuf.", None)
    assert db.apply(INSERT, "completes", signed="1991-12-21") == [1]
    assert db.timeline("5 bis") == [("1992-01-01", None, "Neuf.")]
    assert db.vm.as_of(f"{LAW}#5 bis", "1991-12-31").status == "not_yet_existing"


def test_insert_then_reworded_before_the_snapshot(db: Db) -> None:
    article = insert_article(
        db.conn,
        legal_text_id=1,
        unit_id=None,
        number="5 bis",
        base_number=5,
        sub_number=None,
        suffix="bis",
        order_idx=1,
    )
    db.version(article, "Final.", None)
    db.apply(INSERT, "completes", signed="1991-12-21")
    assert db.timeline("5 bis")[1] == ("1992-01-01", "1997-01-10", "Neuf.")
    db.apply(modify("Final.", "5 bis"), date="1996-07-10", by="loi-00-96", signed="1996-07-09")
    assert db.timeline("5 bis") == [
        ("1992-01-01", "1996-07-09", "Neuf."),
        ("1996-07-10", None, "Final."),
    ]


def test_insert_of_an_existing_article_is_refused(plain: Db) -> None:
    refuse(plain, "already exists", INSERT.replace("5 bis", "5"), "completes")


def test_insert_missing_from_the_later_snapshot_is_refused(db: Db) -> None:
    refuse(db, "missing from the later snapshot", INSERT, "completes", signed="1991-12-21")


def test_insert_with_an_unsupported_number_is_refused(db: Db) -> None:
    evidence = INSERT.replace("5 bis", "5 bis 1")
    refuse(db, "Unsupported", evidence, "completes", date="2001-01-01")


# --- abrogate


def test_abrogate(plain: Db) -> None:
    assert plain.apply(ABROGATE, "abrogates") == [1]
    assert plain.timeline() == [("1990-05-01", "1991-12-31", "Ancien.")]
    before, after = (plain.vm.as_of(f"{LAW}#5", on) for on in ("1991-12-31", "1992-01-01"))
    assert before.status == "in_force"
    assert (after.status, after.version, after.abrogated_by) == ("abrogated", None, "loi-00-01")


def test_abrogate_twice_changes_nothing(plain: Db) -> None:
    relation = plain.relation(ABROGATE, "abrogates")
    plain.vm.apply_relation(relation)
    assert plain.vm.apply_relation(relation) == []


def test_abrogate_the_snapshot_wording(db: Db) -> None:
    db.version(db.article(5), "Consolidé.", None)
    assert db.apply(ABROGATE, "abrogates", date="2022-01-01", signed="2021-12-01") == [1]
    assert db.vm.as_of(f"{LAW}#5", "2021-12-31").status == "in_force"
    assert db.vm.as_of(f"{LAW}#5", "2022-01-01").status == "abrogated"


def test_abrogation_contradicted_by_the_snapshot_is_refused(consolidated: Db) -> None:
    refuse(consolidated, "still contains", ABROGATE, "abrogates", signed="1991-12-21")


def test_second_abrogation_is_refused(plain: Db) -> None:
    plain.apply(ABROGATE, "abrogates", date="1995-01-01", by="loi-00-95")
    for date in ("1994-01-01", "1995-01-01", "1996-01-01"):
        refuse(plain, "already abrogated", ABROGATE, "abrogates", date=date)


def test_abrogation_before_later_versions_is_refused(plain: Db) -> None:
    plain.apply(modify(), date="1995-01-01", by="loi-00-95")
    refuse(plain, "start after", ABROGATE, "abrogates", date="1992-01-01")


def test_change_after_abrogation_is_refused_and_before_is_accepted(plain: Db) -> None:
    plain.apply(ABROGATE, "abrogates", date="1995-01-01", by="loi-00-95")
    refuse(plain, "already abrogated", modify(), date="1996-01-01")
    plain.apply(modify(), date="1993-01-01", by="loi-00-93")
    assert plain.timeline() == [
        ("1990-05-01", "1992-12-31", "Ancien."),
        ("1993-01-01", "1994-12-31", "Nouveau."),
    ]


def test_abrogation_outside_any_version_is_refused(plain: Db) -> None:
    refuse(plain, "versions start after|no version", ABROGATE, "abrogates", date="1980-01-01")


# --- refusals


@pytest.mark.parametrize("status", ["proposed", "rejected", "unresolved"])
def test_relation_must_be_validated(plain: Db, status: str) -> None:
    refuse(plain, "not validated", modify(), status=status)


@pytest.mark.parametrize("kind", ["applies", "cites"])
def test_other_relations_change_nothing(plain: Db, kind: str) -> None:
    relation = plain.relation("L'article 5 est abrogé.", kind)
    before = plain.dump()
    assert plain.vm.apply_relation(relation) == []
    assert plain.dump() == before


def test_unknown_relation(plain: Db) -> None:
    with pytest.raises(ValueError, match="unknown relation id: 99"):
        plain.vm.apply_relation(99)


@pytest.mark.parametrize(
    "evidence",
    [
        None,
        "",
        "la loi n° 00-01 du 21 décembre 1991",
        ABROGATE,
        modify(number="6").replace("6", "7"),
    ],
)
def test_evidence_without_usable_operation_is_refused(plain: Db, evidence: str | None) -> None:
    refuse(plain, "usable operation|unknown article", evidence)


def test_wording_not_printed_in_full_is_refused(plain: Db) -> None:
    refuse(plain, "not printed in full", modify("..... Fin."))


def test_partial_abrogation_never_abrogates(plain: Db) -> None:
    evidence = "L'alinéa 2 de l'article 5 de la loi n° 00-99 est abrogé."
    refuse(plain, "usable operation", evidence, "abrogates")


def test_missing_date_is_refused(plain: Db) -> None:
    refuse(plain, "no effective date", modify(), date=None)


def test_two_dates_that_disagree_are_refused(plain: Db) -> None:
    evidence = modify() + "\nLa présente loi prend effet à compter du 1er mai 1993."
    refuse(plain, "the text says 1993-05-01", evidence)


def test_two_changes_on_the_same_day_are_refused(plain: Db) -> None:
    plain.apply(modify("Premier."), by="loi-00-01")
    refuse(plain, "already starts", modify("Second."), by="loi-00-02")


def test_unchanged_wording_is_refused(plain: Db) -> None:
    refuse(plain, "equals the previous", modify("Ancien."))


def test_change_before_the_first_version_is_refused(plain: Db) -> None:
    refuse(plain, "not loaded", modify(), date="1980-01-01")


def test_unknown_article_is_refused(plain: Db) -> None:
    refuse(plain, "unknown article", modify(number="8"))
    refuse(plain, "unknown article", ABROGATE.replace("5", "8"), "abrogates")


def test_range_needs_a_reviewer_to_choose_the_article(plain: Db) -> None:
    evidence = "Les articles 4 à 6 de la loi n° 00-99 sont abrogés."
    refuse(plain, "doubtful", evidence, "abrogates")
    assert plain.apply(evidence, "abrogates", article=1, by="loi-00-02") == [1]


def test_article_of_another_law_is_refused(plain: Db) -> None:
    other = plain.law("loi-00-50")
    relation = plain.relation(modify(), article=1, text=False)
    plain.conn.execute("UPDATE text_relation SET to_text_id = ? WHERE id = ?", (other, relation))
    plain.conn.commit()
    with pytest.raises(TimelineConflict, match="not in the target text"):
        plain.vm.apply_relation(relation)


def test_overlapping_versions_are_refused(plain: Db) -> None:
    plain.version(1, "Chevauche.", "1991-01-01")
    refuse(plain, "overlap", modify())


def test_two_undated_versions_are_refused(consolidated: Db) -> None:
    consolidated.version(1, "Autre.", None)
    refuse(consolidated, "several versions have no start", modify())


def test_one_bad_article_cancels_the_whole_relation(plain: Db) -> None:
    evidence = (
        "Les articles 5 et 8 de la loi n° 00-99 sont modifiés comme suit : "
        "« Art. 5. — A.\nArt. 8. — B. »"
    )
    refuse(plain, "unknown article", evidence)


def test_two_operations_on_one_chosen_article_are_refused(plain: Db) -> None:
    evidence = modify("A.") + "\n" + modify("B.")
    refuse(plain, "2 usable operation", evidence, article=1)


def test_invalid_evidence_leaves_the_database_unchanged(plain: Db) -> None:
    relation = plain.relation(modify().replace("»", ""))
    before = plain.dump()
    with pytest.raises(ValueError, match="unbalanced"):
        plain.vm.apply_relation(relation)
    assert plain.dump() == before


def test_missing_database(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        VersionManager(tmp_path / "missing.sqlite").apply_relation(1)


def test_same_text_and_day_with_another_wording_is_refused(plain: Db) -> None:
    """It must not be mistaken for a second application of the first relation."""
    plain.apply(modify("Premier."))
    refuse(plain, "already starts", modify("Second."))
    refuse(plain, "already starts", COMPLETE, "completes")


def test_complete_twice_changes_nothing(plain: Db) -> None:
    relation = plain.relation(COMPLETE, "completes")
    plain.vm.apply_relation(relation)
    assert plain.vm.apply_relation(relation) == []


def test_insert_twice_changes_nothing(plain: Db) -> None:
    relation = plain.relation(INSERT, "completes", date="2001-01-01")
    assert plain.vm.apply_relation(relation) == [2]
    assert plain.vm.apply_relation(relation) == []


@pytest.mark.parametrize(
    ("date", "body", "expected"),
    [
        ("1996-01-01", "Consolidé.", ["Ancien.", "Deux.", "Consolidé.", "Consolidé.", "Récent."]),
        ("1994-01-01", "Trois.", ["Ancien.", "Deux.", "Trois.", "Consolidé.", "Récent."]),
    ],
)
def test_old_amendment_applied_after_a_recent_one(
    consolidated: Db, date: str, body: str, expected: list[str]
) -> None:
    consolidated.apply(modify("Deux."), signed="1991-12-21")
    recent = {"date": "2022-01-01", "by": "loi-00-22", "signed": "2021-12-01"}
    consolidated.apply(modify("Récent."), **recent)
    consolidated.apply(modify(body), date=date, by="loi-00-94", signed="1993-12-01")
    days = ("1991-01-01", "1992-01-01", "1996-06-01", "2021-12-31", "2022-01-01")
    found = [consolidated.vm.as_of(f"{LAW}#5", on) for on in days]
    assert all(lookup.status == "in_force" and lookup.reliable for lookup in found)
    assert [lookup.version.content for lookup in found if lookup.version] == expected


def test_recent_amendment_waits_for_the_older_ones(consolidated: Db) -> None:
    """The original wording has no end yet, so two versions cover 2022: nothing is guessed."""
    refuse(consolidated, "overlap", modify(), date="2022-01-01", signed="2021-12-01")


# --- cases found by mutation testing


def test_change_on_the_snapshot_date_is_contained_in_it(consolidated: Db) -> None:
    refuse(consolidated, "should contain", modify(), date=SNAPSHOT)
    consolidated.apply(modify("Consolidé."), date=SNAPSHOT, by="loi-00-97")
    assert consolidated.timeline()[1] == (SNAPSHOT, None, "Consolidé.")


def test_same_wording_by_another_text_on_the_same_day_is_refused(plain: Db) -> None:
    plain.apply(modify(), by="loi-00-01")
    refuse(plain, "already starts", modify(), by="loi-00-02")


def test_article_that_existed_once_cannot_be_inserted_again(plain: Db) -> None:
    plain.conn.execute("UPDATE article_version SET valid_to = '1990-12-31'")
    refuse(plain, "already exists", INSERT.replace("5 bis", "5"), "completes")


def test_new_version_keeps_a_known_end(plain: Db) -> None:
    plain.conn.execute("UPDATE article_version SET valid_to = '1995-12-31'")
    plain.apply(modify())
    assert plain.timeline()[1] == ("1992-01-01", "1995-12-31", "Nouveau.")


def test_abrogation_after_the_last_known_version_is_refused(plain: Db) -> None:
    plain.conn.execute("UPDATE article_version SET valid_to = '1990-12-31'")
    refuse(plain, "no version is in force", ABROGATE, "abrogates")


@pytest.mark.parametrize(
    ("date", "signed"), [(SNAPSHOT, None), ("1997-01-12", SNAPSHOT), ("1992-01-01", None)]
)
def test_new_article_must_appear_in_a_later_snapshot(db: Db, date: str, signed: str | None) -> None:
    refuse(db, "missing from the later", INSERT, "completes", date=date, signed=signed)


def test_new_article_after_the_snapshot_is_accepted(db: Db) -> None:
    assert db.apply(INSERT, "completes", date="1997-01-12", signed="1997-01-12") == [1]


def test_law_not_named_in_the_evidence_is_accepted(plain: Db) -> None:
    """Confidence 0.7 is the accepted minimum for a relation on a whole text."""
    assert plain.apply("L'article 5 est abrogé.", "abrogates") == [1]


@pytest.mark.parametrize(
    ("end", "start", "overlaps"),
    [("1991-12-31", "1992-01-01", False), ("1992-01-01", "1992-01-01", True), (None, "1992", True)],
)
def test_final_overlap_check(plain: Db, end: str | None, start: str, overlaps: bool) -> None:
    plain.conn.execute("UPDATE article_version SET valid_to = ?", (end,))
    plain.version(1, "Autre.", "1992-01-01" if start == "1992" else start)
    law = fetch_legal_text(plain.conn, 1)
    if overlaps:
        with pytest.raises(TimelineConflict, match="overlap"):
            _check_no_overlap(plain.conn, 1, law)
    else:
        _check_no_overlap(plain.conn, 1, law)


def test_same_day_jo_tiebreak_succeeds_with_distinct_jo_numbers(plain: Db) -> None:
    """E08: two amendments on the same day succeed when their JO numbers break the tie."""
    first_law = plain.law("loi-00-01")
    second_law = plain.law("loi-00-02")
    plain.conn.execute("UPDATE legal_text SET jo_number = '10' WHERE id = ?", (first_law,))
    plain.conn.execute("UPDATE legal_text SET jo_number = '11' WHERE id = ?", (second_law,))
    plain.conn.commit()

    plain.apply(modify("Premier."), by="loi-00-01", date="1992-01-01")
    ids = plain.apply(modify("Second."), by="loi-00-02", date="1992-01-01")
    assert len(ids) == 2
    flags_rows = plain.conn.execute(
        "SELECT flags_json FROM article_version WHERE article_id = 1"
    ).fetchall()
    assert any("same_day_jo_tiebreak" in (row[0] or "") for row in flags_rows)
    lookup = plain.vm.as_of(f"{LAW}#5", "1992-06-01")
    assert lookup.status == "in_force" and lookup.reliable is True
    assert lookup.version is not None and lookup.version.content == "Second."


def test_publication_date_fallback_when_no_explicit_date(plain: Db) -> None:
    """P-001: absent explicit dates, source_document.publication_date is used as fallback."""
    from app.common.repository import get_or_create_source, insert_source_document

    src_id = get_or_create_source(plain.conn, name="fake-jo")
    doc_id = insert_source_document(
        plain.conn,
        source_id=src_id,
        kind="jo_issue",
        title="JO 1993-04",
        language="fr",
        url="https://example.invalid/jo-1993-04.pdf",
        local_path="data/fixtures/jo-1993-04.pdf",
        sha256="c" * 64,
        extraction_method="text_layer",
        page_count=1,
        publication_date="1993-04-15",
    )
    amending_id = plain.law("loi-00-93")
    plain.conn.execute(
        "UPDATE legal_text SET source_document_id = ? WHERE id = ?", (doc_id, amending_id)
    )
    plain.conn.commit()

    plain.apply(modify("Via JO."), by="loi-00-93", date=None)
    views = plain.vm.list_versions(f"{LAW}#5")
    assert views[-1].valid_from == "1993-04-15"
    flags_row = plain.conn.execute(
        "SELECT flags_json FROM article_version WHERE id = ?", (views[-1].version_id,)
    ).fetchone()
    assert flags_row is not None and "publication_date_fallback" in (flags_row[0] or "")
