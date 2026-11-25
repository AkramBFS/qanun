# Project Glossary

Status = state of the code on this branch (from docs/CONTRACTS.md; class constructors ignored).

| ID | Meaning | Status |
| --- | --- | --- |
| F1.1 | source registry and JO index: list of sources and Journal officiel issues (year, number, language, URL) | implemented |
| F1.2 | polite downloader: fetches PDFs honouring robots.txt, a minimum delay and SHA-256 de-duplication | implemented |
| F1.3 | PDF extraction: reads a PDF page from its text layer, or by Tesseract OCR when it is a scan | implemented (2 tests failing on dev) |
| F1.4 | issue splitting: cuts one Journal officiel issue into its separate legal texts | implemented, untested |
| F1.5 | relevance filter: keeps only texts that touch labour law; evaluated on hand-labelled texts (precision/recall) | not started (inventory labels only) |
| F2.1 | article segmentation: cuts a law into articles, one record per article | implemented |
| F2.2 | hierarchy: recovers titres, chapitres and sections above the articles | implemented |
| F2.3 | metadata: law number, date and source page of each text | implemented |
| F2.4 | relation extraction: finds modifies / abrogates / applies links between texts | stub |
| F2.5 | ontology tagging: tags articles with concepts of a small labour-law vocabulary | stub |
| F2.6 | review queue: where a human accepts or rejects uncertain extractions | stub |
| F3.1 | amendment parsing: reads an amending text and lists what it changes | stub |
| F3.2 | timeline application: closes the old version of an article and opens the new one at the amendment date | stub |
| F3.3 | as_of: returns the article text in force on a given date | stub |
| F3.4 | diff: shows which words changed between two versions | stub |
| F4.1 | BM25: keyword search (SQLite FTS5) | implemented |
| F4.2 | dense: meaning-based search with BGE-M3 embeddings | implemented |
| F4.3 | RRF fusion: merges the keyword and meaning rankings (Reciprocal Rank Fusion) | implemented |
| F4.4 | ontology expansion: adds synonyms and narrower concepts to the query | stub |
| F4.5 | graph expansion and norm ranking: follows links between texts, ranks conflicts by hierarchy of norms | stub |
| F4.6 | retrieval evaluation: Hit@k and MRR on annotated questions | implemented |
| F5.1 | query analysis: the LLM extracts scope, difficulty, date and facts from the question | stub |
| F5.2 | generation: the LLM writes the answer as cited claims | stub |
| F5.3 | verifier: code checks every citation, quote and number against the cited articles | stub |
| F5.4 | rules and calculator: forward-chaining rule cards and Python date/duration arithmetic | stub |
| F5.5 | composition and confidence: builds the final answer format and a rule-based confidence level (pipeline skeleton) | implemented |
| F5.6 | refusal: "no rule found" answer with the closest articles | implemented |
| F6.1 | ask page | UI implemented, fixture-backed |
| F6.2 | citation panel | UI implemented, fixture-backed |
| F6.3 | Time Machine (version slider) | UI implemented, fixture-backed |
| F6.4 | Law Graph | UI implemented, fixture-backed |
| F6.5 | Under the hood (pipeline trace) | UI implemented, fixture-backed |
| F6.6 | evaluation dashboard | UI implemented, fixture-backed |
| F7.1 | test set | stub |
| F7.2 | runner | stub |
| F7.3 | metrics and test-set format validation | partial (validator and loader implemented, metric functions stubs) |
| F7.4 | report tables | stub |
| X1 | LLM gateway and cache | implemented |
| X2 | database and migrations | implemented |
| X3 | config and secrets | implemented |
| X4 | logging and call counter | partial (call-log table only) |

- Task cards C1-C4 of the Week-2 report: C1 = LLM-alone baseline (F7.1), C2 = BM25 first look (F4.1), C3 = segmentation boundary audit (F2.1), C4 = JO text inventory (F1.5). Authors: see docs/results/contributions_evidence.md.
- **Document prefixes**: D-0xx = entries of `docs/DECISIONS.md` | P-0xx = pending decisions in the same file | UC = use cases.
