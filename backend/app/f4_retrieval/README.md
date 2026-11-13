# F4 Retrieval

## Purpose
Performs hybrid search combining BM25 keyword matching via SQLite FTS5 and dense embedding cosine similarity, applies Reciprocal Rank Fusion (RRF), expands queries via the legal ontology and citation graph, ranks results by legal norm hierarchy, and evaluates retrieval quality with Recall@k and Mean Reciprocal Rank (MRR).

## Input
- For retrieval (F4.1-F4.5): Normalized query, effective date, ontology concepts, and article citation graph.
- For retrieval evaluation (F4.6): Iterable of `Case` instances containing `question_id`, `expected` (`frozenset[int]` of target `article_version` IDs), `retrieved` (`tuple[int, ...]` of ranked `article_version` IDs), `should_refuse`, and `skipped`.

## Output
- For retrieval (F4.1-F4.5): Ranked list of `article_version` IDs.
- For retrieval evaluation (F4.6): Summary metrics dictionary (`n`, `recall@1`, `recall@3`, `recall@5`, `mrr`) computed over scorable cases.

## Key functions
- `# @feature F4.6 Case - single retrieval evaluation case with expected and retrieved IDs`
- `# @feature F4.6 first_rank - find 1-based rank of the first expected ID in retrieved results`
- `# @feature F4.6 scorable - filter evaluation cases to keep only scorable ones`
- `# @feature F4.6 recall_at_k - compute Recall@k across scorable retrieval cases`
- `# @feature F4.6 mrr - compute Mean Reciprocal Rank across scorable retrieval cases`
- `# @feature F4.6 metrics_report - build summary dictionary with count, Recall@k values, and MRR`

## Tests
- `backend/tests/f4_retrieval/test_metrics.py`

## Demo
`make demo F=F4.6` or `python -m app.f4_retrieval.f4_6_metrics`

## Known limits
- Retrieval metrics evaluate only whether at least one expected `article_version` ID appears in the top `k` (`recall_at_k`) and the reciprocal rank of the first hit (`mrr`). Refusal accuracy is evaluated separately in F5.6 / F7.3.

## Owner
TODO

## Buddy
TODO
