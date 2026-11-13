"""Types and errors shared by the LLM gateway and its backends (Feature X1)."""

from pydantic import BaseModel, ConfigDict, Field


# @feature X1  LLMError - base class of every LLM gateway error
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class LLMError(Exception):
    """Base class for all errors raised by the LLM gateway.

    Inputs: a message.
    Outputs: an exception whose str() is the message.
    Example: raise LLMError("something failed")
    """


# @feature X1  LLMConfigError - invalid or missing LLM configuration
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class LLMConfigError(LLMError):
    """Raised when the gateway cannot be built or used because of configuration.

    Inputs: a message telling the user what to fix.
    Outputs: an exception.
    Example: raise LLMConfigError("put GROQ_API_KEY in .env")
    """


# @feature X1  BackendError - one failed call to the model backend
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class BackendError(LLMError):
    """A classified failure of one backend call.

    Inputs:
        kind: 'rate_limit', 'server', 'network', 'client', 'empty', 'unknown' or
            'quota_daily' (the daily quota is spent: terminal, never retried).
        message: Redacted human-readable message (this is also str()).
        code: HTTP-like status code when known.
        retry_after_s: Delay requested by the provider, in seconds, when known.

    Outputs: an exception carrying the four attributes.

    Example:
        >>> BackendError("rate_limit", "slow down", code=429).kind
        'rate_limit'
    """

    def __init__(
        self,
        kind: str,
        message: str,
        *,
        code: int | None = None,
        retry_after_s: float | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.code = code
        self.retry_after_s = retry_after_s


# @feature X1  QuotaExhausted - rate-limit retries used up
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class QuotaExhausted(LLMError):
    """The provider quota or rate limit stayed exhausted after all retries.

    Inputs: message and the number of backend calls made.
    Outputs: an exception with a backend_calls attribute.
    Example: raise QuotaExhausted("quota exhausted", backend_calls=4)
    """

    def __init__(self, message: str, backend_calls: int = 0) -> None:
        super().__init__(message)
        self.backend_calls = backend_calls


# @feature X1  DailyBudgetExceeded - the local or provider daily budget is used up
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class DailyBudgetExceeded(QuotaExhausted):
    """The daily request or token budget is used; the call was not made (or is terminal).

    Inputs: message and the number of backend calls made.
    Outputs: an exception (a QuotaExhausted) with a backend_calls attribute.
    Example: raise DailyBudgetExceeded("daily budget used", backend_calls=0)
    """


# @feature X1  PromptTooLarge - the estimated prompt is over the size limit
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class PromptTooLarge(LLMError):
    """The estimated prompt (system, text and schema) exceeds the allowed size.

    Inputs: a message saying how many estimated tokens were found and the limit.
    Outputs: an exception. The pipeline must shorten or split the context.
    Example: raise PromptTooLarge("prompt too large: about 5000 tokens")
    """


# @feature X1  BackendUnavailable - server, network or empty replies persisted
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class BackendUnavailable(LLMError):
    """Server, network or empty-response failures persisted after all retries.

    Inputs: message and the number of backend calls made.
    Outputs: an exception with a backend_calls attribute.
    Example: raise BackendUnavailable("server down", backend_calls=4)
    """

    def __init__(self, message: str, backend_calls: int = 0) -> None:
        super().__init__(message)
        self.backend_calls = backend_calls


# @feature X1  InvalidModelOutput - model output that is not valid after one repair
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class InvalidModelOutput(LLMError):
    """The model output could not be parsed or validated, even after one repair call.

    Inputs: raw_text (the last output), reason (why it is invalid), backend_calls.
    Outputs: an exception; str() is the reason only (never the prompt).
    Example: raise InvalidModelOutput(raw_text="x", reason="not JSON")
    """

    def __init__(self, raw_text: str, reason: str, backend_calls: int = 0) -> None:
        super().__init__(reason)
        self.raw_text = raw_text
        self.reason = reason
        self.backend_calls = backend_calls


# @feature X1  FakeResponseMissing - the fake backend has nothing to answer
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class FakeResponseMissing(LLMError):
    """Raised by FakeBackend when a script is exhausted or a strict task is unscripted.

    Inputs: a message naming the task.
    Outputs: an exception.
    Example: raise FakeResponseMissing("no scripted response for task 'x'")
    """


# @feature X1  PromptError - problem loading or rendering a prompt file
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class PromptError(LLMError):
    """Raised for a bad prompt name, a missing file or placeholder mismatches.

    Inputs: a message.
    Outputs: an exception.
    Example: raise PromptError("prompt file not found")
    """


# @feature X1  LLMRequest - immutable description of one model request
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class LLMRequest(BaseModel):
    """One request to the gateway. 'refresh' is never part of the cache key.

    Inputs:
        task: Short snake_case task name, used for logging and fake scripts.
        prompt: Prompt text (1 character or more).
        system: Optional system instruction.
        temperature: 0 to 2.
        max_output_tokens: Optional positive output cap.
        prompt_version: Optional label such as 'query_analysis.v1'.
        refresh: When True, skip the cache lookup and overwrite the entry.

    Outputs: a frozen validated model.

    Example:
        >>> LLMRequest(task="ping", prompt="Hello").temperature
        0.0
    """

    model_config = ConfigDict(frozen=True)

    task: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    prompt: str = Field(min_length=1)
    system: str | None = None
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, gt=0)
    prompt_version: str | None = None
    refresh: bool = False


# @feature X1  RawResponse - raw text and token counts returned by a backend
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class RawResponse(BaseModel):
    """What a backend returns for one call.

    Inputs: text, optional tokens_in, optional tokens_out.
    Outputs: a validated model.
    Example: RawResponse(text="hello", tokens_in=3, tokens_out=1)
    """

    text: str
    tokens_in: int | None = None
    tokens_out: int | None = None


# @feature X1  LLMResult - what the gateway returns to feature code
# @tests   backend/tests/common/test_llm_gateway.py
# @demo    make demo F=X1
class LLMResult(BaseModel):
    """Result of one gateway request.

    Inputs: text, parsed model (JSON requests only), cached flag, model, mode,
        token counts, latency, number of backend calls, cache key.
    Outputs: a validated model.
    Example: result.cached is True when no backend call was needed.
    """

    text: str
    parsed: BaseModel | None = None
    cached: bool
    model: str
    mode: str
    tokens_in: int | None
    tokens_out: int | None
    latency_ms: int
    backend_calls: int
    cache_key: str
