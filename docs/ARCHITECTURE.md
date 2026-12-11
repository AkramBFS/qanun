# Jurideazor Architecture

## Architecture and stack

**Five layers, one SQLite file, one FastAPI server, one React front end.**

1. **Ingestion (F1):** source registry → polite downloader (`robots.txt`, rate limit, SHA-256 dedup) → PDF reader (text layer or French/Arabic Tesseract OCR) → splitter (one JO issue → many texts) → relevance filter. (See [Ingestion Diagram](diagrams/activity-s1-ingestion.mmd))
2. **Structuring (F2):** deterministic article segmenter, hierarchy (`titre`/`chapitre`/`section`), metadata, relation extractor, mini-ontology tagger, human review queue.
3. **Versioning (F3):** amendment parser, version timeline manager (`apply_relation`), `as_of(article_ref, date)` returning typed `VersionLookup`, and word-level `diff`.
4. **Retrieval (F4):** FTS5-BM25 + dense `BAAI/bge-m3` embeddings + Reciprocal Rank Fusion (`k=60`), `as_of` date filter, ontology expansion, graph expansion and norm ranking.
5. **Reasoning (F5):** normalization → query analysis → retrieval → rule engine / calculator → schema-constrained generation → deterministic verification → response composition with rule-based confidence and structured refusals. (See [Domain Classes](diagrams/class-domain.mmd) and [Services](diagrams/class-services.mmd))

| Brick | Choice | One sentence for the board | Rejected, and why |
| --- | --- | --- | --- |
| Language | Python 3.11+ (`backend/pyproject.toml`) | Same language for collection, NLP, API, tools, and tests | — |
| PDF text | PyMuPDF | Fast and exposes page numbers needed for provenance | pdfplumber (slower, same result) |
| OCR | Tesseract (French & Arabic) + Pillow preprocessing (`D-013`) + optional `opencv-python-headless` CLAHE/layout (`D-017`) | Pre-2002 and Arabic gazettes are scans; preprocessing is selected by measured digit/number metrics | LLM-as-OCR (burns quota, risks digit hallucinations) |
| Storage | **SQLite** (+ FTS5) | One file (`WAL`, foreign keys enforced), SQL covers graph/timeline/eval, full-text search is built in | Postgres/Elasticsearch/Neo4j: each adds operational overhead for zero gain at \~10⁴ rows |
| Keyword search | FTS5 `bm25(fts_article, 1.0, 0.5)` (`body` 1.0, `headings` 0.5, quoted OR query, small FR/AR stopwords — `D-011`) | Deterministic keyword scoring with diacritic folding and safe query escaping | `rank_bm25` (not installed or used; FTS5 is built into SQLite) |
| Semantic search | **`BAAI/bge-m3`** via `sentence-transformers` (1024-d dense normalized, optional `requirements-embed.txt`, fp16 `.npz` exchange, `HashingEmbedder` in offline tests — `D-016`) | Multilingual FR/AR long-context (`EMBED_MAX_LENGTH=1024`) embeddings bridge lexical paraphrases such as “renvoi” ≈ “licenciement” | `multilingual-e5` (shorter context; replaced by BGE-M3 in `D-016`) |
| Vector index | NumPy matrix + cosine similarity (`float32` in `article_embedding`) | Brute-force dot product over a few thousand unit vectors is exact and explainable | FAISS/Chroma/Qdrant (unnecessary complexity at this scale) |
| Fusion | Reciprocal Rank Fusion (`rrf_fuse`, `k=60`, `k_each = min(100, 3*k)`) with automatic BM25 fallback (`D-016`, `D-024`) | Combines keyword and dense rankings without tuning weights, and degrades cleanly when embeddings are absent | Learned rerankers |
| LLM | `openai/gpt-oss-120b` served by Groq (HTTP API via lazy `requests`), behind `LLMGateway` (`D-008`) | One door for all calls: cache v2, retries, per-minute/daily budgets, JSON repair, telemetry, and call counter | Any other generative model or provider SDK (forbidden) |
| Structured output | JSON schema (`json_schema` / `json_object` fallback) + Pydantic v2 validation | Forces query analysis and claims into machine-checkable shapes with at most one repair attempt | Free text |
| Orchestration | **Hand-written Python pipeline functions** (`pipeline.py`, 957 lines; `composer.py`, 362 lines; `confidence.py`, 67 lines) | Every stage Q0–Q8 is visible, testable offline, and gracefully skips unimplemented stubs (`D-014`) | LangChain, LlamaIndex, CrewAI: hide control flow the oral defence requires explaining |
| Observability (X4) | `app_logging.py` (`D-027`): unified UTC stderr logging, automatic secret/PII redaction (`RedactingFilter`), SQLite call-counter summary (`llm-stats`) | Consistent, secret-free logs across API middleware, pipeline, and CLIs plus clear 24h quota visibility | External log aggregators / unredacted stdout prints |
| API | FastAPI (14 typed REST routes: 10 live, 4 structured `501` waiting on teammates — `D-025`) | Typed boundary validation (`E23`), PII flagging (`E22`), health/lock checks (`E24`), auto OpenAPI at `/docs` | Flask |
| Front end | React + Vite + Tailwind + Framer Motion + Cytoscape.js (`D-026`) | Full design freedom over the 14 REST endpoints with zero static runtime fixtures | Streamlit/Gradio (too constrained for the inspection workbench) |
| Quality | `pytest`, `ruff`, `pre-commit`, `Makefile` / `python tools/run.py`, `check_tags.py`, `gen_contracts.py`, `gen_er.py`, ESLint, Vitest, Playwright `tools/smoke.py` | Offline backend/frontend tests, enforced `@feature` tags, generated docs, and browser smoke checks | — |

**LLM budget rules (CDC section “Règles d’usage de l’API”, `D-008`).** The LLM is used only for: borderline relevance decisions, hard relation cases, concept tagging, rule-card drafting, query analysis, and answer generation. Everything else (splitting, segmentation, versioning, verification, calculation, retrieval) is deterministic code. Every call is cached in `llm_cache` using cache key v2 — SHA-256 of canonical JSON over `(kind, model, system, prompt, temperature, max_output_tokens, backend options, schema, prompt_version)` — so tests and evaluation replay offline, and team members share public-text entries via `llm-cache-export` / `llm-cache-import` (`data/llm_cache/llm_cache.jsonl`). `PromptTooLarge` (`LLM_MAX_PROMPT_TOKENS=4000`) is enforced in all modes. In `real` mode, `BudgetLimiter` enforces `LLM_MIN_INTERVAL_S=2.5` s and `LLM_TPM_LIMIT=7000` tokens/min, and the gateway enforces 24-hour limits (`LLM_DAILY_REQUESTS=900`, `LLM_DAILY_TOKENS=180000`) over `llm_call_log` (warning once at 80%). API keys (`GROQ_API_KEY`) live only in `.env` (git-ignored). Only public legal text is ever sent.

## The answer pipeline, stage by stage

Each stage runs through `AnswerPipeline._stage`, emitting an ordered `StageTrace` (Q0–Q8) with timing, LLM/cache call deltas, and `B-002` model telemetry. Unimplemented teammate stages raise `NotImplementedError` and are recorded as `status="skipped"` (`D-014`). (See [Answer Pipeline Diagram](diagrams/activity-s2-answer.mmd))

| # | Stage | What it does | LLM? | Tag & status |
| --- | --- | --- | --- | --- |
| Q0 | Normalize | Trim/normalize whitespace, best-effort offline language detection (`detect_language`), validate explicit `request.as_of_date`; API layer flags personal data (`E22`) without logging PII; never rejects any language | No | F5.1 / X2 (implemented) |
| Q1 | Query analysis | Single JSON `Analysis` (`query_analysis.v2.txt`): `question_language`, optional explicit `reply_language`, `search_query_fr`, `in_scope`, `difficulty`, `as_of_date` checked deterministically by `find_date_mentions` (FR/AR/EN/ES), `facts`, `missing_facts`, `concepts`, `needs_clarification` | Yes | F5.1 (implemented) |
| Q2 | Ontology expansion | Add synonyms and child concepts (“renvoi” → licenciement; “rupture” → licenciement, démission…) | No | F4.4 (stub — skipped cleanly) |
| Q3 | Hybrid retrieval | BM25 + dense (`BAAI/bge-m3`), fused by RRF (`k=60`), **filtered to versions in force on `as_of_date`** (`VersionManager` / `version_reliably_in_force`); uses original question for indexed corpus languages (`fr` today, plus `ar` once indexed) and Q1 `search_query_fr` for unindexed languages (fallback to original if LLM unavailable); falls back to BM25 automatically when dense vectors or embedder are unavailable | No | F4.1–F4.3 (implemented) |
| Q4 | Graph expansion | Follow `text_relation` links (add applying decrees, flag newer versions) and rank conflicts by norm hierarchy (`loi > décret > arrêté > circulaire`) | No | F4.5 (stub — skipped cleanly) |
| Q5 | Rules / calculator | For practical cases: load validated `rule_card` rows, forward-chain over facts, and run deterministic Python date/duration arithmetic | No | F5.4 (stub — skipped cleanly) |
| Q6 | Generation | Single multilingual path (`answer_generation.v2.txt`): Groq `openai/gpt-oss-120b` writes `GeneratedAnswer` prose in the chosen reply language (digits for numbers) while keeping each `Claim` verbatim `quote` in the original legal text | Yes | F5.2 (implemented) |
| Q7 | Verification | Six language-aware deterministic checks (below, including FR/AR/EN/ES spelled-out numbers, multi-script digits, CJK/Arabic sentence boundaries, and cached localized newer-version notices). On failure: one retry passing failure reasons, else structured refusal (`unverified`) | No | F5.3 (implemented) |
| Q8 | Composition | Map verified claims to `VerifiedClaim` (`version_id`) and `CitedArticle`, build format (a)–(d), attach hand-written FR/AR/EN or cached LLM-localized fixed notices (`fixed_messages.py`, English fallback when unavailable), and compute deterministic confidence from 7 signals — **never self-reported by the LLM** | No | F5.5–F5.6 (implemented) |

**Verifier checks (the anti-hallucination firewall, `backend/app/f5_reasoning/verifier.py`):**

1. `ref_exists`: every claim’s canonical `ref` (`<ref_key>#<number>`) exists in the retrieved context versions.
2. `in_force`: that version was reliably in force on `as_of_date` (`version_reliably_in_force`).
3. `quote_substring`: each claim’s quote appears as a substring of the article text after whitespace normalisation (with a minimum word count unless quoting the entire article).
4. `numbers_grounded`: every number and date in the answer text appears in a cited article, calculator output, asked date, or cited version date.
5. `sentences_mapped`: every sentence of the answer maps to at least one verified claim (plus the fixed newer-version notice when required).
6. `newer_version_stated`: if a newer version of a cited article exists in SQLite, the answer explicitly states so.

**Confidence level (d) (`backend/app/f5_reasoning/confidence.py`, `D-014`, `D-024`)** is computed deterministically from seven `ConfidenceSignals`: `verifier_passed`, `n_sources`, `outside_snapshot`, `interpretation_only` (`is_interpretation` or `norm_rank == 5`), `retried`, `score_margin` (`< 0.15`, using conservative-min underlying `method_scores` across shared retrievers for hybrid runs), and `calculation_used`. Four fixed levels (`insufficient < low < medium < high`) are assigned by taking the lowest triggered rule level and collecting every matching reason.

**Out-of-scope and degradation behaviour (`F5.6`, `D-014`, `D-023`).** Post-Q3 refusals are evaluated strictly in the order `out_of_scope` (Q1) → `no_result` (0 retrieval hits) → `threshold` (`PIPELINE_MIN_TOP_SCORE`, currently kept at `0.0` per `D-023` because `dev` has only 2 in-vocabulary refusal questions `Q020`/`Q022`; configurable via env). Two failed Q7 verifications produce a structured `unverified` refusal. Refusals return a fixed FR/AR notice plus up to three closest retrieved articles with scores and invent nothing. Provider quota/budget/config failures (`QuotaExhausted`, `DailyBudgetExceeded`, `InvalidModelOutput`) degrade to `retrieval_only` (`E12`), displaying retrieved articles with zero unverified model prose.

**Rule cards (the symbolic part, `F5.4`).** A rule card is a small JSON object (`rule_card` table) tied to one `article_version_id`. Drafted from the article, **validated by a human**, and executed deterministically by `RuleEngine.forward_chain`:

```text
rule_id: <NAME>
if:   contract_type == <X> AND seniority_months >= <A> AND seniority_months < <B>
then: <result_field> = <value read from the article>
source: article_version #<id>
```

The engine loops — find rules whose conditions hold on the current facts → fire them → add conclusions to facts → stop when nothing new fires — emitting a `RuleTrace` (`DerivationStep` ladder) fed to Q6, Q7, and the UI Proof Trace.

## API Contract

- **Shared models & service interfaces:** [CONTRACTS.md](CONTRACTS.md) (generated by `python tools/gen_contracts.py` from `backend/app/common/models.py`, `backend/app/api/schemas.py`, and service packages `f2`–`f7`; never edited by hand).
- **HTTP endpoints:** 14 REST routes under `/api` (10 live, 4 returning structured HTTP `501` while `F4.5`, `F2.6`, and `F1.5` are pending), documented live at `/docs` (OpenAPI) and traced end-to-end in [CLICKTHROUGH.md](CLICKTHROUGH.md).

## Data Model

Source of truth: numbered SQL migrations in [backend/migrations/](../backend/migrations/README.md) (`0001_initial.sql` and `0002_llm_call_log.sql`), applied by `app.common.migrate.db_init` (which also maintains `schema_migrations`). The visual schema at [docs/diagrams/er.mmd](diagrams/er.mmd) is generated directly from these migrations via `python tools/gen_er.py` (never edited by hand; see `D-006` for the nine design decisions captured in `0001_initial.sql`).

A freshly migrated database contains **19 tables** (17 relational tables, 1 standalone FTS5 virtual table `fts_article`, and `schema_migrations`), organized in six groups:

| Group | Tables | Role & key columns |
| --- | --- | --- |
| **Sources & texts** | `source`, `source_document`, `legal_text` | Provenance registry (`robots_allowed`), downloaded/local PDFs deduplicated by `sha256` (`kind` in `jo_issue`/`consolidated_text`/`other`, `language` in `fr`/`ar`, `extraction_method`), and legal texts identified by unique human slug `ref_key`, `kind`, `norm_rank` (`1` Constitution .. `5` circulaire), `is_interpretation`, `is_consolidated`, `snapshot_not_before`, and `is_stub`. |
| **Hierarchy, articles & versions** | `structural_unit`, `article`, `article_version` | 4-level heading tree (`level` 1–4); stable article identity (`number`, `base_number`, mutually exclusive `sub_number` / `suffix`, `order_idx`, `abrogated_on`, `abrogated_by_text_id`); immutable version text (`version_kind` in `original`/`amendment`/`consolidated_snapshot`, `content`, `paragraphs_json`, nullable `valid_from` inclusive, `valid_to` NULL when in force, `content_hash`, `page_start`/`page_end`). |
| **Knowledge graph, ontology & rules** | `text_relation`, `concept`, `concept_synonym`, `article_concept`, `rule_card` | Directed legal relations (`modifies`, `abrogates`, `completes`, `applies`, `cites`) with `effective_date`, `evidence_snippet`, and review `status` (`proposed`/`validated`/`rejected`/`unresolved`); hierarchical bilingual concepts (`label_fr`, `label_ar`) with synonyms and article links; symbolic `rule_card` JSON (`conditions_json`, `conclusion_json`, `validated`). |
| **Retrieval indexes** | `fts_article` (FTS5), `article_embedding` | Standalone FTS5 virtual table (`body`, `headings`, `unicode61 remove_diacritics 2`, `rowid = article_version.id`, refilled by `rebuild_fts` because no SQLite triggers are used); dense vectors stored as `float32` BLOBs keyed by `(article_version_id, model)` with `dim`. |
| **Evaluation** | `qa_test`, `qa_run`, `qa_result` | Annotated benchmark questions (`external_id`, `level`, `split` in `dev`/`heldout`, `expected_article_refs_json`, `as_of_date`, `should_refuse`), saved runs (`config_json`, `split`, `llm_calls`), and per-question outcomes (`retrieved_refs_json`, `rank_of_expected`, `answer_json`, `citation_valid`, `refused`, `status` in `ok`/`skipped`/`failed`). |
| **LLM cache, call log & migrations** | `llm_cache`, `llm_call_log`, `schema_migrations` | Deterministic response cache (`cache_key` PK, `model`, `prompt_hash`, `response`, token counts), append-only call audit log (`task`, `model`, `mode`, `cache_hit`, `backend_calls`, tokens, `latency_ms`, `status`, redacted `error`), and SHA-256 migration tracking (`version`, `name`, `sha256`, `applied_at`). |

**Core data invariants:**
- Every citation and cross-module reference uses canonical `<ref_key>#<number>` strings (never unstable row IDs) resolved to an `article_version.id`.
- `valid_from` is inclusive; `valid_to IS NULL` means currently in force; consolidated snapshots carry `valid_from = NULL` and `snapshot_not_before` so historical queries before the snapshot date never invent unknown earlier wording (`D-006`, `D-009`).
- `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL` are enabled on every connection (`backend/app/common/db.py`).
- All SQL lives strictly inside `backend/app/common/repository.py` using parameterised queries; schema changes are allowed only through new sequentially numbered migration files in `backend/migrations/` (currently `0001` through `0004`).
- All 18 REST routes (including `GET /api/source-documents/{doc_id}/page/{page_num}` PDF facsimile rendering, `GET /api/articles` live autocomplete, `POST /api/collect/run`, and `GET/POST /api/review/*`) are live with zero HTTP 501 stubs.
- Optional Blueprint stretch deliverables live in `backend/app/f4_retrieval/rdf_export.py` (RDF Turtle export + read-only SPARQL `SELECT` via `rdflib`) and `backend/app/f7_eval/agentic_experiment.py` (hand-written simple chain vs. bounded agentic retrieval loop evaluation).
