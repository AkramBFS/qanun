"""Tests for the check_tags tool."""

from pathlib import Path

from tools.check_tags import scan_file


def test_valid_file_passes(tmp_path: Path) -> None:
    code = """
# @feature X3  sample - a sample function
# @tests   backend/tests/test_sample.py
# @demo    make demo F=X3
def sample_func() -> None:
    pass
"""
    f = tmp_path / "valid.py"
    f.write_text(code.strip(), encoding="utf-8")
    known = {"X3": "config and secrets"}
    violations = scan_file(f, known)
    assert len(violations) == 0


def test_missing_tags_detected(tmp_path: Path) -> None:
    code = """
def untagged_func() -> None:
    pass
"""
    f = tmp_path / "invalid.py"
    f.write_text(code.strip(), encoding="utf-8")
    known = {"X3": "config and secrets"}
    violations = scan_file(f, known)
    assert len(violations) > 0


def test_unknown_feature_id_fails(tmp_path: Path) -> None:
    code = """
# @feature UNKNOWN  sample - invalid feature ID
# @tests   backend/tests/test_sample.py
# @demo    make demo F=UNKNOWN
def sample_func() -> None:
    pass
"""
    f = tmp_path / "unknown_feat.py"
    f.write_text(code.strip(), encoding="utf-8")
    known = {"X3": "config and secrets"}
    violations = scan_file(f, known)
    assert any("Unknown feature ID" in v.message for v in violations)
