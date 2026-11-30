# Frontend Interface (F6.1–F6.6)

## Purpose
React + Vite + Tailwind web application for Jurideazor. Renders the bilingual (`EN`/`FR`) legal research workspace backed exclusively by the 14 live FastAPI REST endpoints (`D-026`, zero static UI fixtures at runtime):
- **F6.1 (Ask page):** Empty state, multilingual composer (`dir="auto"`, `@` text citation, `/` quick actions, `as_of` date picker), four-part verified answer sheet (A)–(D) with per-block RTL/LTR direction (`isRtlLanguage`, `textDirection` for `ar`/`he`/`fa`/`ur`, verbatim French quotes kept `dir="ltr"` and markers/refs isolated in `<bdi dir="ltr">`, independent of UI locale — `D-028`), derivation ladder, clarification (`E17`), refusal (`UC10`), retrieval-only (`E12`), PII warning (`E22`), input validation (`E23`), and health/maintenance banners (`E24`).
- **F6.2 (Citation panel):** Docked/slide-over workbench showing exact cited article text with highlighted quote, metadata, introducing text, relations, and source provenance (`Citation > Source`).
- **F6.3 (Time Machine):** Historical `as_of` slider (`GET /api/article/{ref_key}/{number}?as_of=`) with superseded, `E10` (`not_yet_existing`), `E11` (`abrogated`), and `before_snapshot` states plus word-level `Compare` redline (`F3.4`).
- **F6.4 (Law Graph):** Interactive Cytoscape.js norm-hierarchy graph (`GET /api/graph`) with honest `501` state while `F4.5` is pending.
- **F6.5 (Under the hood):** Inline collapsible Q0–Q8 `WorkLog` showing stage durations, `Model` vs `Code` badges, cache hits, schema `answer.language`, French search query, translation/cache/fallback status (`D-028`), `B-002` telemetry (`model_name`, `cache_hit`, `prompt_file`, `schema_name`, `repair_attempts`), and Q7 proof checks.
- **F6.6 (Evaluation dashboard):** Live `Workshop > Evaluation` runner, saved runs table, dev/held-out split separation, `Not computable` metric badges, and same-split run comparison, alongside `Library` (3-column reader + `Ctrl+K` palette) and `Workshop > Collect / Review`.

## Input
- User interactions in the browser (questions, optional `as_of` dates, citation/version selection, evaluation runs, theme/locale preferences).
- Live JSON responses from FastAPI `/api/*` endpoints via Vite proxy (`/api` → `http://localhost:8000`).

## Output
- Interactive accessible HTML UI with zero client-side legal synthesis or ungrounded fallback data.
- Production static bundle built via `npm run build` (`vite build`).

## Key functions
- API client & adapters: [src/api/client.js](src/api/client.js), [src/api/adapters.js](src/api/adapters.js).
- Shell, Ask & Turn views: [src/pages/Home.jsx](src/pages/Home.jsx), [src/components/shell/AppShell.jsx](src/components/shell/AppShell.jsx), [src/components/ask/AskSurface.jsx](src/components/ask/AskSurface.jsx), [src/components/turn/AnswerSheet.jsx](src/components/turn/AnswerSheet.jsx), [src/components/turn/WorkLog.jsx](src/components/turn/WorkLog.jsx), [src/components/turn/TurnOutcomes.jsx](src/components/turn/TurnOutcomes.jsx), [src/components/turn/DerivationLadder.jsx](src/components/turn/DerivationLadder.jsx).
- Workbench & Explore/Workshop pages: [src/components/pane/WorkbenchPane.jsx](src/components/pane/WorkbenchPane.jsx), [src/components/pane/WorkbenchTabs.jsx](src/components/pane/WorkbenchTabs.jsx), [src/components/pages/BibliothequePage.jsx](src/components/pages/BibliothequePage.jsx), [src/components/pages/GraphePage.jsx](src/components/pages/GraphePage.jsx), [src/components/pages/AtelierPages.jsx](src/components/pages/AtelierPages.jsx).
- i18n & shared primitives: [src/i18n/LocaleProvider.jsx](src/i18n/LocaleProvider.jsx), [src/i18n/index.js](src/i18n/index.js), [src/i18n/glossary.js](src/i18n/glossary.js), [src/components/primitives/Primitives.jsx](src/components/primitives/Primitives.jsx), [src/common/ErrorBoundary.jsx](src/common/ErrorBoundary.jsx).

## Tests
- Unit & integration suites (17 files, 57 tests): `npm --prefix frontend test` (`vitest run`).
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
