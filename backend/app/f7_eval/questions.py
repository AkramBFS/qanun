"""Evaluation benchmark question loading, import, splitting and export (Feature F7.1)."""

from __future__ import annotations

import csv
import json
import sqlite3
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, get_args

from app.common.db import connect
from app.common.models import Difficulty, EvalQuestion
from app.common.refs import article_sort_key, split_article_ref
from app.common.repository import fetch_article_versions, resolve_article_ref, save_qa_tests
from app.common.temporal import is_in_force, parse_iso_date
from app.common.textutil import normalize_language_code
from app.f7_eval.f7_3_testset import ALLOWED_LEVELS, validate_test

EXPECTED_CSV_COLUMNS = tuple(
    "external_id,language,level,question,expected_answer,"
    "expected_article_refs,as_of_date,should_refuse,annotated_by,notes".split(",")
)
_LEVELS = frozenset(get_args(Difficulty))


def _parse_refs(raw: str, row_num: int, errors: list[str]) -> tuple[list[str], bool]:
    """Parse semicolon-separated '<ref_key>#<number>' references for one CSV row."""
    if not raw.strip():
        return [], False
    refs, bad = [], False
    for piece in raw.split(";"):
        token = piece.strip()
        try:
            ref_key, number = split_article_ref(token)
            article_sort_key(number)
            refs.append(f"{ref_key}#{number}")
        except ValueError as exc:
            errors.append(f"row {row_num}: invalid ref {token!r} ({exc})")
            bad = True
    return refs, bad


def _parse_row(
    row: Mapping[str | None, Any], row_num: int, seen_ids: set[str], errors: list[str]
) -> EvalQuestion | None:
    """Validate one CSV DictReader row into an EvalQuestion or record all errors."""
    if None in row or any(row.get(c) is None for c in EXPECTED_CSV_COLUMNS):
        errors.append(f"row {row_num}: column count does not match header")
        return None
    n0 = len(errors)
    g = {c: str(row[c]).strip() for c in EXPECTED_CSV_COLUMNS}
    if not g["external_id"]:
        errors.append(f"row {row_num}: empty external_id")
    elif g["external_id"] in seen_ids:
        errors.append(f"row {row_num}: duplicate external_id {g['external_id']!r}")
    else:
        seen_ids.add(g["external_id"])
    lang_code = ""
    try:
        lang_code = normalize_language_code(g["language"])
    except ValueError:
        errors.append(f"row {row_num}: invalid language {g['language']!r}")
    for col, allowed in (("level", _LEVELS), ("should_refuse", ("0", "1"))):
        if g[col] not in allowed:
            errors.append(f"row {row_num}: invalid {col} {g[col]!r}")
    if not g["question"]:
        errors.append(f"row {row_num}: empty question")
    if g["as_of_date"]:
        try:
            parse_iso_date(g["as_of_date"])
        except ValueError as exc:
            errors.append(f"row {row_num}: {exc}")
    refs, ref_err = _parse_refs(g["expected_article_refs"], row_num, errors)
    if g["should_refuse"] == "1" and refs:
        errors.append(f"row {row_num}: refusal has non-empty expected_article_refs")
    elif g["should_refuse"] == "0" and not refs and not ref_err:
        errors.append(f"row {row_num}: non-refusal has empty expected_article_refs")
    if len(errors) > n0:
        return None
    return EvalQuestion(
        external_id=g["external_id"],
        question=g["question"],
        language=lang_code,
        level=g["level"],  # type: ignore[arg-type]
        expected_answer=g["expected_answer"] or None,
        expected_article_refs=refs,
        as_of_date=g["as_of_date"] or None,
        should_refuse=(g["should_refuse"] == "1"),
        annotated_by=g["annotated_by"] or None,
        notes=g["notes"] or None,
    )


# @feature F7.1  load_questions_csv - parses annotated evaluation questions from CSV
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    make demo F=F7.1
def load_questions_csv(path: Path) -> list[EvalQuestion]:
    """Read and validate evaluation questions from a UTF-8 CSV (BOM accepted).

    Inputs: path to CSV. Outputs: list of EvalQuestion; raises ValueError listing all errors.
    Example: load_questions_csv(Path("data/questions/test_set_v1.csv"))
    """
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != EXPECTED_CSV_COLUMNS:
            raise ValueError(f"Invalid CSV header: got {reader.fieldnames}")
        questions, seen_ids, errors = [], set(), []
        for row_num, row in enumerate(reader, start=2):
            parsed = _parse_row(row, row_num, seen_ids, errors)
            if parsed is not None:
                questions.append(parsed)
    if errors:
        raise ValueError("Invalid questions CSV:\n" + "\n".join(errors))
    return questions


# @feature F7.1  assign_split - partitions questions into stratified dev/heldout sets
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    make demo F=F7.1
def assign_split(
    questions: Sequence[EvalQuestion],
    *,
    heldout_fraction: float = 0.4,
    seed: int = 20260101,
) -> list[EvalQuestion]:
    """Assign dev or heldout split labels using the deterministic D-019 rule.

    Inputs: questions sequence; heldout_fraction/seed kept for contract compatibility.
    Outputs: new EvalQuestion list with split set. Example: assign_split(questions)
    """
    _ = heldout_fraction, seed
    by_level: dict[str, list[EvalQuestion]] = defaultdict(list)
    for q in questions:
        by_level[q.level].append(q)
    splits: dict[str, str] = {}
    for group in by_level.values():
        for pos, q in enumerate(sorted(group, key=lambda x: x.external_id), start=1):
            splits[q.external_id] = "heldout" if pos % 5 in (2, 4) else "dev"
    return [q.model_copy(update={"split": splits[q.external_id]}) for q in questions]


# @feature F7.1  resolve_refs - resolves canonical article refs to version ids
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    make demo F=F7.1
def resolve_refs(
    conn: sqlite3.Connection, refs: Sequence[str], as_of: str | None = None
) -> tuple[list[int], list[str]]:
    """Resolve '<ref_key>#<number>' references to article_version ids in SQLite.

    Inputs: SQLite connection, refs, optional ISO as_of date.
    Outputs: (resolved_version_ids, unresolved_refs); never raises.
    Example: resolve_refs(c, ["law#1"])
    """
    ids, unresolved = [], []
    for ref in refs:
        aid = resolve_article_ref(conn, ref)
        versions = fetch_article_versions(conn, aid) if aid is not None else []
        if as_of is not None:
            hits = [v for v in versions if is_in_force(v["valid_from"], v["valid_to"], as_of)]
        else:
            hits = [v for v in versions if v["valid_to"] is None]
        if not hits:
            unresolved.append(ref)
        elif (vid := int(hits[-1]["id"])) not in ids:
            ids.append(vid)
    return ids, unresolved


# @feature F7.1  import_questions - inserts annotated benchmark questions into qa_test
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    make demo F=F7.1
def import_questions(
    db_path: Path, questions: Sequence[EvalQuestion], *, replace: bool = False
) -> int:
    """Import EvalQuestion records into SQLite qa_test idempotently.

    Inputs: db_path, EvalQuestion sequence, replace flag.
    Outputs: count imported; unresolved refs never raise. Example: import_questions(db, qs)
    """
    conn = connect(db_path)
    try:
        items: list[tuple[EvalQuestion, list[str]]] = []
        for q in questions:
            _ids, unresolved = resolve_refs(conn, q.expected_article_refs, q.as_of_date)
            missing = set(unresolved)
            items.append((q, [r for r in q.expected_article_refs if r not in missing]))
        with conn:
            return save_qa_tests(conn, items, replace=replace)
    finally:
        conn.close()


# @feature F7.1  export_testset_json - exports dev and heldout test sets in F7.3 JSON format
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    make demo F=F7.1
def export_testset_json(
    questions: Sequence[EvalQuestion],
    resolved: Mapping[str, tuple[Sequence[int], Sequence[str]]],
    split: Mapping[str, str],
    out_dir: Path,
) -> tuple[Path, Path, list[str]]:
    """Export dev and heldout JSON test sets validated with validate_test.

    Inputs: questions, resolved map, split map, out_dir.
    Outputs: (dev_path, heldout_path, excluded_external_ids).
    Example: export_testset_json(qs, resolved, splits, Path("data/questions"))
    """
    buckets: dict[str, list[dict[str, Any]]] = {"dev": [], "heldout": []}
    excluded: list[str] = []
    for q in questions:
        ids, unresolved = resolved.get(q.external_id, ([], []))
        if unresolved:
            excluded.append(q.external_id)
            continue
        # dated/out_of_scope map to "direct"; f4_6/f7_3 skip them via as_of_date/should_refuse.
        item = {
            "id": int(q.external_id[1:] if q.external_id[:1].isalpha() else q.external_id),
            "question": q.question,
            "level": q.level if q.level in ALLOWED_LEVELS else "direct",
            "expected_version_ids": [int(v) for v in ids],
            "as_of_date": q.as_of_date,
            "should_refuse": bool(q.should_refuse),
        }
        validate_test(item)
        buckets[split.get(q.external_id, q.split)].append(item)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {sp: out_dir / f"test_set_v1.{sp}.json" for sp in ("dev", "heldout")}
    for sp, path in paths.items():
        text = json.dumps(buckets[sp], ensure_ascii=False, indent=2) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
    return paths["dev"], paths["heldout"], excluded
