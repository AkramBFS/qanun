"""Model backends for the LLM gateway: protocol, fake, flaky and Groq (Feature X1).

The real adapter talks to the Groq OpenAI-compatible HTTP API with `requests`, which is
imported lazily inside GroqBackend.__init__ and nowhere else.
"""

import hashlib
import importlib
import json
import math
import re
import threading
from collections.abc import Callable, Mapping
from typing import Any, Protocol

from pydantic import BaseModel

from app.common.llm_types import (
    BackendError,
    FakeResponseMissing,
    LLMConfigError,
    LLMRequest,
    RawResponse,
)

FAKE_MODEL_NAME = "fake-model"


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

    # @feature X1  LLMBackend.cache_options - backend settings that change the answer
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def cache_options(self) -> dict[str, Any]:
        """Return the backend options that belong in the cache key (empty for the fake)."""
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
    if str(node.get("title", "")).lower().endswith("language"):
        return "fr"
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
        mode: The mode reported to the gateway ('fake', or 'real' to test real-mode guards).

    Attributes: mode ('fake' by default; tests may pass 'real'), model 'fake-model',
        calls (every request received).

    Example:
        >>> FakeBackend({"t": "hi"}).complete(LLMRequest(task="t", prompt="p"),
        ...                                   json_schema=None).text
        'hi'
    """

    mode = "fake"
    model = FAKE_MODEL_NAME

    def __init__(
        self,
        scripted: Mapping[str, str | list[str] | Callable[[LLMRequest], str]] | None = None,
        strict: bool = False,
        mode: str = "fake",
    ) -> None:
        self.mode = mode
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

    # @feature X1  FakeBackend.cache_options - the fake has no options that change answers
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def cache_options(self) -> dict[str, Any]:
        """Return an empty dict: the fake backend has no cache-relevant options."""
        return {}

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

    # @feature X1  FlakyBackend.cache_options - same options as the inner backend
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def cache_options(self) -> dict[str, Any]:
        """Return the inner backend's cache options."""
        return self._inner.cache_options()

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


# @feature X1  CacheOnlyBackend - offline backend that refuses uncached live model calls
# @tests   backend/tests/common/test_llm_backends.py
# @demo    make demo F=X1
class CacheOnlyBackend:
    """Offline backend for cache-only replay without network calls or API keys.

    Inputs:
        model: Model identifier matching the cache entries to replay.
        cache_options: Backend cache options dict matching the original real backend.
        mode: Reported backend mode ('real' by default to match real cache keys).

    Outputs:
        CacheOnlyBackend instance; complete() always raises BackendError('quota_daily').

    Example:
        >>> b = CacheOnlyBackend("openai/gpt-oss-120b")
        >>> b.cache_options()
        {}
    """

    def __init__(
        self,
        model: str,
        *,
        cache_options: Mapping[str, Any] | None = None,
        mode: str = "real",
    ) -> None:
        self.model = model
        self.mode = mode
        self._cache_options = dict(cache_options or {})

    # @feature X1  CacheOnlyBackend.cache_options - options matching original cached keys
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def cache_options(self) -> dict[str, Any]:
        """Return a copy of the configured cache options."""
        return dict(self._cache_options)

    # @feature X1  CacheOnlyBackend.complete - fails fast on cache miss without network
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def complete(self, request: LLMRequest, *, json_schema: type[BaseModel] | None) -> RawResponse:
        """Refuse any live backend call when replaying offline from llm_cache."""
        _ = request, json_schema
        raise BackendError(
            "quota_daily",
            "Offline cache replay miss: response not in llm_cache and live calls are disabled.",
        )


_WAIT_RE = re.compile(
    r"\bin\s+(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m(?!s))?(\d+(?:\.\d+)?)(ms|s)\b",
    re.IGNORECASE,
)
_DAILY_RE = re.compile(r"per day|\bTPD\b|\bRPD\b", re.IGNORECASE)


def _parse_wait_seconds(text: str) -> float | None:
    """Read a wait such as 'in 7.54s', 'in 1m5.2s' or 'in 450ms' from a message.

    Inputs: provider error text. Outputs: seconds as a float, or None when absent.
    Example: _parse_wait_seconds("Please try again in 1m5.2s") -> 65.2
    """
    match = _WAIT_RE.search(text)
    if match is None:
        return None
    hours, minutes, number, unit = match.groups()
    value = float(number) / 1000.0 if unit.lower() == "ms" else float(number)
    return value + 60.0 * float(minutes or 0) + 3600.0 * float(hours or 0)


def _error_message(body_text: str) -> str:
    """Return error.message of a JSON error body, else the raw body text."""
    try:
        data = json.loads(body_text)
    except ValueError:
        return body_text
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict) and isinstance(error.get("message"), str):
        return error["message"]
    return body_text


def _header_seconds(headers: Mapping[str, Any] | None, name: str) -> float | None:
    """Read a header (case-insensitive) as positive float seconds, else None."""
    for key, raw in (headers or {}).items():
        if str(key).lower() == name:
            try:
                value = float(raw)
            except (TypeError, ValueError):
                return None
            return value if value > 0 else None
    return None


def _redact(text: str, api_key: str) -> str:
    """Replace the API key by [REDACTED] (nothing to do for an empty key)."""
    return text.replace(api_key, "[REDACTED]") if api_key else text


def _classify_http(
    status: int, headers: Mapping[str, Any] | None, body_text: str, api_key: str
) -> BackendError:
    """Map an HTTP error status to a typed BackendError (key redacted, 500 characters max).

    Rules in order: 429 mentioning a daily limit is 'quota_daily'; other 429 is
    'rate_limit' (wait from the retry-after header, else from the message); 408 and 5xx
    are 'server'; any other 4xx is 'client'; anything else is 'unknown'.
    Example: _classify_http(503, {}, 'down', 'k').kind -> 'server'
    """
    message = _error_message(body_text)
    text = _redact(f"HTTP {status}: {message}", api_key)[:500]
    if status == 429:
        if _DAILY_RE.search(message):
            return BackendError("quota_daily", text, code=status)
        wait = _header_seconds(headers, "retry-after") or _parse_wait_seconds(message)
        return BackendError("rate_limit", text, code=status, retry_after_s=wait)
    if status == 408 or 500 <= status <= 599:
        return BackendError("server", text, code=status)
    if 400 <= status <= 499:
        return BackendError("client", text, code=status)
    return BackendError("unknown", text, code=status)


def _classify_exception(exc: Exception, api_key: str) -> BackendError:
    """Map an exception raised by the HTTP call to 'network' or 'unknown' (key redacted)."""
    name = type(exc).__name__
    text = _redact(str(exc) or name, api_key)[:500]
    network = isinstance(exc, (TimeoutError, ConnectionError))
    if network or "Timeout" in name or "Connect" in name:
        return BackendError("network", text)
    return BackendError("unknown", text)


_JSON_SENTENCE = (
    "Return only a JSON object that conforms to this JSON Schema, "
    "with no markdown and no code fence: "
)
_LENGTH_HINT = (
    " The model used its whole token budget before writing the answer: "
    "raise LLM_MAX_COMPLETION_TOKENS or lower LLM_REASONING_EFFORT."
)


# @feature X1  GroqBackend - HTTP adapter for the Groq OpenAI-compatible chat API
# @tests   backend/tests/common/test_llm_backends.py
# @demo    make demo F=X1
class GroqBackend:
    """Real backend for openai/gpt-oss-120b served by Groq (one POST per call).

    Inputs: api_key (personal, gsk_...), model, reasoning_effort, native_schema (ask for a
        json_schema response format, else json_object), timeout_s, http_post (a
        requests.post-like callable; default is requests.post, imported lazily),
        base_url, include_reasoning.
    Attributes: mode 'real', model.
    Example: GroqBackend('k', 'm', http_post=stub_post).mode -> 'real'
    """

    mode = "real"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        reasoning_effort: str = "low",
        native_schema: bool = True,
        timeout_s: float = 60.0,
        http_post: Callable[..., Any] | None = None,
        base_url: str = "https://api.groq.com/openai/v1",
        include_reasoning: bool = False,
    ) -> None:
        self.model = model
        self._api_key = api_key
        self._reasoning_effort = reasoning_effort
        self._native_schema = native_schema
        self._timeout_s = timeout_s
        self._base_url = base_url
        self._include_reasoning = include_reasoning
        if http_post is None:
            try:
                http_post = importlib.import_module("requests").post
            except ImportError as exc:
                raise LLMConfigError(
                    "requests is not installed; "
                    "run: python -m pip install -r backend/requirements.txt"
                ) from exc
        self._post = http_post

    # @feature X1  GroqBackend.cache_options - backend settings that change the answer
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def cache_options(self) -> dict[str, Any]:
        """Return reasoning_effort, native_schema and include_reasoning (part of the key)."""
        return {
            "reasoning_effort": self._reasoning_effort,
            "native_schema": self._native_schema,
            "include_reasoning": self._include_reasoning,
        }

    def _messages(
        self, request: LLMRequest, json_schema: type[BaseModel] | None
    ) -> list[dict[str, str]]:
        """Build the system message (when not empty) and the user message."""
        system = request.system or ""
        if json_schema is not None:
            schema_text = json.dumps(json_schema.model_json_schema(), ensure_ascii=False)
            sentence = _JSON_SENTENCE + schema_text
            system = f"{system}\n\n{sentence}" if system else sentence
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": request.prompt})
        return messages

    def _response_format(self, json_schema: type[BaseModel]) -> dict[str, Any]:
        """Return the json_schema (best effort, strict False) or json_object format."""
        if not self._native_schema:
            return {"type": "json_object"}
        name = re.sub(r"[^A-Za-z0-9_-]", "", json_schema.__name__)[:64] or "schema"
        return {
            "type": "json_schema",
            "json_schema": {
                "name": name,
                "strict": False,
                "schema": json_schema.model_json_schema(),
            },
        }

    def _payload(self, request: LLMRequest, json_schema: type[BaseModel] | None) -> dict[str, Any]:
        """Build the JSON body of the chat completion request."""
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self._messages(request, json_schema),
            "temperature": request.temperature,
            "reasoning_effort": self._reasoning_effort,
            "include_reasoning": self._include_reasoning,
        }
        if request.max_output_tokens is not None:
            payload["max_completion_tokens"] = request.max_output_tokens
        if json_schema is not None:
            payload["response_format"] = self._response_format(json_schema)
        return payload

    def _read_body(self, response: Any) -> dict[str, Any]:
        """Return the decoded JSON body of a 2xx reply or raise BackendError('server')."""
        try:
            body = response.json()
        except ValueError:
            raise BackendError("server", "Groq returned a body that is not valid JSON.") from None
        if not isinstance(body, dict) or not body.get("choices"):
            raise BackendError("server", "Groq returned a reply without choices.")
        return body

    def _to_raw(self, body: dict[str, Any]) -> RawResponse:
        """Extract text and token counts; raise BackendError('empty') for an empty answer."""
        choice = body["choices"][0]
        text = (choice.get("message") or {}).get("content") or ""
        if not text.strip():
            hint = _LENGTH_HINT if choice.get("finish_reason") == "length" else ""
            raise BackendError("empty", "Groq returned an empty answer." + hint)
        usage = body.get("usage") or {}
        tokens_in, tokens_out = usage.get("prompt_tokens"), usage.get("completion_tokens")
        return RawResponse(
            text=text,
            tokens_in=tokens_in if isinstance(tokens_in, int) else None,
            tokens_out=tokens_out if isinstance(tokens_out, int) else None,
        )

    # @feature X1  GroqBackend.complete - one POST to /chat/completions
    # @tests   backend/tests/common/test_llm_backends.py
    # @demo    make demo F=X1
    def complete(self, request: LLMRequest, *, json_schema: type[BaseModel] | None) -> RawResponse:
        """Send ONE chat completion request and return the text with token counts.

        Raises BackendError of kind rate_limit, quota_daily, server, network, client,
        empty or unknown. The API key never appears in a message.
        Example: backend.complete(LLMRequest(task='t', prompt='p'), json_schema=None).text
        """
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        try:
            response = self._post(
                self._base_url + "/chat/completions",
                headers=headers,
                json=self._payload(request, json_schema),
                timeout=self._timeout_s,
            )
        except Exception as exc:
            raise _classify_exception(exc, self._api_key) from exc
        if response.status_code >= 400:
            raise _classify_http(
                response.status_code, response.headers, response.text, self._api_key
            )
        return self._to_raw(self._read_body(response))
