# Feature X1 — LLM Gateway and Prompt Loader

The LLM gateway (`app.common.llm_gateway`) is the single door for every generative-model call in Jurideazor. No other module may import `requests` for model calls or talk to the provider API directly.

## Course Model and Why

- **Common model**: `openai/gpt-oss-120b` served by **Groq** through its OpenAI-compatible HTTP endpoint (`/chat/completions`). The default lives in `backend/app/common/config.py` only; `LLM_MODEL` overrides it when needed (for example, `openai/gpt-oss-20b` only upon teacher announcement).
- **Direct HTTP adapter (`requests`)**: `GroqBackend` (`app.common.llm_backends`) uses `requests.post` imported lazily inside `__init__`. No extra provider SDK is required, and offline tests (`LLM_MODE=fake`) never import `requests`.
- **Single-responsibility split**:
  - `app.common.llm_types`: Pydantic request/result models and `LLMError` hierarchy (`PromptTooLarge`, `DailyBudgetExceeded`, `QuotaExhausted`, `BackendUnavailable`, `InvalidModelOutput`, `BackendError`, `LLMConfigError`).
  - `app.common.llm_budget`: `estimate_tokens` (Arabic-aware conservative estimator) and `BudgetLimiter` (spacing + sliding 60-second tokens-per-minute cap).
  - `app.common.prompts`: versioned `<name>.v<N>.txt` prompt loader (`load_prompt`) and single-pass `{{var}}` renderer (`render_prompt`).
  - `app.common.llm_backends`: `LLMBackend` protocol, `FakeBackend`, `FlakyBackend`, and `GroqBackend`.
  - `app.common.llm_gateway`: `LLMGateway`, `compute_cache_key` (v2), factory (`make_gateway` / `get_gateway`), baseline runner, cache export/import, and CLI.
  - `app.common.repository`: all SQLite queries against `llm_cache` and `llm_call_log`.

## Course Limits vs Default Safety Margins

| Limit dimension | Groq course limit (per account) | Default setting | Value | Why this margin |
|---|---|---|---|---|
| Requests per minute | 30 req/min (floor 2.0 s) | `LLM_MIN_INTERVAL_S` | `2.5` s | Leaves headroom between starts |
| Tokens per minute | ~8,000 tokens/min | `LLM_TPM_LIMIT` | `7,000` | Accounts for estimator error & reasoning |
| Requests per day | 1,000 req/day | `LLM_DAILY_REQUESTS` | `900` | Keeps 100 requests of safety margin |
| Tokens per day | 200,000 tokens/day | `LLM_DAILY_TOKENS` | `180,000` | Keeps 20,000 tokens of safety margin |
| Prompt size per call | Under ~4,000 tokens | `LLM_MAX_PROMPT_TOKENS` | `4,000` | Enforced in both `fake` and `real` modes |
| Completion budget | Shared with TPM/TPD | `LLM_MAX_COMPLETION_TOKENS` | `1,500` | Caps output + reasoning tokens |
| Reasoning tokens | Counted against TPM/TPD | `LLM_REASONING_EFFORT` | `low` | Keeps reasoning overhead small |
| Retries on 429 | At most 2–3 retries | `LLM_MAX_RETRIES` | `2` (0..3) | Respects wait-and-retry without hammering |

## Order of Events for One Request (`LLMGateway`)

1. **Resolve output cap & cache key v2**: compute `effective_max = request.max_output_tokens or default_max_output_tokens`, then SHA-256 of canonical JSON (`v=2`, `kind`, `model`, `system`, `prompt`, `temperature`, `max_output_tokens`, `options=backend.cache_options()`, `schema`, `prompt_version`).
2. **Cache lookup**: if `request.refresh` is `False` and `llm_cache` matches, return immediately (`cached=True`), skipping the size check, daily guard, limiter, and backend call.
3. **Size check (`fake` and `real` modes)**: estimate `need_prompt = estimate_tokens((system or "") + prompt + schema_json)`. If `need_prompt > max_prompt_tokens`, raise `PromptTooLarge` immediately (also caught in CI).
4. **Daily guard (`real` mode only)**: query `llm_usage_since(hours=24, mode="real")`. Emit one `WARNING` per gateway process when usage first reaches 80% of `daily_requests` or `daily_tokens`. If `requests + 1 > daily_requests` or `tokens + need > daily_tokens` (where `need = need_prompt + effective_max`), raise `DailyBudgetExceeded`.
5. **Per-minute limiter (`BudgetLimiter.acquire`)**: enforce `min_interval_s` and sliding 60-second `tpm_limit` for `need`.
6. **Backend call & settle**: send the request; on `BackendError`, `quota_daily` is terminal (`QuotaExhausted` immediately), `client`/`unknown` re-raise, `empty` retries once (`BackendUnavailable`), and `rate_limit`/`server`/`network` retry up to `max_retries` times (repeating steps 4–5). On success, call `limiter.settle(entry_id, actual_tokens)` when token counts are reported.
7. **JSON repair (if `generate_json`)**: parse / validate against the Pydantic schema; on failure run one `json_repair` call (`temperature=0.0`, original truncated to 4,000 chars and previous reply to 2,000 chars).
8. **Cache store & call log**: store raw output in `llm_cache`, append one row to `llm_call_log`, and log metadata at `INFO` (`jurideazor.llm`, never prompt text or API keys).

## Exceptions and Pipeline Handling

| Exception | Meaning | Required pipeline action |
|---|---|---|
| `QuotaExhausted` / `DailyBudgetExceeded` | Provider daily/minute quota or local 24h budget spent | Enter **retrieval-only mode** and stop spending; replay shared cache via `llm-cache-import`; tell the teacher if blocked. **Never** switch models or create extra accounts. |
| `PromptTooLarge` | Estimated prompt + system + schema exceeds `max_prompt_tokens` or `tpm_limit` | **Shorten or split the context** (fewer/shorter passages) before calling again. |
| `InvalidModelOutput` | JSON parse or schema validation failed even after one repair call | Record a **failed generation** (and fall back or refuse per Q7/Q8 rules). |
| `BackendUnavailable` / `BackendError` | Persistent 5xx/network/empty error after retries, or 4xx/unknown failure | Degrade to retrieval-only mode or surface clean failure without leaking keys. |
| `LLMConfigError` | Missing key/model, `ENV=test` with `real`, uninitialized DB, or missing `requests` | Stop setup and print remediation instructions. |

## Key Secrecy Rule

Nobody ever shares a `GROQ_API_KEY` (`gsk_...`). Each student keeps their personal key only in their local git-ignored `.env` file. Pre-commit (`tools/hooks/forbid_secrets.py`) blocks `.env`, SQLite files, and `gsk_...` literals; `LLMGateway` redacts keys from stored errors and logs. Share outputs through `llm-cache-export` / `llm-cache-import`, never by sharing keys.

## Budget Arithmetic

One real call whose prompt is near `4,000` tokens plus `~1,000–1,500` completion/reasoning tokens costs `~5,000–5,500` tokens — **more than half of a minute's token budget** (`~8,000` TPM limit, `7,000` local cap). At `200,000` tokens per day (`180,000` local cap), that allows **roughly 40 heavy calls per day** per account. Always run batch indexing/evaluation offline across multiple days and share cached answers through `data/llm_cache/llm_cache.jsonl`.

## CLI Usage and Environment Variables

- `python tools/run.py llm-ping` (`make llm-ping`): send `"Reponds juste : OK"` in `real` mode (exits `2` in `fake` mode).
- `python tools/run.py llm-stats` (`make llm-stats`): print total real calls and per-`(mode, task)` stats from `llm_call_log`.
- `python tools/run.py llm-ask "<question>"`: ask one question using `BASELINE_SYSTEM` (works in `fake` and `real` modes).
- `python tools/run.py llm-baseline [--questions PATH] [--out PATH]`: run `data/questions/baseline_questions.txt` without retrieval in `real` mode and write `docs/results/llm_alone_baseline.md` (exits `2` in `fake` mode).
- `python tools/run.py llm-cache-export [--out PATH]`: export sorted `llm_cache` rows as deterministic LF JSON Lines (`data/llm_cache/llm_cache.jsonl`).
- `python tools/run.py llm-cache-import [--in PATH]`: validate every line, then insert unseen cache rows without overwriting.
- Both `llm-cache-export` and `llm-cache-import` skip rows whose `model` is `fake-model` (`FAKE_MODEL_NAME`) so fake offline outputs are never exported or imported.
- `python tools/run.py demo X1` (`make demo F=X1`): offline demonstration with a temporary SQLite DB.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_MODE` | `fake` | `fake` (offline) or `real` (Groq HTTP API) |
| `GROQ_API_KEY` | unset | Personal Groq API key (`gsk_...`, `.env` only) |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Generative model name (default in `config.py`) |
| `LLM_MIN_INTERVAL_S` | `2.5` | Minimum seconds between two real calls (`>= 0`) |
| `LLM_MAX_RETRIES` | `2` | Retries after retryable errors (`0..3`) |
| `LLM_NATIVE_SCHEMA` | `1` (`True`) | Use `json_schema` (`strict: false`) when `1`, else `json_object` |
| `LLM_TIMEOUT_S` | `60.0` | HTTP request timeout in seconds (`> 0`) |
| `LLM_REASONING_EFFORT` | `low` | Reasoning effort: `low`, `medium`, or `high` |
| `LLM_MAX_COMPLETION_TOKENS` | `1500` | Default `max_completion_tokens` cap (`1..8000`) |
| `LLM_MAX_PROMPT_TOKENS` | `4000` | Max estimated prompt tokens (`100..8000`) |
| `LLM_TPM_LIMIT` | `7000` | Local sliding-window tokens/minute limit (`1000..100000`) |
| `LLM_DAILY_REQUESTS` | `900` | Local 24-hour real request budget (`1..100000`) |
| `LLM_DAILY_TOKENS` | `180000` | Local 24-hour real token budget (`1000..10000000`) |
