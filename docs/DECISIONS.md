# Architectural Decision Records (ADR)

This document records the architectural and engineering decisions for Jurideazor.

## ADR Template

- **ID**: `D-XXX`
- **Status**: Accepted | Deprecated | Superseded
- **Context**: Context and problem statement.
- **Decision**: The selected solution.
- **Consequences**: Trade-offs, benefits, and obligations.

---

## Accepted Decisions

### D-001: Monorepo with strict branch hierarchy and squash merges into dev
- **Status**: Accepted
- **Context**: The project combines backend, frontend, tools, documentation, and evaluation assets. Multiple students collaborate on distinct features.
- **Decision**: Maintain a single monorepo with `main` <- `dev` <- `feature/x`. `main` and `dev` are protected. All feature branches PR into `dev` and are squash-merged upon approval and green CI. Only the Lead merges `dev` into `main` at milestone gates.
- **Consequences**: Clean, bisectable history on `dev`; no accidental breaking commits on protected branches.

### D-002: SQLite with FTS5, NumPy vector search, hand-written pipeline, no orchestration frameworks
- **Status**: Accepted
- **Context**: High inspectability and deterministic execution are required. Orchestration frameworks (LangChain, LlamaIndex, CrewAI) add unnecessary abstraction layers and make oral defence explanations difficult.
- **Decision**: Use SQLite with FTS5 for BM25 search, NumPy for local cosine similarity ranking, and hand-written Python functions for the Q0–Q8 pipeline.
- **Consequences**: Every line of execution is transparent and explainable by team members; zero heavy external agent dependencies.

### D-003: LLM_MODE=fake in automated tests and CI
- **Status**: Accepted
- **Context**: Automated tests and CI pipelines must run offline, deterministically, fast, and without leaking or requiring secret API keys.
- **Decision**: Set `LLM_MODE=fake` as default in tests and CI. `LLMGateway` returns canned or deterministic test responses when `LLM_MODE=fake`.
- **Consequences**: CI never hits external APIs, costs zero tokens, and cannot fail due to network instability.

### D-004: Deterministic article segmentation and numbering-sequence validation
- **Status**: Accepted
- **Context**: Legal documents contain cross-references, running headers, amendments, and typographical noise that mimic article titles. The extraction must be strictly deterministic without hallucinations or silent dropping of text.
- **Decision**: Combine strict article header regex matching (capital A, mandatory separator) with a greedy numbering-sequence validation automaton featuring one-candidate lookahead; detect headings positionally; keep preamble and closing formula strictly separated; remove running headers and footers by page repetition frequency; repair hyphenated line breaks using the document's own extracted vocabulary; and perform zero database writes until migrations/schema exist.
- **Consequences**: Complete deterministic auditability; transparent rejection logging; human verification checklist generation.
- **Rejected Alternatives**:
  - *Accept every 'Art' line*: Rejected because running headers, wrapped lines, and cross-references produce dozens of false article candidates.
  - *Global longest-increasing-subsequence selection*: Rejected because global dynamic programming can skip valid gaps or misalign legal suffix sequences.
  - *LLM-based segmentation*: Rejected because generative parsing lacks determinism, risks token hallucinations, and violates the rule that code verifies and decides.

### D-005: Consolidated document handling: units, sub-articles, bare markers, and reflow
- **Status**: Accepted
- **Context**: Processing official consolidated texts (such as the 35-page consolidated Loi 90-11) revealed real-world drafting nuances: preliminary constitutional excerpts preceding the law, consolidated sub-articles inserted by amendments (e.g. `Art. 73-1` to `73-6`), typographical noise like running guide words (`Art. 9`, `Art. 20`) and garbled headers (`Relations de travaill`), and single-occurrence words broken across line wraps (`ap-porter`).
- **Decision**:
  1. *Two-Text Partitioning (`front` vs `main`)*: Detect the law boundary at the first strict Article 1 (e.g. `Article ler`). Segment lines before this page as `front` matter with unconstrained starting base (`start_base=None`); segment lines from that page onward as `main` law enforcing `start_base=1`.
  2. *Sub-Article Sequence Support*: Support hyphenated sub-article numbering (`num-sub`) in regex and sequence automaton. Sub-articles (`sub_next`) progress monotonically under their parent base (`73-1`, `73-2`) and reset upon base advance (`74`). Disallow premature or isolated sub-article jumps (`sub_without_base`, `sub_jump`).
  3. *Page Furniture & Guide Word Filtering*: Remove fuzzy running headers matching frequent zone keys with `difflib.SequenceMatcher` ratio >= 0.9. If a document contains >= 20 strict headers, remove all bare guide words (`BARE_MARKER_RE`), while strictly protecting valid headers with trailing text and structural headings. Rejoin split header lines where separators wrap to the subsequent line.
  4. *Vocabulary-Constrained Dehyphenation*: Retain a line-ending hyphen (`a + b`) only if both prefix and suffix exist independently in the document vocabulary and their concatenation does not (e.g. `au-delà`, `délai-congé`). In all other cases, join without hyphen (e.g. `ap-porter` -> `apporter`, `or-ganisme` -> `organisme`).
- **Consequences**: Deterministic, robust extraction across complex consolidated legal gazettes without regressions on clean statutory drafts.
- **Rejected Alternatives**:
  - *Hardcoding page numbers for text partitions*: Rejected because multi-text consolidation boundaries must be determined from textual evidence (`Article ler`).
  - *Treating sub-articles as string suffixes*: Rejected because sub-articles follow integer progression rules distinct from Latin suffixes (`bis`, `ter`).

### D-006: Database schema and data-access architecture
- **Status**: Accepted
- **Context**: The preliminary ER diagram was drafted before F2.1 segmentation. The first loaded document is a consolidated PDF (not a Journal officiel issue) that contains two legal texts and amendments already applied. Schema source of truth: `backend/migrations/0001_initial.sql`.
- **Decision**: Adopt `0001_initial.sql` with nine deviations from the preliminary ER diagram:
  1. *`source_document` replaces `jo_issue`*: generic table with `kind IN ('jo_issue', 'consolidated_text', 'other')`.
  2. *Article numbering*: `article` has `base_number` (integer), `sub_number` (integer, e.g. `73-1`), `suffix` (text, e.g. `bis`) and `order_idx`; a CHECK forbids `sub_number` and `suffix` together.
  3. *Snapshot versions*: `article_version.valid_from` is nullable (start date unknown) and `version_kind` is `original`, `amendment` or `consolidated_snapshot`; `legal_text` has `is_consolidated` and `snapshot_not_before`. No date is invented.
  4. *Stable references*: `legal_text.ref_key` is a unique human key (lowercase letters, digits, hyphens); an article is referred to as `<ref_key>#<article number>`; `qa_test` stores `expected_article_refs_json`, never row ids.
  5. *Relation status*: `text_relation.status` replaces the boolean `validated`; allowed values are `'proposed'`, `'validated'`, `'rejected'`, `'unresolved'` (default `'proposed'`).
  6. *Stub texts*: `legal_text.is_stub` marks amending texts known only by citation.
  7. *Structural levels*: `structural_unit.level` is an integer between 1 and 4.
  8. *Added tables and columns*: `llm_cache` (X1 cache) and `qa_test.split` (`'dev'` or `'heldout'`, default `'dev'`).
  9. *Full-text index*: `fts_article` is a standalone FTS5 table (no `content=` option, no triggers) with columns `body` and `headings`, tokenizer `unicode61 remove_diacritics 2`; its rowid is `article_version.id`; it is refilled by `rebuild_fts`.
- **Consequences**: Consolidated snapshots load without invented dates; tests cite articles by ref, which survives a database rebuild. Because the FTS table has no triggers, any change to article text must be followed by `rebuild_fts`.

### D-007: Centralized LLM gateway architecture and failure policy
- **Status**: Accepted
- **Context**: Feature X1 requires a single choke point for generative model calls across pipeline stages while enforcing offline CI, strict rate/retry budgets, prompt versioning, SQLite caching/logging, and JSON validation without orchestration frameworks.
- **Decision**: Implement `LLMGateway` (`app.common.llm_gateway`) over pluggable synchronous `LLMBackend` implementations (`FakeBackend`, `FlakyBackend`, lazy `GeminiBackend`), backed by versioned `prompts/<name>.v<N>.txt` templates and SQLite `llm_cache` + `llm_call_log` (`0002_llm_call_log.sql`). Rejected alternatives:
  1. *LangChain / LlamaIndex / LiteLLM orchestration wrappers* — forbidden by repository rules and obscures retry, cache and repair behaviour during oral defence.
  2. *Calling `google.genai` directly inside Q1/Q6 pipeline stages* — fragments rate limiting, caching, logging and fake-mode substitution.
  3. *Storing prompts as inline Python f-strings or accepting unvalidated JSON* — breaks prompt versioning in cache keys and violates deterministic schema guarantees.
  4. *Switching models or opening extra accounts on 429 quota exhaustion* — violates course rules; raise `QuotaExhausted` referencing the teacher instead.
- **Consequences**: All tests and CI run offline (`LLM_MODE=fake`) without importing `google.genai`; every real call is metered, cached, redacted, and capped to explicit retries and one JSON repair attempt.

---

### D-008: Common model is Groq openai/gpt-oss-120b
- **Status**: Accepted (supersedes the Gemini statements of D-007 and the CDC)
- **Context**: The course replaced Gemini with `openai/gpt-oss-120b` served via Groq's OpenAI-compatible HTTP API under strict per-account free-tier quotas (30 requests/minute, 1,000 requests/day, ~8,000 tokens/minute, 200,000 tokens/day, and prompts kept under ~4,000 tokens).
- **Decision**: Rework Feature X1 (`app.common.llm_gateway`, `llm_backends`, `llm_budget`, `config`, `repository`) around Groq as follows:
  1. *HTTP adapter with `requests` (no SDK)*: `GroqBackend` calls `/chat/completions` directly via lazily imported `requests.post`; no provider SDK is installed because the API is standard HTTP JSON and `LLM_MODE=fake` imports zero HTTP libraries.
  2. *`json_schema` best-effort mode with `LLM_NATIVE_SCHEMA` fallback*: structured requests send `response_format={"type": "json_schema", "json_schema": {"name": ..., "strict": False, "schema": ...}}` by default and include the schema instruction in the system message, falling back to `{"type": "json_object"}` when `LLM_NATIVE_SCHEMA=0`.
  3. *Reasoning effort `low` and completion cap*: default `LLM_REASONING_EFFORT=low` (`include_reasoning=False`) and `LLM_MAX_COMPLETION_TOKENS=1500` because reasoning tokens count against both completion length and the 8,000 TPM / 200,000 TPD limits.
  4. *Local daily and per-minute budgets with safety margins*: `BudgetLimiter` enforces `LLM_MIN_INTERVAL_S=2.5` (30 RPM margin) and sliding-window `LLM_TPM_LIMIT=7000` (8,000 TPM margin), settling with actual reported tokens; the gateway daily guard enforces `LLM_DAILY_REQUESTS=900` (1,000 RPD margin) and `LLM_DAILY_TOKENS=180000` (200,000 TPD margin) over 24 hours of `llm_call_log`, logging one warning at 80%.
  5. *`PromptTooLarge` enforced in all modes*: `estimate_tokens(system + prompt + schema)` above `LLM_MAX_PROMPT_TOKENS` (4,000) fails fast in both `fake` and `real` modes so oversized prompts are caught offline in CI.
  6. *Cache key v2 with backend options*: `_canonical_payload` (`v: 2`) incorporates `backend.cache_options()` and the resolved effective `max_output_tokens`.
  7. *Shared cache export and import*: `llm-cache-export` and `llm-cache-import` exchange public-text `llm_cache` entries as sorted, deterministic LF JSON Lines (`data/llm_cache/llm_cache.jsonl`) using insert-if-absent semantics. *Rejected alternatives*: sharing personal `gsk_` API keys across teammates (forbidden by security and course rules), or sharing a single binary SQLite database file in Git (causes merge conflicts and leaks local state).
  8. *`quota_daily` is terminal*: a 429 response indicating a daily limit (`per day`, `TPD`, `RPD`) maps to `BackendError('quota_daily')` and immediately raises `QuotaExhausted` with no sleep or retry; non-daily 429s retry at most `LLM_MAX_RETRIES` (default 2, max 3). Never switch model or provider.
- **Consequences**: Automated tests and CI remain 100% offline with zero network calls; real-mode spending is bounded per minute and per day per personal key; team members reuse real answers safely via Git-tracked JSON Lines.

---

### D-009: Contracts: shared models, language policy, snapshot semantics
- **Status**: Accepted
- **Context**: Multiple feature owners implement F2, F3, F4, F5, F7, and the REST API in parallel across separate branches. Before feature code lands, the repository needs frozen boundary types, signatures, and behavioral invariants.
- **Decision**: Define and enforce the shared contracts across backend components and tools:
  1. *Centralized schema models*: all shared domain, retrieval, reasoning, rule/calculator, graph, and evaluation Pydantic v2 models live in `backend/app/common/models.py` (with API-only payloads in `backend/app/api/schemas.py`).
  2. *Compact LLM-facing schemas*: the four models passed into model calls (`Analysis`, `Fact`, `Claim`, `GeneratedAnswer`) use flat shapes without `Field(description=...)` and `extra="ignore"`, capped at 2,500 JSON-schema characters so structured prompts stay well within the ~4,000-token course budget.
  3. *Language policy*: text language (`Literal["fr", "ar"]`) is derived from `source_document.language` (defaulting to `"fr"` when NULL), retrieval searches both languages unless a language filter is supplied, and the answer language follows the detected language of the question (`detect_language`).
  4. *Temporal `VersionLookup` semantics*: `as_of` never returns a bare article version; it returns `VersionLookup` with explicit `VersionStatus` (`in_force`, `abrogated`, `not_yet_existing`, `before_snapshot`, `not_found`) and `reliable=False` when querying consolidated snapshots before `snapshot_not_before`.
  5. *Canonical article references and eval naming*: tests, APIs, and cross-module interfaces pass `<ref_key>#<number>` strings (via `format_article_ref` / `split_article_ref`) instead of raw database primary keys; benchmark question models are named `EvalQuestion` (never `TestQuestion`) so pytest does not collect them as test classes.
  6. *Implemented foundational helpers and read queries*: `refs.py`, `temporal.py`, `textutil.py`, `rrf_fuse`, `fetch_version_views`, and `list_version_ids` are implemented and unit-tested immediately alongside contract generation (`tools/gen_contracts.py` -> `docs/CONTRACTS.md`).
  7. *Signature lock and 501 REST stubs*: contract tests assert exact `inspect.signature` parameter lists so any interface change fails tests until updated intentionally; pending service methods raise `NotImplementedError` naming their owner, and unwired API endpoints return HTTP `501` with typed `response_model` OpenAPI schemas.
- **Consequences**: Feature teams code against one source of truth without merge-time schema drift; LLM schemas stay within token limits; `docs/CONTRACTS.md` stays synchronized via CI drift checks.

### D-010: Recall@k and MRR definitions
- **Status**: Accepted
- **Context**: Retrieval evaluation (F4.6) needs unambiguous metric definitions across questions with single or multiple expected `article_version` IDs, as well as refusal and skipped questions.
- **Decision**: A question is a hit at k if at least one expected `article_version` ID is in the top k. MRR uses 1/rank of the highest-ranked expected ID (0 if absent). Refusal and skipped questions are excluded. Reason: keeps the numbers honest.
- **Consequences**: Retrieval scores reflect only answerable questions that were actually evaluated, without distortion from unanswerable refusal cases or unexecuted skipped cases.
Renumbered from D-007 (duplicate number).

### D-011: BM25 retrieval over FTS5
- **Status**: Accepted
- **Context**: Feature F4.1 implements keyword retrieval (`Bm25Retriever`) over SQLite FTS5 (`fts_article`) as a deterministic baseline that enforces language and temporal in-force guarantees without LLM or external dependencies.
- **Decision**:
  1. *Column weights*: Score `fts_article` using `bm25(fts_article, 1.0, 0.5)` (negated to higher-is-better) weighting `body` at `1.0` and `headings` at `0.5`; heading matches supply section/chapter topic vocabulary that articles often omit in their body text while giving body text primary weight.
  2. *OR query of quoted tokens*: `tokenize_query` extracts NFC lowercased tokens (`[^\W_]+`, max 32 unique tokens) and `build_fts_query` wraps every token in doubled-escaped quotes joined with `OR` so FTS5 operators (`AND`, `OR`, `NOT`, `NEAR`, `:`, `*`) and unbalanced quotes never raise syntax errors.
  3. *Small stopword lists*: `FRENCH_STOPWORDS` and `ARABIC_STOPWORDS` are kept deliberately small (high-frequency grammatical words compared after Latin NFD folding or Arabic diacritic/tatweel stripping) so domain terms are preserved while preserving diacritics in the returned tokens.
  4. *Over-fetch and post-filter*: Query up to `MAX_CANDIDATES = 1000` FTS candidates ordered deterministically by `(score ASC, rowid ASC)`, hydrate via `fetch_version_views`, filter by `languages` and in-force status, then slice top `k` and assign 1-based `rank` only after filtering.
  5. *Shared in-force rule*: When no `VersionManager` is injected, filter via `temporal.version_reliably_in_force`, which serves as the single source of truth shared with `VersionManager` (F3.3).
- **Consequences**:
  - Historical `as_of` queries strictly prior to a consolidated text's `snapshot_not_before` date return zero snapshot results rather than speculating about unknown earlier wording.
  - Known limits: article numbers in queries match digits appearing inside body/heading text rather than article number metadata; Arabic text lacks alef/diacritic normalisation until the Arabic edition is ingested; keyword matching cannot bridge French lexical synonyms (e.g., `'renvoi'` versus `'licenciement'`), motivating ontology expansion (`F4.4`) and dense retrieval (`F4.2`).

### D-012: Test set format and validation
- **Status**: Accepted
- **Context**: Benchmark evaluation needs an unambiguous, strictly validated schema for offline test sets so that typos, missing fields, or invalid refusal definitions are caught immediately.
- **Decision**: Test set format and validation. Each question has id, question, level (direct/combined/practical), expected_version_ids, as_of_date (ISO or null), should_refuse and optional expected_answer. Refusal questions have no expected ids, answerable ones have at least one. Unknown fields are rejected to catch typos. Questions and expected ids are annotated from the legal text only, never from an LLM's memory. Reason: a malformed question silently corrupts every metric.
- **Consequences**: Test set files are validated deterministically at load time before benchmark metrics are computed.

### D-013: Collector and OCR measurement
- **Status**: Accepted
- **Context**: Feature F1 needs polite, reproducible JORADP PDF collection, local PDF registration in SQLite, and empirical selection of Arabic/French Tesseract OCR preprocessing without adding heavy vision dependencies or inventing legal numbers.
- **Decision**:
  1. *Explicit configuration & robots gate*: `collect` refuses any run (including `--dry-run`) unless `config_problems(cfg)` is empty (HTTPS URLs, host consistency, `terms_checked_on` ISO date recorded, no `FILL` markers, `automatic_download_ok` set true after reading terms and `robots.txt`). Real runs additionally enforce `robots.txt` per origin (`RobotsChecker`) and fail with status `blocked_by_robots` or `robots.txt unavailable` whenever robots cannot be fetched.
  2. *Fixed minimum interval & identifiable User-Agent*: `MinIntervalLimiter` enforces a fixed 5.0 s minimum interval by default (`COLLECT_MIN_INTERVAL_S >= 1.0`), and real runs require `COLLECT_CONTACT` in `.env` so `User-Agent` carries a real contact address or URL for site operators.
  3. *Protocol-isolated HTTP client*: `requests` is the sole HTTP client, lazily imported inside `RequestsClient` behind the `HttpClient` / `HttpResponseLike` protocols so tests, dry-runs, and CI stay 100% offline with zero network calls.
  4. *Idempotency, overwrite protection & circuit breaker*: Existing valid PDFs (`> 1024` bytes starting with `%PDF-`) are never overwritten (`already_present`), downloads stream to `.pdf.part` and atomically rename only after validation, database registration deduplicates by SHA-256 (`find_source_document_by_sha`), and `collect` stops after 3 consecutive `'failed'` statuses (`404`/`410` do not trip the breaker).
  5. *`source_document` registration & text-layer probe*: Both `collect` and `register-local` record documents in the existing `source` and `source_document` tables; `probe_pdf` samples up to the first 40 pages and chooses `'text_layer'` only when `chars_median >= 500` and `pages_below_200 <= 10%` of probed pages, else `'ocr'`.
  6. *Number-aware OCR metrics*: `ocr_metrics` measures `cer`, `wer`, `number_recall`, `number_precision`, and `digit_cer` after Unicode/diacritic/digit normalization. Legal figures (article numbers, law numbers like `90-11`, dates, durations) receive dedicated recall/precision and digit-CER metrics because a single misread digit silently corrupts a legal rule.
  7. *Measurement-driven, Pillow-only preprocessing*: Preprocessing variants (`raw`, `gray`, `autocontrast`, `otsu`, `median_otsu`, `deskew_autocontrast`, `deskew_otsu` across DPIs/PSMs) are implemented purely with Pillow (`PIL.Image`, `ImageOps`, `ImageFilter`, no OpenCV or NumPy) for cross-platform portability and oral-defence readability; the active variant (`data/manifests/ocr.chosen.json`) is chosen solely by measured evaluation on hand-typed references in `data/ocr_reference/` (`highest number recall, then lowest digit CER, then lowest CER, then fastest`, recorded in `docs/results/ocr_arabic_eval.md`).
- **Rejected Alternatives**:
  - *Scraping with a headless browser*: Rejected because JORADP serves direct PDF URLs and headless browsers add brittle runtime dependencies where polite HTTP `requests` with `robots.txt` and rate limiting suffices.
  - *OpenCV (`cv2`)*: Rejected to avoid heavy native binary dependencies when Pillow covers grayscale, autocontrast, Otsu binarization, median filtering, and projection-variance deskew cleanly.
  - *OCR through a language model*: Rejected because generative models can hallucinate digits/text, exhaust free-tier course token/RPM limits on gazette scans, and violate deterministic extraction.
  - *Copying an OCR draft as reference*: Rejected because editing a machine draft biases ground truth toward the baseline engine's errors instead of measuring printed page accuracy.

### D-014: Pipeline skeleton: graceful degradation
- **Status**: Accepted
- **Context**: `AnswerPipeline` (F5.5) orchestrates stages Q0–Q8 across features owned by different team members that land independently on `dev`. The end-to-end pipeline, REST endpoints, and CLI need to run deterministically with real BM25 retrieval and real answer composition before every optional stage (Q1 query analysis, Q2 ontology, Q4 graph, Q5 rules, Q6 generation, Q7 verification) is implemented.
- **Decision**:
  1. *Stage-level tolerance of `NotImplementedError`*: Every stage runs through private `_stage(stage_id, fn)` which records timing, gateway call deltas, and `StageTrace` status. `NotImplementedError` is caught as `status='skipped'` (`summary='not implemented yet'`), `LLMError` as `status='failed'` with the exception message, and unexpected `Exception` as `status='failed'` with the exception class name only (never leaking question text). All nine traces Q0..Q8 are always emitted in order.
  2. *Never display unverified generated text*: If Q6 generates an answer while Q7 (`CitationVerifier.verify`) raises `NotImplementedError`, the pipeline discards the generated prose and degrades to `retrieval_only` with reason `'unverified'`. If Q7 runs and fails twice, `AnswerComposer` returns a structured `'refused'` answer (`reason='unverified'`) showing only the fixed unverified notice and closest retrieved hits.
  3. *Single retry policies*: A failed Q7 report triggers at most one Q6+Q7 retry passing `failures=report.failures` and `attempt=2` (setting `retried=True`). A `PromptTooLarge` error in Q6 shrinks context once to `max(1, len(context) // 2)` articles before degrading to `retrieval_only` on a second failure or on `QuotaExhausted` / `DailyBudgetExceeded` / `InvalidModelOutput`.
  4. *Deterministic confidence rule table*: `ConfidenceScorer.score` evaluates all rules (`verifier_passed is False`, `n_sources == 0` -> `'insufficient'`; `outside_snapshot`, `interpretation_only` -> `'low'`; `retried`, `score_margin < 0.15` -> `'medium'`; else `'high'`), picks the lowest triggered level (`insufficient < low < medium < high`), and collects every matching reason in rule order.
  5. *Post-Q3 refusal order*: Refusals after retrieval are evaluated strictly in the order `out_of_scope` -> `no_result` -> `threshold` (`PIPELINE_MIN_TOP_SCORE`), returning up to three closest hits.
  6. *Plug-in path for teammates*: Teammates implement their locked contract methods (`QueryAnalyzer.analyze`, `OntologyService.expand`, `GraphService.expand`, `AnswerGenerator.generate`, `CitationVerifier.verify`, `RuleEngine.forward_chain`, `VersionManager`) in place; `AnswerPipeline.run` and `build_pipeline` automatically transition stages from `'skipped'` to `'ok'` without rewiring (`rank_by_norm` and `RuleEngine` remain explicitly skipped `'not wired yet'` until wired in the follow-up integration step).
- **Consequences**: `POST /api/ask`, `GET /api/article/{ref_key}/{number}`, and `python tools/run.py ask` work immediately against SQLite with zero LLM or teammate-branch blockers, while enforcing strict non-hallucination and verification invariants.

### D-015: Retrieval evaluation runner and measures files
- **Status**: Accepted
- **Context**: The teacher requested verifiable before and after evaluation on the BM25 retrieval baseline across the benchmark questions to diagnose Top-1 retrieval failures.
- **Decision**: Retrieval evaluation runner and measures files. Retrieval is run with k_retrieve=20 and metrics are reported at 1/3/5 so the rank of the expected article is visible for diagnosis. Refusal questions are not searched. Search errors propagate instead of being skipped. Each run is saved as JSON and Markdown under a label, existing files are never overwritten, and the before and after of any fix use the same questions. Hit@5 in the teacher's wording equals Recall@5. Reason: the teacher asked for a verifiable measured before and after, on the same questions.
- **Consequences**: Diagnostic tables show whether expected articles are absent or placed at ranks 6-20; runs produce immutable, audit-ready measures files.

### D-016: Dense retrieval with BGE-M3 and hybrid fusion
- **Status**: Accepted
- **Context**: Keyword BM25 over FTS5 (`D-011`) misses lexical paraphrases and cross-phrasing queries (e.g. "renvoyer" vs "licenciement"). Feature F4.2 adds multilingual dense semantic retrieval and Feature F4.3 fuses BM25 and dense rankings via Reciprocal Rank Fusion without introducing orchestration frameworks or heavy mandatory test dependencies.
- **Decision**:
  1. *Article as retrieval unit*: Each `article_version` is embedded as a single vector rather than chunked sub-passages. `BAAI/bge-m3`'s long context window (`EMBED_MAX_LENGTH=1024` default, up to `8192`) avoids truncating all but the longest outlier articles, and `tools/colab/embed_corpus.py` prints token-length statistics (`max`, count above `max_length`, `mean`) before encoding so truncation is explicitly observed.
  2. *Heading in embedded text (`v1` recipe)*: `embedding_text` prepends the deepest structural heading (`<last heading label>\n<normalised content>`) whenever `heading_path` is non-empty, giving short statutory articles the topical vocabulary of their title/chapter.
  3. *Dense-only representation (no sparse or multi-vector)*: Only `BAAI/bge-m3`'s single dense 1024-d normalised embedding is used. SQLite FTS5 BM25 already supplies exact keyword and digit matching, and a single dense matrix keeps storage and dot-product scoring simple in pure NumPy.
  4. *`float32` in SQLite, `fp16` `.npz` for team exchange*: `article_embedding` stores exact `float32` blobs (`dim * 4` bytes) for direct NumPy matrix multiplication, whereas `dump_embeddings_npz` and Colab export compressed `float16` `.npz` archives (halving size to stay under the 500 KB pre-commit gate) and `import_embeddings` re-normalises vectors back to unit `float32`.
  5. *Matching by `(ref, content_hash)`*: Archives store canonical `<ref_key>#<number>` and `content_hash` rather than database primary keys; imports and read-only `.npz` fallbacks reject or mark unmatched any stale vector whose article text changed.
  6. *Three ways to obtain vectors*: Vectors are not committed (git-ignored by `9e2ad66`); teammates run `embed` (about 6 minutes on CPU once the model is cached), run `tools/colab/embed_corpus.py`, or receive the `.npz` from the team drive and run `import-embeddings`.
  7. *Query embedding on CPU at query time*: `BgeM3Embedder` loads `sentence_transformers` lazily on first `encode()` (default `EMBED_DEVICE=cpu`, `EMBED_BATCH_SIZE=8`, no query prefix needed for `BAAI/bge-m3`), keeping `app.f4_retrieval.dense` import-clean (`numpy` not imported at module load).
  8. *`HashingEmbedder` for tests*: Deterministic `blake2b` unigram+bigram feature hashing (`HashingEmbedder`) stands in for `BgeM3Embedder` in all unit tests and CI so tests stay 100% offline with zero model weights.
  9. *RRF with `k=60` and `k_each = min(100, 3 * k)`*: `HybridRetriever` queries each child retriever with identical `as_of` and `languages` and `k_each = min(100, k * 3)`, then merges version IDs via `rrf_fuse(..., k=60, limit=k)` and unions `found_by`, `method_scores`, and `method_ranks`.
  10. *Graceful degradation on `EmbeddingsMissing`*: When dense vectors are missing in SQLite and `.npz`, `DenseRetriever` raises `EmbeddingsMissing` with CLI instructions, and `HybridRetriever` catches `EmbeddingsMissing`, records `'dense'` in `self.skipped`, and returns BM25 results instead of failing.
- **Consequences**: Automated tests and CI run offline without `torch` or `sentence-transformers`; dense + hybrid retrieval stays inspectable, deterministic, and resilient when embeddings are absent.

### D-017: OpenCV is an optional extra for OCR layout and CLAHE variants
- **Status**: Accepted (`D-016` is reserved by the dense-retrieval branch)
- **Context**: `PR #18` introduced three OpenCV CLAHE variants (`clahe`, `denoise_clahe`, `denoise_clahe_x1.5` in `PREPROCESSORS`) and layout detection (`app.f1_collect.layout`), causing CI and minimal environments without `cv2` to fail on `import cv2` and on `default_variants()`.
- **Decision**:
  1. *Optional extra (`backend/requirements-ocr.txt`)*: `opencv-python-headless==5.1.0.95` is packaged as an optional extra alongside `backend/requirements.txt`; CI continues installing `requirements-dev.txt` (`requirements.txt`) only.
  2. *Supersedes `D-013` point 7 for CLAHE/layout only*: Pillow-only preprocessing remains the core baseline, while OpenCV-backed CLAHE variants and two-column layout helpers remain available so all preprocessing variants can be measured empirically in `docs/results/ocr_arabic_eval.md` before selecting the active variant.
  3. *Lazy import & graceful test skip*: `default_variants()` excludes `CV2_PREPROCESSORS` unless `cv2_available()` is True; `layout.py` and `apply_preprocess` import `cv2` lazily via helpers raising `OcrUnavailable` naming `opencv-python-headless` when absent; OpenCV tests skip cleanly via `pytest.importorskip("cv2")` when absent while missing-`cv2` error paths are covered with `monkeypatch`.
- **Consequences**: Minimal installs and CI pass all offline tests with zero OpenCV binary requirement, while OCR evaluation runs can opt in with `pip install -r backend/requirements-ocr.txt`.

### D-018: A missing robots.txt (HTTP 404) means no restriction
- **Status**: Accepted
- **Context**: `joradp.dz` has no `/robots.txt` (returns HTTP 404). Under RFC 9309, an unreachable/absent `robots.txt` due to `4xx` (excluding `429`) means no crawl restriction, whereas `429`, `5xx`, timeouts, and connection errors mean the policy cannot be determined safely.
- **Decision**:
  1. `RobotsChecker` parses and obeys `2xx` responses, treats non-`429` `4xx` responses (including `404` and `410`) as allowed with message `"robots.txt absent (HTTP <code>) at <url>"`, and refuses `429`, `5xx`, timeouts, and network errors with `download_issue` status `"robots_unavailable"`.
  2. When a download proceeds after an absent `robots.txt`, `download_issue` appends `"robots.txt absent (HTTP <code>) at <url>"` to the result message so `collect_log.jsonl` records it; `joradp.dz`'s 404 observation is also recorded in `docs/results/source_terms.md`.
- **Consequences**: Collector runs proceed politely against sites with no `robots.txt` per standard RFC 9309 while still failing safely on server errors or timeouts.

### D-019: Defensive hardening for evaluation runner and test set validation
- **Status**: Accepted
- **Context**: Adversarial testing of the retrieval evaluation runner (`f4_6_eval.py`), metric computations (`f4_6_metrics.py`), and test set loading (`f7_3_testset.py`) uncovered edge cases: report labels containing path navigation fragments (`..` or `/`) could write outside the designated measures folder; test set files saved with a Windows UTF-8 Byte Order Mark (BOM) crashed `load_tests` with `JSONDecodeError`; non-positive or duplicate expected version IDs passed validation; and boolean or float cutoffs were accepted by `recall_at_k`.
- **Decision**:
  1. Enforce strict label path validation in `save_report`: reject empty labels, path separators (`/`, `\`), and directory escapes (`..`).
  2. Use `utf-8-sig` encoding in `load_tests` to transparently accept both plain UTF-8 and BOM-prefixed UTF-8 test set files.
  3. Validate that `expected_version_ids` contains only positive integers (`v > 0`) without duplicates.
  4. Enforce strict integer type checking in `recall_at_k` (`type(k) is int and not isinstance(k, bool)`).
- **Consequences**: Saved evaluation reports cannot escape their target directories, benchmark files created in Windows text editors load reliably, and evaluation metric inputs are strictly validated.

### D-020: Retrieval evaluation report comparison and strictly identical question sets
- **Status**: Accepted
- **Context**: Comparing before and after retrieval measures requires reliable, reproducible delta calculations. If two runs evaluate different question sets, metrics (Recall@k, MRR) cannot be meaningfully subtracted. Furthermore, re-running retrieval during reporting violates immutability and reproducibility.
- **Decision**:
  1. `f7_4_report.py` reads persisted JSON evaluation reports produced by `f4_6_eval.py` and never re-runs retrieval.
  2. Reports are strictly checked for comparability: all reports must contain exactly the same set of question IDs, have unique labels, and contain at least two runs.
  3. Per-question changes categorize non-refusal items into 'improved', 'worse', 'same', or 'still missing'. Refusal questions are skipped.
  4. Delta rows compute (after - before) signed differences rounded to 3 decimals.
- **Consequences**: Comparison tables are deterministic, audit-trail compliant, and immune to metric skew caused by mismatched question sets.

### D-021: Dev/held-out split rule
- **Status**: Accepted
- **Context**: Curated benchmark questions (`data/questions/test_set_v1.csv`) must be partitioned into development and held-out sets without leakage or PRNG ambiguity.
- **Decision**: Within each level, order the questions by `external_id`; with positions starting at 1, positions where `(position mod 5)` is 2 or 4 are `heldout` (40%), all others are `dev` (60%). Reason: deterministic, stratified by level, and explainable at the oral defence; held-out questions are never evaluated before the final numbers.
- **Consequences**: Every machine produces the identical split from `external_id` order without PRNG dependence, all difficulty levels remain proportionally represented, and `test_set_v1.heldout.json` stays untouched during retrieval/pipeline tuning.

### D-022: End-to-end evaluation runner persistence, cache-only replay, and metric availability
- **Status**: Accepted
- **Context**: Feature F7.2 (`EvalRunner`) executes `qa_test` questions through the real `AnswerPipeline` (Q0–Q8) while several teammate-owned stages (`F3`, `F4.4`, `F4.5`, `F5.1–F5.4`, `F7.3`, `F7.4`) are still stubs, without modifying `0001_initial.sql` or shared Pydantic contracts.
- **Decision**:
  1. *Reuse existing `qa_run` / `qa_result` schema*: Persist full `RunConfig` (plus runtime metadata) in `qa_run.config_json`, map `config.split == 'all'` to `qa_run.split = NULL` (preserving the `CHECK (split IN ('dev', 'heldout'))` constraint), and store per-question `answer_status`, `should_refuse`, `llm_calls`, `cached_calls`, `skip_reason`, and serialized `Answer` inside `qa_result.answer_json`.
  2. *Reuse Moundji's F4.6 / F7.4 code without duplication*: Delegate `summarize` to `app.f7_eval.metrics.summarize` when implemented, falling back to `app.f4_retrieval.f4_6_metrics` via canonical ref interning; adapt DB-loaded runs into `app.f7_eval.f7_4_report` (`check_comparable`, `build_comparison_markdown`) for before/after comparisons so tables are never hand-typed.
  3. *Explicit `not computable` reporting*: Whenever a metric cannot be computed (e.g. `citation_validity` when `use_llm=False` or Q6/Q7 are stubs, `calculation_accuracy` while Q5 `RuleEngine` is unwired, or an empty retrieval slice), display `"not computable (<reason>)"` and never `0.000`.
  4. *Quota exhaustion marks `"skipped"`, never `"failed"`*: Questions failing Q1/Q6 with `QuotaExhausted`, `DailyBudgetExceeded`, or `LLMConfigError` are recorded with `status='skipped'`, and remaining questions switch to `CacheOnlyBackend` so already-cached entries still replay cleanly with zero network calls.
  5. *Strict dev/held-out separation*: Default CLI runs evaluate `dev` only; `heldout` and `all` require `--allow-heldout`, never pool dev and held-out metrics, and label held-out sections prominently.
- **Consequences**: Every evaluation run and comparison is reproducible from SQLite, offline-replayable from `llm_cache`, and honest about which pipeline stages are active.

### D-023: Refusal score threshold calibration on dev split (kept at 0.0)
- **Status**: Accepted
- **Context**: Requirement F5.6 calls for calibrating `PIPELINE_MIN_TOP_SCORE` solely on the `dev` split refusal questions without inventing numbers or touching `heldout`. Stored `dev` evaluation runs #1 (`dev-bm25`, `n=18` total, `13` scorable) and #2 (`dev-hybrid`, `n=18` total, `13` scorable) contain only `2` refusal questions (`Q020` foreign jurisdiction in France, `Q022` legal advice/odds of winning), both sharing labour-law vocabulary with `loi-90-11`.
- **Measured dev numbers**:
  - Run #1 (`bm25`): `Q020` top-1 = `5.3185`, `Q022` top-1 = `5.7553`, while the lowest non-dated answerable FR `dev` question (`Q015`) has top-1 = `5.3371` (range across non-dated answerable FR `dev`: `5.3371..19.1306`; dated `Q016`: `3.1678`, `Q018`: no hit).
  - Run #2 (`hybrid`): `Q020` top-1 RRF = `0.032787` (dense `0.684`, BM25 `5.319`), `Q022` top-1 RRF = `0.029514` (dense `0.484`, BM25 `2.375`), while the lowest non-dated answerable FR `dev` question (`Q013`) has top-1 RRF = `0.031778` (dense `0.518`, BM25 `6.077`), and `Q005`/`Q015` have dense `0.554`/`0.601`. Across all `18` `dev` questions, RRF top-1 falls in `0.016393..0.032787`.
- **Decision**: Keep `PIPELINE_MIN_TOP_SCORE=0.0` (threshold gate implemented and tested in `AnswerPipeline._post_q3_refusal`, configurable via env). Do not invent a non-zero default cutoff because: (1) `n=2` in-vocabulary refusal questions are insufficient and their scores overlap answerable `dev` questions (`Q022 > Q015` on BM25; `Q020 > Q013` on hybrid RRF and dense); (2) RRF scores are rank-only (`0..0.0328`) and cannot share one numeric threshold with unbounded BM25 scores (`0..~20`) or dense cosine similarity (`-1..1`).
- **Limits & what is needed to calibrate**: At least `10–15` `dev` refusal questions including genuinely off-topic (non-labour-law) queries, `F5.1` `QueryAnalyzer` landed on `dev` to refuse wrong-jurisdiction (`Q020`) and legal-advice (`Q022`) queries at Q1, and (if a numeric score gate is kept for hybrid) thresholding on underlying similarity rather than rank-only RRF.

### D-024: Default hybrid retrieval in AnswerPipeline, VersionManager fallback, and underlying-method score margin
- **Status**: Accepted
- **Context**: `build_pipeline` and `build_runner` previously defaulted to `Bm25Retriever` without `VersionManager`, `HybridRetriever` skipped `EmbeddingsMissing` only (not `EmbedderUnavailable`), `filter_candidates` did not tolerate stub `VersionManager.versions_in_force` raising `NotImplementedError`, and `ConfidenceScorer` compared top-1 vs top-2 relative score margin against `_SCORE_MARGIN_MIN = 0.15` even though RRF (`k=60`) compresses all `18` `dev` margins in Run #2 to `0.0079..0.0803` (`< 0.15`), preventing any hybrid answer from reaching `high` confidence.
- **Decision**:
  1. *Hybrid default with per-run switching*: Default `PIPELINE_RETRIEVER=hybrid` (`HybridRetriever([bm25, dense])`) in `Settings`, `build_pipeline`, and `EvalRunner.build_runner`, preserving per-run switching (`--retriever`, `RunConfig.retriever`). Catch both `EmbeddingsMissing` and `EmbedderUnavailable` in `HybridRetriever`, recording `skipped` and `skip_reasons`, and emit `effective_method`, `fallback`, `skipped_retrievers`, and `skip_reasons` in the Q3 `StageTrace`.
  2. *`VersionManager` pass-through with stub fallback*: Inject `VersionManager` into `Bm25Retriever` and `DenseRetriever` everywhere (`pipeline.py`, `runner.py`, `bm25.py`, `search_cli.py`, `compare.py`), and catch `NotImplementedError` in private `_versions_in_force` (`f4_retrieval/common.py`) and `_is_outside_snapshot` (`pipeline.py`) so F3.3 activates automatically upon merge while preserving `version_reliably_in_force` semantics today.
  3. *Conservative-min underlying `method_scores` margin*: In `_compute_score_margin`, when top-1 and top-2 share at least one child retriever in `method_scores` with positive top-1 score, compute `min((s1_m - s2_m) / s1_m)` across shared methods (e.g., Run #2 `Q003`: `0.1552`, `Q012`: `0.2418`, `Q025`: `0.2034`), falling back to `(top1.score - top2.score) / top1.score` for single-method or non-overlapping hits.
  4. *Full Q4/Q5 wiring and real `ConfidenceSignals`*: Wire `GraphService.expand` + `rank_by_norm` (and surface `ConflictNote` limitations), `load_rule_cards` + `RuleEngine.forward_chain` (feeding Q6/Q7/Q8 and `calculation_used`), `outside_snapshot`, `interpretation_only` (`is_interpretation` or `norm_rank == 5` with circulaire limitation notes), and grounded `n_sources`.
- **Consequences**: BM25 and dense standalone behavior remain identical (`bm25_audit` numbers unchanged), `hybrid` falls back cleanly to BM25 when embeddings or `sentence-transformers` are absent, and every confidence signal reflects real runtime data rather than constants.

### D-025: REST API completion (14 endpoints), E24 health checks, E22 PII flag, F3.3/F3.4 wiring, and B-002 telemetry
- **Status**: Accepted
- **Context**: Finishing the REST API layer and repository read helpers required exposing all 14 clickthrough and library/evaluation/workshop endpoints while strictly respecting CODEOWNERS boundaries: teammate features already merged on `dev` (`F3.3`, `F3.4`, `F5.1–F5.3`) had to be wired directly, while unimplemented teammate features (`F1.5`, `F2.6`, `F4.5`) needed structured 501 responses instead of silent empties or fake data. In addition, `POST /api/ask` needed to accept questions in any language (no E19 rejection at the API boundary), detect personal data (E22) without logging PII, and expose real model-stage telemetry (`B-002`) even when `debug=false`.
- **Decision**:
  1. *14-route REST contract & library read helpers*: Keep SQL in `backend/app/common/repository.py` (`inspect_db_health`, `fetch_corpus_stats`, `list_sources`, `fetch_source_document`, `list_legal_texts`, `fetch_legal_text_by_ref`, `list_structural_units`, `list_articles_for_text`, `fetch_text_relations_for_text`) and API-only schemas in `backend/app/api/schemas.py` so `backend/app/common/models.py` stays intact. Wire `GET /api/article/{ref_key}/{number}` (`VersionManager.as_of(ref, on=as_of)`), `GET /api/article/{ref_key}/{number}/diff` (`VersionManager.diff`), `GET /api/eval/runs`, `GET /api/eval/runs/{run_id}`, `GET /api/corpus/stats`, `GET /api/texts`, and `GET /api/texts/{ref_key}`.
  2. *Structured 501 for unimplemented teammate features*: Return HTTP `501` with `detail={"status": "not_available", "feature": "<ID>", "owner": "<name>", "message": "not available yet, waiting for <ID>"}` from `GET /api/graph` (`F4.5`, Moundji), `GET /api/review/items` and `POST /api/review/{kind}/{item_id}` (`F2.6`, Souki), and `POST /api/collect/run` (`F1.5`, Souki), catching `NotImplementedError` from injected services so implementations activate automatically when merged.
  3. *E24 health readiness*: `GET /api/health` calls `inspect_db_health(db_path)` (short-timeout `BEGIN IMMEDIATE` write-lock probe + `fts_article` and `article_embedding` table/row checks) and returns `HealthResponse` with `status="ok"`, `"degraded"` (missing DB, missing keyword index, or missing meaning index), or `"unavailable"` (locked or unreadable DB) plus explicit warning tokens.
  4. *Ask input rules (E23/E22, any language accepted)*: Keep E23 empty/length validation on `AskRequest`; do NOT reject any question language in the API (cross-lingual search and answering belong to `F5.1`/`F5.2` — see `B-009`). Flag personal data (email, Algerian/international phone, 12–20 digit IDs) via `detect_personal_data` with `X-Personal-Data-Warning` / `X-Personal-Data-Categories` headers, a safe E22 limitation banner, and `Q0` trace metadata without echoing or logging raw PII.
  5. *Real B-002 stage telemetry*: Capture `model_name`, `cache_hit`, `prompt_file`, `schema_name`, and `repair_attempts` inside `LLMGateway.capture_telemetry()` + `AnswerPipeline._stage` / `_merge_traces`, and preserve public B-002 and E22 keys in `StageTrace.data` on `POST /api/ask` even when `debug=false`.
- **Consequences**: Every UI workflow has a deterministic REST contract backed by SQLite or an explicit `not available yet` payload, OpenAPI and `docs/CONTRACTS.md` stay machine-generated and synchronized, and `B-002` is closed without changing `models.py` or teammate modules.

### D-026: Full REST API integration for Frontend (F6.1–F6.6, Library, Law Graph, Workshop), Cytoscape.js graph rendering, and backend-driven E19 handling
- **Status**: Accepted
- **Context**: Migrating the React + Vite frontend (`F6`) off static UI fixture files onto the live 14-endpoint FastAPI REST contract required resolving three architectural questions with the Lead: (1) how `GraphePage.jsx` (`F6.4`) should render `GraphData`; (2) how arbitrary question languages / scripts (E19) should be handled at the UI boundary; and (3) which test runner should back `@tests` tags in `frontend/src/`.
- **Decision**:
  1. *Zero static fixture fallback in runtime views*: Remove all imports of `data/fixtures/fake_ui_*.json` from `frontend/src/`. Every view fetches live backend endpoints via `frontend/src/api/client.js` and `frontend/src/api/adapters.js` and renders designed `LoadingState`, `EmptyState`, `ErrorState`, or honest `501 NotAvailableState` cards naming the pending feature ID and owner (`F4.5` Moundji, `F1.5` Souki, `F2.6` Souki). Keep `data/fixtures/` strictly for backend tests or external inspection.
  2. *Switch `GraphePage.jsx` (`F6.4`) to Cytoscape.js*: Replace custom `<svg>` graph drawing with the pre-approved `cytoscape` package (`headless: true` fallback when `<canvas>` is unavailable in jsdom unit tests) arranged by norm rank rows with CSS theme-token styling and client-side filtering.
  3. *Keep `POST /api/ask` open to any language (backend-driven E19)*: Do not block scripts or show a preemptive client-side language warning in the `Composer`. Render the designed E19 `UnsupportedLanguageCard` only if the backend explicitly returns an unsupported-language refusal or HTTP 422 language error; defer language detection and query translation inside `F5.1` to the follow-up task after `F5.1` merges.
  4. *Frontend unit/integration test suite*: Add approved `vitest`, `jsdom`, `@testing-library/react`, and `@testing-library/jest-dom` devDependencies so every `@tests` tag in `frontend/src/` maps to an existing, offline test file.
- **Consequences**: Every user-facing screen reflects real SQLite corpus data or explicit backend status, E22/E23/E24/E10/E11/E12/UC10 states are tested automatically, and zero ungrounded legal data is ever synthesized in the browser.

### D-027: Unified UTC logging, automatic secret/PII redaction, and LLM call counter (Feature X4)
- **Status**: Accepted
- **Context**: Feature X4 previously existed only as the `llm_call_log` SQLite table and an unconfigured logger in `llm_gateway.py`, with no consistent logging setup across the FastAPI service, `AnswerPipeline`, and CLI entrypoints, no centralized secret/personal-data redaction filter, and no unified call-counter summary showing 24-hour quota consumption against local budgets.
- **Decision**:
  1. *Dedicated X4 module (`backend/app/common/app_logging.py`)*: Provide `configure_logging` (idempotent UTC ISO-8601 `stderr` handler on `"jurideazor"`, controlled by `LOG_LEVEL` in `Settings` and `.env.example`, default `INFO`), `get_logger`, `sanitize_log_text`, and `RedactingFilter`.
  2. *Defense-in-depth redaction*: Attach `RedactingFilter` on both the managed handler and child loggers so configured secrets (`GROQ_API_KEY`), provider key shapes (`gsk_...`, `AIza...`), `Bearer` tokens, email addresses, Algerian/international phone numbers, and 12–20 digit IDs are replaced with `[REDACTED*]` markers before formatting.
  3. *Safe structured events across API, pipeline, and CLIs*: FastAPI middleware (`backend/app/main.py`) logs only `method`, `path`, `status`, and `duration_ms` (never query strings, headers, or request bodies); `AnswerPipeline._finalize` logs `status`, `confidence`, `language`, `as_of`, `refusal`, `llm_calls`, `cached_calls`, and `elapsed_ms` (never raw question or answer text); Lead CLI entrypoints (`llm_gateway`, `pipeline`, `migrate`, `bm25`, `dense`, `search_cli`, `runner`) call `configure_logging()` on startup.
  4. *Easy-to-read LLM call counter*: Add `CallCounterSnapshot`, `read_call_counter` (delegating all SQL to `repository.py`), and `format_call_counter`, wired into `python tools/run.py llm-stats` to display total real backend calls, 24-hour request and token usage against local daily limits, cache-hit/fake/failure totals, and the per-`(mode, task)` breakdown without breaking existing CLI output assertions.
- **Consequences**: API, pipeline, LLM gateway, and CLI logs share one grep-friendly UTC format with zero new dependencies, zero schema changes, zero PII/secret leaks, and clear quota visibility.

### D-028: Stateless multilingual chat (Q1 detection + French search query, unified Q6 generator, language-aware Q7 verifier, cached localized notices, and per-block RTL/LTR UI)
- **Status**: Accepted
- **Context**: Jurideazor previously restricted `Language` in `models.py` to `Literal["fr", "ar"]`, carried fixed notices only in French and Arabic, parsed dates and spelled-out numbers only for French and Arabic, and left non-French questions without a French search query for BM25/hybrid retrieval against the current French-only corpus (`corpus_languages == {"fr"}`). Rather than adding a separate translator LLM call or a parallel multilingual answer path (`B-009`), the Lead approved a unified single-path design with no database migration (`source_document.language` stays `fr`/`ar`; `qa_test` stays unchanged) and two optional fields on `Analysis` (`search_query_fr`, `reply_language`).
- **Decision**:
  1. *Contract split (`CorpusLanguage` vs widened `Language`)*: Keep `CorpusLanguage = Literal["fr", "ar"]` on corpus-facing models (`ArticleVersionView`, `RetrievedArticle`, `CitedArticle`, `RetrievalResult.languages`, retriever signatures). Widen `Language` on question/answer models (`Analysis`, `AskRequest`, `Answer`, `EvalQuestion`) to any normalized ISO-639/BCP-47 language code (`fr`, `en`, `ar`, `es`, `he`, `fa`, `ur`, `zh`, `ar-DZ`, ...), validated post-parse via Pydantic `@field_validator` (`normalize_language_code`). Keeping JSON Schema as plain `{"type": "string"}` with zero `pattern` keyword preserves Groq structured-output compatibility (`Analysis.model_json_schema()` is `1,918` compact chars `<= 2,500`, empirically verified live on `openai/gpt-oss-120b`).
  2. *Zero extra LLM call per message & stateless language precedence*: `QueryAnalyzer` (`prompts/query_analysis.v2.txt`, leaving `v1` intact) detects `question_language`, optional explicit `reply_language`, and `search_query_fr` in the existing single Q1 JSON call; French questions incur zero extra LLM calls and retrieve with the original question verbatim (proved by stored DEV runs `#3` vs `#5` and `#6`: Recall@1 `0.615`, Recall@5 `0.769`, MRR `0.705`, delta `+0.000`). Reply language precedence per message is strictly: explicit `request.language` > explicit language requested inside the message (`Analysis.reply_language`) > detected `question_language` (or offline script/stopword fallback when Q1 is unavailable). UI locale (`EN`/`FR`) never decides reply language; `Home.jsx` always sends `language: null`.
  3. *Corpus-language retrieval rule & empirical Arabic decision*: `list_corpus_languages(conn)` reads the languages actually indexed in `article_version` joined with `source_document` (today `{"fr"}`). Any question whose language is not in `corpus_languages` searches with Q1's `search_query_fr` (falling back to the original question with `translation_fallback=True` when Q1 fails or returns empty). Once Arabic articles are indexed (`"ar" in corpus_languages`), Arabic questions automatically search with the original Arabic question without code changes. On the DEV-only EN/AR check set (`data/questions/dev_multilingual_check.csv`, `n=13` scorable / `n=11` non-dated, `UNREVIEWED` translations), Q1 French translation lifts BM25 Hit@5 from `0.091 -> 0.818` (EN) and `0.000 -> 0.818` (AR), while on BGE-M3 hybrid raw EN (`0.538 / 0.846 / 0.679`) and raw AR (`0.615 / 0.846 / 0.699`) score higher than translated EN (`0.462 / 0.769 / 0.625`) and AR (`0.538 / 0.769 / 0.649`) due to cross-lingual dense embeddings and BM25 lexical drag on practical paraphrase `Q013`. Because `AR raw` collapses to `0.000` whenever BM25 runs standalone or as dense fallback, and translation promotes `loi-90-11#5` and `loi-90-11#15` to rank 1 on existing DEV Arabic questions `Q026` and `Q030`, `AnswerPipeline.translate_arabic_when_unindexed` stays `True` by default (configurable for future dense-original/BM25-translated experiments).
  4. *Unified answer generator & language-aware deterministic verifier*: `AnswerGenerator` (`prompts/answer_generation.v2.txt`, leaving `v1` intact) writes prose in the chosen reply language using digits for numbers while keeping citation quotes verbatim in the original legal text. `CitationVerifier` and `number_extraction.py` recognize digits in all Unicode scripts (Latin, Arabic-Indic, Extended Arabic-Indic, Devanagari, CJK), English and Spanish spelled-out numbers/fractions/dates alongside French and Arabic, CJK/Arabic sentence terminators (`。！？؟`), and language-localized newer-version notices without weakening any of the 6 deterministic checks.
  5. *Fixed user notices*: Hand-written FR, AR (verbatim unchanged), and EN messages live in `backend/app/f5_reasoning/fixed_messages.py`. For any other language, messages are translated once from English via `LLMGateway` (`prompts/translate_fixed_messages.v1.txt`), cached in SQLite `llm_cache`, counted, and replayable offline; if the LLM is unavailable or fails, English notices are returned with an explicit note.
  6. *Frontend per-block RTL/LTR & Under-the-hood trace*: `isRtlLanguage` / `textDirection` (`frontend/src/i18n/index.js`) apply `dir="rtl"` to `ar`, `he`, `fa`, `ur` prose independently of UI locale while isolating verbatim French quotes (`dir="ltr"`) and claim markers/article refs (`<bdi dir="ltr">`). `WorkLog` reads `answer.language` from the schema (never guessing from the trace) and surfaces `search_query`, translated flag, cache hit status, and fallback reason.
- **Known limits**:
  - Spelled-out number words in languages other than French, Arabic, English, and Spanish (e.g., German `"zwanzig"`, Italian `"trenta"`) are not parsed by `number_extraction.py`; mitigated by instructing `answer_generation.v2.txt` to write numbers as digits in prose (digits in all scripts are checked).
  - Offline fallback language detection (`detect_language`) covers non-Latin scripts deterministically (`ar`, `he`, `ru`, `el`, `zh`, `ja`, `ko`, `hi`) and 6 common Latin languages (`fr`, `en`, `es`, `de`, `pt`, `it`, plus Arabizi); rarer Latin languages default to `"fr"` only when Q1 is unavailable.
  - Translations in `data/questions/dev_multilingual_check.csv` are marked `UNREVIEWED` until reviewed by hand by the Lead; held-out questions were never inspected or evaluated.
- **Consequences**: Every language works through a single verified pipeline with zero new dependencies, zero schema migrations, preserved French DEV metrics, and automatic Arabic native search once Arabic texts are ingested (`B-006`).

### D-029: Follow-up questions: stateless history and condensation in Q0
- **Status**: Accepted
- **Context**: Jurideazor previously handled every `POST /api/ask` turn in isolation. Follow-up questions such as "And for part-time?" or replies to `needs_clarification` failed because Q1 (`QueryAnalyzer`) saw only a context-free fragment, breaking translation (`search_query_fr`), scope classification, fact extraction, and retrieval. Adding conversational context had to preserve the stateless backend architecture (no schema migration), never treat previous answers as legal evidence, and keep locked `QueryAnalyzer`/`AnswerGenerator` contracts unchanged.
- **Decision**:
  1. *Stateless client-supplied history (`Turn`, `AskRequest`, `Answer`)*: The client sends up to 6 recent `Turn` summaries (`question`, `language`, `answer_status`, `short_answer` capped to 600 chars, `clarification_question` capped to 300 chars, up to 5 `cited_refs`, `as_of_date`, `standalone_question`) plus an optional traced-only `conversation_id` (`^[A-Za-z0-9_-]{1,64}$`). `AskRequest` rejects more than 6 turns with HTTP 422 and silently retains the last 3 turns. `Answer` returns `standalone_question` and `follow_up` while keeping `Answer.question` as the raw user message.
  2. *Previous answers are never evidence*: History is supplied strictly as quoted material (`<conversation>`) to Q0 condensation and never enters Q6 (`AnswerGenerator`), Q7 (`CitationVerifier`), or Q8 (`AnswerComposer`). Every claim, quote, and number in the answer remains grounded exclusively in retrieved corpus articles and deterministic calculations.
  3. *Two-level follow-up detection (`strong` vs `weak`) and safe fallback*: `QuestionCondenser` (`backend/app/f5_reasoning/condenser.py`, `prompts/condense_question.v1.txt`) classifies messages deterministically across FR, AR, EN, and ES. `strong` triggers on a prior `needs_clarification` turn, a first-token follow-up marker, or a follow-up phrase; `weak` triggers on short messages (`<= 8` word tokens). When the model is available (`use_llm=True`), both `strong` and `weak` call `condense_question` at temperature 0; when the model is absent or fails, ONLY `strong` merges deterministically (`prev + message`, collapsed and cut at a space to 400 chars), while `weak` stays unchanged so a short standalone topic change never corrupts retrieval.
  4. *Invented-number guard*: Any rewrite that is empty, multi-line, over 400 chars, or contains a number/date token (via `number_extraction.extract_numbers`, covering ASCII, Arabic-Indic, and spelled-out numbers) absent from allowed sources falls back cleanly. Allowed sources are ONLY the current message, previous user questions, and numbers inside `cited_refs` that resolve to a real article in SQLite — explicitly excluding `short_answer` and `clarification_question` so client-forged or prior-answer figures never become user-stated facts.
  5. *Q0 hosting & clarification loop*: Condensation runs inside Q0 (`PipelineDeps.condenser`), preserving locked Q1–Q8 signatures and counting condenser LLM/cache calls in Q0's `StageTrace`. When `follow_up=True` and the new message names no date (`date_mentions.py`), Q0 inherits `history[-1].as_of_date`. On a prior `needs_clarification`, the clarification question is passed to the LLM condenser so it knows what fact was requested, while deterministic fallback merges `prev.question + reply` (never the clarification prompt text).
  6. *Pending Lead signal (`scope_conflict`)*: When Q1 marks `in_scope=False` while Q3's top-1 hit is found by both `bm25` and `dense`, Q3 and Q8 traces record `scope_conflict=True` without altering refusal rules; downgrading such refusals to a rephrase/clarification remains a pending Lead decision (`TODO(Lead)` in `_post_q3_refusal`).
- **Rejected alternatives**:
  - *Server-side conversation tables*: Rejected to avoid a schema migration, session expiry/privacy state on the server, and multi-user storage complexity.
  - *Summarising the whole chat with the model*: Rejected because recursive summaries burn extra quota, drift semantically, and risk laundering model prose into future prompts.
  - *Feeding history directly to Q6 (`AnswerGenerator`)*: Rejected because prior assistant prose could leak unverified claims or numbers into new answers, violating the corpus-only grounding rule.
  - *Adding a history parameter to `QueryAnalyzer.analyze`*: Rejected because it breaks Anas's locked Q1 signature and mixes conversational coreference resolution with legal scope/date/fact analysis in one prompt.
- **Consequences**: Follow-ups and clarification replies execute through the exact same verified Q1–Q8 pipeline with zero schema migrations, zero new dependencies, deterministic offline fallback, and strict isolation between conversational context and legal evidence.


---

## Pending Decisions

- **P-001: Effective-date rule for amendments**
  - Use the date explicitly stated in the amending text; otherwise fall back to the JORADP publication date. Confirm against one or two real amending texts in P2 before treating as final.
- **P-002: Dev / held-out split rule for benchmark evaluation (Resolved — see D-021)**
  - Resolved by **D-021**: within each level, sort by `external_id`; 1-based positions with `(pos mod 5) in {2, 4}` are `heldout`, all others are `dev`. Held-out is never evaluated before final numbers.
- **P-003: Language of code and documentation**
  - Retain English as the sole language for code, comments, docstrings, commit messages, and PRs per AGENTS.md, with Arabic/French reserved for legal domain text.
- **P-004: Common model name (Resolved — see D-008)**
  - Resolved by **D-008**: the course-imposed model is `openai/gpt-oss-120b` served via Groq (`LLM_MODEL` default in `config.py`). Keep `LLM_MODE=fake` for tests and CI, and set personal `GROQ_API_KEY` in `.env` only when running real calls.
- **P-005: UI language vs answer language (Resolved — see D-028)**
  - Resolved by **D-028**: UI interface language (`EN`/`FR`) never decides the answer language. Each message's reply language follows `request.language` (if explicitly set) > explicit language requested inside the message (`Analysis.reply_language`) > detected `question_language`, while citation quotes stay verbatim in the original legal text.
- **P-006: Norm rank of décret législatif vs ordonnance**
  - Norm rank of `decret_legislatif` vs `ordonnance` (Status: Pending, Lead to confirm whether `decret_legislatif` should share norm rank 2 with `ordonnance` and `loi` or be ranked separately).
- **P-007: Policy for splitting consolidated snapshots into individual article versions**
  - Policy for splitting consolidated snapshots into individual article versions when amending texts are added to the corpus (Status: Pending, Lead to confirm).
- **P-008: migration 0003: legal_text.language, legal_text.parallel_of_id, qa_test.language (needed for the Arabic edition and parallel_ref)**
  - Pending schema migration `0003` to store text-level language, parallel edition links (`parallel_ref`), and question language on `qa_test`.
- **P-009: how the Arabic edition is modelled (separate legal_text with the same article numbers) — confirm with Lead**
  - Confirm with Lead that the Arabic JORADP edition is modelled as a separate `legal_text` sharing canonical article numbers and linked via `parallel_of_id`.

---

## Open backend needs

- **B-001: Optional `ui_lang` parameter on `/api/ask`**
  - Allow the frontend to pass `ui_lang: "en" | "fr"` so Q6 can optionally synthesize the four-part answer prose in the selected UI language while keeping all statutory titles, numbers, and verbatim JORADP quotes in their original French/Arabic text.
- **B-002: Stage telemetry in Q0–Q8 `work_log` payload (Resolved — see D-025)**
  - Resolved by **D-025**: `LLMGateway.capture_telemetry()` records `model_name`, `cache_hit`, `prompt_file`, `schema_name`, and `repair_attempts`; `AnswerPipeline._stage` and `_merge_traces` attach them to Q1/Q6 `StageTrace.data`; and `POST /api/ask` preserves public B-002 and E22 keys even when `debug=false`.
- **B-003: Review queue backend implementation (`GET /api/review/items`, `POST /api/review/{kind}/{item_id}`) — Owner: Souki (`F2.6`)**
  - The REST endpoints `GET /api/review/items` and `POST /api/review/{kind}/{item_id}` are live and return structured HTTP `501 waiting for F2.6 (Souki)` (`D-025`, `CLICKTHROUGH.md`), and `RevuePage` renders an honest `NotAvailableState` (`D-026`). Implementing `ReviewQueue.list_items`, `ReviewQueue.decide`, and `ReviewQueue.progress` (including concurrent-edit handling for E24) activates the Review workflow automatically.
- **B-004: Evaluation metrics and comparison table implementations (`app/f7_eval/metrics.py`, `app/f7_eval/tables.py`) — Owner: Moundji**
  - Implement F7.3 (`hit_at_k`, `recall_at_k`, `reciprocal_rank`, `rank_of_first_expected`, `summarize`) and F7.4 (`comparison_table` accepting `RunReport` models). Until implemented, `EvalRunner` reuses Moundji's `app.f4_retrieval.f4_6_metrics` and `app.f7_eval.f7_4_report`.
- **B-005: Rules and calculator stage (`F5.4`) — Owner: Moundji** *(Anas's `F5.1–F5.3` — `QueryAnalyzer`, `AnswerGenerator`, `CitationVerifier` — are implemented and merged on `dev`)*
  - Implement `RuleEngine.forward_chain`, `load_rule_cards`, and `calculator` (`elapsed`, `add_period`, `seniority_months`) so Q5 activates and `calculation_accuracy` becomes computable end-to-end instead of `"not computable"`.
- **B-006: Arabic corpus ingestion & real amending-text loading (`F1`/`F2`) — Owner: Souki** *(Anas's `F3.1–F3.4` — `amendment_parser`, `timeline`, `VersionManager.as_of`, `versions_in_force`, `diff`, `apply_relation` — are implemented and merged on `dev`)*
  - Ingest the Arabic constitutional/labour texts (`constitution-2020-ar`, etc.) and real amending texts into SQLite so `ar` and pre-snapshot `dated` benchmark questions resolve to in-force versions instead of returning 0 retrieval hits.
- **B-007: Ontology expansion, graph expansion, norm ranking (`F4.4`, `F4.5`), and dev refusal expansion — Owner: Moundji (`F4.4`, `F4.5`) / Team (`F7.1`)**
  - Implement `OntologyService.expand`, `GraphService.expand`, and `GraphService.rank_by_norm` on `dev` so Q2 and Q4 activate without changing `AnswerPipeline`, and add `10–15` off-topic (non-labour-law) refusal questions to the `dev` set so `PIPELINE_MIN_TOP_SCORE` can be empirically calibrated (`D-023`).
- **B-008: Collection pipeline orchestrator (`CollectionPipeline` / `F1.5`) — Owner: Souki**
  - Provide a callable collection pipeline entrypoint (`CollectionPipeline.run`) so `POST /api/collect/run` can replace its structured `501 waiting for F1.5` response with live source collection and relevance filtering.
- **B-009: Multilingual question handling (`F5.1`, `F5.2`, `F5.3`, `F5.5`, `F6`) — Resolved (see D-028)**
  - Resolved by **D-028**: `QueryAnalyzer` (`query_analysis.v2.txt`) detects any question language, optional explicit `reply_language`, and `search_query_fr` in one call; `AnswerGenerator` (`answer_generation.v2.txt`) writes answers in the resolved language while keeping quotes verbatim; `CitationVerifier` & `number_extraction.py` check multi-script digits and FR/AR/EN/ES spelled-out numbers/dates; `fixed_messages.py` provides hand-written FR/AR/EN and cached LLM-localized notices; and the frontend renders per-block RTL/LTR + Under-the-hood language trace. Arabic native retrieval activates automatically once Arabic texts are ingested (`B-006`).
- **B-010: PDF page facsimile endpoint for `Citation > Source` (`GET /api/source-documents/{id}/page/{n}`) — Owners: Souki (`F1`/`F2`), Lead (`X2`)**
  - `GET /api/texts/{ref_key}` returns real JORADP metadata (`source_url`, `sha256`, `extraction_method`, `page_count`), but no backend endpoint yet renders or serves raw PDF page images or page-level highlights. Until implemented, `PageSourceTab` displays verified provenance metadata, SHA-256 checksum, and an explicit note that raw PDF page rendering is not yet exposed.
- **B-011: Optional single-text scope filter (`scope_ref_key`) on `POST /api/ask` — Owners: Lead (`X2`/`F4`), Anas (`F5`)**
  - The Ask Composer lets the user pick a corpus text from `GET /api/texts` via the `@` trigger, currently appending `@<ref_key>` context to the question because `AskRequest` does not yet carry a dedicated `scope_ref_key` / `ref_keys` filter field. Adding an optional scope field would let Q3 constrain candidate retrieval cleanly without prompt text hints.
- **B-012: Corpus-wide article search endpoint (`GET /api/articles?q=...`) — Owner: Lead (`X2`)**
  - `GET /api/texts` supports Command Palette jumping to legal texts and `GET /api/article/{ref_key}/{number}` resolves known article refs, while direct article-by-keyword autocomplete in Command Palette requires a dedicated lightweight search endpoint.
