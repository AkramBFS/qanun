# F4 Retrieval

## Purpose
Performs hybrid search combining BM25 keyword matching via SQLite FTS5 and dense embedding cosine similarity, applies Reciprocal Rank Fusion (RRF), expands queries via the legal ontology and citation graph, ranks results by legal norm hierarchy, and evaluates retrieval quality with Recall@k, Mean Reciprocal Rank (MRR), and diagnostic evaluation reports.

## Input
- For retrieval (F4.1-F4.5): Normalized query, effective date, ontology concepts, and article citation graph.
- For retrieval evaluation (F4.6): Iterable of `Case` instances containing `question_id`, `expected` (`frozenset[int]` of target `article_version` IDs), `retrieved` (`tuple[int, ...]` of ranked `article_version` IDs), `should_refuse`, and `skipped`.
- For evaluation runner (F4.6): Test set JSON file path, search callable, and output directory.

## Output
- For retrieval (F4.1-F4.5): Ranked list of `article_version` IDs.
- For retrieval evaluation (F4.6): Summary metrics dictionary (`n`, `recall@1`, `recall@3`, `recall@5`, `mrr`) computed over scorable cases.
- For evaluation runner (F4.6): Detailed per-question diagnostic tables, JSON report, and Markdown report.

## Key functions
- `# @feature F4.4  OntologyService - expands queries with synonyms and concept hierarchy`
- `# @feature F4.4  OntologyService.expand - returns deterministic expansion terms for query`
- `# @feature F4.5  GraphService - legal relation graph expansion and norm conflict resolution`
- `# @feature F4.5  GraphService.neighbors - returns outgoing/incoming relations for an article`
- `# @feature F4.5  GraphService.expand - adds applying/modifying texts for retrieved hits`
- `# @feature F4.5  GraphService.rank_by_norm - orders items and records norm conflicts`
- `# @feature F4.5  GraphService.export - builds GraphData payload for UI visualization`
- `# @feature F4.5  GraphService.export_triples - exports sourced relational triples`
- `# @feature F4.6  Case - single retrieval evaluation case with expected and retrieved IDs`
- `# @feature F4.6  first_rank - find 1-based rank of the first expected ID in retrieved results`
- `# @feature F4.6  scorable - filter evaluation cases to keep only scorable ones`
- `# @feature F4.6  recall_at_k - compute Recall@k across scorable retrieval cases`
- `# @feature F4.6  mrr - compute Mean Reciprocal Rank across scorable retrieval cases`
- `# @feature F4.6  metrics_report - build summary dictionary with count, Recall@k values, and MRR`
- `# @feature F4.6  to_version_id - extracts integer version id from retriever result`
- `# @feature F4.6  evaluate_retriever - runs retrieval evaluation across test questions`
- `# @feature F4.6  question_rows - builds detailed diagnostic rows for evaluated questions`
- `# @feature F4.6  build_report - builds structured report dictionary from evaluation run`
- `# @feature F4.6  report_to_markdown - formats evaluation report as readable markdown`
- `# @feature F4.6  save_report - writes report to json and markdown files`
- `# @feature F4.6  make_bm25_search - creates search callable wrapping Bm25Retriever`
- `# @feature F4.6  main - CLI entry point for retrieval evaluation runner`

## Tests
- `backend/tests/f4_retrieval/test_metrics.py`
- `backend/tests/f4_retrieval/test_eval.py`
- `backend/tests/f4_retrieval/test_ontology.py`
- `backend/tests/f4_retrieval/test_graph.py`

## Demo
`make demo F=F4.6` or `python -m app.f4_retrieval.f4_6_eval --help`

## Known limits
- Retrieval metrics evaluate only whether at least one expected `article_version` ID appears in the top `k` (`recall_at_k`) and the reciprocal rank of the first hit (`mrr`). Refusal accuracy is evaluated separately in F5.6 / F7.3.
- `make_bm25_search` requires a built SQLite database containing populated `fts_article` and `article_version` tables.

## Owner
Moundji

## Buddy
Lead
