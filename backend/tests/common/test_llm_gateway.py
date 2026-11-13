"""Tests for the LLM gateway types, backends wiring and the gateway itself (Feature X1)."""

import hashlib
import json
import logging
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest
from pydantic import BaseModel, Field, ValidationError

from app.common.config import Settings
from app.common.db import connect
from app.common.llm_backends import FakeBackend, FlakyBackend
from app.common.llm_gateway import (
    LLMGateway,
    RateLimiter,
    compute_cache_key,
    get_gateway,
    main,
    make_gateway,
    reset_gateway,
)
from app.common.llm_types import (
    BackendError,
    BackendUnavailable,
    InvalidModelOutput,
    LLMConfigError,
    LLMError,
    LLMRequest,
    QuotaExhausted,
)
from app.common.repository import llm_call_stats
from tests.common.conftest import FakeClock


@pytest.mark.parametrize("task", ["", "Ping", "1ping", "has-dash", "x" * 65, "has space"])
def test_request_rejects_bad_task_names(task: str) -> None:
    """Task names must match ^[a-z][a-z0-9_]{0,63}$."""
    with pytest.raises(ValidationError):
        LLMRequest(task=task, prompt="p")


def test_request_accepts_valid_task_names() -> None:
    """Boundary task names are accepted."""
    assert LLMRequest(task="a", prompt="p").task == "a"
    assert LLMRequest(task="a" + "b" * 63, prompt="p").task.startswith("ab")


def test_request_rejects_bad_values() -> None:
    """Empty prompt, temperature out of range and non-positive token cap are rejected."""
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="")
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="p", temperature=2.5)
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="p", temperature=-0.1)
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="p", max_output_tokens=0)


def test_request_defaults_and_immutability() -> None:
    """Defaults are as specified and the request is frozen."""
    req = LLMRequest(task="t", prompt="p")
    assert (req.system, req.temperature, req.max_output_tokens) == (None, 0.0, None)
    assert (req.prompt_version, req.refresh) == (None, False)
    with pytest.raises(ValidationError):
        req.prompt = "other"


def test_backend_error_attributes_and_str() -> None:
    """BackendError carries kind, message, code and retry_after_s; str() is the message."""
    err = BackendError("rate_limit", "slow down", code=429, retry_after_s=7.5)
    assert (err.kind, err.message, err.code, err.retry_after_s) == (
        "rate_limit",
        "slow down",
        429,
        7.5,
    )
    assert str(err) == "slow down"
    assert isinstance(err, LLMError)
    plain = BackendError("unknown", "x")
    assert plain.code is None
    assert plain.retry_after_s is None


def test_error_hierarchy() -> None:
    """Gateway exceptions all derive from LLMError and carry backend_calls."""
    assert issubclass(QuotaExhausted, LLMError)
    assert QuotaExhausted("q", backend_calls=4).backend_calls == 4


class _Pair(BaseModel):
    a: int
    b: str


class _PairConstrained(BaseModel):
    a: int = Field(ge=1)
    b: str


def test_compute_cache_key_golden_and_sensitivity() -> None:
    """Golden sha256 matches canonical JSON recipe and every parameter affects it."""
    expected_canonical = json.dumps(
        {
            "v": 1,
            "kind": "text",
            "model": "m",
            "system": None,
            "prompt": "p",
            "temperature": 0.0,
            "max_output_tokens": None,
            "schema": None,
            "prompt_version": None,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    expected_hex = hashlib.sha256(expected_canonical.encode("utf-8")).hexdigest()
    base = {
        "kind": "text",
        "model": "m",
        "system": None,
        "prompt": "p",
        "temperature": 0.0,
        "max_output_tokens": None,
        "schema": None,
        "prompt_version": None,
    }
    base_key = compute_cache_key(**base)
    assert base_key == expected_hex

    changes = [
        {"kind": "json"},
        {"model": "m2"},
        {"system": "sys"},
        {"prompt": "p2"},
        {"temperature": 0.5},
        {"max_output_tokens": 100},
        {"schema": {"type": "object"}},
        {"prompt_version": "v1"},
    ]
    for patch in changes:
        assert compute_cache_key(**{**base, **patch}) != base_key

    schema_a = compute_cache_key(**{**base, "schema": {"b": 2, "a": 1}})
    schema_b = compute_cache_key(**{**base, "schema": {"a": 1, "b": 2}})
    assert schema_a == schema_b

    k1 = compute_cache_key(**{**base, "schema": _Pair.model_json_schema()})
    k2 = compute_cache_key(**{**base, "schema": _PairConstrained.model_json_schema()})
    assert k1 != k2


def test_text_miss_hit_log_and_stats(db_path: Path) -> None:
    """First call misses cache and hits backend; second call replays from cache."""
    backend = FakeBackend({"ping": "pong"})
    clock = FakeClock()
    gw = LLMGateway(backend, db_path=db_path, clock=clock.now, sleep=clock.sleep)
    req = LLMRequest(task="ping", prompt="hello")

    first = gw.generate_text(req)
    assert first.text == "pong"
    assert first.parsed is None
    assert first.cached is False
    assert first.backend_calls == 1
    assert first.model == "fake-model"
    assert first.mode == "fake"
    assert first.tokens_in == 1
    assert first.tokens_out == 1
    expected_key = compute_cache_key(
        kind="text",
        model="fake-model",
        system=None,
        prompt="hello",
        temperature=0.0,
        max_output_tokens=None,
        schema=None,
        prompt_version=None,
    )
    assert first.cache_key == expected_key

    second = gw.generate_text(req)
    assert second.text == "pong"
    assert second.cached is True
    assert second.backend_calls == 0
    assert second.tokens_in is None
    assert len(backend.calls) == 1

    assert gw.stats() == {
        "requests": 2,
        "cache_hits": 1,
        "backend_calls": 1,
        "failures": 0,
        "tokens_in": 1,
        "tokens_out": 1,
    }
    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT cache_hit, backend_calls, status, error FROM llm_call_log ORDER BY id"
        ).fetchall()
        assert [(r["cache_hit"], r["backend_calls"], r["status"], r["error"]) for r in rows] == [
            (0, 1, "ok", None),
            (1, 0, "ok", None),
        ]
        assert llm_call_stats(conn)[0]["requests"] == 2


def test_cache_invalidation_and_refresh_overwrite(db_path: Path) -> None:
    """Changing temperature, system or prompt_version misses; refresh=True overwrites cache."""
    backend = FakeBackend({"t": ["v1", "v2", "v3", "v4", "v5"]})
    gw = LLMGateway(backend, db_path=db_path)

    r1 = gw.generate_text(LLMRequest(task="t", prompt="p"))
    r2 = gw.generate_text(LLMRequest(task="t", prompt="p", temperature=0.2))
    r3 = gw.generate_text(LLMRequest(task="t", prompt="p", system="S"))
    r4 = gw.generate_text(LLMRequest(task="t", prompt="p", prompt_version="v2"))
    assert [r1.text, r2.text, r3.text, r4.text] == ["v1", "v2", "v3", "v4"]
    assert all(not r.cached for r in (r1, r2, r3, r4))

    r_refreshed = gw.generate_text(LLMRequest(task="t", prompt="p", refresh=True))
    assert r_refreshed.text == "v5"
    assert r_refreshed.cached is False

    r_after = gw.generate_text(LLMRequest(task="t", prompt="p"))
    assert r_after.text == "v5"
    assert r_after.cached is True
    assert len(backend.calls) == 5


def test_generate_json_extraction_variants(db_path: Path) -> None:
    """Plain JSON, code fence and brace substring succeed in one call; array fails first parse."""
    backend = FakeBackend(
        {
            "plain": '{"a": 1, "b": "one"}',
            "fenced": '```json\n{"a": 2, "b": "two"}\n```',
            "prose": 'Sure:\n{"a": 3, "b": "three"}\nHope this helps.',
            "arr": "[1, 2, 3]",
            "arr_repair": '{"a": 4, "b": "four"}',
        }
    )
    gw = LLMGateway(backend, db_path=db_path)

    assert gw.generate_json(LLMRequest(task="plain", prompt="p-plain"), _Pair).parsed == _Pair(
        a=1, b="one"
    )
    assert gw.generate_json(LLMRequest(task="fenced", prompt="p-fenced"), _Pair).parsed == _Pair(
        a=2, b="two"
    )
    assert gw.generate_json(LLMRequest(task="prose", prompt="p-prose"), _Pair).parsed == _Pair(
        a=3, b="three"
    )
    arr_res = gw.generate_json(LLMRequest(task="arr", prompt="p-arr"), _Pair)
    assert arr_res.parsed == _Pair(a=4, b="four")
    assert arr_res.backend_calls == 2


def test_generate_json_repair_then_cache_replay(db_path: Path) -> None:
    """Invalid JSON triggers one repair call; identical second call replays from cache cleanly."""
    backend = FakeBackend(
        {
            "extract": ["not json at all"],
            "extract_repair": ['{"a": 7, "b": "fixed"}'],
        }
    )
    gw = LLMGateway(backend, db_path=db_path)
    req = LLMRequest(task="extract", prompt="original text")

    first = gw.generate_json(req, _Pair)
    assert first.parsed == _Pair(a=7, b="fixed")
    assert first.cached is False
    assert first.backend_calls == 2
    assert len(backend.calls) == 2
    assert "not json at all" in backend.calls[1].prompt
    assert "original text" in backend.calls[1].prompt

    second = gw.generate_json(req, _Pair)
    assert second.parsed == _Pair(a=7, b="fixed")
    assert second.cached is True
    assert second.backend_calls == 0
    assert len(backend.calls) == 2

    with closing(connect(db_path)) as conn:
        cache_count = conn.execute("SELECT COUNT(*) FROM llm_cache").fetchone()[0]
    assert cache_count == 2


def test_generate_json_repair_failure_logs_without_prompt(db_path: Path) -> None:
    """Two invalid JSON replies raise InvalidModelOutput, log failed row and leak no prompt."""
    backend = FakeBackend(
        {
            "extract": ["bad-1"],
            "extract_repair": ["still-bad-2"],
        }
    )
    gw = LLMGateway(backend, db_path=db_path)
    secret_prompt = "SENSITIVE_PROMPT_TEXT"

    with pytest.raises(InvalidModelOutput) as exc_info:
        gw.generate_json(LLMRequest(task="extract", prompt=secret_prompt), _Pair)

    assert exc_info.value.backend_calls == 2
    assert exc_info.value.raw_text == "still-bad-2"
    assert secret_prompt not in str(exc_info.value)

    with closing(connect(db_path)) as conn:
        row = conn.execute("SELECT status, backend_calls, error FROM llm_call_log").fetchone()
    assert (row["status"], row["backend_calls"]) == ("failed", 2)
    assert secret_prompt not in (row["error"] or "")
    assert gw.stats()["failures"] == 1


def test_retries_rate_limit_backoff_and_exhaustion(db_path: Path) -> None:
    """Two rate limits sleep [2.0, 4.0] then succeed; max_retries+1 raises QuotaExhausted."""
    clock = FakeClock()
    flaky = FlakyBackend(
        FakeBackend({"t": "ok"}),
        [BackendError("rate_limit", "429-1"), BackendError("rate_limit", "429-2")],
    )
    gw = LLMGateway(flaky, db_path=db_path, sleep=clock.sleep, clock=clock.now, rand=lambda: 1.0)
    res = gw.generate_text(LLMRequest(task="t", prompt="p"))
    assert res.text == "ok"
    assert res.backend_calls == 3
    assert clock.sleeps == [2.0, 4.0]

    clock2 = FakeClock()
    exhaust = FlakyBackend(
        FakeBackend(),
        [BackendError("rate_limit", f"429-{i}") for i in range(4)],
    )
    gw2 = LLMGateway(
        exhaust,
        db_path=db_path,
        max_retries=2,
        sleep=clock2.sleep,
        clock=clock2.now,
        rand=lambda: 1.0,
    )
    with pytest.raises(QuotaExhausted) as exc_info:
        gw2.generate_text(LLMRequest(task="t", prompt="p2"))
    assert exc_info.value.backend_calls == 3
    assert "teacher" in str(exc_info.value).lower()
    assert "CDC" in str(exc_info.value)


def test_retry_after_cap_transient_and_non_retried_errors(db_path: Path) -> None:
    """Verify retry_after_s, cap at 120s, server/network/empty/client/unknown/mixed policies."""
    clock = FakeClock()
    backend = FlakyBackend(
        FakeBackend({"t": "ok"}),
        [BackendError("rate_limit", "wait", retry_after_s=10.0)],
    )
    gw = LLMGateway(backend, db_path=db_path, sleep=clock.sleep, clock=clock.now, rand=lambda: 1.0)
    assert gw.generate_text(LLMRequest(task="t", prompt="p1")).text == "ok"
    assert clock.sleeps == [10.0]

    clock_cap = FakeClock()
    backend_cap = FlakyBackend(
        FakeBackend({"t": "ok"}),
        [BackendError("rate_limit", "wait", retry_after_s=500.0)],
    )
    gw_cap = LLMGateway(
        backend_cap, db_path=db_path, sleep=clock_cap.sleep, clock=clock_cap.now, rand=lambda: 1.0
    )
    gw_cap.generate_text(LLMRequest(task="t", prompt="p2"))
    assert clock_cap.sleeps == [120.0]

    mixed = FlakyBackend(
        FakeBackend({"t": "ok"}),
        [
            BackendError("network", "reset"),
            BackendError("server", "503"),
            BackendError("rate_limit", "429"),
        ],
    )
    gw_mixed = LLMGateway(mixed, db_path=db_path, sleep=FakeClock().sleep, clock=FakeClock().now)
    assert gw_mixed.generate_text(LLMRequest(task="t", prompt="p3")).backend_calls == 4

    client_err = FlakyBackend(FakeBackend(), [BackendError("client", "bad req", code=400)])
    clock_client = FakeClock()
    gw_client = LLMGateway(
        client_err, db_path=db_path, sleep=clock_client.sleep, clock=clock_client.now
    )
    with pytest.raises(BackendError):
        gw_client.generate_text(LLMRequest(task="t", prompt="p4"))
    assert client_err.calls_made == 1
    assert clock_client.sleeps == []

    unknown_err = FlakyBackend(FakeBackend(), [BackendError("unknown", "mystery")])
    with pytest.raises(BackendError):
        LLMGateway(unknown_err, db_path=db_path, sleep=clock_client.sleep).generate_text(
            LLMRequest(task="t", prompt="p5")
        )
    assert unknown_err.calls_made == 1

    empty_backend = FakeBackend({"t": ["   ", "\n"]})
    gw_empty = LLMGateway(
        empty_backend,
        db_path=db_path,
        max_retries=3,
        sleep=FakeClock().sleep,
        clock=FakeClock().now,
    )
    with pytest.raises(BackendUnavailable) as empty_exc:
        gw_empty.generate_text(LLMRequest(task="t", prompt="p6"))
    assert empty_exc.value.backend_calls == 2
    assert len(empty_backend.calls) == 2


def test_rate_limiter_spacing_and_cache_hit_bypass(db_path: Path) -> None:
    """RateLimiter waits [0.0, 4.0, 4.0]; gateway skips limiter on cache hits."""
    clock = FakeClock()
    limiter = RateLimiter(4.0, clock.now, clock.sleep)
    assert [limiter.wait() for _ in range(3)] == [0.0, 4.0, 4.0]
    assert clock.t == 8.0

    gw_clock = FakeClock()
    gw = LLMGateway(
        FakeBackend({"t": "ans"}),
        db_path=db_path,
        min_interval_s=4.0,
        sleep=gw_clock.sleep,
        clock=gw_clock.now,
    )
    gw.generate_text(LLMRequest(task="t", prompt="a"))
    gw.generate_text(LLMRequest(task="t", prompt="b"))
    assert gw_clock.sleeps == [4.0]
    gw.generate_text(LLMRequest(task="t", prompt="a"))
    assert gw_clock.sleeps == [4.0]


def test_secret_redaction_in_log_and_db(db_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Configured secrets are replaced with [REDACTED] in call_log and never logged."""
    caplog.set_level(logging.INFO, logger="jurideazor.llm")
    secret = "gsk" + "_" + "FAKE_SECRET_TOKEN_12345"
    backend = FlakyBackend(FakeBackend(), [BackendError("client", f"invalid key {secret}")])
    gw = LLMGateway(backend, db_path=db_path, secrets=(secret,))

    with pytest.raises(BackendError):
        gw.generate_text(LLMRequest(task="t", prompt="PROMPT_SHOULD_NOT_LOG"))

    with closing(connect(db_path)) as conn:
        err_text = conn.execute("SELECT error FROM llm_call_log").fetchone()["error"]
    assert "[REDACTED]" in err_text
    assert secret not in err_text
    assert secret not in caplog.text
    assert "PROMPT_SHOULD_NOT_LOG" not in caplog.text


def test_factory_safety_checks_and_singleton(db_path: Path, tmp_path: Path) -> None:
    """make_gateway enforces real-mode checks, detects uninitialized DB and resets cleanly."""
    gw = make_gateway(Settings(), db_path=db_path)
    assert gw.generate_text(LLMRequest(task="t", prompt="hi")).text.startswith("[FAKE:t]")

    with pytest.raises(LLMConfigError):
        make_gateway(
            Settings(llm_mode="real", env="dev", groq_api_key=None, llm_model="m"),
            db_path=db_path,
        )
    with pytest.raises(LLMConfigError):
        make_gateway(
            Settings(llm_mode="real", env="test", groq_api_key="k", llm_model="m"),
            db_path=db_path,
        )
    with pytest.raises(LLMConfigError):
        make_gateway(
            Settings(llm_mode="real", env="dev", groq_api_key="k", llm_model=""),
            db_path=db_path,
        )

    uninit_db = tmp_path / "empty.sqlite"
    with pytest.raises(LLMConfigError, match="db-init"):
        make_gateway(Settings(), db_path=uninit_db).generate_text(LLMRequest(task="t", prompt="x"))

    reset_gateway()
    g1 = get_gateway()
    g2 = get_gateway()
    assert g1 is g2
    reset_gateway()
    g3 = get_gateway()
    assert g3 is not g1
    reset_gateway()


def test_concurrency_40_requests_and_no_sdk_import(db_path: Path) -> None:
    """Eight threads running 5 requests each produce 40 call_log rows; SDK stays unimported."""
    gw = LLMGateway(FakeBackend(), db_path=db_path)

    def _worker(tid: int) -> None:
        for i in range(5):
            gw.generate_text(LLMRequest(task="t", prompt=f"thread-{tid}-{i}"))

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(_worker, tid) for tid in range(8)]
        for fut in futures:
            fut.result()

    assert gw.stats()["requests"] == 40
    with closing(connect(db_path)) as conn:
        count = conn.execute("SELECT COUNT(*) FROM llm_call_log").fetchone()[0]
    assert count == 40

    backend_dir = str(Path(__file__).resolve().parents[2])
    code = (
        "import sys; from pathlib import Path; "
        "from app.common.config import Settings; "
        "from app.common.llm_gateway import make_gateway; "
        "make_gateway(Settings(), db_path=Path('unused.sqlite')); "
        "assert 'google.genai' not in sys.modules"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env={**os.environ, "PYTHONPATH": backend_dir},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_cli_stats_and_ping_behavior(
    db_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI stats reports DB totals and CLI ping refuses unless LLM_MODE=real."""
    assert main(["stats", "--db", str(db_path)]) == 0
    assert "No LLM calls recorded yet." in capsys.readouterr().out

    LLMGateway(FakeBackend({"ping": "ok"}), db_path=db_path).generate_text(
        LLMRequest(task="ping", prompt="hello")
    )
    assert main(["stats", "--db", str(db_path)]) == 0
    out = capsys.readouterr().out
    assert "Real backend calls total: 0" in out
    assert "mode=fake task=ping requests=1" in out

    missing_db = tmp_path / "missing.sqlite"
    assert main(["stats", "--db", str(missing_db)]) == 2
    assert "db-init" in capsys.readouterr().err

    monkeypatch.setattr("app.common.llm_gateway.get_settings", lambda: Settings(llm_mode="fake"))
    assert main(["ping", "--db", str(db_path)]) == 2
    assert "Refusing llm-ping" in capsys.readouterr().err

    monkeypatch.setattr(
        "app.common.llm_gateway.get_settings",
        lambda: Settings(llm_mode="real", env="dev", groq_api_key=None, llm_model=""),
    )
    assert main(["ping", "--db", str(db_path)]) == 2
    assert "Configuration error:" in capsys.readouterr().err

    monkeypatch.setattr(
        "app.common.llm_gateway.get_settings",
        lambda: Settings(llm_mode="real", env="dev", groq_api_key="k", llm_model="m"),
    )
    monkeypatch.setattr(
        "app.common.llm_gateway.make_gateway",
        lambda settings, db_path=None: LLMGateway(FakeBackend({"ping": "pong"}), db_path=db_path),
    )
    assert main(["ping", "--db", str(db_path)]) == 0
    assert "Pong from fake-model" in capsys.readouterr().out
