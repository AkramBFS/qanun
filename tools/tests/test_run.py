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


def test_cmd_eval_forwards_args(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify cmd_eval invokes app.f7_eval.runner with forwarded CLI flags."""
    recorded: list[list[str]] = []

    def _fake_run(
        cmd: list[str], cwd: Path | None = None, extra_env: dict | None = None
    ) -> int:
        _ = cwd, extra_env
        recorded.append(cmd)
        return 0

    monkeypatch.setattr(run_mod, "run_command", _fake_run)
    rc = run_mod.cmd_eval(["--list", "--split", "dev"])
    assert rc == 0
    assert len(recorded) == 1
    assert recorded[0][-5:] == ["-m", "app.f7_eval.runner", "--list", "--split", "dev"]


def test_makefile_covers_all_run_commands() -> None:
    """Every command registered in tools/run.py COMMANDS has a matching Makefile target."""
    makefile = (run_mod.REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    targets = {
        line.split(":", 1)[0].strip()
        for line in makefile.splitlines()
        if ":" in line and not line.startswith(("\t", " ", "#", ".PHONY"))
    }
    missing = set(run_mod.COMMANDS.keys()) - targets
    assert missing == set(), f"Makefile is missing targets: {sorted(missing)}"
