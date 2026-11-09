# Jurideazor

Jurideazor is an answer engine for Algerian labour law (Loi 90-11 and modifying texts).
It collects official legal texts, tracks article versions over time, and retrieves answers with verifiable citations.
Built for university module RCR (M1-IA, UC2), emphasizing deterministic verification where code decides and the LLM reads and writes.

## Quickstart

Bootstrap the local development environment and run tests:

```bash
# 1. Setup virtual environment, dependencies, and git hooks
python tools/run.py setup

# 2. Run backend and tools tests offline
python tools/run.py test

# 3. Run code quality checks (linting, formatting, tag validation)
python tools/run.py lint

# 4. Start development servers
python tools/run.py dev-backend   # FastAPI on http://localhost:8000
python tools/run.py dev-frontend  # Vite React on http://localhost:5173
```

### Frontend UI Surfaces (`frontend/src/`)

- **Ask & Agent Turn (`F6.1`, `F5.4`, `F5.5`, `F5.6`):** Empty state (« Que disent les textes ? »), 24px hero composer (`@` mention, `/` actions, date scrubber popover), collapsible work log (« A travaillé… » with `Modèle` vs `Code` badges), 4-part verified answer sheet (a)–(d) with verification ritual, derivation ladder + calculator tape, clarifying question card (`E17`), refusal card (`UC10`), and retrieval-only fallback (`E12`).
- **Workbench Split Pane (`F6.2`, `F6.3`, `F6.5`, `F3.4`):** Resizable right pane with Citation tab, Time Machine chronograph (`as_of`), legal redline Comparatif (*Lecture continue*, *Côte à côte*, *Texte final*), Preuve (Proof Trace), Sous le capot, and Page source facsimile viewer.
- **Corpus & Atelier Pages (`F3.3`, `F6.4`, `F1.1`, `F2.6`, `F6.6`):** Bibliothèque (index + 3-column reader), Graphe des textes (norm-rank bands × publication date), Atelier › Collecte, Atelier › Revue (`J/K/A/E/R/S` triage), Atelier › Évaluation, and a living Design System Gallery (`?page=galerie`).

On systems with `make`, standard targets such as `make setup`, `make test`, and `make lint` are also available.

### Windows

On Windows (where `make` is typically unavailable by default), run commands in **Git Bash** or **PowerShell 7** using `python tools/run.py <target>` (e.g., `python tools/run.py setup`, `python tools/run.py where X3`, `python tools/run.py demo X3`).

## Git Workflow & Branch Model

We follow a strict branch hierarchy:

```text
main (protected)
  ^
  |
dev (protected)
  ^
  |
feature/<ID>-<slug> | fix/<slug> | chore/<slug> | docs/<slug> | test/<slug> | refactor/<slug>
```

- Direct commits and pushes to `main` and `dev` are strictly forbidden.
- Work branches branch from `dev` and pull requests target `dev`.
- Every pull request requires green CI checks and review approval.

## Documentation & Rules

- [AGENTS.md](AGENTS.md): Binding repository rules, architecture constraints, and tag contracts.
- [docs/README.md](docs/README.md): Project architecture, design decisions, use cases, and diagrams.
