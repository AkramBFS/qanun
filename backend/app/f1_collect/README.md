# F1 Collect

## Purpose
Collects official legal texts from the Journal officiel (JORADP), manages source registries, downloads PDFs politely within rate limits, extracts text or OCR, splits gazette issues, and filters for labour-law relevance.

## Input
Raw PDF files of the Journal officiel located in `data/raw/` (e.g. `loi90-11_1990.pdf`).

## Output
Extracted ordered page texts (`list[PageText]`) and text-layer statistical metrics.

## Key functions
- `# @feature F1.3 PageText - text content of a single extracted PDF page`
- `# @feature F1.3 extract_pages - extract text from all pages of a PDF document`
- `# @feature F1.3 text_layer_stats - compute statistical metrics on extracted pages`

## Tests
- `backend/tests/f1_collect/test_pdf_text.py`

## Demo
`make demo F=F2.1` or `python tools/run.py demo F2.1`

## Known limits
- Alinea detection is a heuristic.
- Two-column PDFs are not supported.
- Scanned PDFs need OCR (F1.3, not done).
- Amendments are not applied (F3).

## Owner
SOUKI

## Buddy
ANAS
