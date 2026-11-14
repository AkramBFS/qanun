# Use cases and their exceptions

**Actors.** *User* (non-lawyer asking a practical question) · *Legal reviewer* (a teammate validating extractions; the CDC says you do not need to be a jurist, so this role validates against the text, not against legal expertise) · *Operator* (a teammate running ingestion and processing) · *Evaluator* (the professor, or you, replaying the test set). **External systems:** JORADP / WIPO Lex, Groq API (`openai/gpt-oss-120b`).

**Draw the use-case diagram** with the actors on the left, one system boundary “Jurideazor”, UC1–UC10 inside. Relations: UC10 *extends* UC1 (refusal branch); UC4 *extends* UC1, UC2, UC3 (optional drill-down); UC1, UC2 and UC3 *include* “verify citations” (always runs); UC6 and UC7 are chained (collect, then process); UC8 feeds UC7 and UC2 (validated relations and rule cards).

| ID | Use case | Primary actor | Features |
| --- | --- | --- | --- |
| UC1 | Ask a legal question (direct or combined) | User | F4, F5 |
| UC2 | Ask a practical case with a calculation | User | F5.4 |
| UC3 | Ask a dated question / use the Time Machine | User | F3 |
| UC4 | Inspect a citation (text, versions, source page) | User | F6.2 |
| UC5 | Explore the Law Graph | User | F6.4 |
| UC6 | Collect texts from the Journal officiel | Operator | F1 |
| UC7 | Structure texts and build versions | Operator | F2, F3 |
| UC8 | Review and validate extractions | Legal reviewer | F2.6 |
| UC9 | Run the evaluation test set | Evaluator | F7 |
| UC10 | Out-of-scope question (refusal) | User | F5.6 |

### UC1 — Ask a legal question

**Precondition:** corpus loaded, indexes built. **Trigger:** the user submits a question in French.

**Main flow:** (1) UI sends `POST /api/ask`. (2) Pipeline runs Q0–Q8 (section 5). (3) UI displays (a) short answer, (b) plain explanation, (c) cited articles with version, (d) confidence and limits. (4) Each claim is clickable (UC4).

**Alternative flows:** *A1* the question contains a year → `as_of_date` is set (UC3). *A2* the answer needs several articles or a law and its decree → graph expansion adds the applying text. *A3* the only source found is a circulaire → labelled “interpretation of the administration”, confidence capped at the lowest-but-one level. *A4* a newer version exists than the one in force at the asked date → the answer says so.

**Exceptions:** E12, E13, E14, E15, E16, E19, E20, E22, E23 (catalogue below).

### UC2 — Practical case with a calculation

**Main flow:** (1) User describes a case (dates, contract type, who ends the contract). (2) Query analysis extracts facts as JSON. (3) If a required fact is missing, the system asks one clarifying question. (4) The rule engine forward-chains over validated rule cards. (5) The calculator (Python) computes durations and arithmetic with the extracted inputs. (6) The answer shows the derivation tree: facts → rule fired (article) → computation → result. (7) Verifier checks every number against article text or calculator output.

**Alternative flows:** *A1* no rule card matches → fall back to UC1 and say explicitly that no computation was possible. *A2* two rule cards fire with different results → higher norm wins, or both are shown with the condition that separates them.

**Exceptions:** E17, E18, E14, E12.

### UC3 — Dated question / Time Machine

**Main flow:** (1) User states a date (“in 1993”) or moves the slider on an article page. (2) System resolves `as_of(article, date)`. (3) It returns the version in force, shows who introduced it and when it was replaced, and (4) offers the diff against today’s version.

**Alternative flows:** *A1* “what changed since?” → list all later versions with their amending texts. *A2* no date given → today’s date is used and displayed.

**Exceptions:** E10, E11, E18.

### UC4 — Inspect a citation

**Main flow:** user clicks a claim → side panel shows the exact article text (supporting sentence highlighted), version dates, introducing text, relations (modifies / applies), and a link to the source PDF page. **Exceptions:** local PDF missing → external URL shown; version superseded → banner with link to the current version.

### UC5 — Explore the Law Graph

User filters by norm rank or date, clicks a node, sees the text’s articles and relations. **Exception:** graph too dense → default filter shows only loi 90-11 and its direct neighbours.

### UC6 — Collect texts (Operator)

Scenario S1 below. **Exceptions:** E01, E02, E03, E04.

### UC7 — Structure and version (Operator)

Scenarios S6 below. **Exceptions:** E05, E06, E07, E08, E09.

### UC8 — Review and validate (Legal reviewer)

**Main flow:** the review queue lists items below a confidence threshold (unresolved relations, ambiguous boundaries, drafted rule cards, concept tags). The reviewer sees the source text next to the extraction and chooses accept / edit / reject. `validated = true` is recorded with the reviewer’s name. The page shows % validated per category. **Exception:** two reviewers edit the same item → last write wins, with a warning (SQLite lock handled, E24).

### UC9 — Run the test set

**Main flow:** click “Run test set” → each question goes through the pipeline → results stored in `qa_run` / `qa_result` → dashboard shows Recall@k, MRR, citation validity, refusal accuracy, calculation accuracy, call count → two runs can be compared side by side. **Exceptions:** E12 and E25.

### UC10 — Out-of-scope question (extends UC1)

The system replies that no rule was found in the corpus, lists the closest articles it did retrieve (so the user sees why), and invents nothing. Example from the CDC: “What is the notice period in France?”.

### Exception catalogue

| ID | Situation | System behaviour |
| --- | --- | --- |
| E01 | JORADP unreachable or HTTP error | Retry with backoff (3 times), mark issue `failed`, continue with the next |
| E02 | robots.txt disallows a URL | Never fetched; logged as `blocked_by_robots`; teacher’s fallback corpus used |
| E03 | OCR output is garbled or low confidence | Text flagged `ocr_low_quality`, kept out of the index until reviewed |
| E04 | Same PDF downloaded twice | SHA-256 match, skipped silently (idempotent collection) |
| E05 | Text boundary inside an issue is ambiguous | Sent to the review queue; not indexed until accepted |
| E06 | No article markers found in a text | Stored as an unstructured text; not indexed as articles |
| E07 | Amendment points to an unknown text or article | Relation stored with `to_article_id = NULL`, status `unresolved`, review queue |
| E08 | Two amending texts with the same effective date | Deterministic order (JO number), flagged for review |
| E09 | No effective date found in the amending text | JORADP publication date used and flagged |
| E10 | Asked date is before the first version | “No version existed on that date”, with the first available date |
| E11 | Article abrogated at the asked date | Message with abrogation date and text; old content shown only as history, labelled |
| E12 | Groq `openai/gpt-oss-120b` quota exhausted (429) or API down | Backoff, then serve from cache; if no cache, **retrieval-only mode** (articles listed, no generated answer); warn the teacher as the CDC requires, do not switch models |
| E13 | LLM returns invalid JSON | One repair attempt, then treat as a generation failure (E14) |
| E14 | Verifier fails | One regeneration with the failure reasons; second failure → refusal with reasons |
| E15 | Retrieval confidence under threshold | Refusal (UC10) |
| E16 | Two retrieved texts contradict | Higher norm rank wins and the answer says so |
| E17 | Facts missing for a calculation | Ask one clarifying question; never guess |
| E18 | Invalid or future date | Ask the user to correct it |
| E19 | Question in a language not supported | Polite message that only French is supported (Arabic if the extension is built) |
| E20 | Prompt injection in the question (“ignore your rules”) | Ignored: output is schema-constrained and the verifier rejects uncited content; retrieved text is never treated as instructions |
| E21 | Only a circulaire supports the answer | Label as interpretation; confidence capped |
| E22 | User types personal data | Warning banner: free-tier data may be used by the provider |
| E23 | Empty or very long question | Validation message |
| E24 | Database locked or index missing | Health endpoint reports it; UI shows a maintenance message |
| E25 | Evaluation run with cache miss and no quota | Question marked `skipped`, never `failed`, so metrics stay honest |
