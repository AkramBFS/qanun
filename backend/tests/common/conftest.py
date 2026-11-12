"""Shared fixtures for backend/tests/common."""

from pathlib import Path

import pytest

from app.common.migrate import db_init


class FakeClock:
    """Deterministic clock: sleep(seconds) advances time and records every sleep."""

    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        """Return the current fake time in seconds."""
        return self.t

    def sleep(self, seconds: float) -> None:
        """Advance the fake time and record the requested sleep."""
        self.sleeps.append(seconds)
        self.t += seconds


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """A fresh SQLite file with every migration applied."""
    path = tmp_path / "gateway.sqlite"
    db_init(path)
    return path
