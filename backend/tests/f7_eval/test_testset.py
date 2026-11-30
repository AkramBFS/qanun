"""Unit tests for evaluation test set validation and loading (Feature F7.3)."""

import json
from pathlib import Path

import pytest

from app.f7_eval.f7_3_testset import (
    REQUIRED_FIELDS,
    load_tests,
    validate_test,
)


def good(qid: int = 1, **overrides: object) -> dict:
    """Return a valid test question dictionary with optional field overrides."""
    base: dict = {
        "id": qid,
        "question": "Toy question for Algerian labour law evaluation?",
        "level": "direct",
        "expected_version_ids": [101, 102],
        "as_of_date": "2024-01-15",
        "should_refuse": False,
        "expected_answer": "Toy answer.",
    }
    base.update(overrides)
    return base


def test_valid_question_passes() -> None:
    """Verify answerable question and refusal question with no IDs both pass validation."""
    validate_test(good(1))
    validate_test(good(2, should_refuse=True, expected_version_ids=[]))
    validate_test(good(3, as_of_date=None))
    no_answer = good(4)
    del no_answer["expected_answer"]
    validate_test(no_answer)


@pytest.mark.parametrize("field", sorted(REQUIRED_FIELDS))
def test_missing_required_field_rejected(field: str) -> None:
    """Verify that omitting any required field raises ValueError."""
    data = good(1)
    del data[field]
    with pytest.raises(ValueError, match="missing required field"):
        validate_test(data)


def test_unknown_extra_field_rejected() -> None:
    """Verify that providing an unexpected field raises ValueError to catch typos."""
    data = good(1, unexpected_extra="typo_field")
    with pytest.raises(ValueError, match="unknown field"):
        validate_test(data)


@pytest.mark.parametrize(
    "overrides,match_str",
    [
        ({"id": "1"}, "id must be an int"),
        ({"id": True}, "id must be an int"),
        ({"should_refuse": "False"}, "should_refuse must be a bool"),
        ({"should_refuse": 1}, "should_refuse must be a bool"),
        ({"expected_version_ids": ["101"]}, "expected_version_ids must be a list of ints"),
        ({"expected_version_ids": [True]}, "expected_version_ids must be a list of ints"),
        ({"expected_version_ids": (101, 102)}, "expected_version_ids must be a list of ints"),
        ({"expected_answer": 12345}, "expected_answer must be a str"),
    ],
)
def test_wrong_type_rejected(overrides: dict, match_str: str) -> None:
    """Verify that fields with incorrect types are rejected with a clear message."""
    data = good(1, **overrides)
    with pytest.raises(ValueError, match=match_str):
        validate_test(data)


@pytest.mark.parametrize("bad_q", ["", "   ", "\n\t  "])
def test_empty_or_whitespace_question_rejected(bad_q: str) -> None:
    """Verify that empty or whitespace-only questions are rejected."""
    data = good(1, question=bad_q)
    with pytest.raises(ValueError, match="non-empty string after strip"):
        validate_test(data)


@pytest.mark.parametrize("bad_level", ["unknown", "expert", "", "DIRECT"])
def test_unknown_level_rejected(bad_level: str) -> None:
    """Verify that levels outside allowed set are rejected."""
    data = good(1, level=bad_level)
    with pytest.raises(ValueError, match="level must be one of"):
        validate_test(data)


def test_as_of_date_validation() -> None:
    """Verify invalid calendar dates are rejected while valid dates are accepted."""
    with pytest.raises(ValueError, match="not a valid calendar date"):
        validate_test(good(1, as_of_date="2024-02-30"))

    with pytest.raises(ValueError, match="not in YYYY-MM-DD format"):
        validate_test(good(1, as_of_date="2024-2-1"))

    with pytest.raises(ValueError, match="not a valid calendar date"):
        validate_test(good(1, as_of_date="2023-02-29"))

    with pytest.raises(ValueError, match="as_of_date must be str or None"):
        validate_test(good(1, as_of_date=20240101))

    validate_test(good(1, as_of_date="2024-02-29"))
    validate_test(good(1, as_of_date=None))


def test_refusal_question_with_expected_ids_rejected() -> None:
    """Verify refusal questions must have an empty expected_version_ids list."""
    data = good(1, should_refuse=True, expected_version_ids=[101])
    err_msg = "should_refuse is True but expected_version_ids is not empty"
    with pytest.raises(ValueError, match=err_msg):
        validate_test(data)


def test_answerable_question_with_no_expected_ids_rejected() -> None:
    """Verify answerable questions must specify at least one expected version ID."""
    data = good(1, should_refuse=False, expected_version_ids=[])
    err_msg = "should_refuse is False but expected_version_ids is empty"
    with pytest.raises(ValueError, match=err_msg):
        validate_test(data)


def test_load_tests_valid_file_and_empty_list(tmp_path: Path) -> None:
    """Verify loading valid test set and empty list from JSON files."""
    valid_file = tmp_path / "valid.json"
    valid_file.write_text(json.dumps([good(1), good(2)]), encoding="utf-8")
    loaded = load_tests(str(valid_file))
    assert len(loaded) == 2
    assert loaded[0]["id"] == 1
    assert loaded[1]["id"] == 2

    empty_file = tmp_path / "empty.json"
    empty_file.write_text(json.dumps([]), encoding="utf-8")
    assert load_tests(str(empty_file)) == []


def test_load_tests_duplicate_ids_rejected(tmp_path: Path) -> None:
    """Verify that duplicate question IDs in a test set raise ValueError."""
    dup_file = tmp_path / "duplicate.json"
    dup_file.write_text(json.dumps([good(1), good(1)]), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate question id 1"):
        load_tests(str(dup_file))


def test_load_tests_non_list_rejected(tmp_path: Path) -> None:
    """Verify that a JSON object instead of a list raises ValueError."""
    obj_file = tmp_path / "obj.json"
    obj_file.write_text(json.dumps(good(1)), encoding="utf-8")
    with pytest.raises(ValueError, match="JSON root must be a list"):
        load_tests(str(obj_file))


def test_load_tests_invalid_item_includes_id(tmp_path: Path) -> None:
    """Verify that validating an invalid item raises ValueError including the item id."""
    bad_file = tmp_path / "bad_item.json"
    bad_file.write_text(
        json.dumps([good(1), good(2, level="invalid_level")]),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=r"Question 2:.*level must be one of"):
        load_tests(str(bad_file))


def test_load_tests_utf8_bom(tmp_path: Path) -> None:
    """Verify load_tests accepts UTF-8 files containing a byte order mark (BOM)."""
    bom_file = tmp_path / "bom.json"
    bom_file.write_bytes(b"\xef\xbb\xbf" + json.dumps([good(1)]).encode("utf-8"))
    loaded = load_tests(str(bom_file))
    assert len(loaded) == 1
    assert loaded[0]["id"] == 1


def test_negative_or_duplicate_expected_version_ids_rejected() -> None:
    """Verify non-positive and duplicate expected version IDs are rejected."""
    with pytest.raises(ValueError, match="positive ints"):
        validate_test(good(1, expected_version_ids=[-5]))

    with pytest.raises(ValueError, match="positive ints"):
        validate_test(good(1, expected_version_ids=[0]))

    with pytest.raises(ValueError, match="duplicate ints"):
        validate_test(good(1, expected_version_ids=[10, 10]))
