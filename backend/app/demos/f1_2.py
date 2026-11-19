"""Console demo for Feature F1.2 (polite JORADP collection and idempotent registration)."""

from __future__ import annotations

import tempfile
from collections import Counter
from collections.abc import Iterator, Mapping
from pathlib import Path

import pymupdf

from app.common.migrate import db_init
from app.f1_collect.joradp import (
    CollectReport,
    IssueRef,
    MinIntervalLimiter,
    SourceConfig,
    collect,
)


class _DemoResponse:
    """In-process fake HTTP response for the offline F1.2 demo."""

    def __init__(self, status_code: int, body: bytes, url: str) -> None:
        self.status_code = status_code
        self.url = url
        self.headers: dict[str, str] = {}
        self._body = body

    def iter_content(self, chunk_size: int) -> Iterator[bytes]:
        for start in range(0, len(self._body), chunk_size):
            yield self._body[start : start + chunk_size]

    def close(self) -> None:
        return None


class _DemoClient:
    """In-process fake HTTP client serving canned FAKE PDFs and one 404."""

    def __init__(self, routes: Mapping[str, tuple[int, bytes]]) -> None:
        self._routes = dict(routes)

    def get(
        self, url: str, *, headers: Mapping[str, str], timeout: float, stream: bool = True
    ) -> _DemoResponse:
        status, body = self._routes.get(url, (404, b""))
        return _DemoResponse(status, body, url)


def _fake_pdf(label: str) -> bytes:
    """Build a tiny FAKE PDF document in memory exceeding 1024 bytes."""
    doc = pymupdf.open()
    page = doc.new_page()
    for i in range(14):
        page.insert_text((50, 72 + i * 16), f"FAKE {label} demo line {i + 1} (offline only)")
    data = doc.tobytes(deflate=False)
    doc.close()
    return data


def _demo_config() -> SourceConfig:
    """Build a FAKE example SourceConfig pointing to example.invalid."""
    return SourceConfig(
        name="JORADP (FAKE demo)",
        base_url="https://example.invalid",
        url_template_ar="https://example.invalid/ar/{year}/{filename}",
        url_template_fr="https://example.invalid/fr/{year}/{filename}",
        licence="FAKE demo licence",
        terms_url="https://example.invalid/terms",
        terms_checked_on="2026-01-01",
        terms_summary="FAKE terms for offline demo.",
        automatic_download_ok=True,
    )


def _print_report(title: str, report: CollectReport) -> None:
    """Print each collect line and status counts for one demo pass."""
    print(title)
    for line in report.lines:
        extra = f"({line.pages} pages, {line.extraction_method}) id={line.source_document_id}"
        info = extra if line.source_document_id is not None else f"({line.message})"
        tag = f"{line.ref.edition.upper()} {line.ref.year}/{line.ref.number:03d}"
        print(f"  {tag} {line.status} {info}")
    counts = Counter(line.status for line in report.lines)
    print("  Counts:", ", ".join(f"{k}={counts[k]}" for k in sorted(counts)))


def _demo_routes() -> dict[str, tuple[int, bytes]]:
    """Build in-process FAKE HTTP responses for 3 PDFs and one 404."""
    return {
        "https://example.invalid/robots.txt": (200, b"User-agent: *\nAllow: /\n"),
        "https://example.invalid/ar/1990/A1990017.pdf": (200, _fake_pdf("A1990017")),
        "https://example.invalid/fr/1990/F1990017.pdf": (200, _fake_pdf("F1990017")),
        "https://example.invalid/ar/1991/A1991068.pdf": (200, _fake_pdf("A1991068")),
        "https://example.invalid/fr/1991/F1991068.pdf": (404, b""),
    }


def _run_pass(
    label: str,
    pass_issues: list[IssueRef],
    cfg: SourceConfig,
    client: _DemoClient,
    root: Path,
) -> None:
    """Run one collect pass against the temporary demo directory and database."""
    limiter = MinIntervalLimiter(0.0, clock=lambda: 0.0, sleep=lambda _s: None)
    ua = "JurideazorStudentProject/0.1 (demo; contact: demo@example.invalid)"
    rep = collect(
        pass_issues,
        cfg,
        db_path=root / "demo_f1_2.sqlite",
        out_dir=root / "raw",
        client=client,
        user_agent=ua,
        limiter=limiter,
        timeout_s=5.0,
        max_retries=0,
        log_path=root / "collect.jsonl",
        repo_root=root,
        sleep=lambda _s: None,
    )
    _print_report(label, rep)


def main() -> int:
    """Run two offline collect passes (initial + idempotent replay) in a temp folder."""
    print("=== [Jurideazor] Feature F1.2 Demo: Polite JORADP Collector ===")
    cfg = _demo_config()
    issues = [
        IssueRef("ar", 1990, 17),
        IssueRef("fr", 1990, 17),
        IssueRef("ar", 1991, 68),
        IssueRef("fr", 1991, 68),
    ]
    client = _DemoClient(_demo_routes())
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        db_init(root / "demo_f1_2.sqlite")
        _run_pass("Pass 1 (3 PDFs + 1 404):", issues, cfg, client, root)
        _run_pass("Pass 2 (idempotent):", issues[:3], cfg, client, root)
    print("F1.2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
