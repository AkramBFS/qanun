"""Pytest configuration and shared test fixtures."""

import os
import re

import pytest
from fastapi.testclient import TestClient

# Ensure test suite runs offline with fake LLM mode
os.environ["LLM_MODE"] = "fake"

from app.f2_structure.normalize import Line
from app.main import create_app

_PAGE_MARKER_RE = re.compile(r"^===\s*page\s+(\d+)\s*===", re.IGNORECASE)


def make_lines_from_text(text: str) -> list[Line]:
    """Build Line list from multi-line text interpreting '=== page N ===' markers."""
    lines: list[Line] = []
    page = 1
    for raw in text.splitlines():
        stripped = raw.strip()
        m = _PAGE_MARKER_RE.match(stripped)
        if m:
            page = int(m.group(1))
            continue
        lines.append(Line(text=stripped, page=page))
    return lines


@pytest.fixture
def client() -> TestClient:
    """Fixture providing a FastAPI TestClient."""
    app = create_app()
    return TestClient(app)
