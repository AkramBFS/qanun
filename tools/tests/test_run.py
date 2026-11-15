"""Tests for tools/run.py task runner."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools import run as run_mod


def test_cmd_demo_forwards_trailing_args(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Verify cmd_demo forwards args[1:] to the demo module's sys.argv[1:]."""
    demos_dir = tmp_path / "backend" / "app" / "demos"
    demos_dir.mkdir(parents=True)
    for pkg in (tmp_path / "backend" / "app", demos_dir):
        (pkg / "__init__.py").write_text("", encoding="utf-8")
    (demos_dir / "fake_9.py").write_text(
        "import json, sys\nprint('ARGS=' + json.dumps(sys.argv[1:]))\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(run_mod, "REPO_ROOT", tmp_path)
    rc = run_mod.cmd_demo(["FAKE.9", "--write", "--flag", "val"])
    captured = capfd.readouterr()
    assert rc == 0
    assert 'ARGS=["--write", "--flag", "val"]' in captured.out
