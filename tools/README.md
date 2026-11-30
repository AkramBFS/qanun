# Project Tooling (`tools/`)

## Purpose
Cross-platform CLI runner, quality gates, machine-generated documentation builders, oral-defence drill utilities, Playwright smoke tests, retrieval/corpus audit scripts, and Git pre-commit/pre-push hooks. Every command works identically via `make <target>` or `python tools/run.py <target>` (required on Windows without `make`).

## Input
- Source trees (`backend/app/`, `frontend/src/`), `backend/migrations/*.sql`, `tools/features.json`, staged Git file paths (in hooks), and local SQLite database (`data/db/jurideazor.sqlite`) for audit/eval commands.

## Output
- Automated test, lint, and smoke exit codes.
- Machine-generated documentation: [docs/FEATURE_INDEX.md](../docs/FEATURE_INDEX.md), [docs/CONTRACTS.md](../docs/CONTRACTS.md), [docs/diagrams/er.mmd](../docs/diagrams/er.mmd).
- Reproducible measurement reports under `docs/results/` and `docs/measures/`.

## Key functions
- [run.py](run.py): Unified CLI dispatcher (`setup`, `dev-backend`, `dev-frontend`, `test`, `smoke`, `lint`, `format`, `index`, `where`, `demo`, `drill`, `eval`, `db-init`, `db-load`, `llm-*`, `search`, `embed*`, `ask`, `collect`, `ocr-*`, `testset-build`, audits).
- [check_tags.py](check_tags.py): AST validator enforcing 3-line `@feature`/`@tests`/`@demo` blocks and valid `tools/features.json` IDs on public definitions in `backend/app/` (excluding `demos/`).
- [build_feature_index.py](build_feature_index.py): Generates or `--check`s `docs/FEATURE_INDEX.md` from tags in `backend/app/` and `frontend/src/`.
- [where.py](where.py) and [drill.py](drill.py): Locate tagged code for a feature ID/prefix and pick random implemented features for oral-defence practice.
- [gen_contracts.py](gen_contracts.py) and [gen_er.py](gen_er.py): Deterministically generate or `--check` `docs/CONTRACTS.md` and `docs/diagrams/er.mmd`.
- [smoke.py](smoke.py): Headless Playwright end-to-end check across EN/FR routes, themes, live question submission, workbench tabs, and 11 dismissable layer contracts.
- [hooks/forbid_secrets.py](hooks/forbid_secrets.py) and [hooks/pre_push.py](hooks/pre_push.py): Block `.env`, SQLite files, raw PDFs under `data/`, API key literals (`AIza...`, `gsk_...`), and direct pushes to `main`/`dev`.
- Audit & build helpers: [bm25_audit.py](bm25_audit.py), [hybrid_depth_check.py](hybrid_depth_check.py), [corpus_stats.py](corpus_stats.py), [testset_build.py](testset_build.py), [audit_gray.py](audit_gray.py), [colab/embed_corpus.py](colab/embed_corpus.py).

## Tests
- `tools/tests/test_run.py`, `test_check_tags.py`, `test_build_feature_index.py`, `test_where_and_drill.py`, `test_gen_contracts.py`, `test_gen_er.py`, `test_hooks.py`, `test_bm25_audit.py`, `test_hybrid_depth_check.py`, `test_corpus_stats.py`, `test_colab_embed_corpus.py`, `test_ui_revision.py`.

## Demo
- `python tools/run.py where X4`
- `python tools/run.py drill --seed 42 --reveal`
- `python tools/run.py index --check`

## Known limits
- `check_tags.py` validates Python files under `backend/app/` via AST; frontend JSX tags are indexed by `build_feature_index.py` but not enforced by `check_tags.py`.
- `tools/smoke.py` requires Playwright and Chromium, Microsoft Edge, or Chrome installed locally; CI runs offline `pytest` without Playwright browser binaries.
- `python tools/run.py test` runs `smoke.py` only when called with no extra pytest arguments.

## Owner
Lead (Akram)
