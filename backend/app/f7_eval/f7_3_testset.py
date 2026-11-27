"""Evaluation test set schema validation and loading (Feature F7.3)."""

import json
from datetime import date
from pathlib import Path

REQUIRED_FIELDS: frozenset[str] = frozenset(
    {"id", "question", "level", "expected_version_ids", "as_of_date", "should_refuse"}
)
OPTIONAL_FIELDS: frozenset[str] = frozenset({"expected_answer"})
ALLOWED_FIELDS: frozenset[str] = REQUIRED_FIELDS | OPTIONAL_FIELDS
ALLOWED_LEVELS: frozenset[str] = frozenset({"direct", "combined", "practical"})


def _validate_date(as_of: object, qid: object) -> None:
    """Validate that as_of_date is either None or a real calendar date in YYYY-MM-DD format."""
    if as_of is None:
        return
    if not isinstance(as_of, str):
        raise ValueError(
            f"Question {qid}: as_of_date must be str or None, got {type(as_of).__name__}"
        )
    if len(as_of) != 10 or as_of[4] != "-" or as_of[7] != "-":
        raise ValueError(f"Question {qid}: as_of_date {as_of!r} is not in YYYY-MM-DD format")
    try:
        date.fromisoformat(as_of)
    except ValueError as exc:
        raise ValueError(
            f"Question {qid}: as_of_date {as_of!r} is not a valid calendar date"
        ) from exc


def _validate_types_and_values(test: dict, qid: object) -> None:
    """Check types and constraints for id, question, should_refuse, and level."""
    if type(test["id"]) is not int:
        raise ValueError(f"Question {qid}: id must be an int, got {type(test['id']).__name__}")
    if not isinstance(test["question"], str) or not test["question"].strip():
        raise ValueError(f"Question {qid}: question must be a non-empty string after strip")
    if type(test["should_refuse"]) is not bool:
        val_type = type(test["should_refuse"]).__name__
        raise ValueError(f"Question {qid}: should_refuse must be a bool, got {val_type}")
    if test["level"] not in ALLOWED_LEVELS:
        raise ValueError(
            f"Question {qid}: level must be one of {sorted(ALLOWED_LEVELS)}, got {test['level']!r}"
        )


def _validate_expected_ids(test: dict, qid: object) -> None:
    """Check expected_version_ids type and refusal consistency."""
    ids = test["expected_version_ids"]
    if type(ids) is not list or not all(type(v) is int for v in ids):
        raise ValueError(f"Question {qid}: expected_version_ids must be a list of ints")
    if any(v <= 0 for v in ids):
        raise ValueError(f"Question {qid}: expected_version_ids must contain positive ints")
    if len(ids) != len(set(ids)):
        raise ValueError(f"Question {qid}: expected_version_ids contains duplicate ints")
    if test["should_refuse"] and len(ids) > 0:
        raise ValueError(
            f"Question {qid}: should_refuse is True but expected_version_ids is not empty"
        )
    if not test["should_refuse"] and len(ids) == 0:
        raise ValueError(
            f"Question {qid}: should_refuse is False but expected_version_ids is empty"
        )


# @feature F7.3  validate_test - validates structure and fields of a test question
# @tests   backend/tests/f7_eval/test_testset.py
# @demo    make demo F=F7.3
def validate_test(test: dict) -> None:
    """Validate that a single test question dictionary conforms to required schema.

    Inputs:
        test: Dictionary containing question fields.

    Outputs:
        None. Raises ValueError if any requirement is violated.

    Example:
        >>> q = {
        ...     "id": 1,
        ...     "question": "Duree legale?",
        ...     "level": "direct",
        ...     "expected_version_ids": [10],
        ...     "as_of_date": "2024-01-01",
        ...     "should_refuse": False,
        ... }
        >>> validate_test(q)
    """
    if not isinstance(test, dict):
        raise ValueError(f"Test item must be a dict, got {type(test).__name__}")

    qid = test.get("id", "<missing>")

    missing = [f for f in sorted(REQUIRED_FIELDS) if f not in test]
    if missing:
        raise ValueError(f"Question {qid}: missing required field(s): {', '.join(missing)}")

    extra = [f for f in sorted(test.keys()) if f not in ALLOWED_FIELDS]
    if extra:
        raise ValueError(f"Question {qid}: unknown field(s): {', '.join(extra)}")

    _validate_types_and_values(test, qid)
    _validate_expected_ids(test, qid)
    _validate_date(test["as_of_date"], qid)

    if "expected_answer" in test and not isinstance(test["expected_answer"], str):
        ans_type = type(test["expected_answer"]).__name__
        raise ValueError(f"Question {qid}: expected_answer must be a str, got {ans_type}")


# @feature F7.3  load_tests - loads and validates a JSON test set file
# @tests   backend/tests/f7_eval/test_testset.py
# @demo    make demo F=F7.3
def load_tests(path: str | Path) -> list[dict]:
    """Read a UTF-8 JSON test set file and validate every test item.

    Inputs:
        path: Path to the JSON file as a string or Path object.

    Outputs:
        List of validated test question dictionaries.

    Example:
        >>> tests = load_tests("data/fixtures/fake_tests.json")  # doctest: +SKIP
        >>> len(tests) >= 0
        True
    """
    file_path = Path(path)
    content = file_path.read_text(encoding="utf-8-sig")
    data = json.loads(content)

    if type(data) is not list:
        raise ValueError(f"JSON root must be a list, got {type(data).__name__} in {path}")

    seen_ids: set[int] = set()
    for item in data:
        validate_test(item)
        qid = item["id"]
        if qid in seen_ids:
            raise ValueError(f"Duplicate question id {qid} in {path}")
        seen_ids.add(qid)

    return data


def _demo() -> None:
    """Run a small console demonstration of test validation."""
    toy_test = {
        "id": 1,
        "question": "Quelle est la duree legale du travail ?",
        "level": "direct",
        "expected_version_ids": [10],
        "as_of_date": "2024-01-01",
        "should_refuse": False,
        "expected_answer": "40 heures par semaine.",
    }
    validate_test(toy_test)
    print(f"Validated question {toy_test['id']}: {toy_test['question']}")


if __name__ == "__main__":
    _demo()
