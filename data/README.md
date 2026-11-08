# Data Directory

This directory organizes data assets used across ingestion, storage, and testing.

## Folder Organization

- `raw/`: Raw gazette PDFs downloaded from the Journal officiel (JORADP). **Git-ignored** (except `.gitkeep`).
- `interim/`: Intermediate artifacts (parsed text chunks, OCR dumps, interim JSON files). **Git-ignored** (except `.gitkeep`).
- `db/`: Local SQLite database files (`jurideazor.sqlite`, WAL logs). **Git-ignored** (except `.gitkeep`).
- `fixtures/`: Committed test data fixtures. Contains only tiny, clearly labeled **FAKE** legal text fixtures for automated tests. Never commit real PDFs or full database dumps.
