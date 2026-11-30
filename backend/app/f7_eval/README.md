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
- `# @feature F7.3  hit_at_k - binary indicator whether any expected ref appears in top k`
- `# @feature F7.3  recall_at_k - fraction of expected refs found within the first k hits`
- `# @feature F7.3  reciprocal_rank - inverse 1-based rank of first expected ref found`
- `# @feature F7.3  rank_of_first_expected - 1-based position of first relevant retrieved ref`
- `# @feature F7.3  summarize - aggregates QuestionOutcomes into MetricSummary statistics`
- `# @feature F7.1  load_questions_csv - parses annotated evaluation questions from CSV`
- `# @feature F7.1  import_questions - inserts annotated benchmark questions into qa_test`
- `# @feature F7.1  assign_split - partitions questions into stratified dev/heldout sets`
- `# @feature F7.2  EvalRunner.run_all - evaluates RunConfig across EvalQuestions`
- `# @feature F7.4  comparison_table - formats evaluation RunReports as Markdown or CSV`

## Tests
- `backend/tests/f7_eval/test_testset.py`
- `backend/tests/f7_eval/test_contracts.py`

## Demo
`make demo F=F7.3` or `python -m app.f7_eval.f7_3_testset`

## Known limits
- `f7_3_testset.py` validates schema structure and integrity offline without network access; semantic verification of whether expected version IDs exist in the SQLite database is deferred to evaluation runner ingestion.

## Owner
Moundji

## Buddy
Lead
