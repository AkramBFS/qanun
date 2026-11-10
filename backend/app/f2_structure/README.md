# F2 Structure

## Purpose
Segments raw legal texts into individual articles, constructs the structural hierarchy (titles, chapters, sections), extracts metadata and cross-text relationships, applies ontology tags, and queues uncertain extractions for human review.

## Input
Extracted PDF pages (`PageText`) or normalized document lines (`Line`).

## Output
Structured `SegmentationResult` holding ordered `ArticleDraft` objects with alineas, structural heading paths, boundary page numbers, flags, preamble, closing text, and quality report.

## Key functions
- `# @feature F2.1 ArticleDraft - draft representation of an article extracted from text`
- `# @feature F2.1 normalize_pages - clean text and filter headers/footers`
- `# @feature F2.2 match_heading - parse and validate structural heading lines`
- `# @feature F2.1 match_article_header - parse and validate article header syntax`
- `# @feature F2.1 select_headers - filter and validate sequence of candidate headers`
- `# @feature F2.1 reflow - join wrapped lines and detect paragraph breaks`
- `# @feature F2.1 segment_lines - segment normalized lines into structured articles`
- `# @feature F2.1 segment_pdf - end-to-end PDF document segmentation`
- `# @feature F2.1 build_report - compute comprehensive segmentation statistics`
- `# @feature F2.1 check_invariants - verify structural invariants on segmentation result`
- `# @feature F2.1 select_checklist - select representative articles for human review`
- `# @feature F2.1 write_outputs - serialize JSON report and Markdown checklist`

## Tests
- `backend/tests/f2_structure/test_normalize.py`
- `backend/tests/f2_structure/test_headings.py`
- `backend/tests/f2_structure/test_article_header.py`
- `backend/tests/f2_structure/test_select_headers.py`
- `backend/tests/f2_structure/test_segment_lines.py`
- `backend/tests/f2_structure/test_report.py`
- `backend/tests/f2_structure/test_real_document.py`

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
