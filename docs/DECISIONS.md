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

---

## Pending Decisions

- **P-001: Effective-date rule for amendments**
  - Use the date explicitly stated in the amending text; otherwise fall back to the JORADP publication date. Confirm against one or two real amending texts in P2 before treating as final.
- **P-002: Dev / held-out split rule for benchmark evaluation**
  - Establish exact splitting methodology and ratio for the curated evaluation test set (F7.1).
- **P-003: Language of code and documentation**
  - Retain English as the sole language for code, comments, docstrings, commit messages, and PRs per AGENTS.md, with Arabic/French reserved for legal domain text.
- **P-004: Gemini model name**
  - The professor will announce the real Gemini model identifier. Leave `LLM_MODEL` empty and `LLM_MODE=fake` until announced.
- **P-005: UI language vs answer language (Open decision)**
  - **UI language vs answer language**: whether the backend should return generated answer prose in the user's selected UI language (`EN` / `FR`) while keeping cited excerpts in French, or always generate in French. For now, the UI supports both via bilingual fixture fields (`{ en, fr }`) and explicitly badges French legal source blocks with `"Source text · French"` / `"Texte source · français"`.

---

## Open backend needs

- **B-001: Optional `ui_lang` parameter on `/api/ask`**
  - Allow the frontend to pass `ui_lang: "en" | "fr"` so Q6 can optionally synthesize the four-part answer prose in the selected UI language while keeping all statutory titles, numbers, and verbatim JORADP quotes in French. Until implemented, the UI gracefully renders either bilingual `{ en, fr }` objects or plain strings.
- **B-002: Stage telemetry in Q0–Q8 `work_log` payload**
  - Include `model_name`, `cache_hit`, `prompt_file`, `schema_name`, and `repair_attempts` on model stages (Q1, Q6) in the `/api/ask` trace payload so the inline Work Log can display model and cache status directly inside the expanded Q6 step without a separate debug endpoint.
- **B-003: Review queue decision endpoint (`POST /api/review/{id}/decision`)**
  - Provide an endpoint returning the updated validation counts and checking `updated_at` for concurrent reviewer edits (E24). Until wired, `RevuePage` records decisions in client state and degrades gracefully.
