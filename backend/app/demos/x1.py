"""Console demo for Feature X1 (LLM gateway, prompt loader, cache, repair, retries, stats)."""

import tempfile
from pathlib import Path

from pydantic import BaseModel

from app.common.db import connect
from app.common.llm_backends import FakeBackend, FlakyBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import BackendError, LLMRequest
from app.common.migrate import db_init
from app.common.prompts import load_prompt, prompt_label, render_prompt
from app.common.repository import llm_call_stats


class _DemoAnswer(BaseModel):
    topic: str
    status: str


class _DemoClock:
    """Instant deterministic clock for backoff demonstration."""

    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


def _run_demo(root: Path) -> None:
    """Execute the 6 demo steps inside a disposable directory."""
    db_path = root / "demo_x1.sqlite"
    db_init(db_path)
    print(f"1) Initialized temp SQLite database: {db_path.name}")

    prompts_dir = root / "prompts"
    prompts_dir.mkdir()
    (prompts_dir / "demo_check.v1.txt").write_text(
        "Summarize topic={{topic}} conservatively.\n", encoding="utf-8"
    )
    rendered = render_prompt(
        load_prompt("demo_check", 1, prompts_dir=prompts_dir),
        topic="fake_demo_topic",
    )
    ver = prompt_label("demo_check", 1)
    print(f"2) Loaded and rendered prompt {ver}: {rendered.strip()!r}")

    backend = FakeBackend(
        {
            "demo_text": "Synthetic offline text response.",
            "demo_json": ["{not valid json"],
            "demo_json_repair": ['{"topic": "fake_demo_topic", "status": "ok"}'],
        }
    )
    gw = LLMGateway(backend, db_path=db_path)
    r1 = gw.generate_text(LLMRequest(task="demo_text", prompt=rendered, prompt_version=ver))
    r2 = gw.generate_text(LLMRequest(task="demo_text", prompt=rendered, prompt_version=ver))
    print(
        f"3) Text cache miss/hit: calls=({r1.backend_calls}, {r2.backend_calls}), "
        f"cached=({r1.cached}, {r2.cached})"
    )

    jr = gw.generate_json(LLMRequest(task="demo_json", prompt="Check status"), _DemoAnswer)
    print(f"4) JSON repair: backend_calls={jr.backend_calls}, parsed={jr.parsed}")

    clock = _DemoClock()
    flaky = FlakyBackend(
        FakeBackend({"demo_retry": "Recovered after rate limits"}),
        [BackendError("rate_limit", "429-1"), BackendError("rate_limit", "429-2")],
    )
    gw_retry = LLMGateway(
        flaky, db_path=db_path, sleep=clock.sleep, clock=clock.now, rand=lambda: 1.0
    )
    rr = gw_retry.generate_text(LLMRequest(task="demo_retry", prompt="Retry check"))
    print(f"5) Retry policy: backend_calls={rr.backend_calls}, sleeps={clock.sleeps}")

    conn = connect(db_path)
    try:
        rows = llm_call_stats(conn)
    finally:
        conn.close()
    print(f"6) Gateway in-memory stats: {gw.stats()}")
    print(f"   DB llm_call_stats rows ({len(rows)}): {rows}")


def main() -> int:
    """Run offline 6-step demonstration of the LLM gateway and clean up temp storage."""
    print("=== [Jurideazor] Feature X1 Demo: LLM Gateway ===")
    with tempfile.TemporaryDirectory() as tmp_dir:
        _run_demo(Path(tmp_dir))
    print("Temporary demo DB removed cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
