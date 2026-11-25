"""JORADP issue references, source registry, polite downloader and registration (F1.1, F1.2)."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import random
import re
import sqlite3
import string
import sys
import threading
import time
import urllib.parse
import urllib.robotparser
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

import pymupdf
from pydantic import BaseModel, ConfigDict

from app.common.config import Settings, get_settings, resolve_db_path
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import (
    find_source_document_by_sha,
    get_or_create_source,
    insert_source_document,
)
from app.common.temporal import parse_iso_date
from app.f1_collect.pdf_text import PageText, extract_pages, text_layer_stats

Edition = Literal["ar", "fr"]

_ISSUE_FILENAME_RE = re.compile(r"^([AF])(\d{4})(\d{3})\.pdf$")
_SPEC_ITEM_RE = re.compile(r"^(\d{4}):(\d+)(?:-(\d+))?$")
_ALLOWED_PLACEHOLDERS = frozenset({"year", "number", "number3", "filename"})
_MAX_ISSUES_PER_SPEC = 200
_MIN_YEAR = 1962
_MAX_YEAR = 2100
_AUTOMATION_MSG = (
    "the team has not confirmed that automatic download is allowed: "
    "read the terms and robots.txt, then set automatic_download_ok to true"
)


# @feature F1.1  IssueRef - canonical identifier for one JORADP issue edition
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
@dataclass(frozen=True)
class IssueRef:
    """Reference to one Journal officiel (JORADP) issue edition.

    Inputs:
        edition: Language edition ('ar' or 'fr').
        year: Gazette publication year (1962..2100).
        number: Gazette issue number (1..999).

    Outputs:
        Immutable IssueRef instance.

    Example:
        >>> IssueRef("ar", 1990, 17)
        IssueRef(edition='ar', year=1990, number=17)
    """

    edition: Edition
    year: int
    number: int


# @feature F1.1  issue_filename - formats canonical JORADP PDF file name
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def issue_filename(ref: IssueRef) -> str:
    """Format an IssueRef into its canonical JORADP PDF filename.

    Inputs:
        ref: Validated IssueRef with year in 1962..2100 and number in 1..999.

    Outputs:
        Canonical file name like 'A1990017.pdf' or 'F2026078.pdf'.

    Example:
        >>> issue_filename(IssueRef("ar", 1990, 17))
        'A1990017.pdf'
    """
    if ref.edition not in ("ar", "fr"):
        raise ValueError(f"Unsupported edition: {ref.edition!r}")
    if not (_MIN_YEAR <= ref.year <= _MAX_YEAR):
        raise ValueError(f"Year out of range ({_MIN_YEAR}..{_MAX_YEAR}): {ref.year}")
    if not (1 <= ref.number <= 999):
        raise ValueError(f"Issue number out of range (1..999): {ref.number}")
    prefix = "A" if ref.edition == "ar" else "F"
    return f"{prefix}{ref.year:04d}{ref.number:03d}.pdf"


# @feature F1.1  parse_issue_filename - parses canonical JORADP file name into IssueRef
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def parse_issue_filename(name: str) -> IssueRef | None:
    """Parse a JORADP PDF file name such as 'A1990017.pdf' into an IssueRef.

    Inputs:
        name: File name string (case-sensitive).

    Outputs:
        IssueRef if valid and number != 000, else None.

    Example:
        >>> parse_issue_filename("F1990017.pdf")
        IssueRef(edition='fr', year=1990, number=17)
    """
    match = _ISSUE_FILENAME_RE.fullmatch(name)
    if match is None:
        return None
    prefix, year_str, num_str = match.groups()
    year = int(year_str)
    number = int(num_str)
    if number == 0 or not (_MIN_YEAR <= year <= _MAX_YEAR):
        return None
    edition: Edition = "ar" if prefix == "A" else "fr"
    return IssueRef(edition=edition, year=year, number=number)


def _parse_spec_item(raw_item: str) -> tuple[int, int, int]:
    """Parse one 'year:num' or 'year:first-last' item after stripping whitespace."""
    cleaned = re.sub(r"\s+", "", raw_item)
    match = _SPEC_ITEM_RE.fullmatch(cleaned)
    if match is None:
        raise ValueError(f"Malformed issue spec item: {raw_item!r}")
    year = int(match.group(1))
    first = int(match.group(2))
    last = int(match.group(3)) if match.group(3) is not None else first
    if not (_MIN_YEAR <= year <= _MAX_YEAR):
        raise ValueError(f"Year out of range in issue spec item {raw_item!r}")
    if not (1 <= first <= 999) or not (1 <= last <= 999):
        raise ValueError(f"Issue number out of range in issue spec item {raw_item!r}")
    if last < first:
        raise ValueError(f"Range end precedes start in issue spec item {raw_item!r}")
    return year, first, last


def _validate_editions(editions: Sequence[Edition]) -> list[Edition]:
    """Validate and deduplicate requested editions while preserving order."""
    if not editions:
        raise ValueError("editions must not be empty")
    seen: list[Edition] = []
    for ed in editions:
        if ed not in ("ar", "fr"):
            raise ValueError(f"Unsupported edition: {ed!r}")
        if ed not in seen:
            seen.append(ed)
    return seen


# @feature F1.1  parse_issue_spec - parses CLI issue spec into ordered IssueRef list
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def parse_issue_spec(text: str, editions: Sequence[Edition]) -> list[IssueRef]:
    """Parse an issue specification like '1990:17,1994:20-22' into sorted IssueRefs.

    Inputs:
        text: Comma-separated year:number or year:first-last items.
        editions: Ordered sequence of editions ('ar', 'fr').

    Outputs:
        Deduplicated list of IssueRef ordered by year, number, then edition order.

    Example:
        >>> parse_issue_spec("1990:17", ["ar", "fr"])[0]
        IssueRef(edition='ar', year=1990, number=17)
    """
    ordered_editions = _validate_editions(editions)
    if not text.strip():
        raise ValueError("Issue spec must not be empty")
    pairs: set[tuple[int, int]] = set()
    for raw_item in text.split(","):
        year, first, last = _parse_spec_item(raw_item)
        if last - first + 1 > _MAX_ISSUES_PER_SPEC:
            raise ValueError(f"Issue spec exceeds {_MAX_ISSUES_PER_SPEC} issues at {raw_item!r}")
        for num in range(first, last + 1):
            pairs.add((year, num))
        if len(pairs) * len(ordered_editions) > _MAX_ISSUES_PER_SPEC:
            raise ValueError(f"Issue spec exceeds {_MAX_ISSUES_PER_SPEC} total issues")
    return [
        IssueRef(edition=ed, year=y, number=n) for y, n in sorted(pairs) for ed in ordered_editions
    ]


# @feature F1.1  SourceConfig - JSON configuration for a JORADP download source
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
class SourceConfig(BaseModel):
    """Configuration describing JORADP source URLs, terms check, and download gate.

    Inputs:
        name: Source identifier string.
        base_url: Base HTTPS URL of the source.
        url_template_ar: URL template for Arabic PDFs.
        url_template_fr: URL template for French PDFs.
        licence: Source licence summary.
        terms_url: HTTPS URL of source terms/conditions.
        terms_checked_on: ISO date YYYY-MM-DD when terms were reviewed, or None.
        terms_summary: Short note summarizing terms review.
        automatic_download_ok: Explicit gate set true only after verifying terms/robots.
        notes: Optional descriptive notes.

    Outputs:
        Validated SourceConfig instance.

    Example:
        >>> cfg = SourceConfig(
        ...     name="X", base_url="https://example.invalid",
        ...     url_template_ar="https://example.invalid/{filename}",
        ...     url_template_fr="https://example.invalid/{filename}",
        ...     licence="public", terms_url="https://example.invalid/terms",
        ...     terms_checked_on="2026-01-01", terms_summary="ok",
        ... )
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    base_url: str
    url_template_ar: str
    url_template_fr: str
    licence: str
    terms_url: str
    terms_checked_on: str | None
    terms_summary: str
    automatic_download_ok: bool = False
    notes: str = ""


# @feature F1.1  load_source_config - loads and validates a JORADP source JSON file
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def load_source_config(path: Path) -> SourceConfig:
    """Load a SourceConfig from a UTF-8 JSON file.

    Inputs:
        path: Path to the JSON configuration file.

    Outputs:
        Validated SourceConfig instance.

    Example:
        >>> cfg = load_source_config(Path("data/manifests/joradp.sources.example.json"))
    """
    return SourceConfig.model_validate_json(path.read_text(encoding="utf-8"))


def _extract_placeholders(template: str) -> set[str]:
    """Extract and validate format placeholder names from a URL template."""
    fields: set[str] = set()
    for _literal, field_name, format_spec, conversion in string.Formatter().parse(template):
        if field_name is None:
            continue
        if format_spec or conversion or field_name not in _ALLOWED_PLACEHOLDERS:
            raise ValueError(f"Unsupported placeholder {{{field_name}}} in template {template!r}")
        fields.add(field_name)
    return fields


# @feature F1.1  build_url - builds download URL for an IssueRef from SourceConfig
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def build_url(cfg: SourceConfig, ref: IssueRef) -> str:
    """Render the download URL for an issue reference using the edition template.

    Inputs:
        cfg: SourceConfig holding url_template_ar and url_template_fr.
        ref: Target IssueRef.

    Outputs:
        Formatted URL string. Raises ValueError for unsupported placeholders.

    Example:
        >>> build_url(cfg, IssueRef("ar", 1990, 17))
        'https://example.invalid/1990/A1990017.pdf'
    """
    filename = issue_filename(ref)
    template = cfg.url_template_ar if ref.edition == "ar" else cfg.url_template_fr
    _extract_placeholders(template)
    return template.format(
        year=ref.year,
        number=ref.number,
        number3=f"{ref.number:03d}",
        filename=filename,
    )


def _check_template_problems(name: str, tmpl: str, base_host: str) -> list[str]:
    """Check host match and required placeholders for one edition URL template."""
    problems: list[str] = []
    tmpl_host = urllib.parse.urlsplit(tmpl).netloc.lower()
    if base_host and tmpl_host != base_host:
        problems.append(f"{name} host {tmpl_host!r} differs from base_url host {base_host!r}")
    try:
        fields = _extract_placeholders(tmpl)
    except ValueError as exc:
        problems.append(str(exc))
        return problems
    if "filename" not in fields and "number3" not in fields and "number" not in fields:
        problems.append(f"{name} must include {{filename}} or {{number3}}/{{number}}")
    return problems


def _check_terms_date(terms_checked_on: str | None) -> list[str]:
    """Validate that terms_checked_on is present and a strict YYYY-MM-DD date."""
    if not terms_checked_on:
        return ["terms_checked_on is missing"]
    try:
        parse_iso_date(terms_checked_on)
    except ValueError:
        return [f"terms_checked_on is not a valid ISO date: {terms_checked_on!r}"]
    return []


# @feature F1.1  config_problems - validates whether a SourceConfig is ready to download
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def config_problems(cfg: SourceConfig) -> list[str]:
    """Return all configuration problems blocking real JORADP downloads.

    Inputs:
        cfg: SourceConfig to validate.

    Outputs:
        List of human-readable problem strings; empty means ready for download.

    Example:
        >>> problems = config_problems(cfg)
    """
    problems: list[str] = []
    fill_fields = (
        ("base_url", cfg.base_url),
        ("url_template_ar", cfg.url_template_ar),
        ("url_template_fr", cfg.url_template_fr),
        ("terms_url", cfg.terms_url),
        ("terms_summary", cfg.terms_summary),
        ("licence", cfg.licence),
    )
    for field_name, val in fill_fields:
        if "fill" in val.lower():
            problems.append(f"{field_name} still contains FILL placeholder")
    for field_name, url in fill_fields[:4]:
        if not url.startswith("https://"):
            problems.append(f"{field_name} must start with 'https://'")
    base_host = urllib.parse.urlsplit(cfg.base_url).netloc.lower()
    problems.extend(_check_template_problems("url_template_ar", cfg.url_template_ar, base_host))
    problems.extend(_check_template_problems("url_template_fr", cfg.url_template_fr, base_host))
    problems.extend(_check_terms_date(cfg.terms_checked_on))
    if not cfg.automatic_download_ok:
        problems.append(_AUTOMATION_MSG)
    return problems


# @feature F1.2  MinIntervalLimiter - thread-safe minimum-interval rate limiter
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
class MinIntervalLimiter:
    """Thread-safe limiter enforcing a minimum interval between consecutive operations.

    Inputs:
        min_interval_s: Minimum seconds between two calls (>= 0).
        clock: Injectable monotonic time callable.
        sleep: Injectable sleep callable.

    Outputs:
        MinIntervalLimiter instance.

    Example:
        >>> lim = MinIntervalLimiter(0.0)
        >>> lim.wait()
        0.0
    """

    def __init__(
        self,
        min_interval_s: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if min_interval_s < 0:
            raise ValueError(f"min_interval_s must be >= 0, got {min_interval_s}")
        self._min_interval_s = min_interval_s
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._last: float | None = None

    # @feature F1.2  MinIntervalLimiter.wait - sleeps until minimum interval elapsed
    # @tests   backend/tests/f1_collect/test_joradp.py
    # @demo    make demo F=F1.2
    def wait(self) -> float:
        """Wait until at least min_interval_s elapsed since the previous call.

        Outputs:
            Number of seconds slept (0.0 on first call or when interval already passed).

        Example:
            >>> MinIntervalLimiter(5.0, clock=lambda: 0.0, sleep=lambda s: None).wait()
            0.0
        """
        with self._lock:
            waited = 0.0
            now = self._clock()
            if self._last is not None:
                remaining = (self._last + self._min_interval_s) - now
                if remaining > 0:
                    self._sleep(remaining)
                    waited = remaining
            self._last = self._clock()
            return waited


# @feature F1.2  CollectError - error raised when collection setup or inputs fail
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
class CollectError(Exception):
    """Error raised for configuration, dependency, or PDF registration failures.

    Inputs:
        message: Descriptive error text.

    Outputs:
        CollectError instance.

    Example:
        >>> raise CollectError("invalid config")
    """


# @feature F1.2  HttpResponseLike - structural protocol for streamed HTTP responses
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
class HttpResponseLike(Protocol):
    """Minimal HTTP response interface used by RobotsChecker and download_issue.

    Inputs:
        Response attributes status_code, headers, url and streaming/close methods.

    Outputs:
        Protocol satisfied by requests.Response and test fakes.

    Example:
        >>> isinstance(resp, object)
        True
    """

    status_code: int
    headers: Mapping[str, str]
    url: str

    # @feature F1.2  HttpResponseLike.iter_content - yields response body chunks
    # @tests   backend/tests/f1_collect/test_joradp.py
    # @demo    make demo F=F1.2
    def iter_content(self, chunk_size: int) -> Iterator[bytes]:
        """Yield response body bytes in chunks."""
        ...

    # @feature F1.2  HttpResponseLike.close - releases underlying response resources
    # @tests   backend/tests/f1_collect/test_joradp.py
    # @demo    make demo F=F1.2
    def close(self) -> None:
        """Close the HTTP response stream."""
        ...


# @feature F1.2  HttpClient - structural protocol for HTTP GET clients
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
class HttpClient(Protocol):
    """Minimal HTTP GET client protocol for dependency injection and offline testing.

    Inputs:
        URL, headers mapping, timeout in seconds, and stream flag.

    Outputs:
        HttpResponseLike object.

    Example:
        >>> # Implemented by RequestsClient and test fakes
        >>> True
        True
    """

    # @feature F1.2  HttpClient.get - performs HTTP GET request
    # @tests   backend/tests/f1_collect/test_joradp.py
    # @demo    make demo F=F1.2
    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        timeout: float,
        stream: bool = True,
    ) -> HttpResponseLike:
        """Execute an HTTP GET request and return an HttpResponseLike."""
        ...


# @feature F1.2  RequestsClient - HttpClient backed by lazily imported requests.Session
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
class RequestsClient:
    """HTTP client implementation wrapping a lazily imported requests.Session.

    Inputs:
        None.

    Outputs:
        RequestsClient instance. Raises CollectError if requests is unavailable.

    Example:
        >>> client = RequestsClient()
    """

    def __init__(self) -> None:
        try:
            requests_mod: Any = importlib.import_module("requests")
        except ImportError as exc:
            raise CollectError(
                "requests is not installed; run: python -m pip install -r backend/requirements.txt"
            ) from exc
        self._session = requests_mod.Session()

    # @feature F1.2  RequestsClient.get - executes HTTP GET allowing redirects
    # @tests   backend/tests/f1_collect/test_joradp.py
    # @demo    make demo F=F1.2
    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        timeout: float,
        stream: bool = True,
    ) -> HttpResponseLike:
        """Perform an HTTP GET via requests.Session with redirects enabled.

        Inputs:
            url: Target URL.
            headers: HTTP request headers.
            timeout: Request timeout in seconds.
            stream: Whether to stream response body.

        Outputs:
            requests.Response conforming to HttpResponseLike.

        Example:
            >>> # client.get("https://example.invalid", headers={}, timeout=10.0)
            >>> True
            True
        """
        return self._session.get(
            url,
            headers=dict(headers),
            timeout=timeout,
            stream=stream,
            allow_redirects=True,
        )


def _read_response_text(resp: HttpResponseLike, max_bytes: int = 1_048_576) -> str:
    """Read up to max_bytes from a response and decode as UTF-8."""
    chunks: list[bytes] = []
    total = 0
    for chunk in resp.iter_content(65536):
        if not chunk:
            continue
        chunks.append(chunk)
        total += len(chunk)
        if total >= max_bytes:
            break
    return b"".join(chunks).decode("utf-8", errors="replace")


# @feature F1.2  RobotsChecker - per-origin cached robots.txt checker
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
class RobotsChecker:
    """Fetches, caches per origin, and evaluates robots.txt permissions.

    Inputs:
        client: HttpClient used to fetch /robots.txt.
        user_agent: User-Agent string tested against robots rules.
        timeout_s: Timeout in seconds for fetching robots.txt.

    Outputs:
        RobotsChecker instance.

    Example:
        >>> # checker = RobotsChecker(client, "JurideazorStudentProject/0.1")
        >>> True
        True
    """

    def __init__(self, client: HttpClient, user_agent: str, timeout_s: float = 30.0) -> None:
        self._client = client
        self._user_agent = user_agent
        self._timeout_s = timeout_s
        self._cache: dict[str, tuple[bool, urllib.robotparser.RobotFileParser | str]] = {}

    def _fetch_policy(self, origin: str) -> tuple[bool, urllib.robotparser.RobotFileParser | str]:
        """Fetch and parse robots.txt for one origin, never raising."""
        robots_url = f"{origin}/robots.txt"
        resp: HttpResponseLike | None = None
        try:
            resp = self._client.get(
                robots_url,
                headers={"User-Agent": self._user_agent},
                timeout=self._timeout_s,
                stream=True,
            )
            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                return (True, f"robots.txt absent (HTTP {resp.status_code}) at {robots_url}")
            if 200 <= resp.status_code < 300:
                text = _read_response_text(resp)
                parser = urllib.robotparser.RobotFileParser()
                parser.parse(text.splitlines())
                return (True, parser)
            return (False, f"robots.txt unavailable ({resp.status_code}): not downloading")
        except Exception as exc:
            return (False, f"robots.txt unavailable ({exc}): not downloading")
        finally:
            if resp is not None:
                resp.close()

    # @feature F1.2  RobotsChecker.check - checks whether url may be fetched
    # @tests   backend/tests/f1_collect/test_joradp.py
    # @demo    make demo F=F1.2
    def check(self, url: str) -> tuple[bool, str]:
        """Check robots.txt allowance for url, fetching once per origin.

        Inputs:
            url: Target URL to evaluate.

        Outputs:
            Tuple (allowed, reason_message). Never raises.

        Example:
            >>> # allowed, reason = checker.check("https://example.invalid/jo/a.pdf")
            >>> True
            True
        """
        parsed = urllib.parse.urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        path = parsed.path or "/"
        if origin not in self._cache:
            self._cache[origin] = self._fetch_policy(origin)
        ok, entry = self._cache[origin]
        if isinstance(entry, str):
            return (ok, entry)
        if entry.can_fetch(self._user_agent, url):
            return (True, "robots.txt allows")
        return (False, f"robots.txt disallows {path}")


_PDF_MAGIC = b"%PDF-"
_MIN_PDF_BYTES = 1024
_CHUNK_BYTES = 65536
_CIRCUIT_BREAKER_LIMIT = 3
_STOPPED_MSG = "site seems down or refusing: stopped after 3 consecutive failures"


# @feature F1.2  DownloadResult - outcome metadata for one issue download attempt
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
@dataclass
class DownloadResult:
    """Result returned by download_issue describing outcome and file metadata.

    Inputs:
        status: One of downloaded, already_present, not_found, blocked_by_robots,
            not_pdf, or failed.
        ref: Target IssueRef.
        url: Download URL attempted.
        path: Local PDF path when available, else None.
        http_status: Final HTTP status code or None.
        size: File size in bytes (0 on failure).
        sha256: Lowercase hex SHA-256 digest when file exists, else None.
        attempts: Number of HTTP GET attempts performed.
        message: Human-readable status explanation.

    Outputs:
        DownloadResult instance.

    Example:
        >>> DownloadResult("not_found", IssueRef("ar", 1990, 1), "u", None, 404, 0, None, 1, "404")
        DownloadResult(...)
    """

    status: str
    ref: IssueRef
    url: str
    path: Path | None
    http_status: int | None
    size: int
    sha256: str | None
    attempts: int
    message: str


def _file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file in 64 KB chunks."""
    hasher = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(_CHUNK_BYTES)
                if not chunk:
                    break
                hasher.update(chunk)
    except OSError as exc:
        raise CollectError(f"Cannot read PDF {path}: {exc}") from exc
    return hasher.hexdigest()


def _is_valid_existing_pdf(path: Path) -> bool:
    """Return True if path exists, exceeds 1024 bytes, and begins with %PDF-."""
    if not path.is_file():
        return False
    try:
        if path.stat().st_size <= _MIN_PDF_BYTES:
            return False
        with path.open("rb") as handle:
            return handle.read(5) == _PDF_MAGIC
    except OSError:
        return False


def _header_value(headers: Mapping[str, str] | None, name: str) -> str | None:
    """Lookup an HTTP header value case-insensitively."""
    if not headers:
        return None
    target = name.lower()
    for key, val in headers.items():
        if key.lower() == target:
            return val
    return None


def _retry_delay(
    headers: Mapping[str, str] | None,
    status: int | None,
    failures: int,
    rand: Callable[[], float],
) -> float:
    """Compute bounded retry sleep duration, honouring numeric Retry-After on 429."""
    backoff = min(60.0, 3.0 * (2 ** (failures - 1))) * (0.5 + 0.5 * rand())
    if status == 429:
        raw_after = _header_value(headers, "Retry-After")
        if raw_after is not None:
            try:
                backoff = max(backoff, max(0.0, float(raw_after.strip())))
            except ValueError:
                pass
        return min(120.0, backoff)
    return backoff


def _stream_to_part(
    resp: HttpResponseLike, part_path: Path, max_bytes: int
) -> tuple[str, int, str | None, str]:
    """Stream response chunks into part_path, verifying %PDF- magic and byte bounds."""
    hasher = hashlib.sha256()
    total = 0
    head = bytearray()
    header_ok = False
    with part_path.open("wb") as out:
        for chunk in resp.iter_content(_CHUNK_BYTES):
            if not chunk:
                continue
            if not header_ok:
                head.extend(chunk[: 5 - len(head)])
                if len(head) >= 5:
                    if bytes(head) != _PDF_MAGIC:
                        return ("not_pdf", 0, None, "response does not start with %PDF-")
                    header_ok = True
            total += len(chunk)
            if total > max_bytes:
                return ("failed", 0, None, "file larger than limit")
            hasher.update(chunk)
            out.write(chunk)
    if not header_ok:
        return ("not_pdf", 0, None, "response does not start with %PDF-")
    if total <= _MIN_PDF_BYTES:
        return ("not_pdf", 0, None, f"PDF body too small ({total} bytes)")
    return ("downloaded", total, hasher.hexdigest(), "downloaded")


def _cleanup_part(part_path: Path) -> None:
    """Delete a temporary .part file if it exists."""
    try:
        part_path.unlink(missing_ok=True)
    except OSError:
        pass


def _handle_200(
    resp: HttpResponseLike,
    ref: IssueRef,
    url: str,
    target: Path,
    attempt: int,
    max_bytes: int,
) -> DownloadResult:
    """Validate host, stream PDF body to .part, and atomically rename on success."""
    req_host = urllib.parse.urlsplit(url).netloc.lower()
    final_host = urllib.parse.urlsplit(resp.url).netloc.lower() if resp.url else req_host
    if final_host != req_host:
        return DownloadResult(
            "failed", ref, url, None, 200, 0, None, attempt, "redirected to another host"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    part_path = target.with_suffix(".pdf.part")
    try:
        status, size, digest, msg = _stream_to_part(resp, part_path, max_bytes)
        if status != "downloaded":
            _cleanup_part(part_path)
            return DownloadResult(status, ref, url, None, 200, 0, None, attempt, msg)
        part_path.replace(target)
        return DownloadResult("downloaded", ref, url, target, 200, size, digest, attempt, msg)
    except Exception as exc:
        _cleanup_part(part_path)
        return DownloadResult("failed", ref, url, None, 200, 0, None, attempt, str(exc))


def _classify_non_200(
    resp: HttpResponseLike, ref: IssueRef, url: str, attempt: int
) -> tuple[DownloadResult | None, bool, str]:
    """Classify non-200 status into (terminal_result, retryable, message)."""
    code = resp.status_code
    if code in (404, 410):
        return (
            DownloadResult("not_found", ref, url, None, code, 0, None, attempt, f"HTTP {code}"),
            False,
            f"HTTP {code}",
        )
    if code in (401, 403):
        msg = "access refused: do not insist"
        return (DownloadResult("failed", ref, url, None, code, 0, None, attempt, msg), False, msg)
    if code == 429 or code == 408 or 500 <= code <= 599:
        return (None, True, f"HTTP {code}")
    msg = f"HTTP {code}"
    return (DownloadResult("failed", ref, url, None, code, 0, None, attempt, msg), False, msg)


def _run_one_attempt(
    ref: IssueRef,
    url: str,
    target: Path,
    client: HttpClient,
    headers: Mapping[str, str],
    timeout_s: float,
    attempt: int,
    max_bytes: int,
) -> tuple[DownloadResult | None, int | None, Mapping[str, str] | None, str]:
    """Execute one HTTP GET attempt and return (result_if_done, status, headers, message)."""
    resp: HttpResponseLike | None = None
    try:
        resp = client.get(url, headers=headers, timeout=timeout_s, stream=True)
        if resp.status_code == 200:
            return (_handle_200(resp, ref, url, target, attempt, max_bytes), 200, resp.headers, "")
        terminal, _retryable, msg = _classify_non_200(resp, ref, url, attempt)
        return (terminal, resp.status_code, resp.headers, msg)
    except Exception as exc:
        return (None, None, None, str(exc))
    finally:
        if resp is not None:
            resp.close()


def _retry_loop(
    ref: IssueRef,
    url: str,
    target: Path,
    *,
    client: HttpClient,
    limiter: MinIntervalLimiter,
    user_agent: str,
    timeout_s: float,
    max_retries: int,
    sleep: Callable[[float], None],
    rand: Callable[[], float],
    max_bytes: int,
) -> DownloadResult:
    """Execute bounded GET retry attempts for download_issue."""
    headers = {"User-Agent": user_agent, "Accept": "application/pdf,*/*;q=0.8"}
    last_code: int | None = None
    last_msg = "download failed"
    for attempt in range(1, max_retries + 2):
        limiter.wait()
        res, last_code, resp_headers, msg = _run_one_attempt(
            ref, url, target, client, headers, timeout_s, attempt, max_bytes
        )
        if res is not None:
            return res
        last_msg = msg
        if attempt <= max_retries:
            sleep(_retry_delay(resp_headers, last_code, attempt, rand))
    return DownloadResult("failed", ref, url, None, last_code, 0, None, max_retries + 1, last_msg)


def _precheck_download(
    ref: IssueRef, url: str, target: Path, robots: RobotsChecker
) -> tuple[DownloadResult | None, str | None]:
    """Return early DownloadResult if local/blocked/unavailable, else optional robots note."""
    if _is_valid_existing_pdf(target):
        size = target.stat().st_size
        digest = _file_sha256(target)
        res = DownloadResult(
            "already_present", ref, url, target, None, size, digest, 0, "already present"
        )
        return (res, None)
    allowed, reason = robots.check(url)
    if not allowed:
        status = (
            "robots_unavailable"
            if reason.startswith("robots.txt unavailable")
            else "blocked_by_robots"
        )
        return (DownloadResult(status, ref, url, None, None, 0, None, 0, reason), None)
    note = reason if reason.startswith("robots.txt absent") else None
    return (None, note)


# @feature F1.2  download_issue - downloads one JORADP PDF with robots, limiter, and retries
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def download_issue(
    ref: IssueRef,
    cfg: SourceConfig,
    *,
    client: HttpClient,
    robots: RobotsChecker,
    limiter: MinIntervalLimiter,
    out_dir: Path,
    user_agent: str,
    timeout_s: float,
    max_retries: int,
    sleep: Callable[[float], None] = time.sleep,
    rand: Callable[[], float] = random.random,
    max_bytes: int = 200_000_000,
) -> DownloadResult:
    """Politely download one JORADP PDF if absent, allowed by robots, and valid.

    Inputs: ref, cfg, injected HTTP/robots/limiter/timing hooks, out_dir, limits.
    Outputs: DownloadResult with status, file metadata, attempt count, and message.
    Example: download_issue(ref, cfg, client=c, robots=r, limiter=l, ...)
    """
    url = build_url(cfg, ref)
    target = out_dir / issue_filename(ref)
    early, robots_note = _precheck_download(ref, url, target, robots)
    if early is not None:
        return early
    res = _retry_loop(
        ref,
        url,
        target,
        client=client,
        limiter=limiter,
        user_agent=user_agent,
        timeout_s=timeout_s,
        max_retries=max_retries,
        sleep=sleep,
        rand=rand,
        max_bytes=max_bytes,
    )
    if robots_note and res.message:
        res.message = f"{res.message}; {robots_note}"
    elif robots_note:
        res.message = robots_note
    return res


# @feature F1.2  PdfProbe - text-layer inspection result for a local PDF
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
@dataclass
class PdfProbe:
    """Result of probing a PDF file for page count and text-layer sufficiency.

    Inputs:
        ok: True when PDF opened and was probed successfully.
        pages: Total number of pages in the PDF.
        chars_median: Median extracted characters per probed page.
        pages_below_200: Count of probed pages with fewer than 200 characters.
        extraction_method: 'text_layer' or 'ocr' (empty when ok is False).
        error: Error text when ok is False.

    Outputs:
        PdfProbe instance.

    Example:
        >>> PdfProbe(True, 3, 600.0, 0, "text_layer", "").extraction_method
        'text_layer'
    """

    ok: bool
    pages: int
    chars_median: float
    pages_below_200: int
    extraction_method: str
    error: str


def _extract_probed_pages(path: Path) -> tuple[int, list[PageText]]:
    """Open PDF and extract up to the first 40 pages while reporting real page count."""
    doc = pymupdf.open(str(path))
    try:
        total_pages = len(doc)
        if total_pages <= 40:
            doc.close()
            return total_pages, extract_pages(path)
        pages = [PageText(number=idx, text=doc[idx - 1].get_text("text")) for idx in range(1, 41)]
        return total_pages, pages
    finally:
        if not doc.is_closed:
            doc.close()


# @feature F1.2  probe_pdf - inspects PDF pages to choose text_layer or ocr
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def probe_pdf(path: Path) -> PdfProbe:
    """Probe up to the first 40 pages of a PDF to decide text_layer vs ocr.

    Inputs: path to a local PDF file.
    Outputs: PdfProbe with page count, text stats, and extraction_method; never raises.
    Example: probe_pdf(Path("missing.pdf")).ok -> False
    """
    try:
        total_pages, probed = _extract_probed_pages(path)
        stats = text_layer_stats(probed)
        below = int(stats["pages_below_200_chars"])
        median = float(stats["chars_median"])
        has_text = bool(probed) and median >= 500 and below * 10 <= len(probed)
        method = "text_layer" if has_text else "ocr"
        return PdfProbe(True, total_pages, median, below, method, "")
    except Exception as exc:
        return PdfProbe(False, 0, 0.0, 0, "", str(exc))


def _relative_posix(path: Path, repo_root: Path) -> str:
    """Return POSIX path relative to repo_root when inside it, else resolved POSIX path."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()


def _probe_and_insert(
    conn: sqlite3.Connection,
    path: Path,
    digest: str,
    meta: tuple[int, str, str, str, str | None, int | None, str | None],
    repo_root: Path,
) -> int:
    """Probe PDF file and insert a source_document row."""
    probe = probe_pdf(path)
    if not probe.ok:
        raise CollectError(f"Failed to probe PDF {path}: {probe.error}")
    source_id, kind, title, language, url, jo_year, jo_number = meta
    return insert_source_document(
        conn,
        source_id=source_id,
        kind=kind,
        title=title,
        language=language,
        url=url,
        local_path=_relative_posix(path, repo_root),
        sha256=digest,
        extraction_method=probe.extraction_method,
        page_count=probe.pages,
        jo_year=jo_year,
        jo_number=jo_number,
    )


# @feature F1.1  register_pdf - records a local PDF in source_document idempotently
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def register_pdf(
    conn: sqlite3.Connection,
    path: Path,
    *,
    source_id: int,
    kind: str,
    title: str,
    language: str,
    url: str | None,
    jo_year: int | None,
    jo_number: str | None,
    repo_root: Path,
) -> tuple[int, bool]:
    """Register a PDF in source_document if its SHA-256 is absent.

    Inputs: connection, PDF path, document metadata fields, repo_root.
    Outputs: (source_document_id, created_bool); raises CollectError on unreadable PDF.
    Example: doc_id, created = register_pdf(conn, pdf_path, source_id=1, ...)
    """
    digest = _file_sha256(path)
    existing = find_source_document_by_sha(conn, digest)
    if existing is not None:
        return (existing, False)
    meta = (source_id, kind, title, language, url, jo_year, jo_number)
    return (_probe_and_insert(conn, path, digest, meta, repo_root), True)


# @feature F1.2  CollectLine - per-issue outcome line produced by collect
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
@dataclass
class CollectLine:
    """Outcome summary for one issue in a collection run.

    Inputs:
        ref: Target IssueRef.
        status: Outcome status string.
        message: Human-readable status details.
        source_document_id: Registered DB row id if registered, else None.
        pages: Page count from probe_pdf when available, else None.
        extraction_method: 'text_layer' or 'ocr' when available, else None.

    Outputs:
        CollectLine instance.

    Example:
        >>> CollectLine(IssueRef("ar", 1990, 17), "planned", "https://example.invalid")
        CollectLine(...)
    """

    ref: IssueRef
    status: str
    message: str
    source_document_id: int | None = None
    pages: int | None = None
    extraction_method: str | None = None


# @feature F1.2  CollectReport - aggregate report for one collect run
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
@dataclass
class CollectReport:
    """Aggregate report returned by collect containing all attempted lines.

    Inputs:
        lines: Ordered list of CollectLine results.
        stopped_reason: Circuit-breaker message if collection stopped early, else None.

    Outputs:
        CollectReport instance.

    Example:
        >>> CollectReport(lines=[], stopped_reason=None)
        CollectReport(lines=[], stopped_reason=None)
    """

    lines: list[CollectLine]
    stopped_reason: str | None = None


def _dry_run_report(issues: Sequence[IssueRef], cfg: SourceConfig, out_dir: Path) -> CollectReport:
    """Build a dry-run CollectReport without touching network or database."""
    lines: list[CollectLine] = []
    for ref in issues:
        url = build_url(cfg, ref)
        present = _is_valid_existing_pdf(out_dir / issue_filename(ref))
        note = "already present locally" if present else "to download"
        lines.append(CollectLine(ref=ref, status="planned", message=f"{url} ({note})"))
    return CollectReport(lines=lines, stopped_reason=None)


def _append_collect_log(
    log_path: Path | None, ref: IssueRef, res: DownloadResult, line: CollectLine
) -> None:
    """Append one deterministic JSONL line for an attempted issue when log_path is set."""
    if log_path is None:
        return
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "attempts": res.attempts,
        "edition": ref.edition,
        "http_status": res.http_status,
        "message": line.message,
        "number": ref.number,
        "sha256": res.sha256,
        "size": res.size,
        "status": line.status,
        "url": res.url,
        "year": ref.year,
    }
    with log_path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")


def _write_issue_row(
    conn: sqlite3.Connection, cfg: SourceConfig, res: DownloadResult, repo_root: Path
) -> tuple[int, PdfProbe]:
    """Probe res.path, ensure source row exists, and register source_document."""
    assert res.path is not None
    probe = probe_pdf(res.path)
    if not probe.ok:
        raise CollectError(f"Failed to probe PDF {res.path}: {probe.error}")
    lang_label = "Arabic" if res.ref.edition == "ar" else "French"
    title = f"JORADP {lang_label} edition n°{res.ref.number}/{res.ref.year}"
    with conn:
        src_id = get_or_create_source(
            conn,
            name=cfg.name,
            base_url=cfg.base_url,
            licence=cfg.licence,
            robots_allowed=1,
            notes=cfg.notes,
        )
        doc_id, _ = register_pdf(
            conn,
            res.path,
            source_id=src_id,
            kind="jo_issue",
            title=title,
            language=res.ref.edition,
            url=res.url,
            jo_year=res.ref.year,
            jo_number=str(res.ref.number),
            repo_root=repo_root,
        )
    return doc_id, probe


def _register_issue_result(
    conn: sqlite3.Connection, cfg: SourceConfig, res: DownloadResult, repo_root: Path
) -> CollectLine:
    """Register a downloaded or already_present issue in SQLite and return its CollectLine."""
    if res.status not in ("downloaded", "already_present") or res.path is None:
        return CollectLine(ref=res.ref, status=res.status, message=res.message)
    try:
        doc_id, probe = _write_issue_row(conn, cfg, res, repo_root)
        return CollectLine(
            res.ref, res.status, res.message, doc_id, probe.pages, probe.extraction_method
        )
    except Exception as exc:
        return CollectLine(ref=res.ref, status="failed", message=str(exc))


def _collect_one(
    ref: IssueRef,
    cfg: SourceConfig,
    paths: tuple[Path, Path, Path | None, Path],
    net: tuple[
        HttpClient,
        RobotsChecker,
        str,
        MinIntervalLimiter,
        float,
        int,
        Callable[[float], None],
        Callable[[], float],
    ],
    conn: sqlite3.Connection,
) -> tuple[CollectLine, bool]:
    """Download, register, and log one issue; return (line, failed_bool)."""
    _db_path, out_dir, log_path, repo_root = paths
    client, robots, user_agent, limiter, timeout_s, max_retries, sleep, rand = net
    res = download_issue(
        ref,
        cfg,
        client=client,
        robots=robots,
        limiter=limiter,
        out_dir=out_dir,
        user_agent=user_agent,
        timeout_s=timeout_s,
        max_retries=max_retries,
        sleep=sleep,
        rand=rand,
    )
    line = _register_issue_result(conn, cfg, res, repo_root)
    _append_collect_log(log_path, ref, res, line)
    return line, (line.status == "failed")


def _run_collect_loop(
    issues: Sequence[IssueRef],
    cfg: SourceConfig,
    paths: tuple[Path, Path, Path | None, Path],
    net: tuple[
        HttpClient,
        str,
        MinIntervalLimiter,
        float,
        int,
        Callable[[float], None],
        Callable[[], float],
    ],
) -> CollectReport:
    """Execute download, registration, logging, and circuit breaker across issues."""
    client, user_agent, limiter, timeout_s, max_retries, sleep, rand = net
    robots = RobotsChecker(client, user_agent, timeout_s=timeout_s)
    full_net = (client, robots, user_agent, limiter, timeout_s, max_retries, sleep, rand)
    lines: list[CollectLine] = []
    failures = 0
    stopped: str | None = None
    conn = connect(paths[0])
    try:
        for ref in issues:
            line, failed = _collect_one(ref, cfg, paths, full_net, conn)
            lines.append(line)
            failures = failures + 1 if failed else 0
            if failures >= _CIRCUIT_BREAKER_LIMIT:
                stopped = _STOPPED_MSG
                break
    finally:
        conn.close()
    return CollectReport(lines=lines, stopped_reason=stopped)


# @feature F1.2  collect - orchestrates JORADP download, DB registration, and logging
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def collect(
    issues: Sequence[IssueRef],
    cfg: SourceConfig,
    *,
    db_path: Path,
    out_dir: Path,
    client: HttpClient,
    user_agent: str,
    limiter: MinIntervalLimiter,
    timeout_s: float,
    max_retries: int,
    log_path: Path | None,
    repo_root: Path,
    sleep: Callable[[float], None] = time.sleep,
    rand: Callable[[], float] = random.random,
    dry_run: bool = False,
) -> CollectReport:
    """Download, verify, and register JORADP issues in SQLite with circuit breaker.

    Inputs: issues, validated cfg, local paths, HTTP/limiter/timing hooks, dry_run flag.
    Outputs: CollectReport with per-issue CollectLines and optional stopped_reason.
    Example: collect(refs, cfg, db_path=db, ..., dry_run=True) -> CollectReport(...)
    """
    problems = config_problems(cfg)
    if problems:
        raise CollectError("; ".join(problems))
    if dry_run:
        return _dry_run_report(issues, cfg, out_dir)
    paths = (db_path, out_dir, log_path, repo_root)
    net = (client, user_agent, limiter, timeout_s, max_retries, sleep, rand)
    return _run_collect_loop(issues, cfg, paths, net)


# @feature F1.1  LocalRegistration - per-file registration outcome for local PDFs
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
@dataclass
class LocalRegistration:
    """Result of trying to register one local PDF file into source_document.

    Inputs:
        file: PDF file name inside raw_dir.
        status: 'registered', 'already_registered', 'skipped', or 'failed'.
        document_id: source_document primary key if registered/present, else None.
        message: Status explanation.

    Outputs:
        LocalRegistration instance.

    Example:
        >>> LocalRegistration("A1990017.pdf", "registered", 1, "ok").status
        'registered'
    """

    file: str
    status: str
    document_id: int | None
    message: str


def _load_extra_manifest(extra_manifest: Path | None) -> dict[str, dict[str, Any]]:
    """Load optional JSON mapping filename -> document metadata."""
    if extra_manifest is None:
        return {}
    if not extra_manifest.is_file():
        raise CollectError(f"Extra manifest not found: {extra_manifest}")
    data = json.loads(extra_manifest.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise CollectError(f"Extra manifest must be a JSON object: {extra_manifest}")
    return {str(k): dict(v) for k, v in data.items()}


def _local_pdf_metadata(
    pdf_path: Path, extra_map: Mapping[str, Mapping[str, Any]]
) -> dict[str, Any] | None:
    """Resolve metadata for a local PDF from filename pattern or extra_map."""
    ref = parse_issue_filename(pdf_path.name)
    if ref is not None:
        lang_label = "Arabic" if ref.edition == "ar" else "French"
        return {
            "kind": "jo_issue",
            "language": ref.edition,
            "title": f"JORADP {lang_label} edition n°{ref.number}/{ref.year}",
            "jo_year": ref.year,
            "jo_number": str(ref.number),
        }
    if pdf_path.name in extra_map:
        entry = extra_map[pdf_path.name]
        return {
            "kind": str(entry["kind"]),
            "language": str(entry["language"]),
            "title": str(entry["title"]),
            "jo_year": entry.get("jo_year"),
            "jo_number": entry.get("jo_number"),
        }
    return None


def _register_one_local(
    conn: sqlite3.Connection,
    pdf_path: Path,
    meta: Mapping[str, Any],
    source_name: str,
    repo_root: Path,
) -> LocalRegistration:
    """Register one local PDF inside its own database transaction."""
    try:
        with conn:
            src_id = get_or_create_source(conn, name=source_name)
            doc_id, created = register_pdf(
                conn,
                pdf_path,
                source_id=src_id,
                kind=str(meta["kind"]),
                title=str(meta["title"]),
                language=str(meta["language"]),
                url=None,
                jo_year=meta["jo_year"],
                jo_number=meta["jo_number"],
                repo_root=repo_root,
            )
        status = "registered" if created else "already_registered"
        msg = "registered" if created else "already registered (matching sha256)"
        return LocalRegistration(pdf_path.name, status, doc_id, msg)
    except Exception as exc:
        return LocalRegistration(pdf_path.name, "failed", None, str(exc))


# @feature F1.1  register_local_files - registers local PDFs in raw_dir into SQLite
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def register_local_files(
    db_path: Path,
    raw_dir: Path,
    *,
    extra_manifest: Path | None,
    repo_root: Path,
    source_name: str = "Local files",
) -> list[LocalRegistration]:
    """Scan raw_dir for *.pdf and register matching or manifest-listed files idempotently.

    Inputs: db_path, raw_dir, optional extra_manifest path, repo_root, source_name.
    Outputs: Sorted list of LocalRegistration entries per PDF file in raw_dir.
    Example: register_local_files(db, raw_dir, extra_manifest=None, repo_root=root)
    """
    extra_map = _load_extra_manifest(extra_manifest)
    if not raw_dir.is_dir():
        return []
    pdfs = sorted(raw_dir.glob("*.pdf"), key=lambda p: p.name)
    results: list[LocalRegistration] = []
    conn = connect(db_path)
    try:
        for pdf_path in pdfs:
            meta = _local_pdf_metadata(pdf_path, extra_map)
            if meta is None:
                results.append(
                    LocalRegistration(
                        pdf_path.name,
                        "skipped",
                        None,
                        "name does not match an issue pattern and is not in the extra manifest",
                    )
                )
                continue
            results.append(_register_one_local(conn, pdf_path, meta, source_name, repo_root))
    finally:
        conn.close()
    return results


def _make_client(_settings: Settings) -> HttpClient:
    """Create the default HTTP client (module hook monkeypatched in tests)."""
    return RequestsClient()


class _DryRunClient:
    """Placeholder HttpClient that never performs network requests during --dry-run."""

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        timeout: float,
        stream: bool = True,
    ) -> HttpResponseLike:
        raise CollectError(f"Unexpected network call during dry-run: {url}")


def _resolve_repo_path(path: Path, repo_root: Path) -> Path:
    """Resolve a path relative to repo_root when not already absolute."""
    return path if path.is_absolute() else repo_root / path


def _parse_editions_arg(raw: str) -> list[Edition]:
    """Parse comma-separated editions CLI flag into validated Edition list."""
    parts = [p.strip().lower() for p in raw.split(",") if p.strip()]
    return _validate_editions(parts)  # type: ignore[arg-type]


def _format_collect_line(line: CollectLine) -> str:
    """Format one CollectLine for CLI stdout."""
    prefix = f"{line.ref.edition.upper()} {line.ref.year}/{line.ref.number:03d} {line.status}"
    if (
        line.pages is not None
        and line.extraction_method is not None
        and line.source_document_id is not None
    ):
        return (
            f"{prefix} ({line.pages} pages, {line.extraction_method}) id={line.source_document_id}"
        )
    return f"{prefix} ({line.message})"


def _print_collect_report(report: CollectReport) -> int:
    """Print per-issue collect lines and summary counts; return CLI exit code."""
    for line in report.lines:
        print(_format_collect_line(line))
    if report.stopped_reason:
        print(f"Stopped: {report.stopped_reason}")
    counts = Counter(line.status for line in report.lines)
    summary = ", ".join(f"{k}={counts[k]}" for k in sorted(counts))
    print(f"Summary: {summary or 'none'}")
    has_failure = report.stopped_reason is not None or any(
        line.status == "failed" for line in report.lines
    )
    return 1 if has_failure else 0


def _run_collect_cli(args: argparse.Namespace, repo_root: Path) -> int:
    """Execute the 'collect' CLI subcommand and return its exit code."""
    settings = get_settings()
    if not args.dry_run and not settings.collect_contact:
        print("set COLLECT_CONTACT in .env (an e-mail or URL for site operators)")
        return 2
    editions = _parse_editions_arg(args.editions)
    issues = parse_issue_spec(args.issues, editions)
    cfg_path = _resolve_repo_path(args.config, repo_root)
    if not cfg_path.is_file():
        raise CollectError(f"Source config not found: {cfg_path}")
    cfg = load_source_config(cfg_path)
    out_dir = _resolve_repo_path(args.out, repo_root)
    db_path = _resolve_repo_path(args.db, repo_root) if args.db else resolve_db_path(settings)
    log_path = _resolve_repo_path(args.log, repo_root) if args.log else None
    contact = settings.collect_contact or "dry-run"
    ua = f"JurideazorStudentProject/0.1 (university coursework; contact: {contact})"
    client: HttpClient = _DryRunClient() if args.dry_run else _make_client(settings)
    if not args.dry_run:
        db_init(db_path)
    report = collect(
        issues,
        cfg,
        db_path=db_path,
        out_dir=out_dir,
        client=client,
        user_agent=ua,
        limiter=MinIntervalLimiter(settings.collect_min_interval_s),
        timeout_s=settings.collect_timeout_s,
        max_retries=settings.collect_max_retries,
        log_path=log_path,
        repo_root=repo_root,
        dry_run=args.dry_run,
    )
    return _print_collect_report(report)


def _run_register_local_cli(args: argparse.Namespace, repo_root: Path) -> int:
    """Execute the 'register-local' CLI subcommand and return its exit code."""
    settings = get_settings()
    raw_dir = _resolve_repo_path(args.raw, repo_root)
    extra_path = _resolve_repo_path(args.extra, repo_root) if args.extra else None
    db_path = _resolve_repo_path(args.db, repo_root) if args.db else resolve_db_path(settings)
    db_init(db_path)
    results = register_local_files(db_path, raw_dir, extra_manifest=extra_path, repo_root=repo_root)
    for item in results:
        id_part = f" id={item.document_id}" if item.document_id is not None else ""
        print(f"{item.file}: {item.status}{id_part} ({item.message})")
    return 1 if any(item.status == "failed" for item in results) else 0


def _build_cli_parser() -> argparse.ArgumentParser:
    """Build argument parser for JORADP collection and local registration CLI."""
    parser = argparse.ArgumentParser(description="JORADP collection and local PDF registration.")
    sub = parser.add_subparsers(dest="command", required=True)
    p_col = sub.add_parser("collect", help="Collect JORADP issues")
    p_col.add_argument("--issues", required=True, help="Issue spec, e.g. 1990:17,1994:20-22")
    p_col.add_argument("--editions", default="ar,fr", help="Comma-separated editions (ar,fr)")
    p_col.add_argument("--config", type=Path, default=Path("data/manifests/joradp.sources.json"))
    p_col.add_argument("--out", type=Path, default=Path("data/raw"))
    p_col.add_argument("--db", type=Path, default=None)
    p_col.add_argument("--dry-run", action="store_true")
    p_col.add_argument("--log", type=Path, default=Path("data/interim/collect_log.jsonl"))
    p_reg = sub.add_parser("register-local", help="Register local PDFs into database")
    p_reg.add_argument("--raw", type=Path, default=Path("data/raw"))
    p_reg.add_argument("--extra", type=Path, default=Path("data/manifests/local_files.json"))
    p_reg.add_argument("--db", type=Path, default=None)
    return parser


# @feature F1.1  main - CLI entrypoint for JORADP collection and local registration
# @tests   backend/tests/f1_collect/test_joradp.py
# @demo    make demo F=F1.2
def main(argv: list[str] | None = None) -> int:
    """Run 'collect' or 'register-local' subcommands from the command line.

    Inputs: optional argv list (defaults to sys.argv[1:]).
    Outputs: exit code 0 on success, 1 on partial failure, 2 on config/arg error.
    Example: main(["collect", "--issues", "1997:3", "--dry-run"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[3]
    parser = _build_cli_parser()
    try:
        args = parser.parse_args(argv if argv is not None else sys.argv[1:])
        if args.command == "collect":
            return _run_collect_cli(args, repo_root)
        return _run_register_local_cli(args, repo_root)
    except (CollectError, ValueError) as exc:
        print(f"Error: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
