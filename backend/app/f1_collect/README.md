# F1 Collect

## Purpose
Collects official legal texts from the Journal officiel (JORADP) politely and idempotently, registers downloaded and local PDFs in `source_document`, extracts PDF text layers, measures Arabic/French OCR quality (with dedicated metrics for legal numbers) against hand-typed references, selects preprocessing empirically, and runs Tesseract OCR over scanned PDF pages.

## Input
- Issue specifications (`1990:17,1994:20-22`) and source registry configuration (`data/manifests/joradp.sources.json`, or `data/manifests/joradp.sources.example.json` for offline dry-runs).
- Local PDFs under `data/raw/` and optional metadata manifest (`data/manifests/local_files.json`).
- Hand-typed ground-truth reference pages under `data/ocr_reference/<stem>_p<NNN>.txt` for OCR evaluation.

## Output
- Downloaded PDF files in `data/raw/` (`A<YYYY><NNN>.pdf` / `F<YYYY><NNN>.pdf`), JSONL download logs in `data/interim/collect_log.jsonl`, and `source` / `source_document` database rows with `extraction_method` (`text_layer` vs `ocr`).
- Extracted ordered page texts (`list[PageText]`), text-layer statistics, OCR page text dumps in `data/interim/ocr/`, OCR evaluation reports in `docs/results/ocr_arabic_eval.md`, and optional chosen variant manifest `data/manifests/ocr.chosen.json`.

## Key functions
- `# @feature F1.1 GazetteArchiveEntry / JoArchive - catalog of gazette editions (1962-2026)`
- `# @feature F1.1 JoRefIndex / load_ref_index / lookup_amendments - legal reference citation cross-index`
- `# @feature F1.1 IssueRef - canonical identifier for one JORADP issue edition`
- `# @feature F1.1 issue_filename - formats canonical JORADP PDF file name`
- `# @feature F1.1 parse_issue_filename - parses canonical JORADP file name into IssueRef`
- `# @feature F1.1 parse_issue_spec - parses CLI issue spec into ordered IssueRef list`
- `# @feature F1.1 SourceConfig - JSON configuration for a JORADP download source`
- `# @feature F1.1 load_source_config - loads and validates a JORADP source JSON file`
- `# @feature F1.1 build_url - builds download URL for an IssueRef from SourceConfig`
- `# @feature F1.1 config_problems - validates whether a SourceConfig is ready to download`
- `# @feature F1.1 register_pdf - records a local PDF in source_document idempotently`
- `# @feature F1.1 register_local_files - registers local PDFs in raw_dir into SQLite`
- `# @feature F1.1 main - CLI entrypoint for JORADP collection and local registration`
- `# @feature F1.2 MinIntervalLimiter - thread-safe minimum-interval rate limiter`
- `# @feature F1.2 HttpClient / RequestsClient - HTTP GET abstraction with lazy requests import`
- `# @feature F1.2 RobotsChecker - per-origin cached robots.txt checker`
- `# @feature F1.2 download_issue - downloads one JORADP PDF with robots, limiter, and retries`
- `# @feature F1.2 probe_pdf - inspects PDF pages to choose text_layer or ocr`
- `# @feature F1.2 collect - orchestrates JORADP download, DB registration, and logging`
- `# @feature F1.3 PageLayout / detect_layout / split_regions - two-column layout detection and region extraction`
- `# @feature F1.3 fix_law_numbers - corrects OCR-induced misreads in legal text numbers`
- `# @feature F1.3 merge_ocr_lines - merges line sequences across multiple OCR variants`
- `# @feature F1.3 ocr_page_multi_column - extracts page text respecting multi-column layout`
- `# @feature F1.3 build_compare_html - builds side-by-side interactive OCR review document`
- `# @feature F1.3 PageText - text content of a single extracted PDF page`
- `# @feature F1.3 extract_pages - extract text from all pages of a PDF document`
- `# @feature F1.3 text_layer_stats - compute statistical metrics on extracted pages`
- `# @feature F1.3 normalize_for_eval - normalizes Arabic/Latin OCR text for evaluation`
- `# @feature F1.3 levenshtein - exact unit-cost edit distance via two-row DP`
- `# @feature F1.3 numeric_tokens - extracts normalized numeric tokens from text`
- `# @feature F1.3 score_pair - computes OcrScores for one reference/hypothesis pair`
- `# @feature F1.3 mean_scores - averages OCR rates across multiple OcrScores items`
- `# @feature F1.3 OcrVariant / default_variants - DPI, Pillow preprocessor, and PSM grid`
- `# @feature F1.3 render_page / otsu_threshold / estimate_skew / apply_preprocess`
- `# @feature F1.3 run_tesseract / ocr_page / load_chosen_variant / extract_pages_ocr`
- `# @feature F1.3 load_reference_pages / evaluate_variants / choose_variant / render_report`
- `# @feature F1.4 LegalEnactment / split_gazette - segments issue into discrete legal enactments`
- `# @feature F1.4 parse_enactment_dates - extracts Hijri and Gregorian dates from enactment titles`

## Commands
- `python tools/run.py collect --issues SPEC [--editions ar,fr] [--config PATH] [--dry-run]`
- `python tools/run.py register-local [--raw DIR] [--extra PATH] [--db PATH]`
- `python tools/run.py ocr-eval [--reference DIR] [--raw DIR] [--write-chosen]`
- `python tools/run.py ocr-pdf --pdf PATH [--pages 1-3,7] [--lang ara] [--variant NAME] [--multi-column] [--out DIR]`
- `python tools/run.py jo-index [--ref 90-11] [--issue YYYY:NUM] [--coverage]`
- `python tools/run.py split-issue --input-dir DIR [--out-dir DIR] [--lang fra|ara]`

## Tests
- `backend/tests/f1_collect/test_pdf_text.py`
- `backend/tests/f1_collect/test_joradp.py`
- `backend/tests/f1_collect/test_ocr_metrics.py`
- `backend/tests/f1_collect/test_ocr.py`
- `backend/tests/f1_collect/test_ocr_eval.py`

## Demo
`make demo F=F1.2` or `python tools/run.py demo F1.2`

## Known limits
- No relevance filter yet (`F1.5`).
- OCR quality is unmeasured until hand-typed reference pages exist in `data/ocr_reference/`.
- Tesseract must be installed separately with `ara` and `fra` language data (with `TESSERACT_CMD` set in `.env` when not on `PATH`).
- Real JORADP collection stays refused until `data/manifests/joradp.sources.json` has verified URLs, reviewed terms, and `automatic_download_ok: true`.

## Owner
Souki (collector and OCR)

## Buddy
Anas
