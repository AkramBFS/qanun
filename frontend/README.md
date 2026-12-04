# Frontend Interface (F6.1–F6.6)

## Purpose
React + Vite + Tailwind web application for Jurideazor. Renders the bilingual (`EN`/`FR`) legal research workspace backed exclusively by the 15 live FastAPI REST endpoints (`D-026`, `D-029`, zero static UI fixtures at runtime):
- **F6.1 (Ask page):** Multi-turn conversations persisted under `juri_conversations_v2` (one-time migration from `juri_session_turns_v1`), stateless follow-up history (last 3 turns), `Interpreted as:` line (`dir="auto"`), live NDJSON stage progress (`POST /api/ask/stream` with silent fallback to `POST /api/ask`), multilingual composer (`dir="auto"`, `@` text citation, `/` quick actions, `as_of` date picker), four-part verified answer sheet (A)–(D) with per-block RTL/LTR direction (`D-028`), derivation ladder, server-side clarification (`E17`), refusal (`UC10`), retrieval-only (`E12`), PII warning (`E22`), input validation (`E23`), and health/maintenance banners (`E24`).
- **F6.2 (Citation panel):** Docked/slide-over workbench showing exact cited article text with highlighted quote, metadata, introducing text, relations, and source provenance (`Citation > Source`).
- **F6.3 (Time Machine):** Historical `as_of` slider (`GET /api/article/{ref_key}/{number}?as_of=`) with layout-safe wrapping/truncation for narrow docked panes, superseded, `E10` (`not_yet_existing`), `E11` (`abrogated`), and `before_snapshot` states plus word-level `Compare` redline (`F3.4`).
- **F6.4 (Law Graph):** Interactive Cytoscape.js norm-hierarchy graph (`GET /api/graph`) with honest `501` state while `F4.5` is pending.
- **F6.5 (Under the hood):** User-first inline collapsible `WorkLog` (5 plain-language groups, expandable plain steps, hidden unimplemented skips) and plain-language `Proof` tab checks by default, with an optional persisted `Developer details` toggle in `Settings` (also enabled in Soutenance mode) revealing stage IDs, actor badges, durations, language/translation telemetry (`D-028`), `B-002` telemetry, and raw Q7 verifier logs.
- **F6.6 (Evaluation dashboard):** Live `Workshop > Evaluation` runner, saved runs table, dev/held-out split separation, `Not computable` metric badges, and same-split run comparison, alongside `Library` (3-column reader + `Ctrl+K` palette) and `Workshop > Collect / Review`.

## Input
- User interactions in the browser (questions, optional `as_of` dates, citation/version selection, evaluation runs, theme/locale preferences).
- Live JSON responses from FastAPI `/api/*` endpoints via Vite proxy (`/api` → `http://localhost:8000`).

## Output
- Interactive accessible HTML UI with zero client-side legal synthesis or ungrounded fallback data.
- Production static bundle built via `npm run build` (`vite build`).

## Key functions
- API client, history & adapters: [src/api/client.js](src/api/client.js), [src/api/history.js](src/api/history.js), [src/api/adapters.js](src/api/adapters.js).
- Shell, Ask & Turn views: [src/pages/Home.jsx](src/pages/Home.jsx), [src/components/shell/AppShell.jsx](src/components/shell/AppShell.jsx), [src/components/ask/AskSurface.jsx](src/components/ask/AskSurface.jsx), [src/components/turn/AnswerSheet.jsx](src/components/turn/AnswerSheet.jsx), [src/components/turn/WorkLog.jsx](src/components/turn/WorkLog.jsx), [src/components/turn/TurnOutcomes.jsx](src/components/turn/TurnOutcomes.jsx), [src/components/turn/DerivationLadder.jsx](src/components/turn/DerivationLadder.jsx).
- Workbench & Explore/Workshop pages: [src/components/pane/WorkbenchPane.jsx](src/components/pane/WorkbenchPane.jsx), [src/components/pane/WorkbenchTabs.jsx](src/components/pane/WorkbenchTabs.jsx), [src/components/pages/BibliothequePage.jsx](src/components/pages/BibliothequePage.jsx), [src/components/pages/GraphePage.jsx](src/components/pages/GraphePage.jsx), [src/components/pages/AtelierPages.jsx](src/components/pages/AtelierPages.jsx).
- i18n & shared primitives: [src/i18n/LocaleProvider.jsx](src/i18n/LocaleProvider.jsx), [src/i18n/index.js](src/i18n/index.js), [src/i18n/glossary.js](src/i18n/glossary.js), [src/components/primitives/Primitives.jsx](src/components/primitives/Primitives.jsx), [src/common/ErrorBoundary.jsx](src/common/ErrorBoundary.jsx).

## Tests
- Unit & integration suites (18 files, 69 tests): `npm --prefix frontend test` (`vitest run`).
- Linting: `npm --prefix frontend run lint` (`eslint .`).
- End-to-end browser smoke (Playwright): `python tools/run.py smoke`.

## Demo
- Live UI: `python tools/run.py dev-backend` + `python tools/run.py dev-frontend` (`http://localhost:5173`)
- Offline API demos for every sub-feature: `python tools/run.py demo F6.1` through `F6.6` (`make demo F=F6.1` .. `F6.6`)

## Known limits
- Contains no business logic, SQL, or secrets; every legal datum comes from `/api/*`.
- `Law Graph`, `Workshop > Collect` execution, and `Workshop > Review` display designed `501 NotAvailableState` cards until `F4.5` (Moundji), `F1.5` (Souki), and `F2.6` (Souki) merge.
- `Citation > Source` displays verified JORADP provenance metadata and SHA-256; raw PDF page facsimile rendering awaits `B-010`.

## Owner
Lead (Akram)
