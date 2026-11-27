# F7 Evaluation

## Purpose
Manages curated benchmark test questions and ground-truth citations, validates and loads test set JSON files, runs offline evaluation pipelines, computes retrieval and generation accuracy metrics, and exports benchmark report tables.

## Input
- JSON benchmark test set files containing arrays of test question dictionaries (`id`, `question`, `level`, `expected_version_ids`, `as_of_date`, `should_refuse`, optional `expected_answer`).
- Annotated questions in CSV format (`load_questions_csv`).

## Output
- Validated test question dictionaries (`f7_3_testset.py`).
- Evaluation run outcomes, execution metrics, and comparison tables.

## Key functions
- `# @feature F7.3  validate_test - validates structure and fields of a test question`
- `# @feature F7.3  load_tests - loads and validates a JSON test set file`
- `# @feature F7.1  load_questions_csv - parses annotated evaluation questions from CSV`
- `# @feature F7.1  import_questions - inserts annotated benchmark questions into qa_test`
- `# @feature F7.1  assign_split - partitions questions into stratified dev/heldout sets`
- `# @feature F7.2  EvalRunner.run_all - evaluates RunConfig across EvalQuestions`
- `# @feature F7.4  load_report - loads and validates a saved evaluation report JSON`
- `# @feature F7.4  check_comparable - verifies reports share identical question IDs`
- `# @feature F7.4  delta_row - computes signed metric differences between two runs`
- `# @feature F7.4  comparison_table - renders Markdown metrics table with Delta row`
- `# @feature F7.4  question_changes - computes per-question rank changes between runs`
- `# @feature F7.4  changes_to_markdown - formats per-question changes as Markdown table`
- `# @feature F7.4  build_comparison_markdown - formats full comparison document`
- `# @feature F7.4  main - CLI entry point for evaluation run comparison`

## Tests
- `backend/tests/f7_eval/test_testset.py`
- `backend/tests/f7_eval/test_contracts.py`
- `backend/tests/f7_eval/test_report.py`

## Demo
`make demo F=F7.4` or `python -m app.f7_eval.f7_4_report --help`

## Known limits
- `f7_3_testset.py` validates schema structure and integrity offline without network access; semantic verification of whether expected version IDs exist in the SQLite database is deferred to evaluation runner ingestion.

## Owner
Moundji

## Buddy
Lead
