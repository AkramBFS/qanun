"""Tests for F7.1 CSV question loader, D-019 split rule, SQLite import, and JSON export."""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

import pytest
from tools.testset_build import build_testset

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import EvalQuestion
from app.common.repository import (
    count_rows,
    insert_article,
    insert_article_version,
    insert_legal_text,
)
from app.f7_eval.f7_3_testset import load_tests
from app.f7_eval.questions import (
    EXPECTED_CSV_COLUMNS,
    assign_split,
    export_testset_json,
    import_questions,
    load_questions_csv,
    resolve_refs,
)

_HEADER = ",".join(EXPECTED_CSV_COLUMNS)


def _make_q(ext_id: str, level: str = "direct", *, split: str = "dev") -> EvalQuestion:
    """Create a synthetic EvalQuestion for split/export unit tests."""
    return EvalQuestion(
        external_id=ext_id,
        question=f"FAKE question {ext_id}?",
        language="fr",
        level=level,  # type: ignore[arg-type]
        split=split,  # type: ignore[arg-type]
        expected_article_refs=[] if level == "out_of_scope" else ["fake-law#1"],
        should_refuse=(level == "out_of_scope"),
    )


def _seed_temp_db(db_path: Path) -> tuple[int, int, int]:
    """Initialize db_path and insert fake articles with snapshot and dated versions."""
    db_init(db_path)
    conn = connect(db_path)
    try:
        with conn:
            tid = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
            a1 = insert_article(
                conn,
                legal_text_id=tid,
                unit_id=None,
                number="1",
                base_number=1,
                sub_number=None,
                suffix=None,
                order_idx=1,
            )
            v1 = insert_article_version(conn, article_id=a1, content="S", paragraphs=["S"])
            a52 = insert_article(
                conn,
                legal_text_id=tid,
                unit_id=None,
                number="52 bis",
                base_number=52,
                sub_number=None,
                suffix="bis",
                order_idx=2,
            )
            v_old = insert_article_version(
                conn,
                article_id=a52,
                content="Old",
                paragraphs=["Old"],
                valid_from="1990-01-01",
                valid_to="1994-12-31",
                version_kind="original",
            )
            v_new = insert_article_version(
                conn,
                article_id=a52,
                content="New",
                paragraphs=["New"],
                valid_from="1995-01-01",
                valid_to=None,
                version_kind="amendment",
            )
        return v1, v_old, v_new
    finally:
        conn.close()


def test_load_questions_csv_header_bom_and_errors(tmp_path: Path) -> None:
    """Reject bad headers, accept BOM, and aggregate all row errors with row numbers."""
    bad_hdr = tmp_path / "bad_header.csv"
    bad_hdr.write_text("external_id,language,question\nQ001,fr,Test?\n", encoding="utf-8")
    with pytest.raises(ValueError, match="header"):
        load_questions_csv(bad_hdr)

    bom_csv = tmp_path / "valid_bom.csv"
    bom_csv.write_text(
        "\ufeff" + _HEADER + "\n" + 'Q001,fr,direct,"Fake?","Ans","fake-law#52 bis",,0,Anas,\n',
        encoding="utf-8",
    )
    assert load_questions_csv(bom_csv)[0].expected_article_refs == ["fake-law#52 bis"]

    bad_rows = tmp_path / "bad_rows.csv"
    bad_rows.write_text(
        "\n".join(
            [
                _HEADER,
                'Q001,fr,direct,"Fake 1?","A","fake-law#1",,0,Anas,',
                'Q001,123,bogus,"","A","badref;fake-law#1;",1995-99-99,1,Anas,',
                'Q002,fr,out_of_scope,"Refusal with ref?",,"fake-law#1",,1,Anas,',
                'Q003,ar,dated,"Missing ref?",,,1995-01-01,0,Anas,',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError) as exc_info:
        load_questions_csv(bad_rows)
    msg = str(exc_info.value)
    assert "row 3:" in msg and "duplicate external_id" in msg
    assert "invalid language" in msg and "invalid level" in msg
    assert "empty question" in msg and "invalid ref" in msg
    assert "row 4:" in msg and "refusal has non-empty" in msg
    assert "row 5:" in msg and "non-refusal has empty" in msg


def test_assign_split_d019_synthetic_groups_12_and_3() -> None:
    """Verify exact (pos mod 5 in {2, 4}) split positions on groups of 12 and 3."""
    g12 = [_make_q(f"Q{i:03d}", level="direct") for i in range(1, 13)]
    g3 = [_make_q(f"Q{i:03d}", level="practical") for i in range(101, 104)]
    shuffled = list(reversed(g12)) + list(reversed(g3))
    out1, out2 = assign_split(shuffled), assign_split(shuffled)
    assert out1 == out2
    assert [q.external_id for q in out1] == [q.external_id for q in shuffled]

    splits = {q.external_id: q.split for q in out1}
    assert {q.external_id for q in g12 if splits[q.external_id] == "heldout"} == {
        "Q002",
        "Q004",
        "Q007",
        "Q009",
        "Q012",
    }
    assert {q.external_id for q in g12 if splits[q.external_id] == "dev"} == {
        "Q001",
        "Q003",
        "Q005",
        "Q006",
        "Q008",
        "Q010",
        "Q011",
    }
    assert {q.external_id for q in g3 if splits[q.external_id] == "heldout"} == {"Q102"}
    assert {q.external_id for q in g3 if splits[q.external_id] == "dev"} == {"Q101", "Q103"}


def test_load_real_test_set_v1_csv_and_split() -> None:
    """Verify data/questions/test_set_v1.csv loads 60 rows with expected distributions."""
    repo_root = Path(__file__).resolve().parents[3]
    qs = assign_split(load_questions_csv(repo_root / "data" / "questions" / "test_set_v1.csv"))
    assert len(qs) == 60
    assert Counter(q.language for q in qs) == {"fr": 49, "ar": 11}
    assert Counter(q.level for q in qs) == {
        "direct": 19,
        "combined": 6,
        "practical": 4,
        "dated": 8,
        "out_of_scope": 23,
    }
    assert Counter(q.split for q in qs) == {"dev": 36, "heldout": 24}


def test_adding_questions_keeps_the_first_30_splits() -> None:
    """Q031-Q040 sort after Q001-Q030, so the first 30 keep their D-019 split."""
    repo_root = Path(__file__).resolve().parents[3]
    qs = load_questions_csv(repo_root / "data" / "questions" / "test_set_v1.csv")
    first_30 = [q for q in qs if int(q.external_id[1:]) <= 30]
    before = {q.external_id: q.split for q in assign_split(first_30)}
    after = {q.external_id: q.split for q in assign_split(qs)}
    assert all(after[qid] == split for qid, split in before.items())


def test_dated_wording_answers_are_quoted_from_the_jo_manifests() -> None:
    """Each part of the Q031-Q040 answers is verbatim in the confirmed JO wording of its article.

    The manifests hold the wordings read on JO 17/1990, 68/1991 and 43/1996 (F3.2).
    """
    repo_root = Path(__file__).resolve().parents[3]
    wordings: dict[str, str] = {}
    for name in ("loi-90-11-art73.verified.json", "loi-90-11-art42-44.verified.json"):
        manifest = json.loads((repo_root / "data" / "manifests" / name).read_text("utf-8"))
        for article in manifest["articles"]:
            ref = f"loi-90-11#{article['number']}"
            for version in article["versions"]:
                wordings[ref] = wordings.get(ref, "") + " " + " ".join(version["paragraphs"])
    questions = load_questions_csv(repo_root / "data" / "questions" / "test_set_v1.csv")
    new = [q for q in questions if 31 <= int(q.external_id[1:]) <= 40]
    assert len(new) == 10
    for q in new:
        assert q.expected_answer, q.external_id
        text = " ".join(wordings[ref] for ref in q.expected_article_refs)
        for part in q.expected_answer.split(" ; "):
            assert part in text, q.external_id


def test_arabic_answers_quote_the_cited_article_of_loi_90_11() -> None:
    """Each Arabic answer is verbatim inside its cited article on JO 17/1990 page 565."""
    repo_root = Path(__file__).resolve().parents[3]
    page = (repo_root / "data" / "ocr_reference" / "A1990017_p005.txt").read_text(encoding="utf-8")
    parts = re.split(r"^المادة (\d+) :", page, flags=re.MULTILINE)
    articles = {
        f"loi-90-11#{number}": " ".join(text.split())
        for number, text in zip(parts[1::2], parts[2::2], strict=True)
    }
    questions = load_questions_csv(repo_root / "data" / "questions" / "test_set_v1.csv")
    arabic = [q for q in questions if q.language == "ar" and not q.should_refuse]
    assert len(arabic) == 5
    loi_90_11_arabic = [q for q in arabic if q.expected_article_refs[0].startswith("loi-90-11#")]
    assert len(loi_90_11_arabic) >= 4
    for q in arabic:
        assert len(q.expected_article_refs) == 1
        assert q.expected_answer
        ref = q.expected_article_refs[0]
        if ref.startswith("loi-90-11#"):
            assert q.expected_answer in articles[ref], q.external_id


def test_resolve_refs_temp_db(tmp_path: Path) -> None:
    """Verify resolve_refs handles snapshot, dated in-force, out-of-range, and missing refs."""
    db_file = tmp_path / "resolve.sqlite"
    v1, v_old, v_new = _seed_temp_db(db_file)
    conn = connect(db_file)
    try:
        assert resolve_refs(conn, ["fake-law#1", "missing#9"], None) == ([v1], ["missing#9"])
        assert resolve_refs(conn, ["fake-law#52 bis"], "1992-06-01") == ([v_old], [])
        assert resolve_refs(conn, ["fake-law#52 bis"], "1996-01-01") == ([v_new], [])
        assert resolve_refs(conn, ["fake-law#52 bis"], "1980-01-01") == ([], ["fake-law#52 bis"])
    finally:
        conn.close()


def test_import_questions_temp_db(tmp_path: Path) -> None:
    """Verify import_questions stores resolved refs in qa_test and supports replace."""
    db_file = tmp_path / "import.sqlite"
    _seed_temp_db(db_file)
    qs = [
        _make_q("Q001").model_copy(update={"expected_article_refs": ["fake-law#1", "missing#9"]}),
        _make_q("Q002").model_copy(
            update={"expected_article_refs": ["missing#1"], "language": "ar"}
        ),
    ]
    assert import_questions(db_file, qs, replace=False) == 2
    assert import_questions(db_file, qs[:1], replace=False) == 1
    conn = connect(db_file)
    try:
        assert count_rows(conn, "qa_test") == 2
        r1 = conn.execute(
            "SELECT expected_article_refs_json FROM qa_test WHERE external_id='Q001'"
        ).fetchone()
        r2 = conn.execute(
            "SELECT expected_article_refs_json FROM qa_test WHERE external_id='Q002'"
        ).fetchone()
        assert json.loads(r1["expected_article_refs_json"]) == ["fake-law#1"]
        assert json.loads(r2["expected_article_refs_json"]) == []
    finally:
        conn.close()
    assert import_questions(db_file, qs[:1], replace=True) == 1
    conn = connect(db_file)
    try:
        assert count_rows(conn, "qa_test") == 1
    finally:
        conn.close()


def test_export_testset_json_and_build_testset_cli(tmp_path: Path) -> None:
    """Verify JSON schema export excludes unresolved refs and build_testset stays read-only."""
    db_file = tmp_path / "build.sqlite"
    v1, v_old, _ = _seed_temp_db(db_file)
    csv_path = tmp_path / "q.csv"
    csv_path.write_text(
        "\n".join(
            [
                _HEADER,
                'Q001,fr,direct,"FAKE direct?","A","fake-law#1",,0,Anas,',
                'Q002,fr,dated,"FAKE dated?","","fake-law#52 bis",1992-06-01,0,Anas,',
                'Q003,fr,out_of_scope,"FAKE refuse?",,,,1,Anas,',
                'Q004,ar,direct,"FAKE unresolved?","A","missing#1",,0,Anas,',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "out"
    report = build_testset(csv_path, out_dir, db_file, tmp_path / "report.md", write_db=False)
    assert "Held-out questions were not evaluated." in report and "Q004" in report
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("SELECT COUNT(*) FROM qa_test").fetchone()[0] == 0

    all_items = load_tests(out_dir / "test_set_v1.dev.json") + load_tests(
        out_dir / "test_set_v1.heldout.json"
    )
    by_id = {item["id"]: item for item in all_items}
    assert set(by_id) == {1, 2, 3}
    assert by_id[1]["expected_version_ids"] == [v1]
    assert by_id[2]["level"] == "direct" and by_id[2]["expected_version_ids"] == [v_old]
    assert by_id[3]["level"] == "direct" and by_id[3]["should_refuse"] is True
    dev_p, held_p, excl = export_testset_json(
        [_make_q("Q001"), _make_q("Q004")],
        {"Q001": ([v1], []), "Q004": ([], ["missing#1"])},
        {"Q001": "dev", "Q004": "dev"},
        tmp_path / "direct_export",
    )
    assert (
        excl == ["Q004"]
        and [x["id"] for x in load_tests(dev_p)] == [1]
        and load_tests(held_p) == []
    )


def test_load_questions_csv_and_report_accept_any_language_code(tmp_path: Path) -> None:
    """CSV loader and testset report handle non-fr/ar ISO language codes cleanly."""
    from tools.testset_build import render_testset_report

    csv_path = tmp_path / "multi.csv"
    csv_path.write_text(
        "\n".join(
            [
                _HEADER,
                'Q001,en,direct,"What is the rule?","Ans","fake-law#1",,0,Lead,',
                'Q002,es,direct,"¿Cuál es la regla?","Ans","fake-law#1",,0,Lead,',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    qs = load_questions_csv(csv_path)
    assert [q.language for q in qs] == ["en", "es"]
    report = render_testset_report(qs, {"Q001": ([1], []), "Q002": ([1], [])}, "multi.csv")
    assert "| en |" in report and "| es |" in report
