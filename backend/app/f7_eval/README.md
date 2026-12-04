# F7 Evaluation

## Purpose
Manages curated benchmark test questions and ground-truth citations, validates and loads test set JSON files, runs offline evaluation pipelines, computes retrieval and generation accuracy metrics, and exports benchmark report tables.

## Input
- JSON benchmark test set files containing arrays of test question dictionaries (`id`, `question`, `level`, `expected_version_ids`, `as_of_date`, `should_refuse`, optional `expected_answer`).
- Annotated questions in CSV format (`load_questions_csv`).
- For `EvalRunner` (F7.2): `RunConfig` (`name`, `retriever`, `split`, `k`, `use_llm`, `notes`), `EvalQuestion` rows from `qa_test`, configured retrievers, and optional `AnswerPipeline` (with `--offline` cache-only replay mode).

## Output
- Validated test question dictionaries (`f7_3_testset.py`).
- Evaluation `RunReport` (`outcomes`, overall/per-language/per-level `MetricSummary`, `llm_calls`, `run_id`), SQLite `qa_run`/`qa_result` rows, Markdown reports with explicit `not computable` labels, and DB-backed before/after comparison tables (`runner.py`, `f7_4_report.py`).

## Key functions
- `# @feature F7.3  validate_test - validates structure and fields of a test question`
- `# @feature F7.3  load_tests - loads and validates a JSON test set file`
- **F7.3 Metrics (Moundji):** `hit_at_k`, `recall_at_k`, `reciprocal_rank`, `rank_of_first_expected`, `summarize` in [metrics.py](metrics.py).
- `# @feature F7.1  load_questions_csv - parses annotated evaluation questions from CSV`
- `# @feature F7.1  import_questions - inserts annotated benchmark questions into qa_test`
- `# @feature F7.1  assign_split - partitions questions into stratified dev/heldout sets`
- `# @feature F7.1  resolve_refs - resolves canonical article refs to version ids`
- `# @feature F7.1  export_testset_json - exports dev and heldout test sets in F7.3 JSON format`
- **F7.2 Runner (Lead):** `EvalRunner` (`run_all`, `store`, `list_runs`, `load_run`, `compare_runs`), `format_run_report`, `build_runner`, `main` in [runner.py](runner.py).
- `# @feature F7.4  load_report - loads and validates a saved evaluation report JSON`
- `# @feature F7.4  check_comparable - verifies reports share identical question IDs`
- `# @feature F7.4  delta_row - computes signed metric differences between two runs`
- `# @feature F7.4  comparison_table - renders Markdown metrics table with Delta row`
- `# @feature F7.4  comparison_table - formats evaluation RunReports as Markdown or CSV` in [tables.py](tables.py)
- `# @feature F7.4  question_changes - computes per-question rank changes between runs`
- `# @feature F7.4  changes_to_markdown - formats per-question changes as Markdown table`
- `# @feature F7.4  build_comparison_markdown - formats full comparison document`
- `# @feature F7.4  main - CLI entry point for evaluation run comparison`

## CSV Format and Split Rule (D-021)
- CSV columns (`data/questions/test_set_v1.csv`, UTF-8 with optional BOM): `external_id`, `language` (`fr`/`ar`), `level` (`direct`/`combined`/`practical`/`dated`/`out_of_scope`), `question`, `expected_answer`, `expected_article_refs` (`;` separated `<ref_key>#<number>`), `as_of_date` (`YYYY-MM-DD` or empty), `should_refuse` (`0`/`1`), `annotated_by`, `notes`.
- Split rule (**D-021**): within each `level`, order questions by `external_id`; using 1-based positions, `(pos mod 5) in {2, 4}` go to `heldout` (40%) and all others go to `dev` (60%). Held-out questions are never evaluated during development.
- Arabic questions (`Q026`-`Q030`): each `expected_answer` is copied from the hand-typed, signed-off page `data/ocr_reference/A1990017_p005.txt` (JO 17/1990, p. 565); a test checks the quote is inside the cited article. They resolve to the French version of the same article because the Arabic edition is not ingested. AI-drafted wording, reviewed by Anas against the printed page.

## Tests
- `backend/tests/f7_eval/test_runner.py` (F7.2)
- `backend/tests/f7_eval/test_testset.py`
- `backend/tests/f7_eval/test_questions.py`
- `backend/tests/f7_eval/test_contracts.py`
- `backend/tests/f7_eval/test_report.py`

## Demo
- `make demo F=F7.2` / `python tools/run.py demo F7.2` (offline dev run, cache-only replay with `skipped` handling, DB listing and comparison)
- `make eval` / `python tools/run.py eval --list`
- `make demo F=F7.4` or `python -m app.f7_eval.f7_4_report --help`

## Known limits
- **F7.2 (Runner):** CLI runs evaluate `dev` by default and refuse `heldout` / `all` unless `--allow-heldout` is passed (`D-022`). Quota/budget errors mark remaining uncached questions `skipped` (never `failed`) and switch to `CacheOnlyBackend` (`E25`). Metrics that cannot be computed (such as `citation_validity` when `use_llm=False`, or `calculation_accuracy` while `F5.4` is a stub) display `not computable (<reason>)` rather than `0.000`.
- `f7_3_testset.py` validates schema structure and integrity offline without network access; semantic verification of whether expected version IDs exist in the SQLite database is deferred to evaluation runner ingestion.

## Owner
- `F7.2`: Lead (Akram)
- `F7.3`, `F7.4`: Moundji

## Buddy
Lead / Moundji
