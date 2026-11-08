"""Tests for pre-push and forbid-secrets hook utilities."""

import os
from pathlib import Path

from tools.hooks.forbid_secrets import check_file
from tools.hooks.pre_push import check_push_lines


def test_pre_push_rejects_main_and_dev() -> None:
    lines = ["local_sha 111 refs/heads/main 222"]
    assert not check_push_lines(lines)

    lines_dev = ["local_sha 111 refs/heads/dev 222"]
    assert not check_push_lines(lines_dev)


def test_pre_push_allows_feature_branches() -> None:
    lines = ["local_sha 111 refs/heads/feature/f1-1-index 222"]
    assert check_push_lines(lines)


def test_pre_push_allows_with_override() -> None:
    lines = ["local_sha 111 refs/heads/main 222"]
    os.environ["ALLOW_PROTECTED_PUSH"] = "1"
    try:
        assert check_push_lines(lines)
    finally:
        os.environ.pop("ALLOW_PROTECTED_PUSH", None)


def test_forbid_secrets_env() -> None:
    errors = check_file(".env")
    assert any(".env must never be committed" in e for e in errors)

    assert len(check_file(".env.example")) == 0


def test_forbid_secrets_sqlite() -> None:
    errors = check_file("jurideazor.sqlite")
    assert any("SQLite databases must never be committed" in e for e in errors)


def test_forbid_secrets_pdf_under_data() -> None:
    errors = check_file("data/raw/issue_1.pdf")
    assert any("Raw PDFs under data/" in e for e in errors)


def test_forbid_secrets_api_key(tmp_path: Path) -> None:
    secret_file = tmp_path / "leaked.txt"
    # Construct synthetic key without putting the literal in code
    fake_key = "AIza" + "0" * 35
    secret_file.write_text(f"KEY = '{fake_key}'\n", encoding="utf-8")
    errors = check_file(str(secret_file))
    assert any("Google API key pattern" in e for e in errors)
