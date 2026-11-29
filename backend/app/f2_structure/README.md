# F2 Structure

## Purpose
Segments raw legal texts into individual articles, constructs the structural hierarchy (titles, chapters, sections), extracts metadata and cross-text relationships, applies ontology tags, and queues uncertain extractions for human review.

## Input
Extracted PDF pages (`PageText`) or normalized document lines (`Line`).

## Output
Structured `DocumentSegmentation` holding two partition units:
- `front`: Optional preliminary matter (such as constitutional excerpts on page 1).
- `main`: The core law body containing ordered `ArticleDraft` objects (1 to 158, including sub-articles like 73-1 to 73-6 and suffixes like 33 bis) with alineas, structural heading paths, boundary page numbers, flags, preamble, closing text, and quality report.

## Segmentation Architecture
1. **Normalization and Furniture Removal**:
   - Strips exact and fuzzy running headers/footers (Levenshtein/difflib ratio >= 0.9 against frequent keys).
   - Detects and removes running guide words (`BARE_MARKER_RE`, e.g. `Art. 9`, `Art. 20`) across the document when strict headers count >= 20.
   - Automatically repairs split header lines (e.g. `Art. 31` followed by `-Le recours...`).
2. **Two-Text Partitioning**:
   - Locates the starting page of the main law (first strict `Article 1` header, e.g. `Article ler`).
   - Lines prior to this boundary segment independently into the `front` unit (with `start_base=None`); lines from that page onward form the `main` unit (enforcing `start_base=1`).
3. **Sequence Selection & Sub-Articles**:
   - Monotonic state automaton tracks `last_base` and `last_sub`.
   - Recognizes base progression (`next`), lettered suffixes (`suffix_next`), and consolidated sub-articles (`sub_next`, e.g. `73-1` through `73-6`).
   - Disallows illegal jumps (`sub_without_base`, `sub_jump`, `isolated_jump`).
4. **Refined Reflow & Vocabulary Dehyphenation**:
   - Joins hyphen-wrapped lines (`a-` + `b`) without a hyphen unless both halves exist in the document vocabulary and their concatenation does not (preserving compound legal terms like `au-delà` and `délai-congé`, while repairing OCR artifacts like `ap-porter` and `or-ganisme`).

## Key functions
- `# @feature F2.1 ArticleDraft - draft representation of an article extracted from text`
- `# @feature F2.1 DocumentSegmentation - segmentation container for front and main units`
- `# @feature F2.1 normalize_pages - clean text and filter headers/footers`
- `# @feature F2.2 match_heading - parse and validate structural heading lines`
- `# @feature F2.2 StructuralNode / build_document_tree / flatten_tree - hierarchical document tree construction`
- `# @feature F2.3 DocumentMetadata / extract_document_metadata / parse_visas - legal text metadata extraction`
- `# @feature F2.6 ValidationReport / validate_articles / export_validation_reports - numbering continuity and gap reporting`
- `# @feature F2.1 match_article_header - parse and validate article header syntax`
- `# @feature F2.1 select_headers - filter and validate sequence of candidate headers`
- `# @feature F2.1 reflow - join wrapped lines and detect paragraph breaks`
- `# @feature F2.1 segment_lines - segment normalized lines into structured articles`
- `# @feature F2.1 segment_pdf - end-to-end PDF document segmentation`
- `# @feature F2.1 build_report - compute comprehensive segmentation statistics`
- `# @feature F2.1 check_invariants - verify structural invariants on segmentation result`
- `# @feature F2.1 select_checklist - select representative articles for human review`
- `# @feature F2.1 write_outputs - serialize JSON report and Markdown checklist`

## Commands
- `python tools/run.py demo F=F2.1`
- `python tools/run.py validate-law --json PATH [--expected-max NUM]`

## Tests
- `backend/tests/f2_structure/test_normalize.py`
- `backend/tests/f2_structure/test_headings.py`
- `backend/tests/f2_structure/test_article_header.py`
- `backend/tests/f2_structure/test_select_headers.py`
- `backend/tests/f2_structure/test_segment_lines.py`
- `backend/tests/f2_structure/test_report.py`
- `backend/tests/f2_structure/test_real_document.py`

## Demo
`make demo F=F2.1` or `python tools/run.py demo F=F2.1`

## Known limits
- Alinea detection is a heuristic based on punctuation, full width, and enumeration bullets.
- Multi-column legal gazettes without a text layer require OCR preprocessing.
- Amendments timeline application is delegated to Feature F3.

## Owner
SOUKI

## Buddy
ANAS

## F2.4 Relation extractor (owner: Anas)
- **Key functions**: `RelationExtractor.extract_from_preamble` (visas) and `extract_from_text`
  (amendments, through the F3.1 parser, then abrogations of whole texts and citations).
- **Tests**: `backend/tests/f2_structure/test_relation_extractor.py`. **Demo**: `make demo F=F2.4`
- **Rule**: a text that is unknown or not named gives `to_ref_key` None and confidence 0.3 (E07).
- **Known limits**: French only, no LLM fallback yet. The schema needs a target text or article,
  so an unresolved proposal cannot be stored in `text_relation` as it is: TODO(Lead).
