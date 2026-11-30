# Common Cross-Cutting Layer (X1–X4)

## Purpose
Provides the shared infrastructure used across every backend feature without orchestration frameworks or global mutable state:
- **X1 (LLM gateway and cache):** Single choke point for every generative model call (`openai/gpt-oss-120b` via Groq HTTP API), with SQLite response caching (`llm_cache`), call logging (`llm_call_log`), local per-minute and 24-hour budgets, retries with backoff, Pydantic JSON validation with one repair call, versioned prompt loading, and shared JSONL cache export/import (`D-008`).
- **X2 (Database and migrations):** SQLite connection setup (`PRAGMA foreign_keys = ON`, `WAL`, `sqlite3.Row`), sequential checksummed migration runner (`0001_initial.sql`, `0002_llm_call_log.sql`), centralized Pydantic domain models (`models.py`), canonical `<ref_key>#<number>` helpers (`refs.py`), single-source temporal rules (`temporal.py`), language/PII detection (`textutil.py`), and all parameterised SQL data-access helpers (`repository.py`).
- **X3 (Config and secrets):** Frozen `Settings` dataclass loaded and validated from environment variables (`.env`), with secret masking (`masked_groq_api_key`, safe `__repr__`) and repository-relative DB path resolution.
- **X4 (Logging and call counter):** Unified UTC ISO-8601 logging configuration for API, pipeline, and CLIs, automatic secret and personal-data redaction (`RedactingFilter`, `sanitize_log_text`), and easy-to-read cumulative and 24-hour LLM call-counter summaries (`read_call_counter`, `format_call_counter`).

## Input
- Environment variables from `.env` / process environment (`LLM_MODE`, `GROQ_API_KEY`, `LLM_MODEL`, `DB_PATH`, `ENV`, `LOG_LEVEL`, `LLM_*`, `COLLECT_*`, `PIPELINE_*`, `EMBED_*`).
- Versioned prompt templates in `prompts/<name>.v<N>.txt` (`LLMRequest`, optional Pydantic schema class).
- Numbered SQL migrations in `backend/migrations/` (`0001_initial.sql`, `0002_llm_call_log.sql`).
- SQLite database file path (`data/db/jurideazor.sqlite`) and shared cache snapshots (`data/llm_cache/llm_cache.jsonl`).

## Output
- `LLMResult` (validated text or Pydantic instance, token/latency/cache metadata) and non-PII `B-002` stage telemetry captured via `LLMGateway.capture_telemetry()`.
- Validated domain Pydantic models (`ArticleVersionView`, `Answer`, `VersionLookup`, `RunReport`, etc.) and deterministic SQLite read/write records.
- Immutable `Settings` instance, UTC-formatted redacted log lines on `stderr`, and `CallCounterSnapshot` / formatted call-counter reports.

## Key functions
- **X1:** `LLMGateway` (`generate_text`, `generate_json`, `stats`, `capture_telemetry`), `compute_cache_key`, `make_gateway`, `get_gateway`, `export_cache`, `import_cache`, `run_baseline`, `main` in [llm_gateway.py](llm_gateway.py); `FakeBackend`, `FlakyBackend`, `CacheOnlyBackend`, `GroqBackend` in [llm_backends.py](llm_backends.py); `estimate_tokens`, `BudgetLimiter` in [llm_budget.py](llm_budget.py); `load_prompt`, `render_prompt` in [prompts.py](prompts.py).
- **X2:** `connect` in [db.py](db.py); `apply_migrations`, `db_init`, `current_version`, `list_migrations`, `main` in [migrate.py](migrate.py); `format_article_ref`, `split_article_ref`, `article_sort_key` in [refs.py](refs.py); `parse_iso_date`, `is_in_force`, `version_reliably_in_force` in [temporal.py](temporal.py); `normalize_language_code`, `detect_language`, `detect_personal_data` in [textutil.py](textutil.py); `CorpusLanguage` vs widened `Language` and `Analysis` (`search_query_fr`, `reply_language`) in [models.py](models.py); repository helpers (`rebuild_fts`, `fetch_version_views`, `list_corpus_languages`, `inspect_db_health`, `fetch_corpus_stats`, `llm_cache_*`, `llm_call_log_insert`, `llm_call_stats`, `llm_real_call_total`, `llm_usage_since`) in [repository.py](repository.py).
- **X3:** `Settings`, `Settings.masked_groq_api_key`, `get_settings`, `resolve_db_path` in [config.py](config.py).
- **X4:** `sanitize_log_text`, `RedactingFilter`, `configure_logging`, `get_logger`, `CallCounterSnapshot`, `read_call_counter`, `format_call_counter` in [app_logging.py](app_logging.py).

## Tests
- `backend/tests/common/test_llm_gateway.py`, `test_llm_backends.py`, `test_llm_budget.py`, `test_prompts.py`
- `backend/tests/test_db.py`, `backend/tests/common/test_migrate.py`, `test_models.py`, `test_refs.py`, `test_repository.py`, `test_schema.py`, `test_temporal.py`, `test_textutil.py`
- `backend/tests/test_config.py`, `backend/tests/test_health.py`
- `backend/tests/common/test_logging.py`

## Demo
- `python tools/run.py demo X1` (`make demo F=X1`)
- `python tools/run.py demo X2` (`make demo F=X2`)
- `python tools/run.py demo X3` (`make demo F=X3`)
- `python tools/run.py demo X4` (`make demo F=X4`)

## Known limits
- `fts_article` is a standalone FTS5 virtual table without SQLite triggers (`D-006`); callers must invoke `rebuild_fts(conn)` after modifying article text.
- `LLM_MODE=real` requires a personal `GROQ_API_KEY` in local `.env` and enforces local per-minute (`7,000` TPM, `2.5` s spacing) and 24-hour (`900` requests, `180,000` tokens) budgets (`D-008`).
- Pending schema evolution `0003` (`legal_text.language`, `legal_text.parallel_of_id`, `qa_test.language`, `P-008`) awaits Lead confirmation alongside Arabic corpus ingestion.

## Owner
Lead (Akram)
