"""Tests for the token estimate and the budget limiter (Feature X1)."""

import pytest

from app.common.llm_budget import BudgetLimiter, estimate_tokens
from app.common.llm_types import PromptTooLarge
from tests.common.conftest import FakeClock

ARABIC_LETTER = "\u0627"  # ARABIC LETTER ALEF, used only to build FAKE samples


def test_estimate_tokens_empty_and_minimum() -> None:
    """Empty text costs 0 tokens; any non-empty text costs at least 1."""
    assert estimate_tokens("") == 0
    assert estimate_tokens("a") == 1


def test_estimate_tokens_french_sample() -> None:
    """Non-Arabic text costs one token per 3 characters, rounded up."""
    sample = "Bonjour, ceci est un exemple FAKE."
    assert len(sample) == 34
    assert estimate_tokens(sample) == 12
    assert estimate_tokens("a" * 18) == 6


def test_estimate_tokens_arabic_costs_more_per_character() -> None:
    """Arabic text costs one token per 1.8 characters: more than French of equal length."""
    french = "a" * 18
    arabic = ARABIC_LETTER * 18
    assert estimate_tokens(arabic) == 10
    assert estimate_tokens(arabic) > estimate_tokens(french)


def test_estimate_tokens_mixed_text() -> None:
    """Mixed text adds the Arabic part and the other part before rounding up."""
    assert estimate_tokens("abc" + ARABIC_LETTER * 9) == 6


def test_limiter_interval_only() -> None:
    """With a 2.5 s interval, three acquires wait 0.0, 2.5 and 2.5 seconds."""
    clock = FakeClock()
    limiter = BudgetLimiter(2.5, 7000, clock.now, clock.sleep)
    waits = [limiter.acquire(10)[1] for _ in range(3)]
    assert waits == [0.0, 2.5, 2.5]
    assert clock.t == 5.0


def test_limiter_tokens_wait_for_the_window() -> None:
    """The third 400-token call under a 1000-token limit waits exactly 60 seconds."""
    clock = FakeClock()
    limiter = BudgetLimiter(0.0, 1000, clock.now, clock.sleep)
    assert limiter.acquire(400)[1] == 0.0
    assert limiter.acquire(400)[1] == 0.0
    assert limiter.acquire(400)[1] == 60.0
    assert clock.sleeps == [60.0]


def test_limiter_settle_frees_tokens() -> None:
    """Settling the first call at 100 tokens lets the third call start at once."""
    clock = FakeClock()
    limiter = BudgetLimiter(0.0, 1000, clock.now, clock.sleep)
    first_id, _ = limiter.acquire(400)
    limiter.acquire(400)
    limiter.settle(first_id, 100)
    limiter.settle(9999, 5)  # unknown id: ignored
    assert limiter.acquire(400)[1] == 0.0
    assert clock.sleeps == []


def test_limiter_forgets_entries_older_than_a_minute() -> None:
    """Calls that started 61 seconds ago no longer count against the budget."""
    clock = FakeClock()
    limiter = BudgetLimiter(0.0, 1000, clock.now, clock.sleep)
    limiter.acquire(900)
    clock.t = 61.0
    assert limiter.acquire(900)[1] == 0.0


def test_limiter_need_above_limit_raises() -> None:
    """A single call larger than the per-minute limit can never run."""
    clock = FakeClock()
    limiter = BudgetLimiter(0.0, 1000, clock.now, clock.sleep)
    with pytest.raises(PromptTooLarge):
        limiter.acquire(1001)
    assert clock.sleeps == []
