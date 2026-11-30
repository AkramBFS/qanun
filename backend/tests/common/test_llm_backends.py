"""Tests for the LLM backends: fake, flaky and schema example builder (Feature X1)."""

import datetime
import json
import re
import sys
from enum import Enum
from pathlib import Path
from typing import Literal, Optional

import pytest
from pydantic import BaseModel, Field

from app.common.llm_backends import (
    FAKE_MODEL_NAME,
    CacheOnlyBackend,
    FakeBackend,
    FlakyBackend,
    GroqBackend,
    _classify_exception,
    _classify_http,
    _parse_wait_seconds,
    example_from_schema,
)
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import (
    BackendError,
    DailyBudgetExceeded,
    FakeResponseMissing,
    LLMConfigError,
    LLMRequest,
)
from app.common.migrate import db_init


class Simple(BaseModel):
    """FAKE model with the four scalar types."""

    name: str
    count: int
    ratio: float
    ok: bool


class WithOptional(BaseModel):
    """FAKE model with optional fields."""

    a: str
    b: str | None = None
    c: Optional[int]  # noqa: UP045 - required but nullable on purpose


class WithLiteral(BaseModel):
    """FAKE model with Literal fields."""

    kind: Literal["x", "y"]
    only: Literal["single"]


class Color(Enum):
    """FAKE enum."""

    RED = "red"
    BLUE = "blue"


class WithEnum(BaseModel):
    """FAKE model with an Enum field."""

    color: Color


class Inner(BaseModel):
    """FAKE nested model."""

    v: int


class Outer(BaseModel):
    """FAKE model with a nested model."""

    inner: Inner
    label: str


class Lists(BaseModel):
    """FAKE model with lists."""

    tags: list[str]
    items: list[Inner]


class Mapping(BaseModel):
    """FAKE model with a dict field."""

    scores: dict[str, int]


class Dates(BaseModel):
    """FAKE model with date and datetime."""

    d: datetime.date
    t: datetime.datetime


class A(BaseModel):
    """FAKE union branch A."""

    x: int


class B(BaseModel):
    """FAKE union branch B."""

    y: str


class Union2(BaseModel):
    """FAKE model with a union of two models."""

    item: A | B


class WithDefault(BaseModel):
    """FAKE model with defaults."""

    n: int = 7
    s: str = "hello"


class Bounded(BaseModel):
    """FAKE model with bounds."""

    n: int = Field(ge=5)
    s: str = Field(min_length=10)
    g: int = Field(gt=9)
    f: float = Field(ge=1.5)


class Node(BaseModel):
    """FAKE self-referencing model."""

    label: str
    child: Optional["Node"] = None  # noqa: UP045
    children: list["Node"] = []


class Chain(BaseModel):
    """FAKE self-referencing model without defaults (guard must stop the recursion)."""

    value: int
    nxt: Optional["Chain"]  # noqa: UP045


@pytest.mark.parametrize(
    "model",
    [
        Simple,
        WithOptional,
        WithLiteral,
        WithEnum,
        Outer,
        Lists,
        Mapping,
        Dates,
        Union2,
        WithDefault,
        Bounded,
        Node,
        Chain,
    ],
)
def test_example_from_schema_validates(model: type[BaseModel]) -> None:
    """The generated example is accepted by model_validate for every FAKE model."""
    example = example_from_schema(model.model_json_schema())
    model.model_validate(example)


def test_example_from_schema_specific_values() -> None:
    """Spot-check the rules: bounds, enum first value, defaults and string forms."""
    bounded = example_from_schema(Bounded.model_json_schema())
    assert bounded == {"n": 5, "s": "x" * 10, "g": 10, "f": 1.5}
    assert example_from_schema(WithEnum.model_json_schema()) == {"color": "red"}
    assert example_from_schema(WithDefault.model_json_schema()) == {"n": 7, "s": "hello"}
    assert example_from_schema(Dates.model_json_schema()) == {
        "d": "2000-01-01",
        "t": "2000-01-01T00:00:00Z",
    }
    assert example_from_schema(Simple.model_json_schema()) == {
        "name": "fake",
        "count": 0,
        "ratio": 0.0,
        "ok": False,
    }
    assert example_from_schema(Union2.model_json_schema()) == {"item": {"x": 0}}
    assert example_from_schema({"type": "null"}) is None
    assert example_from_schema({}) is None
    assert example_from_schema({"type": "array", "minItems": 2, "items": {"type": "integer"}}) == [
        0,
        0,
    ]


def _req(task: str = "t", prompt: str = "p one two") -> LLMRequest:
    """Build a FAKE request."""
    return LLMRequest(task=task, prompt=prompt)


def test_fake_default_text_is_deterministic() -> None:
    """The default text is stable per prompt and differs between prompts."""
    backend = FakeBackend()
    first = backend.complete(_req(prompt="alpha"), json_schema=None).text
    again = backend.complete(_req(prompt="alpha"), json_schema=None).text
    other = backend.complete(_req(prompt="beta"), json_schema=None).text
    assert first == again
    assert first != other
    assert first.startswith("[FAKE:t] ")
    assert len(first.split(" ")[1]) == 12


def test_fake_scripted_str_list_callable() -> None:
    """A str repeats, a list is consumed then raises, a callable receives the request."""
    backend = FakeBackend(
        {
            "s": "always",
            "l": ["one", "two"],
            "c": lambda request: "echo:" + request.prompt,
        }
    )
    assert backend.complete(_req("s"), json_schema=None).text == "always"
    assert backend.complete(_req("s"), json_schema=None).text == "always"
    assert backend.complete(_req("l"), json_schema=None).text == "one"
    assert backend.complete(_req("l"), json_schema=None).text == "two"
    with pytest.raises(FakeResponseMissing):
        backend.complete(_req("l"), json_schema=None)
    assert backend.complete(_req("c", "hey"), json_schema=None).text == "echo:hey"


def test_fake_list_script_is_not_shared_with_the_caller() -> None:
    """Consuming a scripted list does not mutate the caller's list."""
    script = ["one"]
    backend = FakeBackend({"l": script})
    backend.complete(_req("l"), json_schema=None)
    assert script == ["one"]


def test_fake_strict_missing_task_raises() -> None:
    """With strict=True an unscripted task raises and names the task."""
    backend = FakeBackend({"known": "x"}, strict=True)
    assert backend.complete(_req("known"), json_schema=None).text == "x"
    with pytest.raises(FakeResponseMissing, match="unknown_task"):
        backend.complete(_req("unknown_task"), json_schema=None)


def test_fake_default_json_validates() -> None:
    """The default JSON answer validates against the requested schema."""
    backend = FakeBackend()
    raw = backend.complete(_req(), json_schema=Outer).text
    assert Outer.model_validate(json.loads(raw)).inner.v == 0


def test_fake_records_calls_and_estimates_tokens() -> None:
    """Every request is recorded; token counts are whitespace word counts."""
    backend = FakeBackend({"t": "a b c d"})
    request = _req("t", "one two three")
    response = backend.complete(request, json_schema=None)
    assert backend.calls == [request]
    assert (response.tokens_in, response.tokens_out) == (3, 4)
    assert backend.mode == "fake"
    assert backend.model == "fake-model"


def test_flaky_raises_in_order_then_delegates() -> None:
    """The first calls raise the scripted errors in order; later calls use the inner backend."""
    errors = [BackendError("server", "e1"), BackendError("network", "e2")]
    inner = FakeBackend({"t": "ok"})
    flaky = FlakyBackend(inner, errors)
    assert (flaky.mode, flaky.model) == ("fake", "fake-model")
    with pytest.raises(BackendError) as first:
        flaky.complete(_req(), json_schema=None)
    assert first.value is errors[0]
    with pytest.raises(BackendError) as second:
        flaky.complete(_req(), json_schema=None)
    assert second.value is errors[1]
    assert flaky.complete(_req(), json_schema=None).text == "ok"
    assert flaky.calls_made == 3
    assert len(inner.calls) == 1


def test_fake_mode_argument_and_cache_options() -> None:
    """FakeBackend can report mode 'real'; fake and flaky backends have no cache options."""
    assert FakeBackend.model == FAKE_MODEL_NAME
    assert FakeBackend().mode == "fake"
    assert FakeBackend(mode="real").mode == "real"
    assert FakeBackend().cache_options() == {}
    assert FlakyBackend(FakeBackend(), []).cache_options() == {}


# --------------------------------------------------------------------------- Groq adapter
FAKE_KEY = "gsk" + "_" + "FakeKeyForTests0123456789"
URL = "https://api.groq.com/openai/v1/chat/completions"


class _Resp:
    """Minimal requests-like response."""

    def __init__(
        self,
        status: int = 200,
        body: object = None,
        headers: dict[str, str] | None = None,
        text: str | None = None,
    ) -> None:
        self.status_code = status
        self.headers = headers or {}
        self._body = body
        self.text = text if text is not None else json.dumps(body)

    def json(self) -> object:
        """Return the body, or decode the text (raises ValueError when invalid)."""
        return self._body if self._body is not None else json.loads(self.text)


class _Post:
    """Stub http_post recording its arguments and returning or raising an outcome."""

    def __init__(self, outcome: object) -> None:
        self.outcome = outcome
        self.calls: list[tuple[str, dict[str, object]]] = []

    def __call__(self, url: str, **kwargs: object) -> object:
        self.calls.append((url, kwargs))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def _ok(text: str = "answer", finish: str = "stop", usage: object = "default") -> _Resp:
    """Build a successful chat completion response."""
    body: dict[str, object] = {
        "choices": [{"message": {"content": text}, "finish_reason": finish}],
    }
    if usage == "default":
        body["usage"] = {"prompt_tokens": 12, "completion_tokens": 5}
    elif usage is not None:
        body["usage"] = usage
    return _Resp(200, body)


def _groq(post: _Post, **kwargs: object) -> GroqBackend:
    return GroqBackend(FAKE_KEY, "m", http_post=post, **kwargs)


def test_groq_text_request_shape() -> None:
    """A text request posts the documented URL, headers, timeout and payload."""
    post = _Post(_ok())
    backend = _groq(post, timeout_s=33.0)
    assert (backend.mode, backend.model) == ("real", "m")
    request = LLMRequest(task="t", prompt="question", temperature=0.3, max_output_tokens=99)
    raw = backend.complete(request, json_schema=None)
    assert (raw.text, raw.tokens_in, raw.tokens_out) == ("answer", 12, 5)
    assert len(post.calls) == 1
    url, kwargs = post.calls[0]
    assert url == URL
    assert kwargs["headers"] == {
        "Authorization": "Bearer " + FAKE_KEY,
        "Content-Type": "application/json",
    }
    assert kwargs["timeout"] == 33.0
    assert kwargs["json"] == {
        "model": "m",
        "messages": [{"role": "user", "content": "question"}],
        "temperature": 0.3,
        "max_completion_tokens": 99,
        "reasoning_effort": "low",
        "include_reasoning": False,
    }


def test_groq_system_message_and_missing_max_tokens() -> None:
    """The system message appears only when given; max_completion_tokens only when set."""
    post = _Post(_ok())
    backend = _groq(post, reasoning_effort="high")
    backend.complete(LLMRequest(task="t", prompt="q", system="be brief"), json_schema=None)
    payload = post.calls[0][1]["json"]
    assert payload["messages"][0] == {"role": "system", "content": "be brief"}
    assert payload["messages"][1] == {"role": "user", "content": "q"}
    assert "max_completion_tokens" not in payload
    assert "response_format" not in payload
    assert payload["reasoning_effort"] == "high"


def test_groq_json_request_with_native_schema() -> None:
    """json_schema mode: strict False, the schema, and system text with both parts."""
    post = _Post(_ok('{"inner": {"v": 1}, "label": "x"}'))
    backend = _groq(post, native_schema=True)
    request = LLMRequest(task="t", prompt="q", system="CALLER-SYSTEM")
    backend.complete(request, json_schema=Outer)
    payload = post.calls[0][1]["json"]
    assert payload["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "Outer", "strict": False, "schema": Outer.model_json_schema()},
    }
    system = payload["messages"][0]["content"]
    assert system.startswith("CALLER-SYSTEM")
    assert "Return only a JSON object that conforms to this JSON Schema" in system
    assert json.dumps(Outer.model_json_schema(), ensure_ascii=False) in system


def test_groq_json_request_with_json_object_mode() -> None:
    """json_object mode carries no schema in response_format but keeps it in the system text."""
    post = _Post(_ok("{}"))
    backend = _groq(post, native_schema=False)
    backend.complete(LLMRequest(task="t", prompt="q", system="CALLER-SYSTEM"), json_schema=Outer)
    payload = post.calls[0][1]["json"]
    assert payload["response_format"] == {"type": "json_object"}
    system = payload["messages"][0]["content"]
    assert "CALLER-SYSTEM" in system
    assert json.dumps(Outer.model_json_schema(), ensure_ascii=False) in system


def test_groq_schema_name_is_reduced() -> None:
    """The schema name keeps only letters, digits, underscore and dash (64 characters max)."""
    odd = type("Odd.Name!" + "x" * 80, (BaseModel,), {"__annotations__": {"a": int}})
    post = _Post(_ok("{}"))
    _groq(post).complete(_req(), json_schema=odd)
    name = post.calls[0][1]["json"]["response_format"]["json_schema"]["name"]
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name)
    assert name.startswith("OddNamexxx")


def test_groq_tokens_none_when_usage_missing() -> None:
    """Missing usage, or missing fields inside it, give None token counts."""
    raw = _groq(_Post(_ok(usage=None))).complete(_req(), json_schema=None)
    assert (raw.tokens_in, raw.tokens_out) == (None, None)
    raw = _groq(_Post(_ok(usage={"prompt_tokens": 7}))).complete(_req(), json_schema=None)
    assert (raw.tokens_in, raw.tokens_out) == (7, None)


def test_groq_empty_content_and_length_hint() -> None:
    """Empty content is 'empty'; finish_reason length adds how to raise the budget."""
    with pytest.raises(BackendError) as plain:
        _groq(_Post(_ok("  "))).complete(_req(), json_schema=None)
    assert plain.value.kind == "empty"
    assert "LLM_MAX_COMPLETION_TOKENS" not in str(plain.value)
    with pytest.raises(BackendError) as length:
        _groq(_Post(_ok("", finish="length"))).complete(_req(), json_schema=None)
    assert length.value.kind == "empty"
    assert "LLM_MAX_COMPLETION_TOKENS" in str(length.value)
    assert "LLM_REASONING_EFFORT" in str(length.value)
    null_content = _Resp(200, {"choices": [{"message": {"content": None}}]})
    with pytest.raises(BackendError) as none:
        _groq(_Post(null_content)).complete(_req(), json_schema=None)
    assert none.value.kind == "empty"


def test_groq_bad_success_bodies_are_server_errors() -> None:
    """A 200 body that is not JSON, or has no choices, is a 'server' error."""
    for response in (_Resp(200, None, text="<html>oops</html>"), _Resp(200, {"choices": []})):
        with pytest.raises(BackendError) as exc_info:
            _groq(_Post(response)).complete(_req(), json_schema=None)
        assert exc_info.value.kind == "server"


def test_groq_http_error_goes_through_classifier() -> None:
    """A 4xx or 5xx reply is classified, with code and redaction."""
    body = {"error": {"message": "bad key " + FAKE_KEY}}
    with pytest.raises(BackendError) as exc_info:
        _groq(_Post(_Resp(401, body))).complete(_req(), json_schema=None)
    assert (exc_info.value.kind, exc_info.value.code) == ("client", 401)
    assert FAKE_KEY not in str(exc_info.value)


def test_groq_exceptions_are_classified_by_name() -> None:
    """Timeouts and connection errors are 'network'; anything else is 'unknown'."""

    class ReadTimeoutThing(Exception):
        pass

    class MyConnectionError(ConnectionError):
        pass

    for exc, kind in [
        (ReadTimeoutThing("slow"), "network"),
        (MyConnectionError("reset"), "network"),
        (TimeoutError("timed out"), "network"),
        (RuntimeError("weird " + FAKE_KEY), "unknown"),
    ]:
        with pytest.raises(BackendError) as exc_info:
            _groq(_Post(exc)).complete(_req(), json_schema=None)
        assert exc_info.value.kind == kind
        assert FAKE_KEY not in str(exc_info.value)
    assert _classify_exception(ValueError("v"), "").kind == "unknown"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Please try again in 7.54s.", 7.54),
        ("try again in 1m5.2s", 65.2),
        ("TRY AGAIN IN 450MS", 0.45),
        ("in 2m0s", 120.0),
        ("no wait here", None),
        ("", None),
    ],
)
def test_parse_wait_seconds(text: str, expected: float | None) -> None:
    """Waits in seconds, minutes plus seconds, and milliseconds are understood."""
    result = _parse_wait_seconds(text)
    if expected is None:
        assert result is None
    else:
        assert result == pytest.approx(expected)


def _msg(text: str) -> str:
    return json.dumps({"error": {"message": text}})


@pytest.mark.parametrize(
    ("status", "headers", "body", "kind", "retry"),
    [
        (429, {"Retry-After": "7"}, _msg("slow down"), "rate_limit", 7.0),
        (429, {"retry-after": "3"}, _msg("try again in 9s"), "rate_limit", 3.0),
        (429, {}, _msg("Please try again in 7.54s"), "rate_limit", 7.54),
        (429, {}, _msg("Please try again in 1m5.2s"), "rate_limit", 65.2),
        (429, {}, _msg("Please try again in 450ms"), "rate_limit", 0.45),
        (429, {}, _msg("limit reached"), "rate_limit", None),
        (429, {}, _msg("Rate limit on tokens per day (TPD): Limit 200000"), "quota_daily", None),
        (429, {}, _msg("Limit on requests per day (RPD) reached"), "quota_daily", None),
        (413, {}, _msg("too large"), "client", None),
        (408, {}, _msg("timeout"), "server", None),
        (500, {}, "plain text body", "server", None),
        (502, {}, _msg("bad gateway"), "server", None),
        (503, {}, _msg("unavailable"), "server", None),
        (400, {}, _msg("bad"), "client", None),
        (401, {}, _msg("no"), "client", None),
        (403, {}, _msg("no"), "client", None),
        (404, {}, _msg("none"), "client", None),
        (422, {}, _msg("unprocessable"), "client", None),
        (302, {}, "moved", "unknown", None),
    ],
)
def test_classify_http_matrix(
    status: int, headers: dict[str, str], body: str, kind: str, retry: float | None
) -> None:
    """Every status maps to the documented kind, code and wait."""
    err = _classify_http(status, headers, body, FAKE_KEY)
    assert err.kind == kind
    assert err.code == status
    assert str(err).startswith(f"HTTP {status}: ")
    if retry is None:
        assert err.retry_after_s is None
    else:
        assert err.retry_after_s == pytest.approx(retry)


def test_classify_http_redacts_key_and_truncates() -> None:
    """The key is replaced by [REDACTED] and the text is cut to 500 characters."""
    err = _classify_http(400, {}, _msg("key " + FAKE_KEY + " is bad"), FAKE_KEY)
    assert FAKE_KEY not in str(err)
    assert "[REDACTED]" in str(err)
    long_err = _classify_http(500, {}, "x" * 2000, FAKE_KEY)
    assert len(str(long_err)) == 500


def test_groq_without_requests_raises_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the requests package GroqBackend refuses and shows the install command."""
    monkeypatch.setitem(sys.modules, "requests", None)
    with pytest.raises(LLMConfigError, match="python -m pip install -r backend/requirements.txt"):
        GroqBackend(FAKE_KEY, "m")


def test_groq_cache_options() -> None:
    """cache_options reports the three settings that change the answer."""
    backend = GroqBackend(FAKE_KEY, "m", http_post=_Post(_ok()), reasoning_effort="medium")
    assert backend.cache_options() == {
        "reasoning_effort": "medium",
        "native_schema": True,
        "include_reasoning": False,
    }
    off = GroqBackend(
        FAKE_KEY, "m", http_post=_Post(_ok()), native_schema=False, include_reasoning=True
    )
    assert off.cache_options()["native_schema"] is False
    assert off.cache_options()["include_reasoning"] is True


def test_cache_only_backend_replays_cache_and_fails_on_miss(tmp_path: Path) -> None:
    """Verify CacheOnlyBackend replays llm_cache entries offline and rejects misses."""
    db_file = tmp_path / "cache_only.sqlite"
    db_init(db_file)
    opts = {"reasoning_effort": "low", "native_schema": True, "include_reasoning": False}
    req = LLMRequest(task="ping", prompt="Hello")

    fake_real = FakeBackend({"ping": "cached reply"}, mode="real")
    fake_real.model = "openai/gpt-oss-120b"
    fake_real.cache_options = lambda: dict(opts)  # type: ignore[method-assign]
    seed_gw = LLMGateway(fake_real, db_path=db_file)
    seeded = seed_gw.generate_text(req)
    assert seeded.text == "cached reply"

    offline_backend = CacheOnlyBackend("openai/gpt-oss-120b", cache_options=opts, mode="real")
    assert offline_backend.model == "openai/gpt-oss-120b"
    assert offline_backend.mode == "real"
    assert offline_backend.cache_options() == opts
    with pytest.raises(BackendError) as exc_info:
        offline_backend.complete(req, json_schema=None)
    assert exc_info.value.kind == "quota_daily"

    replay_gw = LLMGateway(offline_backend, db_path=db_file, daily_requests=0)
    hit = replay_gw.generate_text(req)
    assert hit.cached is True and hit.backend_calls == 0 and hit.text == "cached reply"

    with pytest.raises(DailyBudgetExceeded) as miss_exc:
        replay_gw.generate_text(LLMRequest(task="ping", prompt="Uncached prompt"))
    assert miss_exc.value.backend_calls == 0
