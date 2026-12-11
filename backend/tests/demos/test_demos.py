"""Offline smoke tests ensuring all 41 feature console demos run and exit cleanly."""

from __future__ import annotations

import importlib
import inspect
import json
from pathlib import Path

import pytest

from app.common.config import get_settings

_FEATURES_PATH = Path(__file__).resolve().parents[3] / "tools" / "features.json"


def _all_demo_modules() -> tuple[str, ...]:
    """Return all 41 feature demo module names derived from tools/features.json."""
    raw = json.loads(_FEATURES_PATH.read_text(encoding="utf-8"))
    entries = raw.get("features", raw) if isinstance(raw, dict) else raw
    ids = [e["id"] if isinstance(e, dict) else str(e) for e in entries]
    return tuple(fid.lower().replace(".", "_") for fid in ids)


_ALL_DEMOS = _all_demo_modules()


def test_every_feature_in_registry_has_a_demo_file() -> None:
    """All 41 features in tools/features.json must have a corresponding demo module."""
    demos_dir = Path(__file__).resolve().parents[2] / "app" / "demos"
    missing = [name for name in _ALL_DEMOS if not (demos_dir / f"{name}.py").is_file()]
    assert len(_ALL_DEMOS) == 41
    assert missing == [], f"Missing console demos: {missing}"


@pytest.mark.parametrize("module_name", _ALL_DEMOS)
def test_feature_demo_runs_offline_and_exits_zero(
    module_name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Every feature demo runs offline without touching the real DB and exits 0."""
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
