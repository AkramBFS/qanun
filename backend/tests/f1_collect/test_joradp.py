"""Tests for JORADP issue references, config, rate limiter, HTTP client, and robots (F1.1, F1.2)."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

from app.f1_collect.joradp import (
    CollectError,
    IssueRef,
    MinIntervalLimiter,
    RequestsClient,
    RobotsChecker,
    SourceConfig,
    build_url,
    config_problems,
    issue_filename,
    load_source_config,
    parse_issue_filename,
    parse_issue_spec,
)


class _FakeClock:
    """Deterministic clock where sleep advances time and records durations."""

    def __init__(self, start: float = 0.0) -> None:
        self.t = start
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


class _FakeResponse:
    """Scripted HTTP response satisfying HttpResponseLike."""

    def __init__(
        self,
        status_code: int,
        body: bytes = b"",
        *,
        url: str = "https://example.invalid/robots.txt",
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.url = url
        self.headers = dict(headers or {})
        self._body = body
        self.closed = False

    def iter_content(self, chunk_size: int) -> Iterator[bytes]:
        for start in range(0, len(self._body), chunk_size):
            yield self._body[start : start + chunk_size]

    def close(self) -> None:
        self.closed = True


class _FakeHttpClient:
    """Scripted HTTP client recording requests and returning queued items per URL."""

    def __init__(self, routes: Mapping[str, list[_FakeResponse | Exception]]) -> None:
        self._routes = {url: list(items) for url, items in routes.items()}
        self.calls: list[tuple[str, dict[str, str], float, bool]] = []

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        timeout: float,
        stream: bool = True,
    ) -> _FakeResponse:
        self.calls.append((url, dict(headers), timeout, stream))
        queue = self._routes.get(url)
        if not queue:
            raise AssertionError(f"Unexpected HTTP GET for {url!r}")
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _make_valid_config(**overrides: object) -> SourceConfig:
    """Create a complete FAKE SourceConfig with optional field overrides."""
    data: dict[str, object] = {
        "name": "FAKE JORADP",
        "base_url": "https://example.invalid",
        "url_template_ar": "https://example.invalid/ar/{year}/{filename}",
        "url_template_fr": "https://example.invalid/fr/{year}/F{year}{number3}.pdf",
        "licence": "Official public gazette (FAKE test config)",
        "terms_url": "https://example.invalid/terms",
        "terms_checked_on": "2026-01-01",
        "terms_summary": "FAKE terms summary allowing educational tests.",
        "automatic_download_ok": True,
        "notes": "Synthetic test config.",
    }
    data.update(overrides)
    return SourceConfig.model_validate(data)


def test_issue_filename_valid_and_invalid() -> None:
    """Verify issue_filename formatting, zero-padding, and bounds errors."""
    assert issue_filename(IssueRef("ar", 1990, 17)) == "A1990017.pdf"
    assert issue_filename(IssueRef("fr", 2026, 78)) == "F2026078.pdf"
    assert issue_filename(IssueRef("ar", 1962, 1)) == "A1962001.pdf"
    assert issue_filename(IssueRef("fr", 2100, 999)) == "F2100999.pdf"

    for bad in (
        IssueRef("ar", 1961, 1),
        IssueRef("ar", 2101, 1),
        IssueRef("fr", 1990, 0),
        IssueRef("fr", 1990, 1000),
    ):
        with pytest.raises(ValueError):
            issue_filename(bad)


def test_parse_issue_filename() -> None:
    """Verify strict case-sensitive parsing of JORADP file names."""
    assert parse_issue_filename("A1990017.pdf") == IssueRef("ar", 1990, 17)
    assert parse_issue_filename("F2026078.pdf") == IssueRef("fr", 2026, 78)
    for bad in (
        "a1990017.pdf",
        "A199017.pdf",
        "A1990000.pdf",
        "AConsti.pdf",
        "F1990017.PDF",
        "A1961001.pdf",
    ):
        assert parse_issue_filename(bad) is None


def test_parse_issue_spec_valid_and_ordering() -> None:
    """Verify single, list, range, deduplication, and edition/year/number sorting."""
    refs = parse_issue_spec("1994:20-21, 1990:17, 1994:20", ["fr", "ar"])
    assert refs == [
        IssueRef("fr", 1990, 17),
        IssueRef("ar", 1990, 17),
        IssueRef("fr", 1994, 20),
        IssueRef("ar", 1994, 20),
        IssueRef("fr", 1994, 21),
        IssueRef("ar", 1994, 21),
    ]
    single = parse_issue_spec("1991:68", ["ar"])
    assert single == [IssueRef("ar", 1991, 68)]


@pytest.mark.parametrize(
    "bad_spec",
    ["", "   ", "1990", "1990:", "1990:abc", "1990:5-3", "1990:17,", "1990:1-201"],
)
def test_parse_issue_spec_errors(bad_spec: str) -> None:
    """Reject empty, malformed, reversed, and oversized issue specifications."""
    with pytest.raises(ValueError):
        parse_issue_spec(bad_spec, ["ar"])


def test_parse_issue_spec_rejects_201_across_editions() -> None:
    """Total IssueRefs above 200 across editions must raise ValueError."""
    with pytest.raises(ValueError):
        parse_issue_spec("1990:1-101", ["ar", "fr"])


def test_source_config_load_build_url_and_problems(tmp_path: Path) -> None:
    """Verify SourceConfig loading, URL rendering, placeholder guard, and config_problems."""
    cfg = _make_valid_config()
    assert config_problems(cfg) == []
    assert (
        build_url(cfg, IssueRef("ar", 1990, 17)) == "https://example.invalid/ar/1990/A1990017.pdf"
    )
    assert (
        build_url(cfg, IssueRef("fr", 1990, 17)) == "https://example.invalid/fr/1990/F1990017.pdf"
    )

    cfg_path = tmp_path / "sources.json"
    cfg_path.write_text(json.dumps(cfg.model_dump()), encoding="utf-8")
    loaded = load_source_config(cfg_path)
    assert loaded == cfg

    bad_placeholder = _make_valid_config(url_template_ar="https://example.invalid/{bogus}")
    with pytest.raises(ValueError):
        build_url(bad_placeholder, IssueRef("ar", 1990, 17))


@pytest.mark.parametrize(
    "overrides",
    [
        {"base_url": "https://FILL.example.invalid"},
        {"url_template_ar": "https://example.invalid/FILL/{filename}"},
        {"url_template_fr": "https://example.invalid/FILL/{filename}"},
        {"terms_url": "https://example.invalid/FILL"},
        {"terms_summary": "FILL later"},
        {"licence": "fill me"},
        {"base_url": "http://example.invalid"},
        {"url_template_ar": "http://example.invalid/{filename}"},
        {"url_template_fr": "http://example.invalid/{filename}"},
        {"terms_url": "http://example.invalid/terms"},
        {"url_template_ar": "https://other.invalid/{filename}"},
        {"url_template_fr": "https://example.invalid/static.pdf"},
        {"terms_checked_on": None},
        {"terms_checked_on": "2026-99-99"},
        {"automatic_download_ok": False},
    ],
)
def test_config_problems_individual_failures(overrides: dict[str, object]) -> None:
    """Each broken SourceConfig field produces at least one problem message."""
    cfg = _make_valid_config(**overrides)
    problems = config_problems(cfg)
    assert len(problems) >= 1


def test_min_interval_limiter_waits_and_skips_when_elapsed() -> None:
    """Limiter enforces exact interval waits and skips waiting once elapsed."""
    clock = _FakeClock()
    limiter = MinIntervalLimiter(5.0, clock=clock.now, sleep=clock.sleep)

    waits = [limiter.wait(), limiter.wait(), limiter.wait()]
    assert waits == [0.0, 5.0, 5.0]
    assert clock.sleeps == [5.0, 5.0]

    clock.t += 6.0
    assert limiter.wait() == 0.0
    assert clock.sleeps == [5.0, 5.0]


def test_requests_client_missing_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    """RequestsClient raises CollectError with install hint if requests is missing."""
    monkeypatch.setitem(sys.modules, "requests", None)
    with pytest.raises(CollectError, match="requests is not installed"):
        RequestsClient()


def test_robots_checker_rules_and_caching() -> None:
    """Verify allow, Disallow /, folder disallow, 404, 500, exception, and per-origin cache."""
    ua = "JurideazorStudentProject/0.1 (contact: test@example.invalid)"
    client_allow = _FakeHttpClient(
        {
            "https://allow.invalid/robots.txt": [
                _FakeResponse(200, b"User-agent: *\nDisallow: /private/\n")
            ]
        }
    )
    rc_allow = RobotsChecker(client_allow, ua)
    assert rc_allow.check("https://allow.invalid/public/A1990017.pdf") == (
        True,
        "robots.txt allows",
    )
    allowed, reason = rc_allow.check("https://allow.invalid/private/A1990017.pdf")
    assert (allowed, reason) == (False, "robots.txt disallows /private/A1990017.pdf")
    assert len(client_allow.calls) == 1
    assert client_allow.calls[0][1]["User-Agent"] == ua

    client_multi = _FakeHttpClient(
        {
            "https://deny.invalid/robots.txt": [
                _FakeResponse(200, b"User-agent: *\nDisallow: /\n")
            ],
            "https://missing.invalid/robots.txt": [_FakeResponse(404, b"")],
            "https://err500.invalid/robots.txt": [_FakeResponse(500, b"")],
            "https://boom.invalid/robots.txt": [OSError("network down")],
        }
    )
    rc_multi = RobotsChecker(client_multi, ua)
    assert rc_multi.check("https://deny.invalid/a.pdf")[0] is False
    assert rc_multi.check("https://missing.invalid/a.pdf") == (True, "no robots.txt")
    ok_500, msg_500 = rc_multi.check("https://err500.invalid/a.pdf")
    assert ok_500 is False and "500" in msg_500
    ok_boom, msg_boom = rc_multi.check("https://boom.invalid/a.pdf")
    assert ok_boom is False and "network down" in msg_boom
    assert len(client_multi.calls) == 4
