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

### D-028: Unified evaluation metric and comparison table contracts delegation
- **Status**: Accepted
- **Context**: CONTRACTS.md defines frozen contracts for evaluation metrics (F7.3 `metrics.py`: `hit_at_k`, `recall_at_k`, `reciprocal_rank`, `rank_of_first_expected`, `summarize`) and benchmark reporting (F7.4 `tables.py`: `comparison_table`). To maintain single-source-of-truth semantics without logic duplication across F4.6/F7.3 and F7.4, the contract stubs are implemented as clean, deterministic implementations over domain models.
- **Decision**:
  1. `metrics.py` implements pure-string reference metric calculations (`hit_at_k`, `recall_at_k`, `reciprocal_rank`, `rank_of_first_expected`) with explicit parameter validation (`k >= 1`).
  2. `summarize()` partitions questions into scorable vs refusal vs skipped: skipped items are excluded from all averages; refusal questions are evaluated exclusively in `refusal_accuracy`; scorable items compute `hit_at_1/3/5`, `mrr`, and optional `citation_validity`.
  3. `tables.py:comparison_table()` accepts sequences of `RunReport` domain models and renders aligned Markdown or RFC 4180 CSV tables with formatted metric columns.
- **Consequences**: `EvalRunner` and CI interact directly with canonical `CONTRACTS.md` interfaces; metric calculation is deterministic and tested with verified toy cases.

### D-029: Calendar arithmetic conventions and month-clamping rules
- **Status**: Accepted
- **Context**: Legal calculations (probation, seniority, notice periods, annual leave) require deterministic, standard library date arithmetic without third-party dependencies or hard-coded legal figures. Month durations and end-of-month boundaries vary across the Gregorian calendar and require explicit conventions.
- **Decision**:
  1. *Day-of-month threshold*: In `elapsed(start, end)`, a full calendar month is credited only when the target day of month is reached (e.g., 31 Jan to 29 Feb is 0 full months and 29 days).
  2. *Target clamping*: In `add_period(start, amount, unit)`, adding months or years to a date whose day does not exist in the target month clamps to the final day of that target month (e.g., 2024-01-31 + 1 month = 2024-02-29; 2024-02-29 + 1 year = 2025-02-28).
  3. *No embedded statutory numbers*: Calculation modules perform generic date math and return input metadata along with formulas; legal thresholds (durations, caps) reside strictly in rule cards or verified corpus data.
- **Consequences**: Arithmetic is strictly reproducible, explainable, isolated in pure Python, and protected by comprehensive unit and mutation tests.
### D-030: Forward-chaining rule engine with conflict preservation and fixpoint termination
- **Status**: Accepted
- **Context**: Feature F5.4 requires deterministic forward chaining over legal rule cards to derive statutory conclusions (e.g., notice duration, trial period eligibility, leave days) from user facts. In legal domains, conflicting rules must never silently overwrite established facts or loop indefinitely.
- **Decision**:
  1. *Fixpoint termination*: Every validated rule card fires at most once per execution, guaranteeing termination in finite rounds.
  2. *Conflict preservation*: If a rule derives a conclusion for a field that is already assigned a different value, the engine preserves the earlier value, rejects the overwrite, and logs a conflict derivation step with both values and rule provenance.
  3. *Unresolved input detection*: `missing_facts()` computes required condition fields that cannot be derived by any candidate rule, allowing the caller to ask exactly one targeted clarification question.
  4. *Corpus isolation*: The engine contains zero hard-coded legal figures; rules and values are loaded exclusively from validated database cards.
- **Consequences**: Forward chaining is fully deterministic, audit-traceable in `RuleTrace`, and safe against cyclic rules and fact mutation.
### D-031: Downward-only ontology query expansion without sibling pollution
- **Status**: Accepted
- **Context**: Feature F4.4 expands retrieval queries using a domain ontology (concepts and synonyms) derived from Algerian labour law texts. Broadening queries with parent or sibling concepts causes semantic drift and introduces unrelated statutory topics (e.g., expanding "conge annuel" into sibling "conge de maladie").
- **Decision**:
  1. *Downward-only expansion*: A matched concept expands to its registered synonyms and all recursive descendant concepts (children, grandchildren) in the taxonomy tree. It never expands upwards to ancestors or sideways to siblings.
  2. *Accent and whitespace normalization*: Query matching and token comparisons use NFKD diacritic removal and word-boundary regexes, ensuring queries without accents match accented statutory terms and vice versa.
  3. *Zero query duplication*: Terms already present in the user query or already emitted are excluded from `added_terms`.
  4. *Corpus traceability*: Every ontology concept and synonym is backed by a verified legal source citation (e.g., Loi 90-11 articles) and initialized in `draft` status.
- **Consequences**: Query expansion increases recall for specific sub-categories and synonym variants while strictly preventing topical drift.

### D-034: Prohibition of held-out leakage in ontology data and unverified status labelling
- **Status**: Accepted
- **Context**: An audit of `data/ontology/concepts_fr.csv` revealed that earlier draft entries cited question IDs belonging to the held-out split (`data/questions/test_set_v1.heldout.json`), including synonyms derived solely from held-out questions. Using held-out questions to construct ontology entries biases final retrieval evaluation.
- **Decision**:
  1. *No held-out leakage*: Ontology concepts and synonyms must never be derived from or cite held-out evaluation questions (`test_set_v1.heldout.json`). Synonyms justified only by held-out questions are removed, and a regression test (`test_concepts_csv_has_no_heldout_question_ids`) enforces that no held-out question ID appears in the CSV `source` column.
  2. *Unverified status labelling*: Any ontology row without a literal French statutory source in the repository is marked `source=UNVERIFIED` and `status=draft-unverified`.
  3. *Runtime filtering deferred to team decision*: `OntologyService.expand` currently includes `draft-unverified` rows (documented by `test_expand_currently_uses_draft_unverified_rows`); whether `expand` should ignore `draft-unverified` rows at runtime is left as an explicit team decision.
- **Consequences**: Prevents evaluation leakage from the held-out split while keeping provenance status transparent until the French corpus text is available.

### D-035: Removal of held-out-origin ontology concepts and explicit term exclusion guard
- **Status**: Accepted
- **Context**: A full git-history audit of `data/ontology/concepts_fr.csv` confirmed that five concept rows (ids 4, 19, 27, 33, 35) originated solely from held-out questions in `data/questions/test_set_v1.heldout.json`, alongside three held-out-only synonyms (`CDI`, `syndicat`, `tribunal`). Keeping those rows even under `draft-unverified` preserves held-out-derived concepts in the taxonomy.
- **Decision**:
  1. *Remove held-out-only rows*: Concept rows 4, 19, 27, 33, and 35 are removed from `data/ontology/concepts_fr.csv`. Children of removed row 27 (ids 28 and 32) are re-attached to row 27's parent (id 1, `droit du travail`), preserving a valid acyclic tree.
  2. *Explicit exclusion list and regression test*: All removed labels and held-out-only synonyms are listed in `data/ontology/heldout_excluded_terms.txt`, and `test_concepts_csv_excludes_heldout_origin_terms` fails if any listed term reappears as a label or synonym in `concepts_fr.csv`.
  3. *Re-addition rule*: Removed concepts or synonyms may be re-added only when attested by a committed or locally built statutory corpus text or a dev-split question, with an explicit verified source.
- **Consequences**: Eliminates held-out-only concepts from the ontology while guarding against accidental re-introduction during future curation.

### D-032: Lex superior norm hierarchy ranking and cross-text graph expansion
- **Status**: Accepted
- **Context**: Feature F4.5 resolves multi-text citation networks and statutory precedence in Algerian labour law. When multiple texts regulate a topic or when lower-tier texts contradict higher-tier texts, the retrieval and generation pipeline must resolve precedence deterministically and flag norm conflicts.
- **Decision**:
  1. *Lex superior ordering*: Texts are ranked by statutory norm level (1: Constitution, 2: Loi / Ordonnance / Decret legislatif, 3: Decret executif / presidentiel, 4: Arrete, 5: Circulaire). Items retrieved with higher norm levels precede lower-tier norms.
  2. *Circulaire non-derogation*: Circulaires (norm rank 5) are administrative interpretations only; they never win over or modify statutory rules. Conflicting pairs with rank 5 generate dedicated conflict notes explaining administrative interpretation status.
  3. *Cross-text graph expansion*: Retrieved articles are expanded with applying, completing, or modifying texts from `text_relation`. Relations with future `effective_date` relative to `as_of` or `rejected` status are excluded.
  4. *Dangling stub prevention*: Graph export (`GraphService.export`) guarantees that every source and target endpoint present in exported edges resolves to a valid node in `GraphData.nodes`, synthesizing stub nodes for external references when needed.
- **Consequences**: Complex legal queries with multi-text amendments or hierarchical conflicts produce deterministic norm-ranked citations with explicit conflict audit notes.

### D-033: Strict repository provenance and quarantine for legal knowledge data
- **Status**: Accepted
- **Context**: In legal question-answering systems, ungrounded legal assertions or triples authored from model memory violate AGENTS.md rule 10 ("Never write legal facts from memory"). When legal concepts or relational triples lack verbatim textual backing in the committed repository corpus or manifests, they present a risk of hallucinations or ungrounded reasoning.
- **Decision**:
  1. *Mandatory provenance requirement*: Every legal concept, synonym, or relational triple marked as validated must point to a verified file path and line number within committed repository corpus files (e.g., `data/manifests/loi90-11.manifest.json` or OCR reference files in `data/ocr_reference/`).
  2. *Explicit quarantine status*: Any entry derived solely from heuristic questions, draft test sets, or external uncommitted statutes must be marked with status `draft-unverified` and explicitly tagged as `UNVERIFIED` in its source provenance field.
  3. *Validation guardrails*: Runtime loaders (`OntologyService.load_csv`) and test suites must enforce that entries with status `validated` reject unverified or empty provenance. Fixture triples that lack statutory corpus text are quarantined until authentic JORADP issues are indexed.
- **Consequences**: Guarantees zero unverified legal claims enter the RAG expansion and graph traversal pipeline, maintaining strict auditability for oral defense.

### D-036: Ordonnance n° 97-03 ingestion, Option A1 original 1990 dating of `loi-90-11` Arts. 22–26, and Option B1 cross-article diff
- **Status**: Accepted
- **Context**: `loi-90-11` in the database came from a WIPO Lex consolidated PDF whose preamble listed `ordonnance-97-03` (`1997-01-11`) while keeping the 1990 44-hour text in Arts. 22–26. Visual inspection of JORADP `F1997003.pdf` pp. 6–7 (JO n° 3 of `1997-01-12`) and `F1990017.pdf` p. 4 (JO n° 17 of `1990-04-25`) confirmed that `ordonnance-97-03` set a 40-hour week (Art. 2), took effect two months after publication (`1997-03-12`, Art. 9), and explicitly abrogated Arts. 22–26 of `loi-90-11` (Art. 8) rather than amending `loi-90-11` in place.
- **Decision**:
  1. *Verified ingestion & provenance*: Load `ordonnance-97-03` (`legal_text.id=7`, 10 articles, `valid_from='1997-03-12'`) from `data/manifests/ordonnance-97-03.verified.json` via `app/f3_versions/ord_97_03_loader.py`.
  2. *Option A1 — original 1990 dating + abrogation*: Update `loi-90-11` Arts. 22–26 (`article_version.id` 29–33) to verified 1990 wording from `F1990017.pdf` p. 4 (`version_kind='original'`, `valid_from='1990-04-25'`), reject text-level stub `text_relation.id=5`, record 5 Akram-validated article-level `abrogates` rows (`effective_date='1997-03-12'`), and close those versions via `VersionManager.apply_relation` (`valid_to='1997-03-11'`, `abrogated_on='1997-03-12'`).
  3. *Option B1 — cross-article comparison endpoint*: Keep `VersionManager.diff` same-article-only and add `GET /api/diff` in `app/api/routes.py` plus Time Machine / Compare UI support for following abrogated articles to their superseding `ordonnance-97-03` version.
  4. *Constitution snapshot alignment & incremental embeddings*: Sync `constitution-1996-extract.snapshot_not_before = '1996-12-07'` in SQLite to match `data/manifests/loi90-11.manifest.json`, and add `--only-missing` (`embed_missing_versions`) in `app/f4_retrieval/dense.py` so only new/changed versions are embedded.
  5. *DEV benchmark updates*: With Akram's approval, update DEV `Q015` (`loi-90-11#26` → `ordonnance-97-03#7`) and `Q028` (`loi-90-11#25` → `ordonnance-97-03#6`) and keep held-out untouched.
- **Consequences**: Undated queries retrieve `ordonnance-97-03#2` (`40 heures`) while never citing abrogated `loi-90-11#22`; dated `1995-01-01` queries on weekly hours return `loi-90-11#22` (`44 heures`), whereas pre-1997 queries on un-dated consolidated articles refuse safely.

### D-040: Stage 5 UI fixes — reachable core tabs, accurate `unverified` refusal copy, and Time Machine / Library display polish
- **Status**: Accepted
- **Context**: User-facing QA surfaced four UI issues: (1) closing a core tab in `WorkbenchPane` made `Article`, `Time Machine`, `Compare`, or `Proof` unreachable from the panel; (2) `RefusalCard` displayed `"No rule found in the corpus."` as the headline on `refusal_reason="unverified"`; (3) `TimeMachineTab` exposed raw internal strings (`(AS_OF)`, `consolidated_snapshot`, `v#29`, raw `ordonnance-97-03`), omitted the law number from titles (`relative aux relations de travail`), and mixed ISO/locale date formats; and (4) `BibliothequePage` showed blank titles and green `In force` badges on 0-article stub texts. Separately, `"How does Law 90-11 regulate paid annual leave?"` was diagnosed (without weakening any verifier check) as failing `numbers_grounded` on Claim 1 (`loi-90-11#52`) because English `"one twelfth"` translates French `"au douzième"` and triggers cardinal `"one" -> "1"`.
- **Decision**:
  1. Keep `citation`, `timemachine`, `comparatif`, and `preuve` always visible and reachable inside `WorkbenchPane` (plus a reopen control if a caller passes a subset) and keep `handleSelectPaneTab` idempotent in `Home.jsx`.
  2. Branch `RefusalCard` headline and footer on `answer.refusal_reason === 'unverified'` (`refusal.unverifiedHeadline` / `refusal.unverifiedFooter`).
  3. Add `formatTextDisplayTitle` in `client.js` (wired into `adapters.js` and `BibliothequePage.jsx`), localize `version_kind` (`Original` / `Amended` / `Consolidated`), format `abrogated_by` via `formatRefKeyLabel`, remove raw `(AS_OF)` tokens, format all Time Machine dates uniformly via `formatDate`, and display neutral `Reference stub` badges on 0-article Library entries.
  4. Document the paid-annual-leave refusal root cause in `docs/results/leave_refusal_diagnosis.md` without modifying `verifier.py`.
- **Consequences**: Every core side-panel workflow stays reachable, refusal copy accurately reflects verification failures, Time Machine and Library cards show clean law-numbered titles and uniform dates, and zero verifier checks are weakened.
### D-039: Compliance snapshots for `joradp.dz` and exclusion of unverified `constitution-1996-extract` from evaluation scoring (Stage 4)
- **Status**: Accepted
- **Context**: `constitution-1996-extract` originates from page 1 of the WIPO Lex consolidated PDF (`loi90-11_1990.pdf`) carrying an OCR-garbled decree citation (`n° 96438` instead of a verified JORADP constitutional issue). Scoring benchmark questions against an unverified-origin extract compromises evaluation provenance. Additionally, compliance evidence required dated copies with raw HTTP response headers of `joradp.dz/robots.txt` and its navigation/legal-notice check.
- **Decision**:
  1. *Dated HTTP compliance snapshots*: Save raw HTTP status, response headers, and bodies from single polite requests to `https://www.joradp.dz/robots.txt` (`HTTP 404`, `docs/results/joradp_robots_2026-12-04.txt`), `https://www.joradp.dz/HFR/Index.htm` (`HTTP 200`, `docs/results/joradp_legal_notice_2026-12-04.txt`), and `https://www.joradp.dz/HFR/Adresse.htm` (`HTTP 200`, `docs/results/joradp_adresse_2026-12-04.txt`).
  2. *Keep in corpus, mark unverified*: Retain `constitution-1996-extract` (`legal_text.id=1`, 6 articles) in SQLite, updating `legal_text.notes` and `data/manifests/loi90-11.manifest.json` with an explicit `UNVERIFIED ORIGIN:` marker.
  3. *Exclude from evaluation scoring*: Add `UNVERIFIED_ORIGIN_TEXTS = frozenset({"constitution-1996-extract"})` in both `app.f4_retrieval.compare` and `app.f7_eval.runner` so questions whose expected articles come exclusively from `constitution-1996-extract` (e.g. DEV `Q023`, `Q025`) are automatically marked `skipped` (`unverified_origin`) and excluded from Hit@k, MRR, refusal accuracy, and citation validity without touching `test_set_v1.heldout.json` or `test_set_v1.csv`.
- **Consequences**: Corpus remains intact with honest provenance labels, evaluation metrics reflect strictly verified statutory texts (`n=9` scorable FR DEV questions in `retrieval_comparison_dev_v1.md`), and JORADP compliance evidence includes exact UTC timestamps and HTTP response headers.
### D-038: Proposed symbolic rule cards and deterministic Q5 duration calculations (Stage 3)
- **Status**: Accepted
- **Context**: Feature F5.4 (`RuleEngine` + `calculator`) needed concrete corpus-sourced rule cards and deterministic Q5 arithmetic wiring so practical duration questions compute results in Python (`calc_outputs`) without hard-coding statutory figures in code or auto-validating legal rules without Akram's approval.
- **Decision**:
  1. *Manifest-driven proposed rule cards*: Store two corpus-verified rule cards (`annual_leave_monthly_accrual` from `loi-90-11#41`, `F1990017.pdf` p. 5; `legal_weekly_hours_normal` from `ordonnance-97-03#2`, `F1997003.pdf` p. 7) in `data/manifests/rule_cards_proposed.json` and load them into SQLite with `validated=0` via `app.f5_reasoning.rule_loader`. Only explicit `--approve <name> --by <reviewer>` sets `validated=1`.
  2. *Generic Python computation step (`enrich_facts_with_dates`, `apply_rule_computations`)*: Derive `months_worked` from ISO `start_date`/`end_date` via `calculator.elapsed`, then multiply by the fired card's `leave_days_per_month` rate and apply any `annual_cap_days` recorded on the card. Zero legal constants live in Python code.
  3. *Q6/Q7 grounding*: Emit `DerivationStep(kind="computation"|"result")` so Q6 receives `<calculation>` lines and Q7 whitelists computed outputs via `calc_outputs`.
- **Consequences**: Practical annual-leave calculations execute deterministically in Python and pass Q7 verification on attempt 1 while leaving SQLite `rule_card.validated=0` until Akram approves each card.

### D-041: Whitelisted deterministic calculator_tool dispatcher for Q5 calculations
- **Status**: Accepted
- **Context**: Feature F5.4 already provided pure-Python calendar functions (`elapsed`, `add_period`, `seniority_months`, `seniority`), and PR #62 (`rule_loader.py`) called `calculator.elapsed` directly and multiplied `months * rate` inline. A single audited tool entrypoint is needed so Q5 can invoke calculator operations by name without `eval` or arbitrary expression parsing and record an explicit formula string for every computation.
- **Decision**: Add `calculator_tool(name: str, args: Mapping[str, Any]) -> dict[str, Any]` in `backend/app/f5_reasoning/calculator.py` accepting only five whitelisted operations: `elapsed`, `add_period`, `seniority_months`, `seniority`, and `scale` (`value * factor`). Enforce exact argument key sets and strict types (rejecting booleans as numbers, non-finite floats, unknown names, and extra or missing keys with `ValueError`), and always return `{"name", "args", "result", "formula"}`. Existing `calculator.py` function signatures remain unchanged.
- **Consequences**: Q5 callers (`pipeline.py` / `rule_loader.py`) can route deterministic date and scaling arithmetic through one validated dispatcher with inspectable formulas while keeping zero legal constants in code.

### D-042: Schema completion (migration `0004`), E07/E08/P-001 timeline rules, and Arabic parallel edition modelling
- **Status**: Accepted
- **Context**: Completing bilingual support, same-day amendment disambiguation (E08), unresolved relation persistence (E07), and boundary review required extending the SQLite schema cleanly on top of PR #72's `0003_review_queue.sql`. Meanwhile, `P-001`, `P-006`, `P-007`, `P-008`, and `P-009` awaited final Lead confirmation.
- **Decision**:
  1. *Migration `0004_schema_completion.sql`* (resolving `P-008`): Adds `source_document.publication_date`, `legal_text.language`, `legal_text.parallel_of_id`, `legal_text.jo_number`, `qa_test.language`, `article_concept.validated_by`/`validated_at`, `rule_card.validated_at`; relaxes `text_relation` target CHECK for `status='unresolved'` (E07); adds `'boundary'` to `review_decision`; and creates `boundary_review`.
  2. *Norm rank (`P-006`)*: Confirmed that `decret_legislatif` shares `norm_rank = 2` with `loi` and `ordonnance`.
  3. *Effective-date fallback (`P-001`) & E08 tie-breaking*: `timeline.py` falls back to `source_document.publication_date` (flagged `publication_date_fallback`) when no explicit date is stated, and disambiguates same-day amendments by distinct `legal_text.jo_number` (flagged `same_day_jo_tiebreak`, refusing with `TimelineConflict` when JO numbers are missing or equal).
  4. *Consolidated snapshot replacement (`P-007`)*: Confirmed verified per-article manifests (`art73_loader.py`, `ord_97_03_loader.py`) replace consolidated snapshots with dated JO versions; raw amending texts are hydrated cleanly via `amending_loader.py` flagged `ocr_draft`.
  5. *Arabic parallel edition (`P-009`, `B-006`)*: Confirmed separate `legal_text` rows (`ref_key='loi-90-11-ar'`, `language='ar'`, linked via `parallel_of_id` to `loi-90-11`), loaded idempotently from hand-verified `data/ocr_reference/A1990017_p005.txt` (`arabic_loader.py`) with `D-036` abrogation parity on Arts. 22–26.
- **Consequences**: Zero raw SQL remains outside `repository.py`/`db.py`/`migrate.py`, `parallel_ref` resolves bidirectionally, and `POST /api/collect/run` + `GET/POST /api/review/*` operate end-to-end with zero HTTP 501 routes (`B-003`, `B-008` resolved).

### D-043: Runtime `draft-unverified` ontology exclusion, cross-lingual fraction verification, and dev refusal threshold calibration
- **Status**: Accepted
- **Context**: Three reasoning/retrieval refinements were open: (1) whether `OntologyService.expand` should filter out `draft-unverified` rows (`D-034`), (2) `leave_refusal_diagnosis.md` showed faithful translations (`"au douzième"` ↔ `"one twelfth"`) triggering spurious standalone `"1"` failures in `verifier.py`, and (3) `PIPELINE_MIN_TOP_SCORE` (`D-023`) needed empirical calibration on an expanded `dev` refusal split without touching held-out data.
- **Decision**:
  1. *Ontology runtime guard (`D-034`)*: Attached corpus article provenance to attested rows in `data/ontology/concepts_fr.csv` (keeping status `draft` until human sign-off), enabled `OntologyService.load_db()` + curly-apostrophe normalization, and excluded `draft-unverified` rows from `OntologyService.expand` by default (`include_unverified = False`).
  2. *Strict cross-lingual unit-fraction grounding & verifier confirmations*: Confirmed `MIN_QUOTE_WORDS = 3` and hand-written-only `NEWER_VERSION_NOTICES` (amending `D-028` point 4). Normalized strict unit fractions (`"au douzième"` / `"one twelfth"` / `"1/12"` → `"1/12"`, `"one half"` → `"1/2"`, plus closed equivalences `word:moitié ↔ 1/2`, `word:tiers ↔ 1/3`, `word:quart ↔ 1/4`) and Unicode hyphens `U+2010..U+2015` in `normalize_for_match` without relaxing standalone numeric grounding.
  3. *Scope conflict & refusal threshold (`D-023`, `B-007`)*: Retained hard refusal on `in_scope=False` while emitting trace-only `scope_conflict`. Switched `AnswerPipeline._top_relevance_score` to evaluate `method_scores["dense"]` cosine similarity when dense ran (avoiding rank-only RRF compression). Converted pre-existence dated questions `Q016`–`Q018` to `should_refuse=1` and appended `Q041`–`Q050` (`out_of_scope`) without altering `Q001`–`Q040` splits (`dev` now holds 11 refusal cases). Dev-only `bge-m3` calibration (`docs/results/refusal_threshold_calibration.md`) selected `PIPELINE_MIN_TOP_SCORE = 0.50` in `.env.example` (Precision 1.000, Recall 0.875, F1 0.933, 0% false refusals across 18/18 in-scope dev questions).
  4. *Second rule-calculation family (`F5.4`)*: Routed `rule_loader.py` through `calculator_tool` (`elapsed`, `scale`) and added `overtime_min_surcharge` (`loi-90-11#32`, 50% minimum surcharge, `validated=0` pending human approval while preserving Akram's existing `validated=1` rows).
- **Consequences**: Cross-lingual leave and overtime questions verify deterministically without weakening numeric checks, and hybrid refusal gating separates off-topic queries from in-scope labour law cleanly.

### D-044: PDF facsimile endpoint, structured scope filtering, reply-language control, autocomplete, and Blueprint stretch deliverables
- **Status**: Accepted
- **Context**: Closing `B-001`, `B-010`, `B-011`, and `B-012` plus the two approved Blueprint stretch items (RDF/SPARQL export via `rdflib` and simple chain vs. bounded agentic retrieval evaluation).
- **Decision**:
  1. *PDF facsimile (`B-010`)*: Added `GET /api/source-documents/{doc_id}/page/{page_num}` rendering 150 DPI PNG pages via PyMuPDF with strict path containment inside `data/raw/`, wired into `PageSourceTab` with page navigation, zoom, and graceful fallback.
  2. *Structured `@` scope & reply language (`B-001`, `B-011`)*: Added validated `scope_ref_keys: list[str] | None` to `AskRequest` filtering Q3 retrieval candidates, and exposed an explicit `Auto`/`FR`/`AR`/`EN` reply-language selector in `Composer` mapped to `AskRequest.language`.
  3. *Live article autocomplete (`B-012`)*: Added `GET /api/articles?q=...&limit=...` wired into the `CommandPalette` with debounced querying and direct citation opening.
  4. *Stretch items*: Added `backend/app/f4_retrieval/rdf_export.py` (Turtle export + read-only SPARQL `SELECT` via pre-approved `rdflib`) and `backend/app/f7_eval/agentic_experiment.py` (hand-written max-3-step bounded retrieval loop benchmarked against single-pass chain on `dev` in `docs/results/chain_vs_agentic_eval.md`: Hybrid Hit@1 `0.556 → 0.667`, MRR `0.706 → 0.761`).
- **Consequences**: All 18 REST routes return real responses (0 HTTP 501 stubs), all 41/41 features have verified offline console demos, and both Blueprint stretch items are tested and documented.

### D-045: Runtime switch `ONTOLOGY_INCLUDE_UNVERIFIED` for A/B ontology ablations (F4.4)
- **Status**: Accepted
- **Context**: Moundji added the `ONTOLOGY_INCLUDE_UNVERIFIED` runtime switch in `feature/f4-4-ontology-policy-w5` (originally numbered D-042 on that branch) so `OntologyService.expand` and `OntologyService.descendants` can toggle `draft-unverified` concepts without breaking hierarchy validation or altering frozen method signatures. Lead subsequently confirmed D-034 exclusion by default (D-043).
- **Decision**: Retain `ONTOLOGY_INCLUDE_UNVERIFIED` with default `"0"` (excluding `draft-unverified` concepts per D-034/D-043), allowing `ONTOLOGY_INCLUDE_UNVERIFIED=1` to opt in at runtime for A/B ablations while `descendants()` traverses through unverified intermediate nodes so verified descendants remain reachable.
- **Consequences**: Production defaults exclude unverified ontology rows while preserving a zero-code-edit runtime toggle for controlled retrieval ablations.

---

## Pending Decisions (Resolved Summary)

- **P-001** (Effective-date fallback): Resolved — see **D-042**.
- **P-002** (Dev/held-out split rule): Resolved — see **D-021**.
- **P-003** (Code/docs language): Resolved — English retained across code, docs, and commits; FR/AR reserved for legal text.
- **P-004** (Common model name): Resolved — see **D-008**.
- **P-005** (UI vs answer language): Resolved — see **D-028**.
- **P-006** (Norm rank of `decret_legislatif`): Resolved — shares `norm_rank = 2` (**D-042**).
- **P-007** (Consolidated snapshot splitting): Resolved — see **D-042**.
- **P-008** (Schema columns for language/parallel/pub date): Resolved by migration `0004_schema_completion.sql` (**D-042**).
- **P-009** (Arabic parallel edition modelling): Resolved — separate `legal_text` linked via `parallel_of_id` (**D-042**).

---

## Backend Needs Status (All Closed)

- **B-001** (`AskRequest.language` reply selector in UI): Resolved — see **D-044**.
- **B-002** (Stage telemetry in `work_log`): Resolved — see **D-025**.
- **B-003** (Review queue backend): Resolved — see **D-042**.
- **B-004** (Evaluation metrics & tables `F7.3`/`F7.4`): Resolved (`app/f7_eval/metrics.py`, `tables.py`, `f7_4_report.py`).
- **B-005** (Rules & calculator `F5.4`): Resolved — see **D-038**, **D-041**, **D-043**.
- **B-006** (Arabic corpus & amending-text loading): Resolved — see **D-036**, **D-042**.
- **B-007** (Ontology/graph + expanded dev refusal calibration): Resolved — see **D-031**, **D-032**, **D-043**.
- **B-008** (`CollectionPipeline` + `POST /api/collect/run`): Resolved — see **D-042**.
- **B-009** (Multilingual QA): Resolved — see **D-028**, **D-043**.
- **B-010** (PDF page facsimile endpoint & viewer): Resolved — see **D-044**.
- **B-011** (Structured `scope_ref_keys` filter): Resolved — see **D-044**.
- **B-012** (Article autocomplete `GET /api/articles`): Resolved — see **D-044**.
