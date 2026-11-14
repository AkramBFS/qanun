"""Shared assertion helpers for signature and stub contract tests."""

import inspect
from typing import Any


def assert_params(func: Any, expected: list[str]) -> None:
    """Assert that callable func has exact parameter names (excluding 'self') in order."""
    sig = inspect.signature(func)
    actual = [name for name in sig.parameters if name != "self"]
    assert actual == expected
