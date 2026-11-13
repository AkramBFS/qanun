"""Tests for pre-push and forbid-secrets hook utilities."""

import os
import subprocess
import sys
from pathlib import Path

from tools.hooks.forbid_secrets import check_file
from tools.hooks.pre_push import check_push_lines


def test_pre_push_rejects_main_and_dev() -> None:
    os.environ.pop("PRE_COMMIT_REMOTE_BRANCH", None)
    lines = ["local_sha 111 refs/heads/main 222"]
    assert not check_push_lines(lines)

    lines_dev = ["local_sha 111 refs/heads/dev 222"]
    assert not check_push_lines(lines_dev)


def test_pre_push_env_var_empty_stdin() -> None:
    """Mimic pre-commit invocation: PRE_COMMIT_REMOTE_BRANCH set and empty stdin."""
    hook_script = Path(__file__).resolve().parents[1] / "hooks" / "pre_push.py"
    env = os.environ.copy()
    env.pop("ALLOW_PROTECTED_PUSH", None)

    for protected in ("refs/heads/main", "refs/heads/dev"):
        env["PRE_COMMIT_REMOTE_BRANCH"] = protected
        res = subprocess.run(
            [sys.executable, str(hook_script)],
            input="",
            text=True,
            capture_output=True,
            env=env,
            check=False,
        )
        assert res.returncode == 1
        assert protected in res.stderr

    env["PRE_COMMIT_REMOTE_BRANCH"] = "refs/heads/feature/f1-1-index"
    res_allowed = subprocess.run(
        [sys.executable, str(hook_script)],
        input="",
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    assert res_allowed.returncode == 0


def test_pre_push_allows_feature_branches() -> None:
    os.environ.pop("PRE_COMMIT_REMOTE_BRANCH", None)
    lines = ["local_sha 111 refs/heads/feature/f1-1-index 222"]
    assert check_push_lines(lines)


def test_pre_push_allows_with_override() -> None:
    lines = ["local_sha 111 refs/heads/main 222"]
    os.environ["ALLOW_PROTECTED_PUSH"] = "1"
    os.environ["PRE_COMMIT_REMOTE_BRANCH"] = "refs/heads/main"
    try:
        assert check_push_lines([])
        assert check_push_lines(lines)
    finally:
        os.environ.pop("ALLOW_PROTECTED_PUSH", None)
        os.environ.pop("PRE_COMMIT_REMOTE_BRANCH", None)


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


def test_forbid_secrets_groq_key_rejected(tmp_path: Path) -> None:
    """A file holding a Groq-style key is rejected (key built by concatenation)."""
    secret_file = tmp_path / "leaked_groq.txt"
    fake_key = "gsk" + "_" + "0" * 40
    secret_file.write_text(f"KEY = '{fake_key}'\n", encoding="utf-8")
    errors = check_file(str(secret_file))
    assert any("Groq API key pattern" in e for e in errors)


def test_forbid_secrets_short_gsk_text_accepted(tmp_path: Path) -> None:
    """A short gsk_ text is not a key and is accepted; .env is still rejected."""
    harmless = tmp_path / "harmless.txt"
    harmless.write_text("example: gsk_short\n", encoding="utf-8")
    assert check_file(str(harmless)) == []
    assert any(".env must never be committed" in e for e in check_file(".env"))
