"""LLM gateway: the single door for every generative-model call (Feature X1).

Responsibilities: response cache, size check, daily and per-minute budgets, retries with
back-off, JSON validation with one repair call, a call log and in-memory call counters.
Nothing here imports an HTTP or model library; the real adapter is built by make_gateway.
"""

import argparse
import hashlib
import json
import logging
import random
import re
import sqlite3
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.common.config import Settings, get_settings, resolve_db_path
from app.common.db import connect
from app.common.llm_backends import FAKE_MODEL_NAME, FakeBackend, GroqBackend, LLMBackend
from app.common.llm_budget import BudgetLimiter, estimate_tokens
from app.common.llm_types import (
    BackendError,
    BackendUnavailable,
    DailyBudgetExceeded,
    InvalidModelOutput,
    LLMConfigError,
    LLMError,
    LLMRequest,
    LLMResult,
    PromptTooLarge,
    QuotaExhausted,
    RawResponse,
)
from app.common.repository import (
    llm_cache_all,
    llm_cache_get,
    llm_cache_insert_if_absent,
    llm_cache_put,
    llm_call_log_insert,
    llm_call_stats,
    llm_real_call_total,
    llm_usage_since,
)

_logger = logging.getLogger("jurideazor.llm")

_REPO_ROOT = Path(__file__).resolve().parents[3]
BASELINE_SYSTEM = (
    "Tu es un assistant juridique. Reponds en francais et cite l article de loi "
    "si tu le connais. Si tu ne sais pas, dis-le."
)
_DEFAULT_QUESTIONS = _REPO_ROOT / "data" / "questions" / "baseline_questions.txt"
_DEFAULT_BASELINE_OUT = _REPO_ROOT / "docs" / "results" / "llm_alone_baseline.md"
_DEFAULT_CACHE_FILE = _REPO_ROOT / "data" / "llm_cache" / "llm_cache.jsonl"
_CACHE_KEYS = ("cache_key", "model", "prompt_hash", "response", "tokens_in", "tokens_out")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

_MAX_DELAY_CAP_S = 120.0
_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)

_QUOTA_MESSAGE = (
    "The provider quota or rate limit is exhausted (after {calls} backend call(s); "
    "last error: {last}). Do NOT switch to another model or create extra accounts: "
    "tell the teacher (CDC rule)."
)

_REPAIR_TEMPLATE = (
    "Your previous reply could not be used.\n"
    "Problem: {reason}\n"
    "Original request:\n"
    "{original}\n"
    "Previous reply:\n"
    "{previous}\n"
    "Return ONLY the corrected JSON object, with no explanation and no code fence."
)


def _canonical_payload(
    *,
    kind: str,
    model: str,
    system: str | None,
    prompt: str,
    temperature: float,
    max_output_tokens: int | None,
    options: dict[str, Any],
    schema: dict[str, Any] | None,
    prompt_version: str | None,
) -> str:
    """Return the canonical JSON string whose sha256 is the cache key (payload version 2)."""
    payload = {
        "v": 2,
        "kind": kind,
        "model": model,
        "system": system,
        "prompt": prompt,
        "temperature": temperature,
        "max_output_tokens": max_output_tokens,
        "options": options,
        "schema": schema,
        "prompt_version": prompt_version,
    }
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


# @feature X1  compute_cache_key - deterministic cache key of one model request
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def compute_cache_key(
    *,
    kind: str,
    model: str,
    system: str | None,
    prompt: str,
    temperature: float,
    max_output_tokens: int | None,
    options: dict[str, Any],
    schema: dict[str, Any] | None,
    prompt_version: str | None,
) -> str:
    """Return the sha256 hex of the canonical request description (version 2).

    Inputs: kind ('text', 'json' or 'json_repair'), model, system, prompt, temperature,
        max_output_tokens (the effective value), options (the backend's cache_options),
        schema (a JSON Schema dict or None), prompt_version.
    Outputs: 64-character hex string. The model name and backend options are part of the
        key, so fake and real entries, or two reasoning efforts, never collide.
    Example: compute_cache_key(kind='text', model='m', system=None, prompt='p',
        temperature=0.0, max_output_tokens=None, options={}, schema=None, prompt_version=None)
    """
    canonical = _canonical_payload(
        kind=kind,
        model=model,
        system=system,
        prompt=prompt,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        options=options,
        schema=schema,
        prompt_version=prompt_version,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


_TELEMETRY_SINK: ContextVar[list[dict[str, Any]] | None] = ContextVar(
    "_llm_telemetry_sink", default=None
)


@dataclass
class _Meter:
    """Counters of one gateway request (private)."""

    calls: int = 0
    tokens_in: int | None = None
    tokens_out: int | None = None
    repair_attempts: int = 0

    def add(self, raw: RawResponse) -> None:
        """Add the token counts of one successful backend call."""
        if raw.tokens_in is not None:
            self.tokens_in = (self.tokens_in or 0) + raw.tokens_in
        if raw.tokens_out is not None:
            self.tokens_out = (self.tokens_out or 0) + raw.tokens_out


@dataclass
class _Fetched:
    """Raw text of one cache-or-backend fetch (private)."""

    text: str
    cache_key: str


@dataclass(frozen=True)
class _Limits:
    """Size and daily budget limits of one gateway (private)."""

    daily_requests: int
    daily_tokens: int
    max_prompt_tokens: int
    default_max_output_tokens: int


def _extract_json(text: str) -> tuple[object | None, str]:
    """Strip a code fence, decode JSON, else try the first-{ to last-} substring."""
    candidate = text
    fence = _FENCE_RE.match(text)
    if fence:
        candidate = fence.group(1)
    try:
        return json.loads(candidate), ""
    except json.JSONDecodeError as exc:
        reason = str(exc)
    start, end = candidate.find("{"), candidate.rfind("}")
    if start != -1 and end != -1 and start < end:
        try:
            return json.loads(candidate[start : end + 1]), ""
        except json.JSONDecodeError:
            pass
    return None, reason


def _validation_reason(exc: ValidationError) -> str:
    """Summarise the first 3 pydantic errors as 'loc: message' joined by '; '."""
    parts = []
    for err in exc.errors(include_url=False, include_input=False)[:3]:
        loc = ".".join(str(item) for item in err["loc"]) or "(root)"
        parts.append(f"{loc}: {err['msg']}")
    return "; ".join(parts)[:500]


def _try_parse(text: str, schema: type[BaseModel]) -> tuple[BaseModel | None, str]:
    """Parse and validate model output; return (instance, '') or (None, reason)."""
    loaded, reason = _extract_json(text)
    if loaded is None and reason:
        return None, reason[:500]
    try:
        return schema.model_validate(loaded), ""
    except ValidationError as exc:
        return None, _validation_reason(exc)


def _repair_prompt(original_prompt: str, previous: str, reason: str) -> str:
    """Build the exact repair prompt text."""
    return _REPAIR_TEMPLATE.format(
        reason=reason, original=original_prompt[:4000], previous=previous[:2000]
    )


def _repair_task_name(task: str) -> str:
    """Return task + '_repair', shortened if needed to respect the 64-character limit."""
    return task[: 64 - len("_repair")] + "_repair"


# @feature X1  LLMGateway - cache, limiter, retries, JSON repair and call log
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class LLMGateway:
    """The single door for generative-model calls.

    Inputs:
        backend: Any LLMBackend (fake, flaky or real).
        db_path: SQLite file holding llm_cache and llm_call_log (a short-lived
            connection is opened per operation; none is kept on the object).
        min_interval_s, tpm_limit: spacing and tokens-per-minute budget of the limiter.
        max_retries, base_delay_s, max_delay_s: retry policy.
        daily_requests, daily_tokens: daily budget guard (real backends only).
        max_prompt_tokens: estimated prompt size above which PromptTooLarge is raised.
        default_max_output_tokens: output cap used when a request has none.
        sleep, clock, rand: injectable for tests.
        secrets: strings replaced by [REDACTED] in logs and stored errors.

    Outputs: generate_text, generate_json (LLMResult) and stats().

    Example:
        >>> gw = LLMGateway(FakeBackend(), db_path=Path("x.sqlite"))
        >>> gw.stats()["requests"]
        0
    """

    def __init__(
        self,
        backend: LLMBackend,
        *,
        db_path: Path,
        min_interval_s: float = 0.0,
        max_retries: int = 3,
        base_delay_s: float = 2.0,
        max_delay_s: float = 60.0,
        tpm_limit: int = 7000,
        daily_requests: int = 900,
        daily_tokens: int = 180000,
        max_prompt_tokens: int = 4000,
        default_max_output_tokens: int = 1500,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        rand: Callable[[], float] = random.random,
        secrets: tuple[str, ...] = (),
    ) -> None:
        self._backend = backend
        self._db_path = Path(db_path)
        self._max_retries = max_retries
        self._base_delay_s = base_delay_s
        self._max_delay_s = max_delay_s
        self._sleep = sleep
        self._clock = clock
        self._rand = rand
        self._secrets = tuple(s for s in secrets if s)
        self._limiter = BudgetLimiter(min_interval_s, tpm_limit, clock, sleep)
        self._limits = _Limits(
            daily_requests, daily_tokens, max_prompt_tokens, default_max_output_tokens
        )
        self._warned = False
        self._stats_lock = threading.Lock()
        self._stats = dict.fromkeys(
            ("requests", "cache_hits", "backend_calls", "failures", "tokens_in", "tokens_out"), 0
        )

    # @feature X1  LLMGateway.stats - in-memory request/call counters
    # @tests   backend/tests/common/test_llm_gateway.py
    # @demo    make demo F=X1
    def stats(self) -> dict[str, int]:
        """Return in-memory totals since this object was created (thread-safe copy)."""
        with self._stats_lock:
            return dict(self._stats)

    # @feature X1  LLMGateway.capture_telemetry - collects non-PII per-call telemetry in context
    # @tests   backend/tests/common/test_llm_gateway.py
    # @demo    make demo F=X1
    @contextmanager
    def capture_telemetry(self) -> Iterator[list[dict[str, Any]]]:
        """Capture B-002 telemetry dicts emitted by gateway calls within the context block.

        Inputs: none.
        Outputs: context manager yielding a list populated with non-PII call telemetry dicts.
        Example: with gw.capture_telemetry() as events: gw.generate_json(req, Schema)
        """
        events: list[dict[str, Any]] = []
        token = _TELEMETRY_SINK.set(events)
        try:
            yield events
        finally:
            _TELEMETRY_SINK.reset(token)

    def _record_telemetry(
        self,
        request: LLMRequest,
        schema: type[BaseModel] | None,
        meter: _Meter,
    ) -> None:
        """Append non-PII B-002 call telemetry to the active capture sink, if any."""
        sink = _TELEMETRY_SINK.get()
        if sink is None:
            return
        prompt_file = f"prompts/{request.prompt_version}.txt" if request.prompt_version else None
        sink.append(
            {
                "task": request.task,
                "model_name": self._backend.model,
                "cache_hit": meter.calls == 0,
                "prompt_file": prompt_file,
                "schema_name": schema.__name__ if schema is not None else None,
                "repair_attempts": meter.repair_attempts,
            }
        )

    # @feature X1  LLMGateway.generate_text - cached free-text completion
    # @tests   backend/tests/common/test_llm_gateway.py
    # @demo    make demo F=X1
    def generate_text(self, request: LLMRequest) -> LLMResult:
        """Answer a free-text request (cache first, then the backend).

        Inputs: an LLMRequest. Outputs: LLMResult with parsed=None.
        Example: gateway.generate_text(LLMRequest(task='ping', prompt='Hello')).text
        """
        return self._run(request, None)

    # @feature X1  LLMGateway.generate_json - cached structured output with one repair
    # @tests   backend/tests/common/test_llm_gateway.py
    # @demo    make demo F=X1
    def generate_json(self, request: LLMRequest, schema: type[BaseModel]) -> LLMResult:
        """Answer a request with JSON validated against a pydantic class.

        Inputs: an LLMRequest and the schema class. Outputs: LLMResult whose parsed is a
        schema instance. Raises InvalidModelOutput after one failed repair call.
        Example: gateway.generate_json(request, MySchema).parsed
        """
        return self._run(request, schema)

    # ------------------------------------------------------------------ request
    def _run(self, request: LLMRequest, schema: type[BaseModel] | None) -> LLMResult:
        """Run one request and always write exactly one call-log row."""
        started = self._clock()
        meter = _Meter()
        try:
            result = self._execute(request, schema, meter, started)
        except Exception as exc:
            self._record_telemetry(request, schema, meter)
            try:
                self._finish(request, meter, started, error=exc)
            except LLMConfigError:
                pass
            raise
        self._record_telemetry(request, schema, meter)
        self._finish(request, meter, started, error=None)
        return result

    def _execute(
        self, request: LLMRequest, schema: type[BaseModel] | None, meter: _Meter, started: float
    ) -> LLMResult:
        """Fetch the raw text, parse it for JSON requests, and build the result."""
        kind = "text" if schema is None else "json"
        fetched = self._fetch(request, schema, kind, meter)
        text, parsed = fetched.text, None
        if schema is not None:
            parsed, text = self._parse_or_repair(request, schema, fetched.text, meter)
        return LLMResult(
            text=text,
            parsed=parsed,
            cached=meter.calls == 0,
            model=self._backend.model,
            mode=self._backend.mode,
            tokens_in=meter.tokens_in,
            tokens_out=meter.tokens_out,
            latency_ms=self._latency_ms(started),
            backend_calls=meter.calls,
            cache_key=fetched.cache_key,
        )

    def _latency_ms(self, started: float) -> int:
        """Elapsed milliseconds according to the injected clock."""
        return int(round((self._clock() - started) * 1000))

    def _cache_key(
        self,
        request: LLMRequest,
        schema: type[BaseModel] | None,
        kind: str,
        effective_max: int,
    ) -> str:
        """Compute the cache key; the effective output cap and backend options are in it."""
        return compute_cache_key(
            kind=kind,
            model=self._backend.model,
            system=request.system,
            prompt=request.prompt,
            temperature=request.temperature,
            max_output_tokens=effective_max,
            options=self._backend.cache_options(),
            schema=schema.model_json_schema() if schema is not None else None,
            prompt_version=request.prompt_version,
        )

    def _fetch(
        self,
        request: LLMRequest,
        schema: type[BaseModel] | None,
        kind: str,
        meter: _Meter,
    ) -> _Fetched:
        """Return the raw text: cache hit, or size check, backend call and cache store."""
        effective = request.max_output_tokens or self._limits.default_max_output_tokens
        key = self._cache_key(request, schema, kind, effective)
        if not request.refresh:
            hit = self._db_call(lambda conn: llm_cache_get(conn, key))
            if hit is not None:
                return _Fetched(text=hit["response"], cache_key=key)
        need_prompt = self._check_size(request, schema)
        raw = self._call_backend(request, schema, meter, need_prompt, effective)
        self._store(key, request, raw)
        return _Fetched(text=raw.text, cache_key=key)

    def _store(self, key: str, request: LLMRequest, raw: RawResponse) -> None:
        """Write one raw response to the cache (overwrites an existing entry)."""
        self._db_call(
            lambda conn: llm_cache_put(
                conn,
                cache_key=key,
                model=self._backend.model,
                prompt_hash=hashlib.sha256(request.prompt.encode("utf-8")).hexdigest(),
                response=raw.text,
                tokens_in=raw.tokens_in,
                tokens_out=raw.tokens_out,
            )
        )

    def _check_size(self, request: LLMRequest, schema: type[BaseModel] | None) -> int:
        """Estimate the prompt tokens; raise PromptTooLarge above the limit (all modes)."""
        text = (request.system or "") + request.prompt
        if schema is not None:
            text += json.dumps(schema.model_json_schema(), ensure_ascii=False)
        need = estimate_tokens(text)
        limit = self._limits.max_prompt_tokens
        if need > limit:
            raise PromptTooLarge(
                f"Prompt too large: about {need} estimated tokens, over the limit of {limit} "
                "(the course asks for calls under about 4000 tokens). "
                "Split the context or shorten the prompt."
            )
        return need

    # --------------------------------------------------------------- JSON repair
    def _parse_or_repair(
        self,
        request: LLMRequest,
        schema: type[BaseModel],
        text: str,
        meter: _Meter,
    ) -> tuple[BaseModel, str]:
        """Parse model output; on failure make ONE repair call, then parse again."""
        parsed, reason = _try_parse(text, schema)
        if parsed is not None:
            return parsed, text
        repair = LLMRequest(
            task=_repair_task_name(request.task),
            prompt=_repair_prompt(request.prompt, text, reason),
            system=request.system,
            temperature=0.0,
            refresh=request.refresh,
        )
        meter.repair_attempts += 1
        fixed = self._fetch(repair, schema, "json_repair", meter).text
        parsed, reason2 = _try_parse(fixed, schema)
        if parsed is None:
            raise InvalidModelOutput(raw_text=fixed, reason=reason2, backend_calls=meter.calls)
        return parsed, fixed

    # ------------------------------------------------------------ backend + retry
    def _call_backend(
        self,
        request: LLMRequest,
        schema: type[BaseModel] | None,
        meter: _Meter,
        need_prompt: int,
        effective_max: int,
    ) -> RawResponse:
        """Call the backend: daily guard, limiter, call, settle; retries repeat all of it."""
        resolved = request.model_copy(update={"max_output_tokens": effective_max})
        need = need_prompt + effective_max
        failures = 0
        empties = 0
        while True:
            self._daily_guard(need, meter)
            entry_id, _ = self._limiter.acquire(need)
            meter.calls += 1
            try:
                raw = self._backend.complete(resolved, json_schema=schema)
                if not raw.text or not raw.text.strip():
                    raise BackendError("empty", "The model backend returned an empty response.")
            except BackendError as err:
                failures += 1
                empties += 1 if err.kind == "empty" else 0
                self._after_failure(err, failures, empties, meter)
                continue
            self._settle(entry_id, raw)
            meter.add(raw)
            return raw

    def _settle(self, entry_id: int, raw: RawResponse) -> None:
        """Tell the limiter the real token total when the backend reported it."""
        if raw.tokens_in is not None or raw.tokens_out is not None:
            self._limiter.settle(entry_id, (raw.tokens_in or 0) + (raw.tokens_out or 0))

    def _daily_guard(self, need: int, meter: _Meter) -> None:
        """Real backends only: refuse a call that would exceed the daily budget."""
        if self._backend.mode != "real":
            return
        usage = self._db_call(lambda conn: llm_usage_since(conn, hours=24, mode="real"))
        lim = self._limits
        if usage["requests"] + 1 > lim.daily_requests or usage["tokens"] + need > lim.daily_tokens:
            raise DailyBudgetExceeded(
                "The daily budget on this machine is used "
                f"(requests {usage['requests']}/{lim.daily_requests}, "
                f"tokens {usage['tokens']}/{lim.daily_tokens}). Wait for the next day, or "
                "replay shared answers with llm-cache-import "
                "(python tools/run.py llm-cache-import). If this blocks the work, tell the "
                "teacher. Do NOT switch model or create accounts.",
                backend_calls=meter.calls,
            )
        self._warn_if_near_limit(usage)

    def _warn_if_near_limit(self, usage: dict[str, int]) -> None:
        """Log ONE warning per gateway when usage first reaches 80 percent of a limit."""
        lim = self._limits
        near = usage["requests"] >= 0.8 * lim.daily_requests
        near = near or usage["tokens"] >= 0.8 * lim.daily_tokens
        if near and not self._warned:
            self._warned = True
            _logger.warning(
                "llm daily budget is above 80 percent (requests %d/%d, tokens %d/%d)",
                usage["requests"],
                lim.daily_requests,
                usage["tokens"],
                lim.daily_tokens,
            )

    def _after_failure(self, err: BackendError, failures: int, empties: int, meter: _Meter) -> None:
        """Re-raise, raise an exhaustion error, or sleep before the next attempt."""
        if err.kind == "quota_daily":
            message = _QUOTA_MESSAGE.format(calls=meter.calls, last=self._redact(str(err)))
            raise QuotaExhausted(message, backend_calls=meter.calls) from err
        if err.kind in ("client", "unknown"):
            raise err
        exhausted = empties > 1 if err.kind == "empty" else failures > self._max_retries
        if exhausted:
            self._raise_exhausted(err, meter)
        delay = min(self._max_delay_s, self._base_delay_s * 2 ** (failures - 1))
        delay *= 0.5 + 0.5 * self._rand()
        if err.retry_after_s:
            delay = max(delay, err.retry_after_s)
        self._sleep(min(delay, _MAX_DELAY_CAP_S))

    def _raise_exhausted(self, err: BackendError, meter: _Meter) -> None:
        """Raise QuotaExhausted (rate limit) or BackendUnavailable (anything else)."""
        last = self._redact(str(err))
        if err.kind == "rate_limit":
            message = _QUOTA_MESSAGE.format(calls=meter.calls, last=last)
            raise QuotaExhausted(message, backend_calls=meter.calls) from err
        raise BackendUnavailable(last, backend_calls=meter.calls) from err

    # ---------------------------------------------------------- database and log
    def _db_call(self, action: Callable[[sqlite3.Connection], Any]) -> Any:
        """Run action on a short-lived connection; a missing table becomes LLMConfigError."""
        conn = connect(self._db_path)
        try:
            return action(conn)
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc):
                raise LLMConfigError(
                    "LLM cache or call-log table is missing: run python tools/run.py db-init"
                ) from exc
            raise
        finally:
            conn.close()

    def _redact(self, text: str) -> str:
        """Replace every configured secret in text by [REDACTED]."""
        for secret in self._secrets:
            text = text.replace(secret, "[REDACTED]")
        return text

    def _finish(
        self, request: LLMRequest, meter: _Meter, started: float, *, error: Exception | None
    ) -> None:
        """Write the call-log row, update counters and emit one INFO log line."""
        status = "failed" if error is not None else "ok"
        cache_hit = error is None and meter.calls == 0
        latency = self._latency_ms(started)
        message = self._redact(str(error) or type(error).__name__) if error is not None else None
        self._db_call(
            lambda conn: llm_call_log_insert(
                conn,
                task=request.task,
                model=self._backend.model,
                mode=self._backend.mode,
                cache_hit=cache_hit,
                backend_calls=meter.calls,
                tokens_in=meter.tokens_in,
                tokens_out=meter.tokens_out,
                latency_ms=latency,
                status=status,
                error=message,
            )
        )
        self._update_stats(meter, cache_hit, error is not None)
        _logger.info(
            "llm task=%s model=%s mode=%s cache_hit=%s backend_calls=%d latency_ms=%d status=%s",
            request.task,
            self._backend.model,
            self._backend.mode,
            cache_hit,
            meter.calls,
            latency,
            status,
        )

    def _update_stats(self, meter: _Meter, cache_hit: bool, failed: bool) -> None:
        """Add one request to the in-memory totals."""
        with self._stats_lock:
            self._stats["requests"] += 1
            self._stats["cache_hits"] += 1 if cache_hit else 0
            self._stats["backend_calls"] += meter.calls
            self._stats["failures"] += 1 if failed else 0
            self._stats["tokens_in"] += meter.tokens_in or 0
            self._stats["tokens_out"] += meter.tokens_out or 0


def _build_backend(settings: Settings) -> LLMBackend:
    """Return FakeBackend in fake mode, or build the Groq adapter after safety checks."""
    if settings.llm_mode != "real":
        return FakeBackend()
    if settings.env == "test":
        raise LLMConfigError("Real model calls are forbidden in the test environment (ENV=test).")
    if not settings.groq_api_key or not settings.llm_model:
        raise LLMConfigError(
            "Real mode needs GROQ_API_KEY and LLM_MODEL: put GROQ_API_KEY in .env "
            "(your personal key, starting with gsk_); the model is openai/gpt-oss-120b, "
            "announced by the course."
        )
    return GroqBackend(
        settings.groq_api_key,
        settings.llm_model,
        reasoning_effort=settings.llm_reasoning_effort,
        native_schema=settings.llm_native_schema,
        timeout_s=settings.llm_timeout_s,
    )


# @feature X1  make_gateway - builds a gateway from settings
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def make_gateway(
    settings: Settings | None = None,
    *,
    db_path: Path | None = None,
    backend: LLMBackend | None = None,
    **overrides: Any,
) -> LLMGateway:
    """Build an LLMGateway from settings, with optional overrides.

    Inputs: settings (default get_settings()), db_path (default resolve_db_path),
        backend (default chosen by settings.llm_mode), keyword overrides for the
        gateway parameters (min_interval_s, max_retries, sleep, clock, ...).
    Outputs: a ready LLMGateway. Raises LLMConfigError for unsafe or incomplete real mode.
    Example: make_gateway(Settings(), db_path=Path('x.sqlite')).stats()
    """
    settings = settings if settings is not None else get_settings()
    database = Path(db_path) if db_path is not None else resolve_db_path(settings)
    chosen = backend if backend is not None else _build_backend(settings)
    params: dict[str, Any] = {
        "min_interval_s": settings.llm_min_interval_s,
        "max_retries": settings.llm_max_retries,
        "tpm_limit": settings.llm_tpm_limit,
        "daily_requests": settings.llm_daily_requests,
        "daily_tokens": settings.llm_daily_tokens,
        "max_prompt_tokens": settings.llm_max_prompt_tokens,
        "default_max_output_tokens": settings.llm_max_completion_tokens,
        "secrets": (settings.groq_api_key,) if settings.groq_api_key else (),
    }
    params.update(overrides)
    return LLMGateway(chosen, db_path=database, **params)


_gateway_lock = threading.Lock()
_gateway: LLMGateway | None = None


# @feature X1  get_gateway - process-wide gateway singleton
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def get_gateway() -> LLMGateway:
    """Return the process-wide gateway, creating it with make_gateway() on first use.

    Inputs: none. Outputs: the shared LLMGateway.
    Example: get_gateway() is get_gateway() -> True
    """
    global _gateway
    with _gateway_lock:
        if _gateway is None:
            _gateway = make_gateway()
        return _gateway


# @feature X1  reset_gateway - clears the singleton (for tests)
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def reset_gateway() -> None:
    """Forget the singleton so the next get_gateway() builds a new one.

    Inputs: none. Outputs: none.
    Example: reset_gateway()
    """
    global _gateway
    with _gateway_lock:
        _gateway = None


def _cli_parser() -> argparse.ArgumentParser:
    """Build the CLI parser (ping, stats, ask, baseline, cache-export, cache-import)."""
    parser = argparse.ArgumentParser(description="Jurideazor LLM gateway CLI (Feature X1).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("ping", "stats", "ask", "baseline", "cache-export", "cache-import"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--db", type=Path, default=None, help="Path to SQLite database file.")
        if name == "ask":
            cmd.add_argument("question", help="The question to send to the model.")
        if name == "baseline":
            cmd.add_argument("--questions", type=Path, default=_DEFAULT_QUESTIONS)
            cmd.add_argument("--out", type=Path, default=_DEFAULT_BASELINE_OUT)
        if name == "cache-export":
            cmd.add_argument("--out", type=Path, default=_DEFAULT_CACHE_FILE)
        if name == "cache-import":
            cmd.add_argument("--in", dest="infile", type=Path, default=_DEFAULT_CACHE_FILE)
    return parser


def _cmd_stats(db_arg: Path | None) -> int:
    """Print cumulative call-log stats from SQLite."""
    db_file = Path(db_arg) if db_arg is not None else resolve_db_path(get_settings())
    conn: sqlite3.Connection | None = None
    try:
        conn = connect(db_file)
        total_real = llm_real_call_total(conn)
        rows = llm_call_stats(conn)
    except sqlite3.OperationalError as exc:
        print(
            f"Cannot read LLM call stats ({exc}): run python tools/run.py db-init",
            file=sys.stderr,
        )
        return 2
    finally:
        if conn is not None:
            conn.close()
    print(f"Real backend calls total: {total_real}")
    if not rows:
        print("No LLM calls recorded yet.")
        return 0
    for row in rows:
        print(
            f"mode={row['mode']} task={row['task']} requests={row['requests']} "
            f"hits={row['cache_hits']} calls={row['backend_calls']} "
            f"failures={row['failures']} in={row['tokens_in']} out={row['tokens_out']}"
        )
    return 0


def _cmd_ping(db_arg: Path | None) -> int:
    """Send one tiny prompt in real mode; refuse when LLM_MODE is not real."""
    settings = get_settings()
    if settings.llm_mode != "real":
        print(
            f"Refusing llm-ping: LLM_MODE is {settings.llm_mode!r}; "
            "real ping requires LLM_MODE=real with GROQ_API_KEY in .env.",
            file=sys.stderr,
        )
        return 2
    try:
        gw = make_gateway(settings, db_path=db_arg)
        result = gw.generate_text(LLMRequest(task="ping", prompt="Reponds juste : OK"))
    except LLMConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except LLMError as exc:
        print(f"Ping failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Pong from {result.model} (cached={result.cached}, "
        f"latency_ms={result.latency_ms}): {result.text.strip()[:80]}"
    )
    return 0


def _baseline_request(question: str) -> LLMRequest:
    """Build the baseline request: fixed system text, no retrieval, 700 tokens at most."""
    return LLMRequest(
        task="baseline_alone",
        prompt=question,
        system=BASELINE_SYSTEM,
        temperature=0.0,
        max_output_tokens=700,
        prompt_version="baseline.v1",
    )


def _cmd_ask(db_arg: Path | None, question: str) -> int:
    """Send one question with the baseline system text and print the answer."""
    try:
        gw = make_gateway(get_settings(), db_path=db_arg)
        result = gw.generate_text(
            LLMRequest(task="ask", prompt=question, system=BASELINE_SYSTEM, temperature=0.0)
        )
    except LLMConfigError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except LLMError as exc:
        print(f"Ask failed: {exc}", file=sys.stderr)
        return 1
    print(result.text.strip())
    print(
        f"tokens in/out: {result.tokens_in}/{result.tokens_out} | cached: {result.cached} "
        f"| model: {result.model}"
    )
    return 0


def _cell(text: str) -> str:
    """Make text safe for one Markdown table cell: newlines become <br>, | becomes /."""
    return text.strip().replace("\r\n", "\n").replace("\n", "<br>").replace("|", "/")


# @feature X1  read_questions - loads non-empty, non-comment lines from a questions file
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def read_questions(path: Path) -> list[str]:
    """Read one question per line; blank lines and lines starting with '#' are ignored.

    Inputs: path of a UTF-8 text file. Outputs: list of questions.
    Example: read_questions(Path('data/questions/baseline_questions.txt'))
    """
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]


def _format_tokens(result: LLMResult) -> str:
    """Format tokens_in/tokens_out for Markdown, using '-' when a count is None."""
    t_in = "-" if result.tokens_in is None else str(result.tokens_in)
    t_out = "-" if result.tokens_out is None else str(result.tokens_out)
    return f"{t_in}/{t_out}"


def _write_baseline(rows: list[tuple[str, LLMResult | None, str]], out_path: Path) -> None:
    """Write the Markdown table of (question, result or None, error text) rows."""
    out = [
        "Generated by llm-baseline. The model answered WITHOUT any retrieval. "
        "A human fills the last two columns by checking each answer against the corpus.",
        "",
        "| # | Question | Model answer | Tokens in/out | Cached | "
        "Error noted by a human | Article that settles it |",
        "|---|---|---|---|---|---|---|",
    ]
    for number, (question, result, error) in enumerate(rows, start=1):
        if result is None:
            answer, tokens, cached = _cell("ERROR: " + error), "-", "-"
        else:
            answer, tokens, cached = _cell(result.text), _format_tokens(result), str(result.cached)
        out.append(f"| {number} | {_cell(question)} | {answer} | {tokens} | {cached} | | |")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_bytes(("\n".join(out) + "\n").encode("utf-8"))


# @feature X1  run_baseline - ask every question without retrieval and write the table
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def run_baseline(gateway: LLMGateway, questions: list[str], out_path: Path) -> int:
    """Send each question as task 'baseline_alone' and write docs/results-style Markdown.

    A QuotaExhausted or DailyBudgetExceeded stops the run: the rows done so far are
    written, the message is printed and 1 is returned. Another LLMError is noted in the
    row and the run continues. Returns 0 when every question was processed.
    Example: run_baseline(gateway, ['Question ?'], Path('out.md')) -> 0
    """
    rows: list[tuple[str, LLMResult | None, str]] = []
    status = 0
    for question in questions:
        try:
            rows.append((question, gateway.generate_text(_baseline_request(question)), ""))
        except QuotaExhausted as exc:
            print(f"Baseline stopped: {exc}", file=sys.stderr)
            status = 1
            break
        except LLMError as exc:
            rows.append((question, None, str(exc)))
    _write_baseline(rows, out_path)
    return status


def _cmd_baseline(db_arg: Path | None, questions_path: Path, out_path: Path) -> int:
    """Run the baseline in real mode only; in fake mode explain and write nothing."""
    settings = get_settings()
    if settings.llm_mode != "real":
        print(
            "LLM_MODE is fake: the baseline needs the real model; "
            "set LLM_MODE=real and GROQ_API_KEY in .env",
            file=sys.stderr,
        )
        return 2
    try:
        questions = read_questions(questions_path)
        gateway = make_gateway(settings, db_path=db_arg)
    except (LLMConfigError, OSError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    status = run_baseline(gateway, questions, out_path)
    print(f"Baseline written to {out_path}")
    return status


def _export_cache_counts(conn: sqlite3.Connection, out_path: Path) -> tuple[int, int]:
    """Write non-fake llm_cache rows as sorted JSON lines; return (exported, skipped_fake)."""
    all_rows = llm_cache_all(conn)
    rows = [row for row in all_rows if row["model"] != FAKE_MODEL_NAME]
    skipped_fake = len(all_rows) - len(rows)
    lines = [json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_bytes("".join(line + "\n" for line in lines).encode("utf-8"))
    return len(rows), skipped_fake


# @feature X1  export_cache - write every shareable cache row as sorted JSON lines
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def export_cache(conn: sqlite3.Connection, out_path: Path) -> int:
    """Write non-fake llm_cache rows as one JSON object per line, sorted by cache_key, LF endings.

    Rows whose model equals FAKE_MODEL_NAME are skipped. Two exports are byte-identical.
    Inputs: connection and output path (parent folders are created). Outputs: row count.
    Example: export_cache(conn, Path('data/llm_cache/llm_cache.jsonl')) -> 3
    """
    exported, _ = _export_cache_counts(conn, out_path)
    return exported


def _check_cache_line(number: int, line: str) -> dict[str, Any]:
    """Validate one export line; raise ValueError('line N: reason') when it is bad."""
    try:
        row = json.loads(line)
    except ValueError:
        raise ValueError(f"line {number}: not valid JSON") from None
    if not isinstance(row, dict):
        raise ValueError(f"line {number}: not a JSON object")
    missing = [key for key in _CACHE_KEYS if key not in row]
    if missing:
        raise ValueError(f"line {number}: missing key(s) {', '.join(missing)}")
    if not isinstance(row["cache_key"], str) or not _HEX64_RE.fullmatch(row["cache_key"]):
        raise ValueError(f"line {number}: cache_key must be 64 lowercase hex characters")
    for key in ("response", "model", "prompt_hash"):
        if not isinstance(row[key], str):
            raise ValueError(f"line {number}: {key} must be a string")
    for key in ("tokens_in", "tokens_out"):
        if row[key] is not None and (isinstance(row[key], bool) or not isinstance(row[key], int)):
            raise ValueError(f"line {number}: {key} must be an integer or null")
    return {key: row[key] for key in _CACHE_KEYS}


def _import_cache_counts(conn: sqlite3.Connection, in_path: Path) -> tuple[int, int, int]:
    """Validate lines, then insert non-fake rows; return (inserted, skipped, skipped_fake)."""
    text = Path(in_path).read_text(encoding="utf-8")
    rows = [
        _check_cache_line(number, line)
        for number, line in enumerate(text.splitlines(), start=1)
        if line.strip()
    ]
    inserted, skipped, skipped_fake = 0, 0, 0
    try:
        for row in rows:
            if row["model"] == FAKE_MODEL_NAME:
                skipped_fake += 1
            elif llm_cache_insert_if_absent(conn, **row):
                inserted += 1
            else:
                skipped += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return inserted, skipped, skipped_fake


# @feature X1  import_cache - load shared cache rows without overwriting
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def import_cache(conn: sqlite3.Connection, in_path: Path) -> tuple[int, int]:
    """Validate EVERY line first, then insert missing non-fake rows in one transaction.

    Lines whose model equals FAKE_MODEL_NAME are skipped.
    Inputs: connection and a JSON-lines file written by export_cache.
    Outputs: (inserted, skipped). Raises ValueError naming the first bad line, in which
        case nothing is imported. Existing keys are never overwritten.
    Example: import_cache(conn, Path('data/llm_cache/llm_cache.jsonl')) -> (3, 0)
    """
    inserted, skipped, _ = _import_cache_counts(conn, in_path)
    return inserted, skipped


def _cmd_cache(command: str, db_arg: Path | None, path: Path) -> int:
    """Run cache-export or cache-import on the configured database."""
    if command == "cache-import" and not Path(path).is_file():
        print(f"Cache file not found: {path}", file=sys.stderr)
        return 2
    db_file = Path(db_arg) if db_arg is not None else resolve_db_path(get_settings())
    conn = connect(db_file)
    try:
        if command == "cache-export":
            exported, skipped_fake = _export_cache_counts(conn, path)
            print(f"Exported {exported} cache rows to {path}")
            if skipped_fake > 0:
                print(f"skipped {skipped_fake} fake rows")
            return 0
        inserted, skipped, skipped_fake = _import_cache_counts(conn, path)
        print(
            f"Imported cache rows: inserted={inserted} skipped={skipped} "
            f"skipped_fake={skipped_fake}"
        )
        return 0
    except FileNotFoundError:
        print(f"Cache file not found: {path}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"Cache import refused, nothing imported: {exc}", file=sys.stderr)
        return 2
    except sqlite3.OperationalError as exc:
        print(f"Cannot use llm_cache ({exc}): run python tools/run.py db-init", file=sys.stderr)
        return 2
    finally:
        conn.close()


# @feature X1  main - CLI entrypoint (ping, stats, ask, baseline, cache-export, cache-import)
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for the gateway sub-commands.

    Inputs: argv list (defaults to sys.argv[1:]).
    Outputs: process exit code (0 on success, 1 on a model failure, 2 on refusal or
        missing setup).
    Example: main(['stats'])
    """
    args = _cli_parser().parse_args(argv if argv is not None else sys.argv[1:])
    if args.command == "stats":
        return _cmd_stats(args.db)
    if args.command == "ask":
        return _cmd_ask(args.db, args.question)
    if args.command == "baseline":
        return _cmd_baseline(args.db, args.questions, args.out)
    if args.command == "cache-export":
        return _cmd_cache("cache-export", args.db, args.out)
    if args.command == "cache-import":
        return _cmd_cache("cache-import", args.db, args.infile)
    return _cmd_ping(args.db)


if __name__ == "__main__":
    sys.exit(main())
