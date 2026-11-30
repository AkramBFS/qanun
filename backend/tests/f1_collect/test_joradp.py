"""Tests for JORADP issue references, config, rate limiter, HTTP client, and robots (F1.1, F1.2)."""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path

import pymupdf
import pytest

import app.f1_collect.joradp as joradp_mod
from app.common.config import get_settings
from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import count_rows, get_or_create_source
from app.f1_collect.joradp import (
    CollectError,
    IssueRef,
    MinIntervalLimiter,
    RequestsClient,
    RobotsChecker,
    SourceConfig,
    build_url,
    collect,
    config_problems,
    download_issue,
    issue_filename,
    load_source_config,
    main,
    parse_issue_filename,
    parse_issue_spec,
    probe_pdf,
    register_local_files,
    register_pdf,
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
    assert rc_multi.check("https://missing.invalid/a.pdf") == (
        True,
        "robots.txt absent (HTTP 404) at https://missing.invalid/robots.txt",
    )
    ok_500, msg_500 = rc_multi.check("https://err500.invalid/a.pdf")
    assert ok_500 is False and "500" in msg_500
    ok_boom, msg_boom = rc_multi.check("https://boom.invalid/a.pdf")
    assert ok_boom is False and "network down" in msg_boom
    assert len(client_multi.calls) == 4


class _CountingLimiter(MinIntervalLimiter):
    """MinIntervalLimiter subclass counting how many times wait() was invoked."""

    def __init__(self, min_interval_s: float, clock: _FakeClock) -> None:
        super().__init__(min_interval_s, clock=clock.now, sleep=clock.sleep)
        self.wait_calls = 0

    def wait(self) -> float:
        self.wait_calls += 1
        return super().wait()


def _make_pdf_bytes(
    num_pages: int = 1,
    lines_per_page: list[str] | None = None,
    *,
    pad_bytes: bool = False,
) -> bytes:
    """Create a tiny synthetic PDF document in memory using PyMuPDF."""
    doc = pymupdf.open()
    for i in range(num_pages):
        page = doc.new_page()
        if lines_per_page:
            for idx, line in enumerate(lines_per_page):
                page.insert_text((50, 72 + idx * 16), f"{line} [p{i + 1}]")
        if pad_bytes:
            page.draw_rect(pymupdf.Rect(50, 50, 500, 700))
    data = doc.tobytes(deflate=False)
    doc.close()
    return data


def _long_fake_lines() -> list[str]:
    """Return 15 lines (~800 chars) of FAKE text so probe_pdf classifies as text_layer."""
    return [f"FAKE synthetic legal line {i:02d} for offline testing." for i in range(15)]


def _download_helper(
    tmp_path: Path,
    routes: dict[str, list[_FakeResponse | Exception]],
    ref: IssueRef | None = None,
    *,
    max_retries: int = 2,
    max_bytes: int = 200_000_000,
):
    """Run download_issue with fake client, clock, robots, and counting limiter."""
    target_ref = ref or IssueRef("ar", 1990, 17)
    cfg = _make_valid_config()
    ua = "JurideazorStudentProject/0.1 (university coursework; contact: team@example.invalid)"
    client = _FakeHttpClient(routes)
    robots = RobotsChecker(client, ua)
    clock = _FakeClock()
    limiter = _CountingLimiter(0.0, clock)
    res = download_issue(
        target_ref,
        cfg,
        client=client,
        robots=robots,
        limiter=limiter,
        out_dir=tmp_path,
        user_agent=ua,
        timeout_s=10.0,
        max_retries=max_retries,
        sleep=clock.sleep,
        rand=lambda: 1.0,
        max_bytes=max_bytes,
    )
    return res, client, clock, limiter, ua


def test_download_issue_success_and_already_present(tmp_path: Path) -> None:
    """Success writes file with matching sha256; second call skips network entirely."""
    pdf_bytes = _make_pdf_bytes(1, _long_fake_lines())
    assert len(pdf_bytes) > 1024
    url = "https://example.invalid/ar/1990/A1990017.pdf"
    routes = {
        "https://example.invalid/robots.txt": [_FakeResponse(200, b"User-agent: *\nAllow: /\n")],
        url: [_FakeResponse(200, pdf_bytes, url=url)],
    }
    res, client, _clock, limiter, ua = _download_helper(tmp_path, routes)
    assert res.status == "downloaded"
    assert res.http_status == 200
    assert res.attempts == 1
    assert res.size == len(pdf_bytes)
    assert res.sha256 == hashlib.sha256(pdf_bytes).hexdigest()
    assert res.path == tmp_path / "A1990017.pdf"
    assert res.path.read_bytes() == pdf_bytes
    assert not (tmp_path / "A1990017.pdf.part").exists()
    assert limiter.wait_calls == 1
    get_calls = [c for c in client.calls if c[0] == url]
    assert len(get_calls) == 1
    assert get_calls[0][1]["User-Agent"] == ua

    # Already present makes zero network or robots calls
    res2, client2, _c2, limiter2, _ua2 = _download_helper(tmp_path, {})
    assert res2.status == "already_present"
    assert res2.sha256 == res.sha256
    assert res2.attempts == 0
    assert client2.calls == []
    assert limiter2.wait_calls == 0


def test_download_issue_blocked_and_terminal_statuses(tmp_path: Path) -> None:
    """Robots block, 404, 403, HTML 200, tiny PDF, cross-host redirect, and size cap."""
    url = "https://example.invalid/ar/1990/A1990017.pdf"
    robots_url = "https://example.invalid/robots.txt"

    res_blk, cli_blk, *_ = _download_helper(
        tmp_path, {robots_url: [_FakeResponse(200, b"User-agent: *\nDisallow: /ar/\n")]}
    )
    assert res_blk.status == "blocked_by_robots"
    assert [c[0] for c in cli_blk.calls] == [robots_url]

    res_404, cli_404, *_ = _download_helper(
        tmp_path,
        {robots_url: [_FakeResponse(404)], url: [_FakeResponse(404, url=url)]},
    )
    assert res_404.status == "not_found" and res_404.attempts == 1
    assert len([c for c in cli_404.calls if c[0] == url]) == 1

    res_403, cli_403, *_ = _download_helper(
        tmp_path,
        {robots_url: [_FakeResponse(404)], url: [_FakeResponse(403, url=url)]},
    )
    assert res_403.status == "failed" and "access refused: do not insist" in res_403.message
    assert len([c for c in cli_403.calls if c[0] == url]) == 1

    res_html, *_ = _download_helper(
        tmp_path / "html",
        {
            robots_url: [_FakeResponse(404)],
            url: [_FakeResponse(200, b"<html>error</html>", url=url)],
        },
    )
    assert res_html.status == "not_pdf"
    assert not (tmp_path / "html" / "A1990017.pdf").exists()
    assert not (tmp_path / "html" / "A1990017.pdf.part").exists()

    res_tiny, *_ = _download_helper(
        tmp_path / "tiny",
        {robots_url: [_FakeResponse(404)], url: [_FakeResponse(200, b"%PDF-1.4 tiny", url=url)]},
    )
    assert res_tiny.status == "not_pdf"

    res_redir, *_ = _download_helper(
        tmp_path / "redir",
        {
            robots_url: [_FakeResponse(404)],
            url: [_FakeResponse(200, b"%PDF-1.4" + b"x" * 1500, url="https://other.invalid/x.pdf")],
        },
    )
    assert res_redir.status == "failed" and "redirected" in res_redir.message

    res_big, *_ = _download_helper(
        tmp_path / "big",
        {
            robots_url: [_FakeResponse(404)],
            url: [_FakeResponse(200, b"%PDF-1.4" + b"x" * 2000, url=url)],
        },
        max_bytes=1500,
    )
    assert res_big.status == "failed" and "larger than limit" in res_big.message
    assert not (tmp_path / "big" / "A1990017.pdf.part").exists()


def test_download_issue_retries_backoff_and_limiter_counts(tmp_path: Path) -> None:
    """500/429/network retries honour backoff, Retry-After, and exact limiter counts."""
    pdf_bytes = _make_pdf_bytes(1, _long_fake_lines())
    url = "https://example.invalid/ar/1990/A1990017.pdf"
    robots_url = "https://example.invalid/robots.txt"

    res_500, cli_500, clk_500, lim_500, _ = _download_helper(
        tmp_path / "r1",
        {
            robots_url: [_FakeResponse(404)],
            url: [_FakeResponse(500, url=url), _FakeResponse(200, pdf_bytes, url=url)],
        },
    )
    assert res_500.status == "downloaded" and clk_500.sleeps == [3.0]
    assert lim_500.wait_calls == len([c for c in cli_500.calls if c[0] == url]) == 2

    res_429, _c429, clk_429, lim_429, _ = _download_helper(
        tmp_path / "r2",
        {
            robots_url: [_FakeResponse(404)],
            url: [
                _FakeResponse(429, url=url, headers={"Retry-After": "10"}),
                _FakeResponse(200, pdf_bytes, url=url),
            ],
        },
    )
    assert res_429.status == "downloaded"
    assert clk_429.sleeps == [10.0]
    assert lim_429.wait_calls == 2

    res_fail, cli_fail, clk_fail, lim_fail, _ = _download_helper(
        tmp_path / "r3",
        {
            robots_url: [_FakeResponse(404)],
            url: [
                _FakeResponse(500, url=url),
                _FakeResponse(500, url=url),
                _FakeResponse(500, url=url),
            ],
        },
        max_retries=2,
    )
    assert res_fail.status == "failed" and res_fail.attempts == 3
    assert clk_fail.sleeps == [3.0, 6.0]
    assert len([c for c in cli_fail.calls if c[0] == url]) == 3
    assert lim_fail.wait_calls == 3

    res_net, _cn, clk_net, lim_net, _ = _download_helper(
        tmp_path / "r4",
        {
            robots_url: [_FakeResponse(404)],
            url: [OSError("connection reset"), _FakeResponse(200, pdf_bytes, url=url)],
        },
    )
    assert res_net.status == "downloaded" and clk_net.sleeps == [3.0] and lim_net.wait_calls == 2


def test_probe_pdf_text_layer_ocr_and_corrupt(tmp_path: Path) -> None:
    """probe_pdf detects text_layer vs ocr, caps page scan at 40, and handles corrupt files."""
    text_pdf = tmp_path / "text.pdf"
    text_pdf.write_bytes(_make_pdf_bytes(3, _long_fake_lines()))
    p_text = probe_pdf(text_pdf)
    assert p_text.ok is True
    assert p_text.pages == 3
    assert p_text.chars_median >= 500
    assert p_text.pages_below_200 == 0
    assert p_text.extraction_method == "text_layer"

    blank_pdf = tmp_path / "blank.pdf"
    blank_pdf.write_bytes(_make_pdf_bytes(2, None))
    p_blank = probe_pdf(blank_pdf)
    assert p_blank.ok is True
    assert p_blank.pages == 2
    assert p_blank.extraction_method == "ocr"

    long_pdf = tmp_path / "long.pdf"
    long_pdf.write_bytes(_make_pdf_bytes(42, _long_fake_lines()))
    p_long = probe_pdf(long_pdf)
    assert p_long.ok is True and p_long.pages == 42 and p_long.extraction_method == "text_layer"

    bad_pdf = tmp_path / "not_really.pdf"
    bad_pdf.write_text("plain text, not a pdf", encoding="utf-8")
    p_bad = probe_pdf(bad_pdf)
    assert p_bad.ok is False and p_bad.error != ""


def test_register_pdf_idempotent_and_errors(tmp_path: Path) -> None:
    """register_pdf inserts once, deduplicates by sha256, stores POSIX path, fails on bad PDF."""
    db_file = tmp_path / "test.sqlite"
    db_init(db_file)
    raw_dir = tmp_path / "data" / "raw"
    raw_dir.mkdir(parents=True)
    pdf_path = raw_dir / "A1990017.pdf"
    pdf_path.write_bytes(_make_pdf_bytes(2, _long_fake_lines()))

    conn = connect(db_file)
    try:
        with conn:
            src_id = get_or_create_source(conn, name="FAKE JORADP")
            doc_id1, created1 = register_pdf(
                conn,
                pdf_path,
                source_id=src_id,
                kind="jo_issue",
                title="JORADP Arabic edition n°17/1990",
                language="ar",
                url="https://example.invalid/ar/1990/A1990017.pdf",
                jo_year=1990,
                jo_number="17",
                repo_root=tmp_path,
            )
            doc_id2, created2 = register_pdf(
                conn,
                pdf_path,
                source_id=src_id,
                kind="jo_issue",
                title="duplicate",
                language="ar",
                url=None,
                jo_year=1990,
                jo_number="17",
                repo_root=tmp_path,
            )
        assert created1 is True
        assert created2 is False
        assert doc_id2 == doc_id1
        row = conn.execute(
            "SELECT local_path, page_count FROM source_document WHERE id = ?", (doc_id1,)
        ).fetchone()
        assert row["local_path"] == "data/raw/A1990017.pdf"
        assert row["page_count"] == 2

        with pytest.raises(CollectError):
            register_pdf(
                conn,
                raw_dir / "missing.pdf",
                source_id=src_id,
                kind="other",
                title="missing",
                language="fr",
                url=None,
                jo_year=None,
                jo_number=None,
                repo_root=tmp_path,
            )
    finally:
        conn.close()


def test_collect_end_to_end_idempotent_dedup_and_log(tmp_path: Path) -> None:
    """collect downloads, registers, logs JSONL, deduplicates bytes, and is idempotent."""
    db_file = tmp_path / "collect.sqlite"
    db_init(db_file)
    out_dir = tmp_path / "raw"
    log_path = tmp_path / "logs" / "collect.jsonl"
    cfg = _make_valid_config()
    ua = "JurideazorStudentProject/0.1 (contact: team@example.invalid)"

    pdf_a = _make_pdf_bytes(2, _long_fake_lines())
    pdf_b = _make_pdf_bytes(3, ["FAKE short text"], pad_bytes=True)
    assert len(pdf_b) > 1024
    url_a = "https://example.invalid/ar/1990/A1990017.pdf"
    url_f = "https://example.invalid/fr/1990/F1990017.pdf"
    url_dup = "https://example.invalid/ar/1991/A1991001.pdf"

    client = _FakeHttpClient(
        {
            "https://example.invalid/robots.txt": [
                _FakeResponse(200, b"User-agent: *\nAllow: /\n")
            ],
            url_a: [_FakeResponse(200, pdf_a, url=url_a)],
            url_f: [_FakeResponse(200, pdf_b, url=url_f)],
            url_dup: [_FakeResponse(200, pdf_a, url=url_dup)],
        }
    )
    clock = _FakeClock()
    limiter = MinIntervalLimiter(0.0, clock=clock.now, sleep=clock.sleep)
    refs = [IssueRef("ar", 1990, 17), IssueRef("fr", 1990, 17), IssueRef("ar", 1991, 1)]

    report = collect(
        refs,
        cfg,
        db_path=db_file,
        out_dir=out_dir,
        client=client,
        user_agent=ua,
        limiter=limiter,
        timeout_s=10.0,
        max_retries=1,
        log_path=log_path,
        repo_root=tmp_path,
        sleep=clock.sleep,
        rand=lambda: 1.0,
    )
    assert report.stopped_reason is None
    assert [line.status for line in report.lines] == ["downloaded", "downloaded", "downloaded"]
    assert report.lines[0].extraction_method == "text_layer"
    assert report.lines[1].extraction_method == "ocr"
    assert report.lines[2].source_document_id == report.lines[0].source_document_id

    conn = connect(db_file)
    try:
        assert count_rows(conn, "source") == 1
        assert count_rows(conn, "source_document") == 2
        row = conn.execute(
            "SELECT kind, title, language, jo_year, jo_number FROM source_document WHERE id = ?",
            (report.lines[0].source_document_id,),
        ).fetchone()
        assert dict(row) == {
            "kind": "jo_issue",
            "title": "JORADP Arabic edition n°17/1990",
            "language": "ar",
            "jo_year": 1990,
            "jo_number": "17",
        }
    finally:
        conn.close()

    log_lines = [json.loads(ln) for ln in log_path.read_text(encoding="utf-8").splitlines()]
    assert len(log_lines) == 3
    assert set(log_lines[0].keys()) == {
        "edition",
        "year",
        "number",
        "url",
        "status",
        "http_status",
        "size",
        "sha256",
        "attempts",
        "message",
    }

    # Second run is idempotent and writes no new DB rows
    report2 = collect(
        refs[:2],
        cfg,
        db_path=db_file,
        out_dir=out_dir,
        client=_FakeHttpClient({}),
        user_agent=ua,
        limiter=limiter,
        timeout_s=10.0,
        max_retries=1,
        log_path=None,
        repo_root=tmp_path,
        sleep=clock.sleep,
    )
    assert [line.status for line in report2.lines] == ["already_present", "already_present"]
    conn2 = connect(db_file)
    try:
        assert count_rows(conn2, "source_document") == 2
    finally:
        conn2.close()


def test_collect_dry_run_config_errors_and_circuit_breaker(tmp_path: Path) -> None:
    """Verify dry_run, config_problems refusal, 404 reset, and 3-failure circuit breaker."""
    bad_cfg = _make_valid_config(automatic_download_ok=False, terms_url="http://FILL.invalid")
    clock = _FakeClock()
    limiter = MinIntervalLimiter(0.0, clock=clock.now, sleep=clock.sleep)

    class _ExplodingClient:
        def get(self, url: str, *, headers: Mapping[str, str], timeout: float, stream: bool = True):
            raise AssertionError(f"Client must not be called in dry_run: {url}")

    with pytest.raises(CollectError) as exc_info:
        collect(
            [IssueRef("ar", 1990, 17)],
            bad_cfg,
            db_path=tmp_path / "never.sqlite",
            out_dir=tmp_path / "raw",
            client=_ExplodingClient(),
            user_agent="ua",
            limiter=limiter,
            timeout_s=5.0,
            max_retries=0,
            log_path=None,
            repo_root=tmp_path,
            dry_run=True,
        )
    assert "automatic_download_ok" in str(exc_info.value) and "FILL" in str(exc_info.value)

    cfg = _make_valid_config()
    dry_report = collect(
        [IssueRef("ar", 1990, 17)],
        cfg,
        db_path=tmp_path / "never.sqlite",
        out_dir=tmp_path / "raw",
        client=_ExplodingClient(),
        user_agent="ua",
        limiter=limiter,
        timeout_s=5.0,
        max_retries=0,
        log_path=tmp_path / "dry_log.jsonl",
        repo_root=tmp_path,
        dry_run=True,
    )
    assert len(dry_report.lines) == 1
    assert dry_report.lines[0].status == "planned"
    assert "https://example.invalid/ar/1990/A1990017.pdf" in dry_report.lines[0].message
    assert not (tmp_path / "never.sqlite").exists()

    # Circuit breaker: fail, fail, 404 (resets), fail, fail, fail -> stops before 7th issue
    db_file = tmp_path / "cb.sqlite"
    db_init(db_file)
    refs = [IssueRef("ar", 1990, n) for n in range(1, 8)]
    routes: dict[str, list[_FakeResponse | Exception]] = {
        "https://example.invalid/robots.txt": [_FakeResponse(404)],
        "https://example.invalid/ar/1990/A1990001.pdf": [_FakeResponse(403)],
        "https://example.invalid/ar/1990/A1990002.pdf": [_FakeResponse(403)],
        "https://example.invalid/ar/1990/A1990003.pdf": [_FakeResponse(404)],
        "https://example.invalid/ar/1990/A1990004.pdf": [_FakeResponse(403)],
        "https://example.invalid/ar/1990/A1990005.pdf": [_FakeResponse(403)],
        "https://example.invalid/ar/1990/A1990006.pdf": [_FakeResponse(403)],
        # 7th URL intentionally absent: must never be requested
    }
    cb_report = collect(
        refs,
        cfg,
        db_path=db_file,
        out_dir=tmp_path / "cb_raw",
        client=_FakeHttpClient(routes),
        user_agent="ua",
        limiter=limiter,
        timeout_s=5.0,
        max_retries=0,
        log_path=None,
        repo_root=tmp_path,
        sleep=clock.sleep,
    )
    assert (
        cb_report.stopped_reason
        == "site seems down or refusing: stopped after 3 consecutive failures"
    )
    assert [line.status for line in cb_report.lines] == [
        "failed",
        "failed",
        "not_found",
        "failed",
        "failed",
        "failed",
    ]
    assert not (tmp_path / "cb_raw").exists() or not list((tmp_path / "cb_raw").glob("*.pdf"))


def test_register_local_files_and_failures(tmp_path: Path) -> None:
    """register_local_files handles issues, extra manifest, skips, replay, and corrupt PDFs."""
    db_file = tmp_path / "local.sqlite"
    db_init(db_file)
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "A1990017.pdf").write_bytes(_make_pdf_bytes(1, _long_fake_lines()))
    (raw_dir / "F1990017.pdf").write_bytes(_make_pdf_bytes(1, ["FAKE french line"], pad_bytes=True))
    (raw_dir / "AConsti.pdf").write_bytes(_make_pdf_bytes(2, _long_fake_lines()))
    (raw_dir / "notes.pdf").write_bytes(_make_pdf_bytes(1, ["FAKE notes"], pad_bytes=True))

    manifest_path = tmp_path / "local_files.json"
    manifest_path.write_text(
        json.dumps(
            {
                "AConsti.pdf": {
                    "kind": "other",
                    "language": "ar",
                    "title": "FAKE Constitution",
                    "jo_year": 2020,
                    "jo_number": "82",
                }
            }
        ),
        encoding="utf-8",
    )

    first = register_local_files(db_file, raw_dir, extra_manifest=manifest_path, repo_root=tmp_path)
    assert [(r.file, r.status) for r in first] == [
        ("A1990017.pdf", "registered"),
        ("AConsti.pdf", "registered"),
        ("F1990017.pdf", "registered"),
        ("notes.pdf", "skipped"),
    ]
    assert "does not match an issue pattern" in first[3].message

    second = register_local_files(
        db_file, raw_dir, extra_manifest=manifest_path, repo_root=tmp_path
    )
    assert [(r.file, r.status) for r in second] == [
        ("A1990017.pdf", "already_registered"),
        ("AConsti.pdf", "already_registered"),
        ("F1990017.pdf", "already_registered"),
        ("notes.pdf", "skipped"),
    ]

    (raw_dir / "A1990018.pdf").write_text("not a pdf", encoding="utf-8")
    third = register_local_files(db_file, raw_dir, extra_manifest=manifest_path, repo_root=tmp_path)
    by_name = {r.file: r for r in third}
    assert by_name["A1990018.pdf"].status == "failed"


def test_committed_source_config_is_complete_and_has_no_placeholders() -> None:
    """Committed real source config is complete with no placeholders; example stays valid."""
    repo_root = Path(__file__).resolve().parents[3]
    real_cfg = load_source_config(repo_root / "data" / "manifests" / "joradp.sources.json")
    assert config_problems(real_cfg) == []
    assert real_cfg.base_url == "https://www.joradp.dz"
    forbidden = ("<", ">", "FILL", "TO BE FILLED")
    for field_name, value in real_cfg.model_dump().items():
        if isinstance(value, str):
            for marker in forbidden:
                assert marker not in value, (
                    f"Offending field {field_name}={value!r} contains {marker!r}"
                )

    example_cfg = load_source_config(
        repo_root / "data" / "manifests" / "joradp.sources.example.json"
    )
    assert config_problems(example_cfg) == []


def _write_unfilled_config(example_src: Path, dest: Path) -> Path:
    """Write a copy of example_src with FILL placeholders and downloads disabled.

    Inputs: example_src template path, dest output JSON path.
    Outputs: dest path written on disk.
    Example: _write_unfilled_config(example_src, tmp_path / "sources.unfilled.json")
    """
    fill_data = json.loads(example_src.read_text(encoding="utf-8"))
    fill_data.update(
        {
            "base_url": "FILL: base URL",
            "url_template_ar": "FILL: Arabic URL template",
            "url_template_fr": "FILL: French URL template",
            "licence": "FILL: licence summary",
            "terms_url": "FILL: terms URL",
            "terms_checked_on": None,
            "terms_summary": "FILL: terms review summary",
            "automatic_download_ok": False,
        }
    )
    dest.write_text(json.dumps(fill_data), encoding="utf-8")
    return dest


def test_cli_collect_and_register_local(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """CLI handles dry-run, fake client, missing contact, FILL config, bad spec, register-local."""
    repo_root = Path(__file__).resolve().parents[3]
    example_src = repo_root / "data" / "manifests" / "joradp.sources.example.json"
    tmp_cfg = tmp_path / "sources.example.json"
    tmp_cfg.write_text(example_src.read_text(encoding="utf-8"), encoding="utf-8")
    db_file = tmp_path / "cli.sqlite"

    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.delenv("COLLECT_CONTACT", raising=False)
    monkeypatch.setenv("COLLECT_MIN_INTERVAL_S", "1.0")
    get_settings.cache_clear()

    try:
        # 1. Dry run works even without COLLECT_CONTACT and creates no DB
        rc_dry = main(
            [
                "collect",
                "--issues",
                "1990:17",
                "--editions",
                "ar",
                "--config",
                str(tmp_cfg),
                "--out",
                str(tmp_path / "raw"),
                "--db",
                str(db_file),
                "--dry-run",
            ]
        )
        out_dry = capsys.readouterr().out
        assert rc_dry == 0
        assert "AR 1990/017 planned" in out_dry
        assert not db_file.exists()

        # 2. Missing COLLECT_CONTACT returns 2 with hint on real run
        rc_nocontact = main(
            ["collect", "--issues", "1990:17", "--config", str(tmp_cfg), "--db", str(db_file)]
        )
        out_nocontact = capsys.readouterr().out
        assert rc_nocontact == 2
        assert "COLLECT_CONTACT" in out_nocontact

        # 3. Real run with monkeypatched _make_client
        monkeypatch.setenv("COLLECT_CONTACT", "team@example.invalid")
        get_settings.cache_clear()
        pdf_bytes = _make_pdf_bytes(1, _long_fake_lines())
        target_url = "https://example.invalid/jo/ar/1990/A1990017.pdf"
        fake_client = _FakeHttpClient(
            {
                "https://example.invalid/robots.txt": [_FakeResponse(404)],
                target_url: [_FakeResponse(200, pdf_bytes, url=target_url)],
            }
        )
        monkeypatch.setattr(joradp_mod, "_make_client", lambda _s: fake_client)

        rc_real = main(
            [
                "collect",
                "--issues",
                "1990:17",
                "--editions",
                "ar",
                "--config",
                str(tmp_cfg),
                "--out",
                str(tmp_path / "raw"),
                "--db",
                str(db_file),
                "--log",
                str(tmp_path / "log.jsonl"),
            ]
        )
        out_real = capsys.readouterr().out
        assert rc_real == 0
        assert "AR 1990/017 downloaded (1 pages, text_layer) id=" in out_real
        assert "Summary: downloaded=1" in out_real

        # 4. Config with FILL returns 2 and lists problems
        fill_cfg = _write_unfilled_config(example_src, tmp_path / "sources.unfilled.json")
        rc_fill = main(["collect", "--issues", "1990:17", "--config", str(fill_cfg), "--dry-run"])
        out_fill = capsys.readouterr().out
        assert rc_fill == 2
        assert "FILL" in out_fill

        # 5. Bad --issues returns 2
        rc_bad = main(["collect", "--issues", "bad", "--config", str(tmp_cfg), "--dry-run"])
        capsys.readouterr()
        assert rc_bad == 2

        # 6. register-local prints one line per file
        (tmp_path / "raw" / "F1990017.pdf").write_bytes(
            _make_pdf_bytes(1, ["FAKE french"], pad_bytes=True)
        )
        rc_reg = main(
            [
                "register-local",
                "--raw",
                str(tmp_path / "raw"),
                "--extra",
                str(repo_root / "data" / "manifests" / "local_files.json"),
                "--db",
                str(db_file),
            ]
        )
        out_reg = capsys.readouterr().out
        assert rc_reg == 0
        assert "A1990017.pdf: already_registered" in out_reg
        assert "F1990017.pdf: registered" in out_reg
    finally:
        get_settings.cache_clear()


def test_robots_rfc9309_status_and_run_log(tmp_path: Path) -> None:
    """RFC 9309: 200 Disallow blocks, 4xx (not 429) allows + logs, 429/5xx/timeout refuses."""
    robots_url = "https://example.invalid/robots.txt"
    pdf_url = "https://example.invalid/ar/1990/A1990017.pdf"

    res_blk, *_ = _download_helper(
        tmp_path / "blk",
        {robots_url: [_FakeResponse(200, b"User-agent: *\nDisallow: /ar/\n")]},
    )
    assert res_blk.status == "blocked_by_robots"

    for code in (410, 403):
        checker = RobotsChecker(_FakeHttpClient({robots_url: [_FakeResponse(code)]}), "ua")
        assert checker.check(pdf_url) == (True, f"robots.txt absent (HTTP {code}) at {robots_url}")

    for item in (
        _FakeResponse(429),
        _FakeResponse(500),
        TimeoutError("timed out"),
        ConnectionError("refused"),
    ):
        sub_dir = tmp_path / f"err_{type(item).__name__}_{getattr(item, 'status_code', 'exc')}"
        res_err, cli_err, *_ = _download_helper(sub_dir, {robots_url: [item]})
        assert res_err.status == "robots_unavailable"
        assert [c[0] for c in cli_err.calls] == [robots_url]

    db_file = tmp_path / "log.sqlite"
    db_init(db_file)
    log_path = tmp_path / "collect_log.jsonl"
    pdf_bytes = _make_pdf_bytes(1, _long_fake_lines())
    clock = _FakeClock()
    report = collect(
        [IssueRef("ar", 1990, 17)],
        _make_valid_config(),
        db_path=db_file,
        out_dir=tmp_path / "raw_404",
        client=_FakeHttpClient(
            {
                robots_url: [_FakeResponse(404)],
                pdf_url: [_FakeResponse(200, pdf_bytes, url=pdf_url)],
            }
        ),
        user_agent="ua",
        limiter=MinIntervalLimiter(0.0, clock=clock.now, sleep=clock.sleep),
        timeout_s=5.0,
        max_retries=0,
        log_path=log_path,
        repo_root=tmp_path,
        sleep=clock.sleep,
    )
    assert [line.status for line in report.lines] == ["downloaded"]
    logged = json.loads(log_path.read_text(encoding="utf-8").splitlines()[0])
    assert f"robots.txt absent (HTTP 404) at {robots_url}" in logged["message"]
