# Jurideazor Architecture

## Architecture and stack

**Five layers, one SQLite file, one FastAPI server, one React front end.**

1. **Ingestion (F1):** source registry → polite downloader (robots.txt, rate limit, SHA-256 dedup) → PDF reader (text or OCR) → splitter (one JO issue → many texts) → relevance filter. (See [Ingestion Diagram](diagrams/activity-s1-ingestion.mmd))
2. **Structuring (F2):** article segmenter, hierarchy (titre/chapitre/section), relation extractor, mini-ontology tagger, human review queue.
3. **Versioning (F3):** version manager that applies an amending text to the article timeline; `as_of(article, date)`.
4. **Retrieval (F4):** FTS5-BM25 + dense embeddings + Reciprocal Rank Fusion, date filter, ontology expansion, graph expansion.
5. **Reasoning (F5):** query analysis → retrieval → rule engine / calculator → generation → verification → response composer. (See [Domain Classes](diagrams/class-domain.mmd) and [Services](diagrams/class-services.mmd))

| Brick | Choice | One sentence for the board | Rejected, and why |
| --- | --- | --- | --- |
| Language | Python 3.11 | Same language for scraping, NLP, API, tests | — |
| PDF text | PyMuPDF | Fast, gives page numbers we need for provenance | pdfplumber (slower, same result) |
| OCR | Tesseract (French) + light image cleanup | Pre-2002 PDFs are scans; this is the standard open OCR | LLM-as-OCR (burns quota) |
| Storage | **SQLite** (+ FTS5) | One file, SQL is enough, full-text search is built in | Postgres/Elasticsearch/Neo4j: each adds a concept for zero gain at \~10⁴ rows |
| Keyword search | FTS5 `bm25()` | BM25 ranks by term frequency and rarity; exact article numbers match | `rank_bm25` kept only as a cross-check |
| Semantic search | multilingual-e5 (small/base) via sentence-transformers, local | Embeddings put similar meanings close; handles “renvoi” ≈ “licenciement” | BGE-M3 if hardware allows; it is heavier |
| Vector index | NumPy matrix + cosine similarity | A few thousand vectors: brute force is exact and explainable | FAISS/Chroma/Qdrant (optional later, not needed) |
| Fusion | Reciprocal Rank Fusion | Combines two rankings without tuning weights | Learned rerankers |
| LLM | `openai/gpt-oss-120b` served by Groq (HTTP API via `requests`), behind `LLMGateway` | One door for all calls: caching, retries, rate/token limit, call counter | Any other generative model (forbidden) |
| Structured output | JSON schema + Pydantic validation | Forces citations into a machine-checkable shape | Free text |
| Orchestration | **Hand-written pipeline functions** | \~300 lines; every step is visible | LangChain, LlamaIndex, CrewAI: hide the logic the professor wants to see |
| API | FastAPI | Typed endpoints, auto docs at /docs | Flask |
| Front end | React + Vite + Tailwind + Framer Motion + Cytoscape.js | Your design freedom; it only calls \~6 REST endpoints, so the rest of the team need not read JSX | Streamlit/Gradio (too constrained for your design) |
| Quality | pytest, ruff, pre-commit, Makefile | `make test`, `make demo`, `make where F=F3.2` | — |

**LLM budget rules (CDC section “Règles d’usage de l’API”).** The LLM is used only for: borderline relevance decisions, hard relation cases, concept tagging, rule-card drafting, query analysis, answer generation. Everything else (splitting, versioning, verification, calculation, retrieval) is deterministic code. Every call is cached in `llm_cache` keyed by `sha256(model + prompt + params)`, so the test set replays offline. Heavy jobs run as offline batches. The gateway counts calls for the report. API keys live in `.env` (git-ignored). Only public legal texts are ever sent.

## The answer pipeline, stage by stage

Each stage is one function with a feature tag. Together they are the “logic architecture” you will be asked to explain. (See [Answer Pipeline Diagram](diagrams/activity-s2-answer.mmd))

| # | Stage | What it does | LLM? | Tag |
| --- | --- | --- | --- | --- |
| Q0 | Normalize | Clean text, detect an explicit date or year in the question | No | F5.1 |
| Q1 | Query analysis | JSON out: in\_scope?, difficulty (direct / combined / practical), as\_of\_date, extracted facts, legal concepts | Yes | F5.1 |
| Q2 | Ontology expansion | Add synonyms and child concepts (“renvoi” → licenciement; “rupture” → licenciement, démission…) | No | F4.4 |
| Q3 | Hybrid retrieval | BM25 + dense, fused by RRF, **filtered to versions in force on as\_of\_date** | No | F4.1–F4.3 |
| Q4 | Graph expansion | Follow relations: add the decree that applies a retrieved article; flag if a newer text modified it; rank conflicts by norm hierarchy (loi > décret > arrêté > circulaire) | No | F4.5 |
| Q5 | Rules / calculator | For practical cases: forward-chain over rule cards, call Python tools for durations and arithmetic | No | F5.4 |
| Q6 | Generation | The Groq model (`openai/gpt-oss-120b`) writes the answer as JSON: short answer, explanation, and a list of claims, each with article\_version\_id and a verbatim quote | Yes | F5.2 |
| Q7 | Verification | Deterministic checks (below). On failure: one regeneration with the failure reasons, else refuse | No | F5.3 |
| Q8 | Composition | Build format (a)–(d); confidence computed from signals, **never self-reported by the LLM** | No | F5.5 |

**Verifier checks (the anti-hallucination firewall):**

1. Every cited `article_version_id` exists in the corpus.
2. That version was in force on `as_of_date`.
3. Each claim’s quote is a substring of the article text after whitespace normalisation.
4. Every number and date in the answer text appears in a cited article or in a calculator output.
5. Every sentence of the answer maps to at least one claim.
6. If a newer version exists, the answer says so.

**Confidence level (d)** is derived from: retrieval score margin between the top and the next result, verifier pass or retry, number of independent sources, and whether a circular (interpretation) was involved. Four fixed levels with a fixed rule table.

**Out-of-scope behaviour.** Q1 says out of scope, or the best retrieval score is under a threshold calibrated on the test set, or the verifier fails twice → the system answers “I find no rule in the corpus” and lists the closest articles it did find. The threshold is justified by the refusal questions in the test set (a number for the report).

**Rule cards (the symbolic part).** A rule card is a small JSON object tied to one article version. Drafted by the LLM from the article, **validated by a human**, executed by the engine. The shape (placeholders only, the real values come from the corpus):

```text
rule_id: <NAME>
if:   contract_type == <X> AND seniority_months >= <A> AND seniority_months < <B>
then: <result_field> = <value read from the article>
source: article_version #<id>
```

The engine loops: find rules whose conditions hold on the current facts → fire them → add conclusions to the facts → stop when nothing new fires. That is forward chaining, exactly the course’s algorithm, and the trace of fired rules is the Proof Trace. **Pick the one calculation family after the corpus is built** (trial period, seniority-based leave, or notice are the candidates); choose whichever the texts support most cleanly.

## API Contract
The shared Pydantic models, service interfaces, and REST endpoint stubs are documented in [CONTRACTS.md](CONTRACTS.md) (generated) and at `/docs` on the running server.

## Data Model
TODO (See [Entity-Relationship Diagram](diagrams/er.mmd))
