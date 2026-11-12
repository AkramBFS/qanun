# Feature X1 — LLM Gateway and Prompt Loader

The LLM gateway (`app.common.llm_gateway`) is the single door for every generative-model call in Jurideazor. No other module may import `google.genai` or build model clients directly.

## Core Design Rules

- **One generative model only**: `LLM_MODEL` comes from environment settings (`.env`).
- **Fake by default**: `LLM_MODE=fake` uses `FakeBackend` with deterministic text/schema-derived answers and zero network traffic. `ENV=test` forbids `LLM_MODE=real`.
- **Single-responsibility split**:
  - `app.common.llm_types`: Pydantic request/result models and `LLMError` exception hierarchy.
  - `app.common.prompts`: versioned `<name>.v<N>.txt` prompt loader (`load_prompt`) and single-pass `{{var}}` renderer (`render_prompt`).
  - `app.common.llm_backends`: `LLMBackend` protocol, `FakeBackend`, `FlakyBackend`, and lazy `GeminiBackend` (imports `google.genai` only inside `__init__`).
  - `app.common.llm_gateway`: `RateLimiter`, `LLMGateway`, `compute_cache_key`, factory (`make_gateway` / `get_gateway`), and CLI (`ping`, `stats`).
  - `app.common.repository`: all SQLite queries against `llm_cache` and `llm_call_log`.

## Request Lifecycle (`LLMGateway`)

1. **Deterministic Cache Key**: SHA-256 of canonical JSON (`kind`, `model`, `system`, `prompt`, `temperature`, `max_output_tokens`, `schema`, `prompt_version`). Model name is included so `fake-model` never collides with real model entries.
2. **Cache Check**: `llm_cache` hit returns immediately with `cached=True`, skipping `RateLimiter`, unless `request.refresh=True`.
3. **Rate Limiting & Retries**: `RateLimiter` enforces `LLM_MIN_INTERVAL_S` between backend calls. `rate_limit` (429), `server` (5xx), and `network` errors retry up to `LLM_MAX_RETRIES` times with jittered exponential backoff capped at 120s (respecting `retry_after_s`). Exhausted rate limits raise `QuotaExhausted` (instructing the caller to tell the teacher, never switch models or accounts). `empty` responses retry once then raise `BackendUnavailable`. `client` (4xx != 429) and `unknown` errors fail fast.
4. **JSON Validation & Single Repair**: `generate_json` strips code fences / extracts `{...}` objects and validates against a Pydantic model. On validation failure, `LLMGateway` executes **one** `json_repair` call at `temperature=0.0`; a second failure raises `InvalidModelOutput` without leaking prompt contents in the error summary.
5. **Observability & Redaction**: Every request appends one row to `llm_call_log` (`cache_hit`, `backend_calls`, `tokens_in`, `tokens_out`, `latency_ms`, `status`, redacted `error`). `jurideazor.llm` logs only metadata at INFO — never prompt text or API keys.

## CLI & Environment Variables

- `python tools/run.py llm-stats` (`make llm-stats`): print real backend call count and per-`(mode, task)` totals from `llm_call_log`.
- `python tools/run.py llm-ping` (`make llm-ping`): send one tiny check prompt when `LLM_MODE=real`; refuses with exit code `2` in fake mode.
- `python tools/run.py demo X1` (`make demo F=X1`): offline 6-step demonstration using a temporary SQLite database.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_MODE` | `fake` | `fake` (offline) or `real` (Gemini API) |
| `LLM_MODEL` | `""` | Generative model name (required when `real`) |
| `GEMINI_API_KEY` | unset | Secret API key (never committed or logged) |
| `LLM_MIN_INTERVAL_S` | `4.0` | Minimum delay in seconds between backend calls |
| `LLM_MAX_RETRIES` | `3` | Retry budget on transient / rate-limit errors |
| `LLM_NATIVE_SCHEMA` | `true` | Pass `response_mime_type` + `response_schema` to Gemini |
| `LLM_TIMEOUT_S` | `60.0` | HTTP request timeout converted to milliseconds for SDK |
