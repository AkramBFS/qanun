"""Tests for build_feature_index tool."""

from pathlib import Path

from tools.build_feature_index import build_markdown_table, scan_file_tags


def test_scan_file_tags(tmp_path: Path) -> None:
    code = """
# @feature X3  Settings - app settings
# @tests   backend/tests/test_config.py
# @demo    make demo F=X3
class Settings:
    pass
"""
    f = tmp_path / "sample.py"
    f.write_text(code.strip(), encoding="utf-8")
    entries = scan_file_tags(f, tmp_path)
    assert len(entries) == 1
    assert entries[0].feature_id == "X3"
    assert "backend/tests/test_config.py" in entries[0].tests
    assert "make demo F=X3" in entries[0].demo


def test_build_markdown_table() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    md = build_markdown_table(repo_root)
    assert "| Feature | Title | Location | Tests | Demo |" in md
    assert "| X3 |" in md
