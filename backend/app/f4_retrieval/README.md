# F4 Retrieval

## Purpose
Performs hybrid search combining BM25 keyword matching via SQLite FTS5 and dense embedding cosine similarity, applies Reciprocal Rank Fusion (RRF), expands queries via the legal ontology and citation graph, ranks results by legal norm hierarchy, and evaluates retrieval quality with Recall@k, Mean Reciprocal Rank (MRR), and diagnostic evaluation reports.

## Input
- For retrieval (F4.1-F4.3): Raw query string (`fr`/`ar`), optional ISO `as_of` date, `k` (1..100), optional `languages` tuple, SQLite database (`fts_article`, `article_version`, `article_embedding`), optional `VersionManager`, and optional fp16 `.npz` embedding archive (`data/embeddings/bge-m3.npz`).
- For ontology/graph retrieval (F4.4-F4.5): Normalized query, effective date, ontology concepts, and article citation graph.
- For retrieval evaluation (F4.6): Iterable of `Case` instances containing `question_id`, `expected` (`frozenset[int]` of target `article_version` IDs), `retrieved` (`tuple[int, ...]` of ranked `article_version` IDs), `should_refuse`, and `skipped`.
- For evaluation runner (F4.6): Test set JSON file path, search callable, and output directory.

## Output
- For retrieval (F4.1-F4.3): Ranked `list[RetrievedArticle]` filtered to in-force versions on `as_of` with 1-based contiguous ranks, `found_by`, `method_scores`, `method_ranks`, `heading_path`, and `snippet`.
- For retrieval (F4.4-F4.5): Expanded query terms, graph-expanded candidates, and norm-ranked results with `ConflictNote` items.
- For retrieval evaluation (F4.6): Summary metrics dictionary (`n`, `recall@1`, `recall@3`, `recall@5`, `mrr`) computed over scorable cases.
- For evaluation runner (F4.6): Detailed per-question diagnostic tables, JSON report, and Markdown report.

## Key functions
- **F4.1 BM25 (Lead):** `tokenize_query`, `build_fts_query`, `Bm25Retriever` (`search`), `main` in [bm25.py](bm25.py); `validate_search_args`, `filter_candidates`, `make_snippet`, `to_retrieved_article`, `build_results`, `format_result_line` in [common.py](common.py); `Retriever` protocol in [retriever.py](retriever.py); unified CLI `main` in [search_cli.py](search_cli.py).
- **F4.2 Dense (Lead):** `TextEmbedder`, `BgeM3Embedder` (`BAAI/bge-m3`), `HashingEmbedder` (offline tests), `make_embedder`, `embedding_text`, `DenseRetriever` (`search`, `reload`), `export_articles_jsonl`, `embed_corpus`, `dump_embeddings_npz`, `import_embeddings_report`, `import_embeddings`, `EmbeddingsMissing`, `EmbedderUnavailable`, `main` in [dense.py](dense.py).
- **F4.3 RRF Fusion (Lead):** `rrf_fuse` (`k=60`), `HybridRetriever` (`search` with automatic BM25 fallback when embeddings or `sentence-transformers` are unavailable) in [fusion.py](fusion.py).
- **F4.4 Ontology Expansion (Moundji):** `OntologyService` (`load_db`, `load_csv`, `descendants`, `expand`) in [ontology.py](ontology.py): expands queries with synonyms and downward narrower concepts without sibling pollution; supports `ONTOLOGY_INCLUDE_UNVERIFIED` (`"0"` default per D-034/D-043/D-045 to exclude `draft-unverified` rows at runtime without breaking hierarchy validation; `"1"` to opt in for A/B ablations).
- **F4.6 Retrieval Evaluation (Moundji):**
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
- `backend/tests/f4_retrieval/test_bm25.py` (F4.1)
- `backend/tests/f4_retrieval/test_common.py` (F4.1)
- `backend/tests/f4_retrieval/test_search_cli.py` (F4.1)
- `backend/tests/f4_retrieval/test_dense.py` (F4.2)
- `backend/tests/f4_retrieval/test_fusion.py` (F4.3)
- `backend/tests/f4_retrieval/test_ontology.py` (F4.4)
- `backend/tests/f4_retrieval/test_graph.py` (F4.5)
- `backend/tests/f4_retrieval/test_contracts.py` (F4.1-F4.5)
- `backend/tests/f4_retrieval/test_compare.py` (F4.6)
- `backend/tests/f4_retrieval/test_metrics.py` (F4.6)
- `backend/tests/f4_retrieval/test_eval.py` (F4.6)

## Demo
- `make demo F=F4.1` / `python tools/run.py demo F4.1` (BM25 keyword retrieval)
- `make demo F=F4.2` / `python tools/run.py demo F4.2` (dense embedding, `.npz` round-trip, FR/AR & temporal search)
- `make demo F=F4.3` / `python tools/run.py demo F4.3` (Reciprocal Rank Fusion)
- `make demo F=F4.6` or `python -m app.f4_retrieval.f4_6_eval --help`

## Known limits
- **F4.1 (BM25):** Article numbers in queries match digits inside body/heading text rather than article-number metadata; keyword search does not bridge French lexical synonyms without F4.2/F4.4 (`D-011`).
- **F4.2 (Dense):** Real `BAAI/bge-m3` encoding requires optional `backend/requirements-embed.txt` (`sentence-transformers`, `torch`); offline tests use deterministic `HashingEmbedder` (`D-016`).
- **F4.3 (RRF Fusion):** RRF scores depend on rank only (`k=60`, bounded near `0..0.0328`) and fall back to BM25 alone when dense vectors or the local embedder are unavailable (`D-016`, `D-024`).
- Retrieval metrics evaluate only whether at least one expected `article_version` ID appears in the top `k` (`recall_at_k`) and the reciprocal rank of the first hit (`mrr`). Refusal accuracy is evaluated separately in F5.6 / F7.3.
- `make_bm25_search` requires a built SQLite database containing populated `fts_article` and `article_version` tables.

## Owner
- `F4.1`, `F4.2`, `F4.3`: Lead (Akram)
- `F4.4`, `F4.5`, `F4.6`: Moundji

## Buddy
Lead / Moundji
