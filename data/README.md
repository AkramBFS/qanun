# Data Directory

This directory organizes data assets used across ingestion, storage, and testing.

## Folder Organization

- `raw/`: Raw gazette PDFs downloaded from the Journal officiel (JORADP). **Git-ignored** (except `.gitkeep`).
- `interim/`: Intermediate artifacts (parsed text chunks, OCR page dumps in `interim/ocr/`, OCR evaluation hypothesis dumps in `interim/ocr_eval/`, collection logs in `interim/collect_log.jsonl`, interim JSON files). **Git-ignored** (except `.gitkeep`).
- `ocr_reference/`: Hand-typed ground-truth reference pages (`<stem>_p<NNN>.txt`) used by `ocr-eval` to measure OCR accuracy and select preprocessing. Committed (with human transcription and sign-off rules in `ocr_reference/README.md`).
- `db/`: Local SQLite database files (`jurideazor.sqlite`, WAL logs). **Git-ignored** (except `.gitkeep`).
- `embeddings/`: Shared precomputed dense vector archives (`bge-m3.npz`, fp16) and import instructions (see `embeddings/README.md`).
- `fixtures/`: Committed test data fixtures. Contains only tiny, clearly labeled **FAKE** legal text fixtures for automated tests. Never commit real PDFs or full database dumps.
