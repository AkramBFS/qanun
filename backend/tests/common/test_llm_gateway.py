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
from app.common.llm_backends import FAKE_MODEL_NAME, FakeBackend, FlakyBackend, GroqBackend
from app.common.llm_budget import BudgetLimiter
from app.common.llm_gateway import (
    BASELINE_SYSTEM,
    LLMGateway,
    _canonical_payload,
    compute_cache_key,
    export_cache,
    get_gateway,
    import_cache,
    main,
    make_gateway,
    read_questions,
    reset_gateway,
    run_baseline,
)
from app.common.llm_types import (
    BackendError,
    BackendUnavailable,
    DailyBudgetExceeded,
    InvalidModelOutput,
    LLMConfigError,
    LLMError,
    LLMRequest,
    PromptTooLarge,
    QuotaExhausted,
    RawResponse,
)
from app.common.migrate import db_init
from app.common.repository import (
    llm_cache_all,
    llm_cache_get,
    llm_cache_put,
    llm_call_log_insert,
    llm_call_stats,
)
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
    expected_canonical = (
        '{"kind":"text","max_output_tokens":null,"model":"m","options":{},"prompt":"p",'
        '"prompt_version":null,"schema":null,"system":null,"temperature":0.0,"v":2}'
    )
    expected_hex = hashlib.sha256(expected_canonical.encode("utf-8")).hexdigest()
    base = {
        "kind": "text",
        "model": "m",
        "system": None,
        "prompt": "p",
        "temperature": 0.0,
        "max_output_tokens": None,
        "options": {},
        "schema": None,
        "prompt_version": None,
    }
    assert _canonical_payload(**base) == expected_canonical
    base_key = compute_cache_key(**base)
    assert base_key == expected_hex

    changes = [
        {"kind": "json"},
        {"model": "m2"},
        {"system": "sys"},
        {"prompt": "p2"},
        {"temperature": 0.5},
        {"max_output_tokens": 100},
        {"options": {"reasoning_effort": "high"}},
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
        max_output_tokens=1500,
        options={},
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
    """BudgetLimiter waits [0.0, 2.5, 2.5]; gateway skips limiter on cache hits."""
    clock = FakeClock()
    limiter = BudgetLimiter(2.5, 7000, clock.now, clock.sleep)
    assert [limiter.acquire(10)[1] for _ in range(3)] == [0.0, 2.5, 2.5]
    assert clock.t == 5.0

    gw_clock = FakeClock()
    gw = LLMGateway(
        FakeBackend({"t": "ans"}),
        db_path=db_path,
        min_interval_s=2.5,
        sleep=gw_clock.sleep,
        clock=gw_clock.now,
    )
    gw.generate_text(LLMRequest(task="t", prompt="a"))
    gw.generate_text(LLMRequest(task="t", prompt="b"))
    assert gw_clock.sleeps == [2.5]
    gw.generate_text(LLMRequest(task="t", prompt="a"))
    assert gw_clock.sleeps == [2.5]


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

    with pytest.raises(LLMConfigError, match="GROQ_API_KEY"):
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
    """Eight threads running 5 requests each produce 40 call_log rows; requests stays unimported."""
    gw = LLMGateway(FakeBackend(), db_path=db_path, tpm_limit=100000)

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
        "assert 'requests' not in sys.modules"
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


class _TokenBackend(FakeBackend):
    """FAKE backend that reports fixed token counts (to exercise limiter settling)."""

    def __init__(self, tokens_in: int, tokens_out: int, mode: str = "fake") -> None:
        super().__init__(mode=mode)
        self._tokens = (tokens_in, tokens_out)

    def complete(self, request: LLMRequest, *, json_schema: type[BaseModel] | None) -> RawResponse:
        """Return a fixed text with the configured token counts."""
        self.calls.append(request)
        return RawResponse(text="ok", tokens_in=self._tokens[0], tokens_out=self._tokens[1])


class _OptionsBackend(FakeBackend):
    """FAKE backend that reports one cache option."""

    def cache_options(self) -> dict[str, object]:
        """Return a non-empty option set."""
        return {"reasoning_effort": "high"}


def test_new_error_classes_hierarchy() -> None:
    """DailyBudgetExceeded is a QuotaExhausted; PromptTooLarge is an LLMError."""
    assert issubclass(DailyBudgetExceeded, QuotaExhausted)
    assert issubclass(PromptTooLarge, LLMError)
    assert DailyBudgetExceeded("d", backend_calls=2).backend_calls == 2


def test_cache_key_changes_with_options_and_effective_max_tokens(db_path: Path) -> None:
    """Backend options and the effective output cap are part of the cache key."""
    request = LLMRequest(task="t", prompt="same")
    first = LLMGateway(FakeBackend(), db_path=db_path).generate_text(request)
    assert LLMGateway(FakeBackend(), db_path=db_path).generate_text(request).cached is True

    other_cap = LLMGateway(FakeBackend(), db_path=db_path, default_max_output_tokens=200)
    assert other_cap.generate_text(request).cached is False
    explicit = LLMRequest(task="t", prompt="same", max_output_tokens=1500)
    assert LLMGateway(FakeBackend(), db_path=db_path).generate_text(explicit).cached is True

    other_opts = LLMGateway(_OptionsBackend(), db_path=db_path).generate_text(request)
    assert other_opts.cached is False
    assert other_opts.cache_key != first.cache_key


def test_effective_max_tokens_is_passed_to_the_backend(db_path: Path) -> None:
    """The backend receives the resolved output cap, not None."""
    backend = FakeBackend()
    gw = LLMGateway(backend, db_path=db_path, default_max_output_tokens=321)
    gw.generate_text(LLMRequest(task="t", prompt="a"))
    gw.generate_text(LLMRequest(task="t", prompt="b", max_output_tokens=50))
    assert [c.max_output_tokens for c in backend.calls] == [321, 50]


def test_prompt_too_large_in_fake_mode(db_path: Path) -> None:
    """A long prompt raises PromptTooLarge with no backend call and a failed log row."""
    backend = FakeBackend()
    gw = LLMGateway(backend, db_path=db_path, max_prompt_tokens=100)
    with pytest.raises(PromptTooLarge) as exc_info:
        gw.generate_text(LLMRequest(task="t", prompt="a" * 1000))
    assert "334 estimated tokens" in str(exc_info.value)
    assert "4000" in str(exc_info.value)
    assert backend.calls == []
    with closing(connect(db_path)) as conn:
        row = conn.execute("SELECT status, backend_calls FROM llm_call_log").fetchone()
    assert (row["status"], row["backend_calls"]) == ("failed", 0)


def test_prompt_size_counts_system_and_schema(db_path: Path) -> None:
    """The size check includes the system text and, for JSON, the schema text."""
    gw = LLMGateway(FakeBackend(), db_path=db_path, max_prompt_tokens=100)
    with pytest.raises(PromptTooLarge):
        gw.generate_text(LLMRequest(task="t", prompt="a", system="s" * 1000))
    gw_small = LLMGateway(FakeBackend(), db_path=db_path, max_prompt_tokens=10)
    with pytest.raises(PromptTooLarge):
        gw_small.generate_json(LLMRequest(task="t", prompt="a"), _Pair)


def test_cache_hit_skips_size_check_and_guards(db_path: Path) -> None:
    """A cached request costs nothing: no size check, no daily guard, no backend call."""
    request = LLMRequest(task="t", prompt="a" * 600)
    LLMGateway(FakeBackend(), db_path=db_path).generate_text(request)
    strict = FakeBackend(mode="real")
    gw = LLMGateway(strict, db_path=db_path, max_prompt_tokens=10, daily_requests=0, daily_tokens=0)
    result = gw.generate_text(request)
    assert result.cached is True
    assert strict.calls == []


def _log_real(db_path: Path, calls: int, tokens: int) -> None:
    """Insert one real-mode call-log row dated now."""
    with closing(connect(db_path)) as conn:
        llm_call_log_insert(
            conn,
            task="seed",
            model="m",
            mode="real",
            cache_hit=False,
            backend_calls=calls,
            tokens_in=tokens,
            tokens_out=None,
            latency_ms=1,
            status="ok",
            error=None,
        )


def test_daily_guard_blocks_before_any_backend_call(db_path: Path) -> None:
    """Near the daily request limit a real-mode request is refused with zero calls."""
    _log_real(db_path, calls=10, tokens=0)
    backend = FakeBackend(mode="real")
    gw = LLMGateway(backend, db_path=db_path, daily_requests=10, daily_tokens=10**6)
    with pytest.raises(DailyBudgetExceeded) as exc_info:
        gw.generate_text(LLMRequest(task="t", prompt="p"))
    message = str(exc_info.value)
    assert "10/10" in message
    assert "llm-cache-import" in message
    assert "teacher" in message
    assert "Do NOT switch model" in message
    assert backend.calls == []
    assert exc_info.value.backend_calls == 0


def test_daily_guard_token_limit_and_below_limits(db_path: Path) -> None:
    """The token limit counts the estimated need; below both limits the call proceeds."""
    _log_real(db_path, calls=1, tokens=900)
    blocked = FakeBackend(mode="real")
    gw = LLMGateway(
        blocked,
        db_path=db_path,
        daily_requests=10,
        daily_tokens=1000,
        default_max_output_tokens=100,
    )
    with pytest.raises(DailyBudgetExceeded):
        gw.generate_text(LLMRequest(task="t", prompt="p"))
    assert blocked.calls == []

    allowed = FakeBackend(mode="real")
    gw_ok = LLMGateway(
        allowed,
        db_path=db_path,
        daily_requests=10,
        daily_tokens=1100,
        default_max_output_tokens=100,
    )
    assert gw_ok.generate_text(LLMRequest(task="t", prompt="p")).backend_calls == 1
    assert len(allowed.calls) == 1


def test_daily_guard_ignores_fake_backends(db_path: Path) -> None:
    """The daily guard applies to real backends only."""
    _log_real(db_path, calls=999, tokens=10**6)
    gw = LLMGateway(FakeBackend(), db_path=db_path, daily_requests=1, daily_tokens=1000)
    assert gw.generate_text(LLMRequest(task="t", prompt="p")).backend_calls == 1


def test_daily_warning_is_logged_once(db_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Crossing 80 percent of a daily limit logs one warning for the gateway."""
    caplog.set_level(logging.WARNING, logger="jurideazor.llm")
    _log_real(db_path, calls=8, tokens=0)
    gw = LLMGateway(FakeBackend(mode="real"), db_path=db_path, daily_requests=10)
    gw.generate_text(LLMRequest(task="t", prompt="p1"))
    gw.generate_text(LLMRequest(task="t", prompt="p2"))
    warnings = [r for r in caplog.records if "80 percent" in r.getMessage()]
    assert len(warnings) == 1
    assert "p1" not in warnings[0].getMessage()


def test_limiter_integration_third_call_waits_a_minute(db_path: Path) -> None:
    """With need about 400 tokens per call and a 1000 limit, the third call waits 60 s."""
    clock = FakeClock()
    gw = LLMGateway(
        _TokenBackend(200, 200),
        db_path=db_path,
        tpm_limit=1000,
        default_max_output_tokens=399,
        clock=clock.now,
        sleep=clock.sleep,
    )
    for name in ("p1", "p2", "p3"):
        gw.generate_text(LLMRequest(task="t", prompt=name))
    assert clock.sleeps == [60.0]


def test_limiter_is_settled_with_reported_tokens(db_path: Path) -> None:
    """Calls that report only 100 tokens leave room: three calls need no waiting."""
    clock = FakeClock()
    gw = LLMGateway(
        _TokenBackend(50, 50),
        db_path=db_path,
        tpm_limit=1000,
        default_max_output_tokens=399,
        clock=clock.now,
        sleep=clock.sleep,
    )
    for name in ("p1", "p2", "p3"):
        gw.generate_text(LLMRequest(task="t", prompt=name))
    assert clock.sleeps == []


def test_quota_daily_is_terminal(db_path: Path) -> None:
    """A quota_daily error makes one backend call, no sleep, and raises QuotaExhausted."""
    clock = FakeClock()
    flaky = FlakyBackend(FakeBackend(), [BackendError("quota_daily", "tokens per day (TPD)")])
    gw = LLMGateway(flaky, db_path=db_path, max_retries=3, clock=clock.now, sleep=clock.sleep)
    with pytest.raises(QuotaExhausted) as exc_info:
        gw.generate_text(LLMRequest(task="t", prompt="p"))
    assert flaky.calls_made == 1
    assert exc_info.value.backend_calls == 1
    assert "teacher" in str(exc_info.value)
    assert clock.sleeps == []


def test_repair_prompt_is_truncated(db_path: Path) -> None:
    """The repair request keeps 4000 characters of the prompt and 2000 of the reply."""
    backend = FakeBackend({"t": ["B" * 2000 + "TAILPREV"], "t_repair": ['{"a": 1, "b": "x"}']})
    gw = LLMGateway(backend, db_path=db_path)
    gw.generate_json(LLMRequest(task="t", prompt="A" * 4000 + "TAILMARK"), _Pair)
    repair = backend.calls[1].prompt
    assert "TAILMARK" not in repair
    assert "TAILPREV" not in repair
    assert "A" * 4000 in repair
    assert "B" * 2000 in repair


def test_real_mode_factory_builds_groq_gateway(db_path: Path) -> None:
    """Real settings give a GroqBackend and pass every limit from the settings."""
    fake_key = "gsk" + "_" + "FakeKeyForFactory0123456"
    settings = Settings(
        llm_mode="real",
        env="dev",
        groq_api_key=fake_key,
        llm_model="openai/gpt-oss-120b",
        llm_min_interval_s=3.0,
        llm_max_retries=1,
        llm_tpm_limit=5000,
        llm_daily_requests=50,
        llm_daily_tokens=20000,
        llm_max_prompt_tokens=900,
        llm_max_completion_tokens=321,
        llm_reasoning_effort="high",
        llm_native_schema=False,
    )
    gw = make_gateway(settings, db_path=db_path)
    backend = gw._backend
    assert isinstance(backend, GroqBackend)
    assert (backend.mode, backend.model) == ("real", "openai/gpt-oss-120b")
    assert backend.cache_options() == {
        "reasoning_effort": "high",
        "native_schema": False,
        "include_reasoning": False,
    }
    assert gw._max_retries == 1
    assert gw._limits.daily_requests == 50
    assert gw._limits.daily_tokens == 20000
    assert gw._limits.max_prompt_tokens == 900
    assert gw._limits.default_max_output_tokens == 321
    assert gw._secrets == (fake_key,)


def test_real_mode_factory_rejects_empty_model(db_path: Path) -> None:
    """An empty model name is refused in real mode."""
    with pytest.raises(LLMConfigError):
        make_gateway(
            Settings(llm_mode="real", env="dev", groq_api_key="k", llm_model=""), db_path=db_path
        )


def test_cli_ask_in_fake_mode(
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI ask prints the fake text, tokens, cached flag and model in fake mode."""
    monkeypatch.setattr("app.common.llm_gateway.get_settings", lambda: Settings(llm_mode="fake"))
    rc = main(["ask", "--db", str(db_path), "Bonjour"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "[FAKE:ask]" in out
    assert "tokens in/out:" in out
    assert "cached: False" in out
    assert "model: fake-model" in out


def test_cli_baseline_refuses_fake_mode(
    db_path: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI baseline returns 2 in fake mode and writes nothing."""
    out_file = tmp_path / "baseline.md"
    monkeypatch.setattr("app.common.llm_gateway.get_settings", lambda: Settings(llm_mode="fake"))
    rc = main(["baseline", "--db", str(db_path), "--out", str(out_file)])
    assert rc == 2
    err = capsys.readouterr().err
    assert "LLM_MODE is fake" in err
    assert "GROQ_API_KEY" in err
    assert not out_file.exists()


def test_run_baseline_writes_8_row_table(db_path: Path, tmp_path: Path) -> None:
    """run_baseline writes 8 rows, escapes newlines and pipes, and leaves last 2 cells empty."""
    q_file = Path(__file__).resolve().parents[3] / "data" / "questions" / "baseline_questions.txt"
    questions = read_questions(q_file)
    assert len(questions) == 8

    backend = FakeBackend(
        {"baseline_alone": "Line one\nLine two | with pipe"},
        mode="real",
    )
    gw = LLMGateway(backend, db_path=db_path)
    out_file = tmp_path / "llm_alone_baseline.md"
    rc = run_baseline(gw, questions, out_file)
    assert rc == 0
    assert len(backend.calls) == 8
    first_call = backend.calls[0]
    assert first_call.task == "baseline_alone"
    assert first_call.system == BASELINE_SYSTEM
    assert first_call.max_output_tokens == 700
    assert first_call.prompt_version == "baseline.v1"

    lines = out_file.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("Generated by llm-baseline.")
    assert lines[2].startswith("| # | Question | Model answer | Tokens in/out | Cached |")
    data_rows = lines[4:]
    assert len(data_rows) == 8
    for idx, row in enumerate(data_rows, start=1):
        assert row.startswith(f"| {idx} | ")
        assert "Line one<br>Line two / with pipe" in row
        assert row.endswith(" | | |")


def test_run_baseline_stops_on_daily_budget_exceeded(
    db_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """DailyBudgetExceeded stops baseline after completed rows, writes them, returns 1."""
    _log_real(db_path, calls=2, tokens=0)
    backend = FakeBackend({"baseline_alone": "ans"}, mode="real")
    gw = LLMGateway(backend, db_path=db_path, daily_requests=4)
    out_file = tmp_path / "partial.md"
    rc = run_baseline(gw, ["Q1 ?", "Q2 ?", "Q3 ?", "Q4 ?"], out_file)
    assert rc == 1
    assert "Baseline stopped:" in capsys.readouterr().err
    lines = out_file.read_text(encoding="utf-8").splitlines()
    data_rows = lines[4:]
    assert len(data_rows) == 2
    assert "| 1 | Q1 ? |" in data_rows[0]
    assert "| 2 | Q2 ? |" in data_rows[1]


class _ShareableBackend(FakeBackend):
    """Test backend producing rows with a non-fake model name."""

    model = "openai/gpt-oss-120b"


def test_cache_export_deterministic_and_import_roundtrip(
    db_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Export is deterministic and byte-identical; import populates a fresh DB identically."""
    gw = LLMGateway(_ShareableBackend({"t": "resp-1"}), db_path=db_path)
    gw.generate_text(LLMRequest(task="t", prompt="alpha"))
    gw.generate_text(LLMRequest(task="t", prompt="beta"))

    export1 = tmp_path / "sub" / "cache1.jsonl"
    export2 = tmp_path / "cache2.jsonl"
    assert main(["cache-export", "--db", str(db_path), "--out", str(export1)]) == 0
    out_text = capsys.readouterr().out
    assert "fake rows" not in out_text
    assert main(["cache-export", "--db", str(db_path), "--out", str(export2)]) == 0
    bytes1 = export1.read_bytes()
    assert bytes1 == export2.read_bytes()
    assert b"\r\n" not in bytes1

    fresh_db = tmp_path / "fresh.sqlite"
    db_init(fresh_db)
    assert main(["cache-import", "--db", str(fresh_db), "--in", str(export1)]) == 0

    with closing(connect(db_path)) as c1, closing(connect(fresh_db)) as c2:
        assert llm_cache_all(c1) == llm_cache_all(c2)


def test_cache_import_skips_existing_without_overwriting(db_path: Path, tmp_path: Path) -> None:
    """Existing cache keys stay untouched; only new keys are inserted."""
    k_existing = "a" * 64
    k_new = "b" * 64
    with closing(connect(db_path)) as conn:
        llm_cache_put(
            conn,
            cache_key=k_existing,
            model="m",
            prompt_hash="h1",
            response="original-value",
            tokens_in=5,
            tokens_out=2,
        )

    jsonl = tmp_path / "shared.jsonl"
    rows = [
        {
            "cache_key": k_existing,
            "model": "m",
            "prompt_hash": "h1",
            "response": "SHOULD-NOT-OVERWRITE",
            "tokens_in": 99,
            "tokens_out": 99,
        },
        {
            "cache_key": k_new,
            "model": "m",
            "prompt_hash": "h2",
            "response": "newly-added",
            "tokens_in": 3,
            "tokens_out": 1,
        },
    ]
    jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    with closing(connect(db_path)) as conn:
        inserted, skipped = import_cache(conn, jsonl)
        assert (inserted, skipped) == (1, 1)
        assert llm_cache_get(conn, k_existing)["response"] == "original-value"
        assert llm_cache_get(conn, k_new)["response"] == "newly-added"


@pytest.mark.parametrize(
    "bad_line",
    [
        "{not json",
        json.dumps(
            {
                "cache_key": "abc",
                "model": "m",
                "prompt_hash": "h",
                "response": "r",
                "tokens_in": 1,
                "tokens_out": 1,
            }
        ),
        json.dumps(
            {
                "cache_key": "a" * 64,
                "model": "m",
                "prompt_hash": "h",
                "tokens_in": 1,
                "tokens_out": 1,
            }
        ),
    ],
)
def test_cache_import_malformed_line_aborts_atomically(
    db_path: Path, tmp_path: Path, bad_line: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Any malformed line aborts the whole import, names the line, and writes nothing."""
    good_line = json.dumps(
        {
            "cache_key": "c" * 64,
            "model": "m",
            "prompt_hash": "h",
            "response": "r",
            "tokens_in": 1,
            "tokens_out": 1,
        }
    )
    bad_file = tmp_path / "bad.jsonl"
    bad_file.write_text(good_line + "\n" + bad_line + "\n", encoding="utf-8")

    rc = main(["cache-import", "--db", str(db_path), "--in", str(bad_file)])
    assert rc == 2
    assert "line 2:" in capsys.readouterr().err
    with closing(connect(db_path)) as conn:
        assert llm_cache_all(conn) == []


def test_cache_import_empty_and_missing_file(
    db_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Empty cache file inserts 0; missing file prints a message and returns 2."""
    empty_file = tmp_path / "empty.jsonl"
    empty_file.write_text("", encoding="utf-8")
    with closing(connect(db_path)) as conn:
        assert import_cache(conn, empty_file) == (0, 0)
    assert main(["cache-import", "--db", str(db_path), "--in", str(empty_file)]) == 0
    assert "inserted=0 skipped=0" in capsys.readouterr().out

    missing = tmp_path / "does_not_exist.jsonl"
    assert main(["cache-import", "--db", str(db_path), "--in", str(missing)]) == 2
    assert "not found" in capsys.readouterr().err.lower()

    with closing(connect(db_path)) as conn:
        assert export_cache(conn, tmp_path / "out.jsonl") == 0


def test_cache_export_skips_fake_rows_and_is_byte_identical(
    db_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Export writes only non-fake rows, reports skipped fake rows, and is byte-identical."""
    fake_gw = LLMGateway(FakeBackend({"t": "fake-ans"}), db_path=db_path)
    real_gw = LLMGateway(_ShareableBackend({"t": "real-ans"}), db_path=db_path)
    fake_gw.generate_text(LLMRequest(task="t", prompt="p-fake"))
    real_gw.generate_text(LLMRequest(task="t", prompt="p-real"))

    out1 = tmp_path / "export1.jsonl"
    out2 = tmp_path / "export2.jsonl"
    assert main(["cache-export", "--db", str(db_path), "--out", str(out1)]) == 0
    stdout1 = capsys.readouterr().out
    assert "Exported 1 cache rows" in stdout1
    assert "skipped 1 fake rows" in stdout1

    assert main(["cache-export", "--db", str(db_path), "--out", str(out2)]) == 0
    capsys.readouterr()
    assert out1.read_bytes() == out2.read_bytes()

    lines = out1.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["model"] == "openai/gpt-oss-120b"
    assert FAKE_MODEL_NAME not in out1.read_text(encoding="utf-8")


def test_cache_import_skips_fake_lines(
    db_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Import skips FAKE_MODEL_NAME lines, inserts non-fake rows, and reports skipped_fake."""
    fake_key = "d" * 64
    real_key = "e" * 64
    rows = [
        {
            "cache_key": fake_key,
            "model": FAKE_MODEL_NAME,
            "prompt_hash": "h1",
            "response": "fake-response",
            "tokens_in": 1,
            "tokens_out": 2,
        },
        {
            "cache_key": real_key,
            "model": "openai/gpt-oss-120b",
            "prompt_hash": "h2",
            "response": "real-response",
            "tokens_in": 5,
            "tokens_out": 7,
        },
    ]
    jsonl = tmp_path / "mixed.jsonl"
    jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    assert main(["cache-import", "--db", str(db_path), "--in", str(jsonl)]) == 0
    stdout = capsys.readouterr().out
    assert "inserted=1 skipped=0 skipped_fake=1" in stdout
    with closing(connect(db_path)) as conn:
        stored = llm_cache_all(conn)
        assert [row["cache_key"] for row in stored] == [real_key]
        assert llm_cache_get(conn, fake_key) is None


def test_capture_telemetry_cache_miss_hit_and_json_repair(db_path: Path) -> None:
    """capture_telemetry records model_name, cache_hit, prompt_file, schema_name and repairs."""

    class _Simple(BaseModel):
        answer: str

    backend = FakeBackend(
        scripted={
            "demo_task": ["not-valid-json", json.dumps({"answer": "ok"})],
            "demo_task_repair": [json.dumps({"answer": "repaired"})],
        }
    )
    gw = LLMGateway(backend, db_path=db_path)

    with gw.capture_telemetry() as first:
        req = LLMRequest(task="demo_task", prompt="hello", prompt_version="query_analysis.v1")
        res = gw.generate_json(req, _Simple)
    assert res.parsed == _Simple(answer="repaired")
    assert first == [
        {
            "task": "demo_task",
            "model_name": FAKE_MODEL_NAME,
            "cache_hit": False,
            "prompt_file": "prompts/query_analysis.v1.txt",
            "schema_name": "_Simple",
            "repair_attempts": 1,
        }
    ]

    with gw.capture_telemetry() as second:
        gw.generate_json(req, _Simple)
    assert second == [
        {
            "task": "demo_task",
            "model_name": FAKE_MODEL_NAME,
            "cache_hit": True,
            "prompt_file": "prompts/query_analysis.v1.txt",
            "schema_name": "_Simple",
            "repair_attempts": 1,
        }
    ]

    clean_req = LLMRequest(task="demo_task", prompt="clean", prompt_version="answer_generation.v1")
    with gw.capture_telemetry() as clean_miss:
        assert gw.generate_json(clean_req, _Simple).parsed == _Simple(answer="ok")
    assert clean_miss[0]["cache_hit"] is False and clean_miss[0]["repair_attempts"] == 0
    with gw.capture_telemetry() as clean_hit:
        gw.generate_json(clean_req, _Simple)
    assert clean_hit[0]["cache_hit"] is True and clean_hit[0]["repair_attempts"] == 0

    fail_backend = FakeBackend(
        scripted={
            "broken_task": ["bad-json"],
            "broken_task_repair": ["still-bad"],
        }
    )
    fail_gw = LLMGateway(fail_backend, db_path=db_path)
    with pytest.raises(InvalidModelOutput):
        with fail_gw.capture_telemetry() as failed:
            fail_gw.generate_json(LLMRequest(task="broken_task", prompt="boom"), _Simple)
    assert len(failed) == 1
    assert failed[0]["repair_attempts"] == 1
    assert failed[0]["schema_name"] == "_Simple"
