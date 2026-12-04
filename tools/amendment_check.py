"""Check the amending texts of loi 90-11 against its consolidated text (Feature F3.1).

Two steps:
    extract  cut each amending text out of the French OCR pages of its JO issue
             and write it to data/amending_texts/<ref_key>.txt (raw OCR, not edited);
    check    parse each text with parse_amendment_text, after a quote clean-up,
             and compare every operation with the consolidated article in the database.

Usage:
    python tools/amendment_check.py extract --ocr-dir data/interim/ocr_fr
    python tools/amendment_check.py check [--db data/db/jurideazor.sqlite]
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.common.models import AmendmentOperation
from app.f3_versions.amendment_parser import parse_amendment_text
from app.f5_reasoning.verifier import normalize_for_match

TEXTS_DIR = REPO_ROOT / "data" / "amending_texts"
DEFAULT_DB = REPO_ROOT / "data" / "db" / "jurideazor.sqlite"
TARGET = "loi-90-11"
# ref_key -> (JO issue file stem, number as printed). The ref_keys and numbers come from
# data/manifests/loi90-11.manifest.json ("amended_by"); the issue of each text was read on
# the cover index of the French OCR (first page listing it, see docs/results).
AMENDING_TEXTS: dict[str, tuple[str, str]] = {
    "loi-91-29": ("F1991068", "91-29"),
    "decret-legislatif-94-03": ("F1994020", "94-03"),
    "ordonnance-96-21": ("F1996043", "96-21"),
    "ordonnance-97-02": ("F1997003", "97-02"),
    "ordonnance-97-03": ("F1997003", "97-03"),
}
QUOTE_MARKS = '"“”«»„'
MATCH_THRESHOLD = 0.9


@dataclass(frozen=True)
class OperationCheck:
    """One parsed operation compared with the consolidated article.

    Example: OperationCheck("loi-91-29", "modify", "73", 1.0, "matches", 0.97)
    """

    text: str
    kind: str
    target: str
    confidence: float
    verdict: str
    similarity: float | None


def extract_amending_text(issue_text: str, number: str) -> str:
    """Cut one amending text out of the OCR of its whole JO issue.

    The title also appears in the cover index, so the last title occurrence is the body.
    The text ends before its signature line "Fait à Alger".
    Inputs: OCR of every page joined, number such as "97-03". Output: the text.
    Raises ValueError if the title is not found.
    Example: extract_amending_text("Loi n° 91-29 du ...\\nFait à Alger", "91-29")
    """
    num = re.escape(number).replace(r"\-", r"\s*[-—–.]\s*")
    title = rf"^(Loi|Ordonnance|Décret\s+législatif)\s*:?\s*n\S*\s*{num}\s+du"
    found = list(re.finditer(title, issue_text, re.MULTILINE | re.IGNORECASE))
    if not found:
        raise ValueError(f"title of {number} not found")
    start = found[-1].start()
    end = issue_text.find("Fait à Alger", start)
    return issue_text[start : end if end != -1 else len(issue_text)]


def _classify_marks(text: str) -> list[tuple[int, str]]:
    """Label each quote mark: 'open' before "Art", 'close' at a line end, else 'noise'.

    Example: _classify_marks('"Art. 5. — x".') -> [(0, 'open'), (13, 'close')]
    """
    marks = []
    for found in re.finditer(f"[{QUOTE_MARKS}]", text):
        i = found.start()
        rest_of_line = text[i + 1 :].split("\n", 1)[0]
        if re.match(r"\s*A[rı]t\b", text[i + 1 : i + 8]):
            marks.append((i, "open"))
        elif re.fullmatch(r"\s*[.,;:|]?\s*", rest_of_line):
            marks.append((i, "close"))
        else:
            marks.append((i, "noise"))
    return marks


def normalize_ocr_quotes(text: str) -> tuple[str, int]:
    """Turn OCR quote marks into balanced « » pairs, dropping the ones that cannot pair.

    A dropped opener means the wording of that article is not captured: the parser then
    returns it without wording and a low confidence, it never guesses.
    Inputs: OCR text. Outputs: cleaned text and the number of marks dropped.
    Example: normalize_ocr_quotes('x ” y\\n"Art. 5. — z".') -> ('x  y\\n«Art. 5. — z».', 1)
    """
    replace: dict[int, str] = {}
    pending: int | None = None
    for i, kind in _classify_marks(text):
        if kind == "open":
            if pending is not None:
                replace[pending] = ""
            pending = i
        elif kind == "close" and pending is not None:
            replace[pending], replace[i], pending = "«", "»", None
        else:
            replace[i] = ""
    if pending is not None:
        replace[pending] = ""
    chars = [replace.get(i, ch) for i, ch in enumerate(text)]
    return "".join(chars), sum(1 for v in replace.values() if v == "")


def compare_operation(
    op: AmendmentOperation, consolidated: str | None
) -> tuple[str, float | None]:
    """Compare one operation with the consolidated wording of its target article.

    Verdicts: 'absent' (article not in the consolidated text), 'not reflected' (abrogated
    article still printed), 'abrogation reflected', 'no wording' (nothing to compare),
    'matches' (similarity >= 0.9) or 'differs'.
    Inputs: operation, consolidated content or None. Output: (verdict, similarity or None).
    Example: compare_operation(op_with_same_text, same_text) -> ("matches", 1.0)
    """
    if op.kind == "abrogate":
        return (
            ("abrogation reflected", None)
            if consolidated is None
            else ("not reflected", None)
        )
    if consolidated is None:
        return "absent", None
    if not op.new_content:
        return "no wording", None
    a = normalize_for_match(op.new_content).split()
    b = normalize_for_match(consolidated).split()
    ratio = SequenceMatcher(None, a, b, autojunk=False).ratio()
    return ("matches" if ratio >= MATCH_THRESHOLD else "differs"), round(ratio, 3)


def load_consolidated(db_path: Path) -> dict[str, str]:
    """Read the consolidated wording of every non-abrogated article of loi 90-11.

    Input: SQLite path. Output: {article number: content}.
    Example: load_consolidated(DEFAULT_DB)["73"].startswith("Le licenciement")
    """
    query = (
        "SELECT a.number, v.content FROM article a "
        "JOIN legal_text t ON t.id = a.legal_text_id "
        "JOIN article_version v ON v.article_id = a.id "
        "WHERE t.ref_key = ? AND a.abrogated_on IS NULL AND v.is_abrogated_marker = 0"
    )
    with sqlite3.connect(db_path) as conn:
        return {number: content for number, content in conn.execute(query, (TARGET,))}


def check_text(
    ref_key: str, text: str, consolidated: dict[str, str]
) -> list[OperationCheck]:
    """Parse one amending text and compare each operation on loi 90-11.

    Inputs: ref_key, raw OCR text, consolidated wordings. Output: one row per operation.
    Example: check_text("loi-91-29", text, load_consolidated(DEFAULT_DB))
    """
    cleaned, _ = normalize_ocr_quotes(text)
    rows = []
    for op in parse_amendment_text(cleaned, target_ref_key=TARGET):
        verdict, ratio = compare_operation(op, consolidated.get(op.target_number))
        rows.append(
            OperationCheck(
                ref_key, op.kind, op.target_number, op.confidence, verdict, ratio
            )
        )
    return rows


def to_markdown(rows: list[OperationCheck]) -> str:
    """Render the checks as a Markdown table.

    Example: to_markdown([]).startswith("| text |")
    """
    lines = [
        "| text | operation | article | confidence | verdict | similarity |",
        "| --- | --- | --- | ---: | --- | ---: |",
    ]
    for r in rows:
        sim = "-" if r.similarity is None else f"{r.similarity:.3f}"
        lines.append(
            f"| {r.text} | {r.kind} | {r.target} | {r.confidence:.1f} | {r.verdict} | {sim} |"
        )
    return "\n".join(lines)


def _cmd_extract(ocr_dir: Path) -> int:
    """Write data/amending_texts/<ref_key>.txt from the OCR pages of each issue."""
    TEXTS_DIR.mkdir(parents=True, exist_ok=True)
    for ref_key, (stem, number) in AMENDING_TEXTS.items():
        pages = sorted(ocr_dir.glob(f"{stem}_p*.txt"))
        issue = "\n".join(p.read_text(encoding="utf-8") for p in pages)
        text = extract_amending_text(issue, number)
        (TEXTS_DIR / f"{ref_key}.txt").write_text(text, encoding="utf-8", newline="\n")
        print(f"{ref_key}: {len(text)} chars")
    return 0


def _cmd_check(db_path: Path) -> int:
    """Print the comparison table for every amending text."""
    consolidated = load_consolidated(db_path)
    rows: list[OperationCheck] = []
    for ref_key in AMENDING_TEXTS:
        text = (TEXTS_DIR / f"{ref_key}.txt").read_text(encoding="utf-8")
        rows += check_text(ref_key, text, consolidated)
    print(to_markdown(rows))
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point: extract or check."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("extract").add_argument("--ocr-dir", type=Path, required=True)
    sub.add_parser("check").add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args(argv)
    if args.command == "extract":
        return _cmd_extract(args.ocr_dir)
    return _cmd_check(args.db)


if __name__ == "__main__":
    raise SystemExit(main())
