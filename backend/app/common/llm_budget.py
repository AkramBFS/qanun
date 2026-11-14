"""Token estimate and per-minute budget limiter for the LLM gateway (Feature X1).

The course limits are about 8000 tokens per minute and 30 requests per minute.
Everything here is local arithmetic: no network, no model, injectable clock.
"""

import math
import threading
from collections.abc import Callable
from dataclasses import dataclass

from app.common.llm_types import PromptTooLarge

_WINDOW_S = 60.0
_ARABIC_RANGES = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)


def _is_arabic(char: str) -> bool:
    """Return True when the character is in one of the Arabic Unicode blocks."""
    code = ord(char)
    return any(low <= code <= high for low, high in _ARABIC_RANGES)


# @feature X1  estimate_tokens - conservative token estimate of a text
# @tests   backend/tests/common/test_llm_budget.py
# @demo    make demo F=X1
def estimate_tokens(text: str) -> int:
    """Estimate how many tokens a text costs (a conservative guard, not an exact count).

    Rule: Arabic characters count 1 token per 1.8 characters, every other character
    1 token per 3.0 characters; the result is rounded up and is at least 1.

    Inputs: text. Outputs: 0 for empty text, else an integer >= 1.
    Example: estimate_tokens("abc") -> 1
    """
    if not text:
        return 0
    arabic = sum(1 for char in text if _is_arabic(char))
    other = len(text) - arabic
    return max(1, math.ceil(arabic / 1.8 + other / 3.0))


@dataclass
class _Entry:
    """One registered call: id, start time and token count (private)."""

    entry_id: int
    start: float
    tokens: int


# @feature X1  BudgetLimiter - spaces calls and keeps tokens per minute under a limit
# @tests   backend/tests/common/test_llm_budget.py
# @demo    make demo F=X1
class BudgetLimiter:
    """Thread-safe limiter: minimum interval between starts and a tokens-per-minute cap.

    Inputs: min_interval_s, tpm_limit, an injectable clock and an injectable sleep.
    Outputs: acquire() sleeps as long as needed, registers the call and returns
        (entry_id, seconds_waited); settle() replaces the estimate by the real count.
    Example: BudgetLimiter(2.5, 7000, time.monotonic, time.sleep).acquire(500)
    """

    def __init__(
        self,
        min_interval_s: float,
        tpm_limit: int,
        clock: Callable[[], float],
        sleep: Callable[[float], None],
    ) -> None:
        self._min_interval_s = min_interval_s
        self._tpm_limit = tpm_limit
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._entries: list[_Entry] = []
        self._last_start: float | None = None
        self._next_id = 1

    def _forget_old(self, now: float) -> None:
        """Drop entries that started a full window (60 s) ago or earlier."""
        self._entries = [e for e in self._entries if now - e.start < _WINDOW_S]

    def _interval_wait(self, now: float) -> float:
        """Seconds to wait so that two starts are at least min_interval_s apart."""
        if self._last_start is None:
            return 0.0
        return max(0.0, self._last_start + self._min_interval_s - now)

    def _token_wait(self, now: float, need: int) -> float:
        """Seconds until enough old entries expire for `need` tokens to fit."""
        used = sum(e.tokens for e in self._entries)
        if used + need <= self._tpm_limit:
            return 0.0
        freed = 0
        for entry in self._entries:
            freed += entry.tokens
            if used - freed + need <= self._tpm_limit:
                return max(0.0, entry.start + _WINDOW_S - now)
        return 0.0

    # @feature X1  BudgetLimiter.acquire - wait for interval and token budget, then register
    # @tests   backend/tests/common/test_llm_budget.py
    # @demo    make demo F=X1
    def acquire(self, need_tokens: int) -> tuple[int, float]:
        """Wait until a call of need_tokens may start, register it, return (id, waited).

        Raises PromptTooLarge when need_tokens alone is above the per-minute limit.
        Example: limiter.acquire(400) -> (1, 0.0)
        """
        if need_tokens > self._tpm_limit:
            raise PromptTooLarge(
                f"This call needs about {need_tokens} tokens, more than the per-minute "
                f"budget of {self._tpm_limit}: shorten or split it."
            )
        waited = 0.0
        with self._lock:
            while True:
                now = self._clock()
                self._forget_old(now)
                wait_s = max(self._interval_wait(now), self._token_wait(now, need_tokens))
                if wait_s > 0:
                    self._sleep(wait_s)
                    waited += wait_s
                    continue
                entry = _Entry(self._next_id, now, need_tokens)
                self._next_id += 1
                self._entries.append(entry)
                self._last_start = now
                return entry.entry_id, waited

    # @feature X1  BudgetLimiter.settle - replace an estimate by the actual token count
    # @tests   backend/tests/common/test_llm_budget.py
    # @demo    make demo F=X1
    def settle(self, entry_id: int, actual_tokens: int) -> None:
        """Replace the token count of a registered call; an unknown id is ignored.

        Example: limiter.settle(1, 120)
        """
        with self._lock:
            for entry in self._entries:
                if entry.entry_id == entry_id:
                    entry.tokens = actual_tokens
                    return
