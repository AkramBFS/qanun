"""Model backends for the LLM gateway: protocol, fake, flaky (Feature X1).

The real Gemini adapter is added in the same module; the SDK is imported lazily
inside GeminiBackend.__init__ and nowhere else.
"""

import hashlib
import json
import math
import threading
from collections.abc import Callable, Mapping
from typing import Any, Protocol

from pydantic import BaseModel

from app.common.llm_types import (
    BackendError,
    FakeResponseMissing,
    LLMRequest,
    RawResponse,
)


# @feature X1  LLMBackend - protocol every model backend implements
# @tests   backend/tests/common/test_llm_backends.py
# @demo    make demo F=X1
class LLMBackend(Protocol):
    """Interface of a model backend.

    Attributes:
        mode: 'fake' or 'real'.
        model: Model identifier reported in logs and part of the cache key.

    Methods:
        complete(request, json_schema=...): one call; json_schema is not None exactly
        when the caller wants JSON.

    Example:
        >>> backend = FakeBackend()
        >>> backend.mode
        'fake'
    """

    mode: str
    model: str

    # @feature X1  LLMBackend.complete - perform one model call
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def complete(self, request: LLMRequest, *, json_schema: type[BaseModel] | None) -> RawResponse:
        """Perform one model call and return the raw text with token counts."""
        ...


def _resolve_node(node: dict[str, Any], defs: dict[str, Any], active: tuple[str, ...]) -> object:
    """Build an example for one schema node (see example_from_schema)."""
    if "$ref" in node:
        name = str(node["$ref"]).split("/")[-1]
        if name in active:
            return None
        return _resolve_node(defs.get(name, {}), defs, (*active, name))
    for key in ("default", "const"):
        if key in node:
            return node[key]
    if "enum" in node:
        return node["enum"][0] if node["enum"] else None
    for key in ("anyOf", "oneOf", "allOf"):
        if key in node:
            return _example_from_branches(node[key], defs, active, first_only=key == "allOf")
    return _example_by_type(node, defs, active)


def _example_from_branches(
    branches: list[Any], defs: dict[str, Any], active: tuple[str, ...], *, first_only: bool
) -> object:
    """Use the first usable branch of anyOf/oneOf/allOf (a null branch is skipped)."""
    for branch in branches:
        if first_only or branch != {"type": "null"}:
            return _resolve_node(branch, defs, active)
    return None


def _example_string(node: dict[str, Any]) -> str:
    """Return a minimal valid string for a string schema node."""
    fmt = node.get("format")
    if fmt == "date":
        return "2000-01-01"
    if fmt == "date-time":
        return "2000-01-01T00:00:00Z"
    min_length = node.get("minLength", 0)
    return "x" * min_length if min_length > 4 else "fake"


def _example_number(node: dict[str, Any], *, as_float: bool = False) -> int | float:
    """Return the smallest simple integer or float allowed by minimum bounds, else 0."""
    if "minimum" in node:
        return float(node["minimum"]) if as_float else int(math.ceil(float(node["minimum"])))
    if "exclusiveMinimum" in node:
        raw = float(node["exclusiveMinimum"])
        return raw + 1.0 if as_float else int(math.floor(raw)) + 1
    return 0.0 if as_float else 0


def _example_by_type(node: dict[str, Any], defs: dict[str, Any], active: tuple[str, ...]) -> object:
    """Build an example from the JSON Schema 'type' keyword."""
    kind = node.get("type")
    if kind == "object":
        props = node.get("properties", {})
        return {key: _resolve_node(sub, defs, active) for key, sub in props.items()}
    if kind == "array":
        count = node.get("minItems", 0)
        return [_resolve_node(node.get("items", {}), defs, active) for _ in range(count)]
    if kind == "string":
        return _example_string(node)
    if kind == "integer":
        return _example_number(node, as_float=False)
    if kind == "number":
        return _example_number(node, as_float=True)
    if kind == "boolean":
        return False
    return None


# @feature X1  example_from_schema - minimal valid instance of a JSON Schema
# @tests   backend/tests/common/test_llm_backends.py
# @demo    make demo F=X1
def example_from_schema(schema: dict[str, Any]) -> object:
    """Build a minimal valid instance from a pydantic model_json_schema() dictionary.

    Order of rules: $ref (with recursion guard), default, const, enum, anyOf/oneOf
    (first non-null branch), then the type: object (every property), array (minItems
    items), string, integer, number, boolean, null. Unknown schemas give None.
    allOf is treated like a single wrapper (first element).

    Inputs: a JSON Schema dict that may contain '$defs'.
    Outputs: a JSON-compatible value.
    Example: example_from_schema({'type': 'integer', 'minimum': 5}) -> 5
    """
    return _resolve_node(schema, schema.get("$defs", {}), ())


# @feature X1  FakeBackend - offline deterministic backend for tests and demos
# @tests   backend/tests/common/test_llm_backends.py
# @demo    make demo F=X1
class FakeBackend:
    """Deterministic backend that never touches the network.

    Inputs:
        scripted: Optional task -> str | list[str] | callable(request) -> str.
            A str answers every time, a list is consumed in order, a callable
            receives the request.
        strict: When True an unscripted task raises FakeResponseMissing.

    Attributes: mode 'fake', model 'fake-model', calls (every request received).

    Example:
        >>> FakeBackend({"t": "hi"}).complete(LLMRequest(task="t", prompt="p"),
        ...                                   json_schema=None).text
        'hi'
    """

    mode = "fake"
    model = "fake-model"

    def __init__(
        self,
        scripted: Mapping[str, str | list[str] | Callable[[LLMRequest], str]] | None = None,
        strict: bool = False,
    ) -> None:
        self._scripted: dict[str, Any] = {
            task: list(entry) if isinstance(entry, list) else entry
            for task, entry in (scripted or {}).items()
        }
        self._strict = strict
        self._lock = threading.Lock()
        self.calls: list[LLMRequest] = []

    def _scripted_text(self, request: LLMRequest) -> str | None:
        """Return the scripted text for the request's task, or None if unscripted."""
        if request.task not in self._scripted:
            return None
        entry = self._scripted[request.task]
        if isinstance(entry, str):
            return entry
        if callable(entry):
            return str(entry(request))
        with self._lock:
            if not entry:
                raise FakeResponseMissing(f"scripted responses exhausted for task {request.task!r}")
            return str(entry.pop(0))

    def _default_text(self, request: LLMRequest, json_schema: type[BaseModel] | None) -> str:
        """Return the default answer: stable text, or a minimal valid JSON object."""
        if self._strict:
            raise FakeResponseMissing(f"no scripted response for task {request.task!r}")
        if json_schema is not None:
            example = example_from_schema(json_schema.model_json_schema())
            return json.dumps(example, ensure_ascii=False)
        digest = hashlib.sha256(request.prompt.encode("utf-8")).hexdigest()[:12]
        return f"[FAKE:{request.task}] {digest}"

    # @feature X1  FakeBackend.complete - return scripted or schema-derived fake output
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def complete(self, request: LLMRequest, *, json_schema: type[BaseModel] | None) -> RawResponse:
        """Answer from the script or the default; record the request.

        Inputs: request and optional JSON schema class.
        Outputs: RawResponse with token estimates (whitespace-split word counts).
        Example: FakeBackend().complete(req, json_schema=None).tokens_in
        """
        with self._lock:
            self.calls.append(request)
        text = self._scripted_text(request)
        if text is None:
            text = self._default_text(request, json_schema)
        return RawResponse(
            text=text,
            tokens_in=len(request.prompt.split()),
            tokens_out=len(text.split()),
        )


# @feature X1  FlakyBackend - wraps a backend and fails the first calls on purpose
# @tests   backend/tests/common/test_llm_backends.py
# @demo    make demo F=X1
class FlakyBackend:
    """Raise scripted BackendError objects first, then delegate to the inner backend.

    Inputs: inner backend and the list of errors to raise, one per call, in order.
    Attributes: mode and model (copied from inner), calls_made (every call counted).
    Example: FlakyBackend(FakeBackend(), [BackendError("server", "down")])
    """

    def __init__(self, inner: LLMBackend, failures: list[BackendError]) -> None:
        self.mode = inner.mode
        self.model = inner.model
        self._inner = inner
        self._failures = list(failures)
        self._lock = threading.Lock()
        self.calls_made = 0

    # @feature X1  FlakyBackend.complete - fail scripted times then delegate
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def complete(self, request: LLMRequest, *, json_schema: type[BaseModel] | None) -> RawResponse:
        """Raise the next scripted error, or delegate once the errors are used up.

        Inputs: request and optional JSON schema class.
        Outputs: the inner backend's RawResponse.
        Example: flaky.complete(req, json_schema=None)
        """
        with self._lock:
            index = self.calls_made
            self.calls_made += 1
        if index < len(self._failures):
            raise self._failures[index]
        return self._inner.complete(request, json_schema=json_schema)
