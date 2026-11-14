"""Evaluation benchmark question loading, import and splitting contracts (Feature F7.1)."""

from collections.abc import Sequence
from pathlib import Path

from app.common.models import EvalQuestion


# @feature F7.1  load_questions_csv - parses annotated evaluation questions from CSV
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.1
def load_questions_csv(path: Path) -> list[EvalQuestion]:
    """Read annotated corpus evaluation questions from a UTF-8 CSV file.

    Owner: Moundji. Feature F7.1. Validates refs, language, level, and annotator metadata.
    Inputs: CSV file path. Outputs: list of EvalQuestion models.
    Example: load_questions_csv(Path("data/fixtures/questions.csv"))
    """
    raise NotImplementedError("load_questions_csv: not implemented yet (Moundji, F7.1)")


# @feature F7.1  import_questions - inserts annotated benchmark questions into qa_test
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.1
def import_questions(
    db_path: Path,
    questions: Sequence[EvalQuestion],
    *,
    replace: bool = False,
) -> int:
    """Import EvalQuestion records into SQLite qa_test table idempotently.

    Owner: Moundji. Feature F7.1. Clears existing rows only when replace=True.
    Inputs: db_path, sequence of EvalQuestion, replace flag. Outputs: count imported.
    Example: import_questions(Path("corp.sqlite"), qs, replace=False)
    """
    raise NotImplementedError("import_questions: not implemented yet (Moundji, F7.1)")


# @feature F7.1  assign_split - partitions questions into stratified dev/heldout sets
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.1
def assign_split(
    questions: Sequence[EvalQuestion],
    *,
    heldout_fraction: float = 0.4,
    seed: int = 20260101,
) -> list[EvalQuestion]:
    """Assign dev or heldout split labels using a deterministic stratified split.

    Owner: Moundji. Feature F7.1. Deterministic stratified split by level and language.
    Inputs: questions, heldout_fraction in (0, 1), fixed PRNG seed.
    Outputs: new list of EvalQuestion copies with split populated.
    Example: assign_split(questions, heldout_fraction=0.4, seed=20260101)
    """
    raise NotImplementedError("assign_split: not implemented yet (Moundji, F7.1)")
