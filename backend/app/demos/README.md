# Feature Console Demos (`backend/app/demos/`)

## Purpose
Self-contained offline console demonstrations invoked via `make demo F=<ID>` or `python tools/run.py demo <ID>`. Each demo exercises one sub-feature end-to-end on synthetic FAKE data (or the local corpus where explicitly documented) so every feature can be demonstrated live during oral defence without spending LLM quota or mutating the database.

## Input
- Feature ID passed to `python tools/run.py demo <ID>` (mapped by lowercasing and replacing `.` with `_`, e.g., `F6.2` → `app.demos.f6_2`).
- Optional trailing CLI flags forwarded to the demo module (`argv`).

## Output
- Human-readable console output illustrating inputs, intermediate traces, and verified outputs, exiting with code `0`.

## Key functions
- **Cross-cutting (Lead):** [x1.py](x1.py) (`X1` LLM gateway), [x2.py](x2.py) (`X2` SQLite schema & FTS5), [x3.py](x3.py) (`X3` config & masked secrets), [x4.py](x4.py) (`X4` UTC logging, redaction & call counter).
- **Retrieval (Lead):** [f4_1.py](f4_1.py) (`F4.1` BM25), [f4_2.py](f4_2.py) (`F4.2` dense embeddings & `.npz`), [f4_3.py](f4_3.py) (`F4.3` RRF fusion).
- **Reasoning & Evaluation (Lead):** [f5_5.py](f5_5.py) (`F5.5` pipeline & confidence), [f5_6.py](f5_6.py) (`F5.6` refusals & E12), [f7_2.py](f7_2.py) (`F7.2` eval runner & cache replay).
- **Interface API contracts (Lead):** [f6_1.py](f6_1.py) (`F6.1` Ask), [f6_2.py](f6_2.py) (`F6.2` Citation), [f6_3.py](f6_3.py) (`F6.3` Time Machine), [f6_4.py](f6_4.py) (`F6.4` Law Graph), [f6_5.py](f6_5.py) (`F6.5` Under the hood), [f6_6.py](f6_6.py) (`F6.6` Evaluation dashboard).
- **Teammate demos:** `f1_2.py`, `f2_1.py` (Souki); `f2_4.py`, `f3_1.py`–`f3_4.py`, `f5_1.py`–`f5_3.py` (Anas).

## Tests
- `backend/tests/demos/test_demos.py` verifies all 16 Lead-owned demos execute offline and exit `0`.

## Known limits
- Modules in `backend/app/demos/` are intentionally exempt from `tools/check_tags.py` per `AGENTS.md` section 7.
- `f4_1.py` uses `data/db/jurideazor.sqlite` when present and automatically falls back to a temporary FAKE database when absent.

## Owner
Lead (Akram) for demo infrastructure and Lead-owned feature demos; each feature owner maintains their own demo module.
