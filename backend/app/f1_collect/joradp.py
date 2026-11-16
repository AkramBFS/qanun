"""JORADP issue references, source registry, polite downloader and registration (F1.1, F1.2)."""

from __future__ import annotations

import importlib
import re
import string
import threading
import time
import urllib.parse
import urllib.robotparser
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.common.temporal import parse_iso_date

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
            if resp.status_code in (404, 410):
                return (True, "no robots.txt")
            if resp.status_code == 200:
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
