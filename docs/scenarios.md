# Activity-diagram scenarios

Eight scenarios; draw each with swim-lanes (UI / API / Pipeline / DB / Groq openai/gpt-oss-120b). Two are given as flowcharts you can copy into the report; the others are step lists with the decision diamonds marked.

**S1 — Ingest one Journal officiel issue (UC6, F1).** Lanes: Operator, Collector, Extractor, Filter, DB.

```mermaid
flowchart TD
  A[Operator starts collection] --> B[Load JO index and build list]
  B --> C[Pick next issue]
  C --> D{Hash already stored?}
  D -- yes --> C
  D -- no --> E{robots txt allows?}
  E -- no --> X[Log and skip] --> C
  E -- yes --> F[Download with rate limit]
  F --> G{Download ok?}
  G -- no --> H{Retries left?}
  H -- yes --> F
  H -- no --> Y[Mark failed and log] --> C
  G -- yes --> I{PDF has text layer?}
  I -- yes --> J[Extract text with PyMuPDF]
  I -- no --> K[OCR with Tesseract]
  J --> L[Split issue into individual texts]
  K --> L
  L --> M[Score relevance by keywords]
  M --> N{Score band}
  N -- high --> P[Keep]
  N -- low --> Q[Discard and log]
  N -- borderline --> O[LLM classification cached]
  O --> P
  O --> Q
  P --> R[Store legal_text with metadata and source link]
  R --> S[Segment into articles]
  S --> T[Extract relations]
  T --> U[Apply versions]
  U --> C
```

**S2 — Answer a question with verification (UC1, F4+F5).** Lanes: User, UI, API, Pipeline, DB, Groq (openai/gpt-oss-120b).

```mermaid
flowchart TD
  A[User submits question] --> B[Normalize and detect date]
  B --> C[Query analysis by LLM]
  C --> D{In scope?}
  D -- no --> R[Refusal with closest articles]
  D -- yes --> E[Ontology expansion]
  E --> F[Hybrid retrieval filtered by date]
  F --> G{Best score above threshold?}
  G -- no --> R
  G -- yes --> H[Graph expansion and norm ranking]
  H --> I{Practical case?}
  I -- no --> K[Generate claims as JSON]
  I -- yes --> J{All needed facts known?}
  J -- no --> CL[Ask one clarification question]
  J -- yes --> RC[Rule engine and calculator]
  RC --> K
  K --> L{Verifier passes?}
  L -- yes --> M[Compose answer a b c d with confidence]
  L -- no --> N{Retry already used?}
  N -- no --> K
  N -- yes --> R
  M --> Z[Display with clickable citations]
  R --> Z
```

**S3 — Practical case with a calculation (UC2).** User describes case → *\[decision\]* all facts present? no: ask one question, wait for reply → retrieve articles for the concept (e.g. the chosen calculation family) → *\[decision\]* validated rule card exists? no: fall back to S2 with a “no computation” flag → forward-chain: loop { find rules whose conditions hold; fire; add conclusions } until nothing new → calculator computes durations (code, not LLM) → LLM phrases the explanation from the trace → verifier checks numbers against trace and articles → display derivation tree.

**S4 — Time Machine (UC3).** User opens an article → UI loads all versions → user drags the slider → UI calls `as_of` → *\[decision\]* version found? no: show reason (not yet existing / abrogated, with text and date) → yes: show text, introducing text, validity interval → *\[decision\]* later version exists? yes: show “replaced on \<date> by \<text>” and offer diff.

**S5 — Out-of-scope refusal (UC10).** Question arrives → query analysis says out of scope OR best retrieval score under threshold OR verifier failed twice → compose refusal: standard sentence + the three closest articles with scores + reason code → log for the evaluation of refusal accuracy.

**S6 — Apply an amendment (UC7, F2+F3).** Amending text stored → relation extractor scans for modification patterns (regex first, LLM for hard cases) → *\[decision\]* target text and article resolved? no: mark unresolved, push to review queue → yes: *\[decision\]* relation type? *modifies*: close open version (`valid_to = effective_date − 1`), insert new version with new content; *abrogates*: close version, set abrogation fields; *completes*: insert a new article and its first version; *applies*: store relation only → *\[decision\]* effective date known? no: use publication date, flag → re-run FTS and embeddings for the touched versions → log.

**S7 — Replay the test set (UC9, F7).** Evaluator clicks run → load `qa_test` rows → for each question: run pipeline with the chosen config → *\[decision\]* LLM answer cached? yes: reuse; no: *\[decision\]* quota available? no: mark skipped → compute metrics (rank of expected article, citation validity, refusal correctness, number correctness) → store `qa_result` → aggregate into `qa_run` → show table and diff versus the previous run.

**S8 — Review queue (UC8, F2.6).** Reviewer opens queue → picks an item → UI shows source page next to the extraction → *\[decision\]* correct? accept / edit then accept / reject → DB updates `validated`, reviewer, timestamp → if the item was a relation, S6 is re-triggered for it → progress counters updated.
