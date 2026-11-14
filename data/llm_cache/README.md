# Shared LLM Cache (`data/llm_cache/`)

This folder holds exported `llm_cache` snapshots (`llm_cache.jsonl`) containing shared model answers computed on **public legal text only**. No API keys, prompts with personal data, or SQLite database files are stored here.

- **Committed on purpose**: unlike `data/db/`, `llm_cache.jsonl` is tracked in Git so teammates can share real-model results offline and avoid re-spending daily Groq token quotas.
- **Same model for all members**: every team member must run the same course model (`LLM_MODEL=openai/gpt-oss-120b` in `config.py`) so cache keys match across machines.
- **Export from your local database**:
  ```bash
  python tools/run.py llm-cache-export
  ```
- **Import into your local database** (after `db-init`; existing keys are never overwritten):
  ```bash
  python tools/run.py llm-cache-import
  ```
- **Pre-commit size limit**: pre-commit rejects added files larger than **500 KB**. If `llm_cache.jsonl` grows past 500 KB, stop and tell the Lead before committing.
- **No fake rows**: both `llm-cache-export` and `llm-cache-import` skip rows whose `model` equals `fake-model` (`FAKE_MODEL_NAME`), so fake offline responses are never shared or imported.
