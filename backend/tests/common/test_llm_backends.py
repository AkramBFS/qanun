"""Tests for the LLM backends: fake, flaky and schema example builder (Feature X1)."""

import datetime
import json
import sys
from enum import Enum
from types import SimpleNamespace
from typing import Literal, Optional

import pytest
from pydantic import BaseModel, Field

from app.common.llm_backends import (
    FakeBackend,
    FlakyBackend,
    GeminiBackend,
    _classify_error,
    example_from_schema,
)
from app.common.llm_types import BackendError, FakeResponseMissing, LLMConfigError, LLMRequest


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


class _StubModels:
    """Fake SDK client.models object recording generate_content kwargs."""

    def __init__(self, outcome: object) -> None:
        self.outcome = outcome
        self.recorded: list[dict[str, object]] = []

    def generate_content(self, *, model: str, contents: str, config: object) -> object:
        """Record call and either return outcome or raise it."""
        self.recorded.append({"model": model, "contents": contents, "config": config})
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def _stub_client(outcome: object) -> SimpleNamespace:
    return SimpleNamespace(models=_StubModels(outcome))


def test_gemini_backend_stub_text_usage_and_schema() -> None:
    """GeminiBackend forwards parameters, handles usage metadata and toggles native_schema."""
    resp = SimpleNamespace(
        text="answer text",
        usage_metadata=SimpleNamespace(prompt_token_count=12, candidates_token_count=5),
    )
    client = _stub_client(resp)
    backend = GeminiBackend("fake-key", "m", native_schema=True, client=client)
    assert (backend.mode, backend.model) == ("real", "m")

    req = LLMRequest(
        task="qa", prompt="question", system="sys", temperature=0.3, max_output_tokens=99
    )
    raw = backend.complete(req, json_schema=Outer)
    assert (raw.text, raw.tokens_in, raw.tokens_out) == ("answer text", 12, 5)
    call = client.models.recorded[0]
    assert (call["model"], call["contents"]) == ("m", "question")
    cfg = call["config"]
    assert cfg.system_instruction == "sys"
    assert cfg.temperature == 0.3
    assert cfg.max_output_tokens == 99
    assert cfg.response_mime_type == "application/json"
    assert cfg.response_schema is Outer

    client_no_schema = _stub_client(SimpleNamespace(text='{"ok": true}', usage_metadata=None))
    backend_off = GeminiBackend("fake-key", "m", native_schema=False, client=client_no_schema)
    raw2 = backend_off.complete(_req(), json_schema=Outer)
    assert (raw2.tokens_in, raw2.tokens_out) == (None, None)
    assert not hasattr(client_no_schema.models.recorded[0]["config"], "response_schema")


def test_gemini_backend_empty_response_and_error_mapping() -> None:
    """Empty responses become 'empty'; stub SDK and network errors map to expected kinds."""
    empty_backend = GeminiBackend("k", "m", client=_stub_client(SimpleNamespace(text="  ")))
    with pytest.raises(BackendError) as empty_exc:
        empty_backend.complete(_req(), json_schema=None)
    assert empty_exc.value.kind == "empty"

    class _FakeHttpError(Exception):
        def __init__(self, code: int, msg: str, headers: dict[str, str] | None = None) -> None:
            super().__init__(msg)
            self.code = code
            self.response = SimpleNamespace(status_code=code, headers=headers or {})

    for err, expected_kind, expected_code, expected_retry in [
        (_FakeHttpError(429, "limit", {"Retry-After": "12"}), "rate_limit", 429, 12.0),
        (_FakeHttpError(503, "down"), "server", 503, None),
        (_FakeHttpError(400, "bad"), "client", 400, None),
        (TimeoutError("timed out"), "network", None, None),
        (ConnectionError("reset"), "network", None, None),
        (RuntimeError("unexpected"), "unknown", None, None),
    ]:
        with pytest.raises(BackendError) as exc_info:
            GeminiBackend("k", "m", client=_stub_client(err)).complete(_req(), json_schema=None)
        assert exc_info.value.kind == expected_kind
        assert exc_info.value.code == expected_code
        assert exc_info.value.retry_after_s == expected_retry


def test_gemini_sdk_api_error_classification_offline() -> None:
    """Real SDK APIError objects classify cleanly without making any network call."""
    errors = pytest.importorskip("google.genai.errors")
    err_429 = errors.APIError(429, {"error": {"message": "quota exceeded"}})
    classified = _classify_error(err_429)
    assert classified.kind == "rate_limit"
    assert classified.code == 429
    err_400 = errors.APIError(400, {"error": {"message": "bad argument"}})
    assert _classify_error(err_400).kind == "client"


class _FakeHttpError(Exception):
    """Minimal duck-typed HTTP error for classifier tests."""

    def __init__(self, code: int, msg: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(msg)
        self.code = code
        self.response = SimpleNamespace(status_code=code, headers=headers or {})


def test_gemini_backend_text_config_and_client_codes() -> None:
    """Text calls omit JSON schema fields; 429 without retry text and 401/404 classify."""
    resp = SimpleNamespace(text="plain answer", usage_metadata=None)
    client = _stub_client(resp)
    backend = GeminiBackend("fake-key", "m", native_schema=True, client=client)
    req = LLMRequest(
        task="summary",
        prompt="hello text",
        system="sys-text",
        temperature=0.2,
        max_output_tokens=64,
    )
    raw = backend.complete(req, json_schema=None)
    assert raw.text == "plain answer"
    cfg = client.models.recorded[0]["config"]
    assert cfg.system_instruction == "sys-text"
    assert cfg.temperature == 0.2
    assert cfg.max_output_tokens == 64
    assert not hasattr(cfg, "response_mime_type")
    assert not hasattr(cfg, "response_schema")

    plain_429 = _classify_error(_FakeHttpError(429, "rate limit without duration"))
    assert plain_429.kind == "rate_limit"
    assert plain_429.retry_after_s is None
    assert _classify_error(_FakeHttpError(401, "unauthorized")).kind == "client"
    assert _classify_error(_FakeHttpError(404, "not found")).kind == "client"


def test_classify_error_429_retry_in_message() -> None:
    """_classify_error parses 'retry in 18.7s' out of a 429 error message."""
    classified = _classify_error(_FakeHttpError(429, "Quota exceeded; please retry in 18.7s"))
    assert classified.kind == "rate_limit"
    assert classified.code == 429
    assert classified.retry_after_s == pytest.approx(18.7)


def test_classify_error_408_is_network_timeout() -> None:
    """HTTP 408 Request Timeout classifies as retryable 'network' rather than 'client'."""
    classified = _classify_error(_FakeHttpError(408, "request timeout"))
    assert classified.kind == "network"
    assert classified.code == 408


def test_gemini_backend_missing_sdk_raises_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Initializing GeminiBackend without google-genai raises LLMConfigError with install hint."""
    monkeypatch.setitem(sys.modules, "google.genai", None)
    monkeypatch.setitem(sys.modules, "google.genai.types", None)
    with pytest.raises(LLMConfigError, match="google-genai"):
        GeminiBackend("fake-key", "m")
