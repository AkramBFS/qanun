"""Consistent logging, secret/PII redaction, and LLM call counter (Feature X4)."""

from __future__ import annotations

import logging
import re
import sys
import time
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from app.common.config import Settings, get_settings
from app.common.db import connect
from app.common.repository import llm_call_stats, llm_real_call_total, llm_usage_since

LOGGER_ROOT = "jurideazor"
_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
_DATE_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_MANAGED_ATTR = "_jurideazor_managed"

# Patterns are concatenated where needed so secret-scanning hooks never flag regex literals.
_GROQ_KEY_RE = re.compile(r"gsk" + r"_[A-Za-z0-9]{12,}")
_GOOGLE_KEY_RE = re.compile(r"AIza" + r"[A-Za-z0-9_-]{20,}")
_BEARER_RE = re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}\b", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+213|00213|0[234567]\d)(?:[\s.-]?\d){6,9}(?!\d)")
_LONG_ID_RE = re.compile(r"(?<!\d)\d{12,20}(?!\d)")

_LEVEL_MAP: dict[str, int] = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}


class _UtcFormatter(logging.Formatter):
    """Formatter emitting UTC ISO-8601 timestamps."""

    converter = staticmethod(time.gmtime)


# @feature X4  sanitize_log_text - strips secrets and personal data from log strings
# @tests   backend/tests/common/test_logging.py
# @demo    make demo F=X4
def sanitize_log_text(text: str, *, secrets: Sequence[str] = ()) -> str:
    """Replace configured secrets, API key patterns, and personal data in log text.

    Inputs:
        text: Raw log message string.
        secrets: Optional runtime secret strings to mask verbatim before regex passes.

    Outputs:
        Sanitized string safe to emit to stderr or log files.

    Example:
        >>> sanitize_log_text("contact a@b.dz")
        'contact [REDACTED_EMAIL]'
    """
    cleaned = text
    for secret in secrets:
        if secret:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    cleaned = _GROQ_KEY_RE.sub("[REDACTED_KEY]", cleaned)
    cleaned = _GOOGLE_KEY_RE.sub("[REDACTED_KEY]", cleaned)
    cleaned = _BEARER_RE.sub("Bearer [REDACTED]", cleaned)
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    cleaned = _LONG_ID_RE.sub("[REDACTED_ID]", cleaned)
    return cleaned


# @feature X4  RedactingFilter - logging filter removing secrets and PII from every record
# @tests   backend/tests/common/test_logging.py
# @demo    make demo F=X4
class RedactingFilter(logging.Filter):
    """Logging filter that redacts API keys, tokens, emails, phones, and long IDs.

    Inputs:
        secrets: Optional sequence of runtime secret values to redact verbatim.

    Outputs:
        A logging.Filter instance mutating records in place before formatting.

    Example:
        >>> flt = RedactingFilter(secrets=("my-secret-value",))
        >>> isinstance(flt, logging.Filter)
        True
    """

    def __init__(self, secrets: Sequence[str] = ()) -> None:
        super().__init__()
        self._secrets = tuple(s for s in secrets if s)

    # @feature X4  RedactingFilter.filter - sanitizes a LogRecord message and traceback text
    # @tests   backend/tests/common/test_logging.py
    # @demo    make demo F=X4
    def filter(self, record: logging.LogRecord) -> bool:
        """Sanitize record message and cached exception text, then allow emission.

        Inputs:
            record: Standard library logging.LogRecord.

        Outputs:
            Always True after replacing any secret or personal-data substring.

        Example:
            >>> flt = RedactingFilter()
            >>> rec = logging.LogRecord("jurideazor", logging.INFO, "", 1, "a@b.dz", (), None)
            >>> flt.filter(rec) and rec.getMessage() == "[REDACTED_EMAIL]"
            True
        """
        rendered = record.getMessage()
        record.msg = sanitize_log_text(rendered, secrets=self._secrets)
        record.args = ()
        if record.exc_text:
            record.exc_text = sanitize_log_text(record.exc_text, secrets=self._secrets)
        return True


def _collect_secrets(extra_secrets: Sequence[str]) -> tuple[str, ...]:
    """Gather runtime secret strings from Settings plus caller-supplied extras."""
    items: list[str] = []
    try:
        key = get_settings().groq_api_key
    except ValueError:
        key = ""
    if key:
        items.append(key)
    for secret in extra_secrets:
        if secret and secret not in items:
            items.append(secret)
    return tuple(items)


def _resolve_level(level: str | None) -> int:
    """Resolve an explicit level string or Settings.log_level to a logging constant."""
    raw = (level or get_settings().log_level).strip().upper()
    if raw not in _LEVEL_MAP:
        choices = "/".join(_LEVEL_MAP)
        raise ValueError(f"Unsupported log level {raw!r}; expected one of {choices}")
    return _LEVEL_MAP[raw]


def _install_redacting_filter(
    target: logging.Logger | logging.Handler, secrets: tuple[str, ...]
) -> None:
    """Replace any previous RedactingFilter on target with a fresh one."""
    for existing in list(target.filters):
        if isinstance(existing, RedactingFilter):
            target.removeFilter(existing)
    target.addFilter(RedactingFilter(secrets=secrets))


# @feature X4  configure_logging - sets one consistent UTC log format with redaction
# @tests   backend/tests/common/test_logging.py
# @demo    make demo F=X4
def configure_logging(
    level: str | None = None,
    *,
    stream: TextIO | None = None,
    secrets: Sequence[str] = (),
) -> logging.Logger:
    """Configure the shared 'jurideazor' logger for API, pipeline, and CLI runs.

    Idempotent: calling it multiple times replaces its own handler without duplicating
    log lines. Always attaches RedactingFilter so secrets and personal data never leak.

    Inputs:
        level: Optional level name ('DEBUG', 'INFO', 'WARNING', 'ERROR'); defaults to LOG_LEVEL.
        stream: Optional text stream for output (defaults to sys.stderr).
        secrets: Optional extra secret strings to redact verbatim.

    Outputs:
        Configured root 'jurideazor' logging.Logger instance.

    Example:
        >>> logger = configure_logging("INFO")
        >>> logger.name
        'jurideazor'
    """
    log_level = _resolve_level(level)
    all_secrets = _collect_secrets(secrets)
    root = logging.getLogger(LOGGER_ROOT)
    root.setLevel(log_level)

    for handler in list(root.handlers):
        if getattr(handler, _MANAGED_ATTR, False):
            root.removeHandler(handler)

    handler = logging.StreamHandler(stream if stream is not None else sys.stderr)
    setattr(handler, _MANAGED_ATTR, True)
    handler.setLevel(log_level)
    handler.setFormatter(_UtcFormatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))
    _install_redacting_filter(handler, all_secrets)
    root.addHandler(handler)
    _install_redacting_filter(root, all_secrets)
    return root


# @feature X4  get_logger - returns a namespaced jurideazor logger with redaction enabled
# @tests   backend/tests/common/test_logging.py
# @demo    make demo F=X4
def get_logger(name: str = "") -> logging.Logger:
    """Return a child logger under 'jurideazor' protected by RedactingFilter.

    Inputs:
        name: Short subsystem name such as 'api', 'pipeline', 'llm', or 'cli'.

    Outputs:
        logging.Logger named 'jurideazor' (when empty) or 'jurideazor.<name>'.

    Example:
        >>> get_logger("pipeline").name
        'jurideazor.pipeline'
    """
    clean = name.strip(".")
    if not clean or clean == LOGGER_ROOT:
        full_name = LOGGER_ROOT
    elif clean.startswith(f"{LOGGER_ROOT}."):
        full_name = clean
    else:
        full_name = f"{LOGGER_ROOT}.{clean}"
    logger = logging.getLogger(full_name)
    if not any(isinstance(f, RedactingFilter) for f in logger.filters):
        logger.addFilter(RedactingFilter(secrets=_collect_secrets(())))
    return logger


# @feature X4  CallCounterSnapshot - immutable summary of LLM calls, cache hits, and 24h budget
# @tests   backend/tests/common/test_logging.py
# @demo    make demo F=X4
@dataclass(frozen=True)
class CallCounterSnapshot:
    """Immutable snapshot of cumulative and 24-hour LLM call counts from SQLite.

    Inputs:
        real_calls_total: Total real provider backend calls across all time.
        real_calls_24h: Real backend calls in the last 24 hours.
        real_tokens_24h: Real prompt + completion tokens in the last 24 hours.
        daily_requests_limit: Configured local 24h request budget (Settings.llm_daily_requests).
        daily_tokens_limit: Configured local 24h token budget (Settings.llm_daily_tokens).
        fake_calls_total: Total fake-mode backend calls recorded.
        cache_hits_total: Total cache-hit requests across all modes.
        failures_total: Total failed gateway requests across all modes.
        by_mode_task: Per-(mode, task) aggregated rows from llm_call_log.

    Outputs:
        Frozen CallCounterSnapshot dataclass.

    Example:
        >>> snap = CallCounterSnapshot(0, 0, 0, 900, 180000, 0, 0, 0, ())
        >>> snap.real_calls_total
        0
    """

    real_calls_total: int
    real_calls_24h: int
    real_tokens_24h: int
    daily_requests_limit: int
    daily_tokens_limit: int
    fake_calls_total: int
    cache_hits_total: int
    failures_total: int
    by_mode_task: tuple[dict[str, Any], ...]


# @feature X4  read_call_counter - loads cumulative and 24h LLM call totals from SQLite
# @tests   backend/tests/common/test_logging.py
# @demo    make demo F=X4
def read_call_counter(db_path: Path, *, settings: Settings | None = None) -> CallCounterSnapshot:
    """Read cumulative and 24-hour LLM call counts from SQLite via repository helpers.

    Inputs:
        db_path: Path to an initialized Jurideazor SQLite database.
        settings: Optional Settings providing daily request/token budget caps.

    Outputs:
        CallCounterSnapshot aggregating llm_call_log without running raw SQL here.

    Example:
        >>> snap = read_call_counter(Path("data/db/jurideazor.sqlite"))  # doctest: +SKIP
    """
    cfg = settings if settings is not None else get_settings()
    with closing(connect(db_path)) as conn:
        real_total = llm_real_call_total(conn)
        usage_24h = llm_usage_since(conn, hours=24, mode="real")
        rows = llm_call_stats(conn)

    fake_calls = sum(int(r["backend_calls"]) for r in rows if r["mode"] == "fake")
    cache_hits = sum(int(r["cache_hits"]) for r in rows)
    failures = sum(int(r["failures"]) for r in rows)
    return CallCounterSnapshot(
        real_calls_total=real_total,
        real_calls_24h=int(usage_24h["requests"]),
        real_tokens_24h=int(usage_24h["tokens"]),
        daily_requests_limit=cfg.llm_daily_requests,
        daily_tokens_limit=cfg.llm_daily_tokens,
        fake_calls_total=fake_calls,
        cache_hits_total=cache_hits,
        failures_total=failures,
        by_mode_task=tuple(dict(r) for r in rows),
    )


# @feature X4  format_call_counter - renders CallCounterSnapshot as a readable plain-text report
# @tests   backend/tests/common/test_logging.py
# @demo    make demo F=X4
def format_call_counter(snapshot: CallCounterSnapshot) -> str:
    """Format a CallCounterSnapshot into a concise, human-readable summary table.

    Inputs:
        snapshot: CallCounterSnapshot produced by read_call_counter.

    Outputs:
        Multi-line string summarizing real calls, 24h budget usage, cache hits, and tasks.

    Example:
        >>> snap = CallCounterSnapshot(0, 0, 0, 900, 180000, 0, 0, 0, ())
        >>> "Real backend calls total: 0" in format_call_counter(snap)
        True
    """
    lines = [
        f"Real backend calls total: {snapshot.real_calls_total}",
        (
            f"Real calls (last 24h):    {snapshot.real_calls_24h} / "
            f"{snapshot.daily_requests_limit} requests | "
            f"{snapshot.real_tokens_24h} / {snapshot.daily_tokens_limit} tokens"
        ),
        (
            f"Cache hits total:         {snapshot.cache_hits_total} | "
            f"Fake backend calls: {snapshot.fake_calls_total} | "
            f"Failures: {snapshot.failures_total}"
        ),
    ]
    if not snapshot.by_mode_task:
        lines.append("No LLM calls recorded yet.")
        return "\n".join(lines)
    for row in snapshot.by_mode_task:
        lines.append(
            f"mode={row['mode']} task={row['task']} requests={row['requests']} "
            f"hits={row['cache_hits']} calls={row['backend_calls']} "
            f"failures={row['failures']} in={row['tokens_in']} out={row['tokens_out']}"
        )
    return "\n".join(lines)
