"""Console demo for Feature X1 (LLM gateway, prompt loader, cache, repair, retries, stats)."""

import tempfile
from pathlib import Path

from pydantic import BaseModel

from app.common.db import connect
from app.common.llm_backends import FakeBackend, FlakyBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import BackendError, LLMRequest, PromptTooLarge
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


def _demo_prompt_and_cache(root: Path, db_path: Path) -> LLMGateway:
    """Steps 2-4: prompt loading, text caching, JSON repair, and zero-call replay."""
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

    json_req = LLMRequest(task="demo_json", prompt="Check status")
    jr = gw.generate_json(json_req, _DemoAnswer)
    print(f"4) JSON repair: backend_calls={jr.backend_calls}, parsed={jr.parsed}")
    replay = gw.generate_json(json_req, _DemoAnswer)
    print(f"   replay: backend_calls={replay.backend_calls}, cached={replay.cached}")
    return gw


def _demo_retry_and_stats(db_path: Path, gw: LLMGateway) -> None:
    """Steps 5-6: retry backoff demonstration and DB statistics output."""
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


def _demo_prompt_too_large(db_path: Path) -> None:
    """Step 7: show PromptTooLarge guard on an oversized FAKE prompt."""
    gw_size = LLMGateway(FakeBackend(), db_path=db_path)
    long_prompt = "FAKE " * 3000
    try:
        gw_size.generate_text(LLMRequest(task="demo_large", prompt=long_prompt))
    except PromptTooLarge as exc:
        print(f"7) PromptTooLarge guard: {str(exc)[:90]}...")


def main() -> int:
    """Run offline 7-step demonstration of the LLM gateway and clean up temp storage."""
    print("=== [Jurideazor] Feature X1 Demo: LLM Gateway ===")
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)
        db_path = root / "demo_x1.sqlite"
        db_init(db_path)
        print(f"1) Initialized temp SQLite database: {db_path.name}")
        gw = _demo_prompt_and_cache(root, db_path)
        _demo_retry_and_stats(db_path, gw)
        _demo_prompt_too_large(db_path)
    print("Temporary demo DB removed cleanly.")
    print("X1 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
