"""Tests for the LLM backends: fake, flaky and schema example builder (Feature X1)."""

import datetime
import json
from enum import Enum
from typing import Literal, Optional

import pytest
from pydantic import BaseModel, Field

from app.common.llm_backends import FakeBackend, FlakyBackend, example_from_schema
from app.common.llm_types import BackendError, FakeResponseMissing, LLMRequest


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
