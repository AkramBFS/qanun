"""Offline smoke tests ensuring all Lead-owned console demos run and exit cleanly."""

from __future__ import annotations

import importlib
import inspect
from pathlib import Path

import pytest

from app.common.config import get_settings

_LEAD_DEMOS = (
    "x1",
    "x2",
    "x3",
    "x4",
    "f4_1",
    "f4_2",
    "f4_3",
    "f5_5",
    "f5_6",
    "f6_1",
    "f6_2",
    "f6_3",
    "f6_4",
    "f6_5",
    "f6_6",
    "f7_2",
)


@pytest.mark.parametrize("module_name", _LEAD_DEMOS)
def test_lead_demo_runs_offline_and_exits_zero(
    module_name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Every Lead-owned feature demo runs offline without touching the real DB and exits 0."""
    # Point DB_PATH at a nonexistent file so demos like f4_1 use their synthetic FAKE DB.
    monkeypatch.setenv("DB_PATH", str(tmp_path / "absent_demo.sqlite"))
    monkeypatch.setenv("LLM_MODE", "fake")
    monkeypatch.setenv("GROQ_API_KEY", "")
    get_settings.cache_clear()
    try:
        mod = importlib.import_module(f"app.demos.{module_name}")
        rc = mod.main([]) if "argv" in inspect.signature(mod.main).parameters else mod.main()
        assert rc == 0
        out = capsys.readouterr().out
        assert out.strip() != ""
    finally:
        get_settings.cache_clear()


def test_f5_6_demo_covers_all_refusal_and_retrieval_only_modes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify F5.6 demo exercises all 4 refusal reasons plus E12 retrieval_only in FR and AR."""
    mod = importlib.import_module("app.demos.f5_6")
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "refusal_reason=out_of_scope" in out
    assert "refusal_reason=no_result" in out
    assert "refusal_reason=threshold" in out
    assert "refusal_reason=unverified" in out
    assert out.count("status=retrieval_only") == 2


def test_f5_5_demo_exercises_fallback_and_no_result_refusal(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify F5.5 demo exercises hybrid answered, retry, circulaire, BM25 fallback, no_result."""
    mod = importlib.import_module("app.demos.f5_5")
    assert mod.main() == 0
    out = capsys.readouterr().out
    assert "Status: answered | Confidence: high" in out
    assert "Status: answered | Confidence: medium" in out
    assert "Status: answered | Confidence: low" in out
    assert "Status: retrieval_only | Confidence: insufficient" in out
    assert "fallback from hybrid" in out
    assert "Status: refused | Confidence: insufficient" in out
