"""Build dev/held-out JSON test sets and report from annotated CSV (Feature F7.1)."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "backend") not in sys.path:
    sys.path.insert(0, str(REPO / "backend"))

from app.common.config import get_settings, resolve_db_path
from app.common.models import EvalQuestion
from app.f7_eval.questions import (
    assign_split,
    export_testset_json,
    import_questions,
    load_questions_csv,
    resolve_refs,
)

LEVELS: tuple[str, ...] = ("direct", "combined", "practical", "dated", "out_of_scope")
LANGUAGES: tuple[str, ...] = ("fr", "ar")


def _lang_level_table(questions: Sequence[EvalQuestion]) -> list[str]:
    """Render Language x Level counts table for all languages present."""
    counts = Counter((q.language, q.level) for q in questions)
    extra = sorted({q.language for q in questions} - set(LANGUAGES))
    langs = (*LANGUAGES, *extra)
    lines = [
        "## Language x Level",
        "",
        "| Language | " + " | ".join(LEVELS) + " | Total |",
        "| --- | " + " | ".join("---:" for _ in LEVELS) + " | ---: |",
    ]
    for lang in langs:
        row = [str(counts[(lang, lvl)]) for lvl in LEVELS]
        total = sum(counts[(lang, lvl)] for lvl in LEVELS)
        lines.append(f"| {lang} | " + " | ".join(row) + f" | {total} |")
    totals = [str(sum(counts[(lang, lvl)] for lang in langs)) for lvl in LEVELS]
    lines.append("| Total | " + " | ".join(totals) + f" | {len(questions)} |")
    return lines


def _level_split_table(questions: Sequence[EvalQuestion]) -> list[str]:
    """Render Level x (dev, heldout) counts table."""
    counts = Counter((q.level, q.split) for q in questions)
    lines = [
        "",
        "## Level x Split",
        "",
        "| Level | dev | heldout | Total |",
        "| --- | ---: | ---: | ---: |",
    ]
    for lvl in LEVELS:
        d, h = counts[(lvl, "dev")], counts[(lvl, "heldout")]
        lines.append(f"| {lvl} | {d} | {h} | {d + h} |")
    td = sum(counts[(lvl, "dev")] for lvl in LEVELS)
    th = sum(counts[(lvl, "heldout")] for lvl in LEVELS)
    lines.append(f"| Total | {td} | {th} | {td + th} |")
    return lines


def _unresolved_lines(
    questions: Sequence[EvalQuestion],
    resolved: Mapping[str, tuple[Sequence[int], Sequence[str]]],
) -> list[str]:
    """Render Unresolved References section."""
    lines = ["", "## Unresolved References", ""]
    unres = [
        (q, resolved[q.external_id][1]) for q in questions if resolved[q.external_id][1]
    ]
    if not unres:
        lines.append("None (all expected article references resolved).")
        return lines
    lines.extend(
        [
            "Questions with unresolved references are omitted from both JSON files:",
            "",
            "| external_id | split | language | unresolved refs |",
            "| --- | --- | --- | --- |",
        ]
    )
    for q, refs in unres:
        lines.append(
            f"| {q.external_id} | {q.split} | {q.language} | {', '.join(refs)} |"
        )
    return lines


def _scorable_lines(
    questions: Sequence[EvalQuestion],
    resolved: Mapping[str, tuple[Sequence[int], Sequence[str]]],
) -> list[str]:
    """Render Scorable Questions per Split section and held-out notice."""
    scorable = {
        sp: sum(
            1
            for q in questions
            if q.split == sp
            and q.language == "fr"
            and q.as_of_date is None
            and not q.should_refuse
            and not resolved[q.external_id][1]
        )
        for sp in ("dev", "heldout")
    }
    return [
        "",
        "## Scorable Questions per Split",
        "",
        "Criteria: French (`fr`), no `as_of_date`, `should_refuse` is false, all refs resolved.",
        "",
        f"- `dev`: {scorable['dev']}",
        f"- `heldout`: {scorable['heldout']}",
        f"- Total scorable: {scorable['dev'] + scorable['heldout']}",
        "",
        "Held-out questions were not evaluated.",
    ]


# @feature F7.1  render_testset_report - formats test set split and resolution report
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    python tools/run.py testset-build --csv data/questions/test_set_v1.csv --out data/questions
def render_testset_report(
    questions: Sequence[EvalQuestion],
    resolved: Mapping[str, tuple[Sequence[int], Sequence[str]]],
    csv_label: str,
) -> str:
    """Render deterministic Markdown report for test set split, resolution, and scorability.

    Inputs: split-assigned questions, resolved map {external_id: (ids, unresolved)}, source label.
    Outputs: Markdown report string ending with newline.
    Example: render_testset_report(qs, resolved, "data/questions/test_set_v1.csv")
    """
    lines = [
        "# Test Set v1 Report",
        "",
        f"Source: `{csv_label}` ({len(questions)} questions).",
        "",
        *_lang_level_table(questions),
        *_level_split_table(questions),
        *_unresolved_lines(questions, resolved),
        *_scorable_lines(questions, resolved),
    ]
    return "\n".join(lines) + "\n"


# @feature F7.1  build_testset - builds dev/heldout JSON files and Markdown report from CSV
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    python tools/run.py testset-build --csv data/questions/test_set_v1.csv --out data/questions
def build_testset(
    csv_path: Path,
    out_dir: Path,
    db_path: Path,
    report_path: Path,
    *,
    write_db: bool = False,
) -> str:
    """Load CSV, assign D-019 split, resolve refs read-only, export JSONs, and write report.

    Inputs: csv_path, out_dir, db_path, report_path, optional write_db flag.
    Outputs: rendered Markdown report string. Writes DB qa_test only when write_db is True.
    Example: build_testset(Path("q.csv"), Path("out"), Path("db.sqlite"), Path("report.md"))
    """
    questions = assign_split(load_questions_csv(csv_path))
    conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        resolved = {
            q.external_id: resolve_refs(conn, q.expected_article_refs, q.as_of_date)
            for q in questions
        }
    finally:
        conn.close()
    if write_db:
        import_questions(db_path, questions, replace=False)
    split_map = {q.external_id: q.split for q in questions}
    export_testset_json(questions, resolved, split_map, out_dir)
    try:
        csv_label = csv_path.resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        csv_label = csv_path.as_posix()
    report = render_testset_report(questions, resolved, csv_label)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8", newline="\n")
    return report


# @feature F7.1  main - CLI entrypoint for testset-build
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    python tools/run.py testset-build --csv data/questions/test_set_v1.csv --out data/questions
def main(argv: list[str] | None = None) -> int:
    """Parse CLI options, build dev/heldout JSON test sets, and print Markdown report.

    Inputs: optional argv list (--csv, --out, --db, --report, --write-db).
    Outputs: exit code 0 on success, 2 if CSV or DB is missing/invalid.
    Example: main(["--csv", "data/questions/test_set_v1.csv", "--out", "data/questions"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python tools/testset_build.py")
    p.add_argument("--csv", type=Path, default=REPO / "data/questions/test_set_v1.csv")
    p.add_argument("--out", type=Path, default=REPO / "data/questions")
    p.add_argument("--db", type=Path, default=None)
    p.add_argument(
        "--report", type=Path, default=REPO / "docs/results/testset_v1_report.md"
    )
    p.add_argument("--write-db", action="store_true")
    ns = p.parse_args(argv)
    db = ns.db if ns.db is not None else resolve_db_path(get_settings())
    if not ns.csv.is_file() or not db.is_file():
        print(f"Missing CSV or DB: csv={ns.csv} db={db}", file=sys.stderr)
        return 2
    report = build_testset(ns.csv, ns.out, db, ns.report, write_db=ns.write_db)
    print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
