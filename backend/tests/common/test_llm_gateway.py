"""Tests for the LLM gateway types, backends wiring and the gateway itself (Feature X1)."""

import pytest
from pydantic import ValidationError

from app.common.llm_types import BackendError, LLMError, LLMRequest, QuotaExhausted


@pytest.mark.parametrize("task", ["", "Ping", "1ping", "has-dash", "x" * 65, "has space"])
def test_request_rejects_bad_task_names(task: str) -> None:
    """Task names must match ^[a-z][a-z0-9_]{0,63}$."""
    with pytest.raises(ValidationError):
        LLMRequest(task=task, prompt="p")


def test_request_accepts_valid_task_names() -> None:
    """Boundary task names are accepted."""
    assert LLMRequest(task="a", prompt="p").task == "a"
    assert LLMRequest(task="a" + "b" * 63, prompt="p").task.startswith("ab")


def test_request_rejects_bad_values() -> None:
    """Empty prompt, temperature out of range and non-positive token cap are rejected."""
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="")
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="p", temperature=2.5)
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="p", temperature=-0.1)
    with pytest.raises(ValidationError):
        LLMRequest(task="t", prompt="p", max_output_tokens=0)


def test_request_defaults_and_immutability() -> None:
    """Defaults are as specified and the request is frozen."""
    req = LLMRequest(task="t", prompt="p")
    assert (req.system, req.temperature, req.max_output_tokens) == (None, 0.0, None)
    assert (req.prompt_version, req.refresh) == (None, False)
    with pytest.raises(ValidationError):
        req.prompt = "other"


def test_backend_error_attributes_and_str() -> None:
    """BackendError carries kind, message, code and retry_after_s; str() is the message."""
    err = BackendError("rate_limit", "slow down", code=429, retry_after_s=7.5)
    assert (err.kind, err.message, err.code, err.retry_after_s) == (
        "rate_limit",
        "slow down",
        429,
        7.5,
    )
    assert str(err) == "slow down"
    assert isinstance(err, LLMError)
    plain = BackendError("unknown", "x")
    assert plain.code is None
    assert plain.retry_after_s is None


def test_error_hierarchy() -> None:
    """Gateway exceptions all derive from LLMError and carry backend_calls."""
    assert issubclass(QuotaExhausted, LLMError)
    assert QuotaExhausted("q", backend_calls=4).backend_calls == 4
