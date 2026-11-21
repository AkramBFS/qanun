# Project Glossary

| ID | Title | Plain explanation |
| --- | --- | --- |
| F1.1 | source registry and JO index | Record describing one gazette issue across Arabic and French editions. |
| F1.2 | polite downloader | Thread-safe limiter enforcing a minimum interval between consecutive operations. |
| F1.3 | PDF extraction (text or OCR) | Bounding coordinates and partition ratios for a two-column legal gazette page. |
| F1.4 | issue splitting | Individual legal text (loi, décret, arrêté) extracted from a gazette issue. |
| F1.5 | relevance filter | Build deterministic Markdown corpus statistics from DB, raw PDFs, and JO labels. |
| F2.1 | article segmentation | Draft representation of an article extracted from legal text. |
| F2.2 | hierarchy | Parsed metadata for a legal heading line. |
| F2.3 | metadata | Metadata describing the origin of a corpus document. |
| F2.4 | relation extraction | Stub extractor proposing cross-text relations from preambles and article bodies. |
| F2.5 | ontology tagging | Stub service loading ontology concepts from CSV and tagging corpus articles. |
| F2.6 | review queue | List review queue items by kind and status alongside per-kind completion counts. |
| F3.1 | amendment parsing | Parse an amending article body into structured modify/insert/abrogate operations. |
| F3.2 | timeline application | Apply an amending or abrogating text_relation to close or create versions. |
| F3.3 | as_of | Contract for resolving article versions across time, diffing and applying relations. |
| F3.4 | diff | Compute word-level diff segments between two article version ids. |
| F4.1 | BM25 | Normalise, tokenize, filter stopwords and cap query tokens at MAX_TOKENS. |
| F4.2 | dense | Cosine-similarity dense retriever over precomputed SQLite or .npz article vectors. |
| F4.3 | RRF fusion | Fuse ranked lists of integer version ids using Reciprocal Rank Fusion. |
| F4.4 | ontology expansion | Stub bilingual labour-law ontology query expansion service. |
| F4.5 | graph expansion and norm ranking | Stub legal relation graph traversal, norm ranking and export service. |
| F4.6 | retrieval evaluation | Compare bm25, dense and hybrid retrieval on annotated questions and write Markdown. |
| F5.1 | query analysis | Stub query analyzer translating a user question into an Analysis contract. |
| F5.2 | generation | Stub generator drafting grounded answers with explicit claim citations. |
| F5.3 | verifier | Normalize legal text consistently for quote substring verification. |
| F5.4 | rules and calculator | Calculate calendar-exact duration between ISO dates start and end. |
| F5.5 | composition and confidence | Return a cached AnswerPipeline wired from application Settings. |
| F5.6 | refusal | Assemble an honest refusal Answer without fabricated claims. |
| F6.1 | ask page | Catches uncaught render errors in child component trees and displays fallback UI. |
| F6.2 | citation panel | Return article versions and incoming relations for ref_key#number. |
| F6.3 | Time Machine | Horizontal legal chronograph with discrete version segments and custom date input. |
| F6.4 | Law Graph | Export legal text nodes and relation edges optionally filtered by ref_key and as_of. |
| F6.5 | Under the hood | Inline agentic work log with step badges, expandable inspection, and Q6 cache details. |
| F6.6 | evaluation dashboard | Benchmark runner with 8 metric tiles, F4 retrieval table, and threshold plot. |
| F7.1 | test set | Read annotated corpus evaluation questions from a UTF-8 CSV file. |
| F7.2 | runner | Run an offline evaluation benchmark and optionally store results in SQLite. |
| F7.3 | metrics | Validate that a single test question dictionary conforms to required schema. |
| F7.4 | report tables | Format multiple RunReport summaries into a report-ready Markdown or CSV table. |
| X1 | LLM gateway and cache | The single door for generative-model calls. |
| X2 | database and migrations | Create a configured SQLite connection. |
| X3 | config and secrets | Load and cache application configuration from environment variables. |
| X4 | logging and call counter | Gateway call counter and structured call logging (not tagged separately yet). |

- **Member C tasks**: C1 = LLM-alone baseline (F7.1) | C2 = BM25 first look (F4.1) | C3 = segmentation boundary audit (F2.1) | C4 = JO text inventory (F1.5).
- **Document prefixes**: D-0xx = entries of `docs/DECISIONS.md` | P-0xx = pending decisions in the same file | UC = use cases.
