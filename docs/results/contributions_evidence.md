# Contribution Evidence

## `git shortlog -sn origin/dev`

```text
   123	Mohammed Akram Boufas
     8	moundjiboucenna
     5	AnasGT
     3	Souki-houcine-dev12
```

## Summary Table (17 Key Files)

| File | First-commit author | Blame lines per author |
| --- | --- | --- |
| `backend/app/f1_collect/joradp.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 1643 |
| `backend/app/f1_collect/ocr.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 618; Souki-houcine-dev12: 162 |
| `backend/app/f1_collect/ocr_eval.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 515 |
| `backend/app/f1_collect/ocr_metrics.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 209 |
| `backend/app/f1_collect/pdf_text.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 96 |
| `backend/app/f1_collect/issue_splitter.py` | Souki-houcine-dev12 | Souki-houcine-dev12: 307; Mohammed Akram Boufas: 6 |
| `backend/app/f1_collect/jo_index.py` | Souki-houcine-dev12 | Souki-houcine-dev12: 307; Mohammed Akram Boufas: 6 |
| `backend/app/f1_collect/layout.py` | Souki-houcine-dev12 | Souki-houcine-dev12: 276; Mohammed Akram Boufas: 13 |
| `backend/app/f2_structure/article_segmenter.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 724 |
| `backend/app/f2_structure/loader.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 531 |
| `backend/app/f2_structure/metadata.py` | Souki-houcine-dev12 | Souki-houcine-dev12: 181; Mohammed Akram Boufas: 6 |
| `backend/app/f2_structure/tree.py` | Souki-houcine-dev12 | Souki-houcine-dev12: 174; Mohammed Akram Boufas: 12 |
| `backend/app/f2_structure/validation.py` | Souki-houcine-dev12 | Souki-houcine-dev12: 231; Mohammed Akram Boufas: 6 |
| `backend/app/f4_retrieval/bm25.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 222 |
| `backend/app/f4_retrieval/dense.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 842 |
| `backend/app/f4_retrieval/f4_6_eval.py` | moundjiboucenna | moundjiboucenna: 399 |
| `backend/app/f5_reasoning/pipeline.py` | Mohammed Akram Boufas | Mohammed Akram Boufas: 679 |

## Per author

### Mohammed Akram Boufas

- Non-merge commits on `origin/dev`: **103**

Top 12 two-level folders touched (file-touch count):

| Touches | Folder |
| ---: | --- |
| 141 | `backend/app` |
| 102 | `docs` |
| 100 | `backend/tests` |
| 72 | `frontend/src` |
| 26 | `.` |
| 25 | `tools` |
| 18 | `docs/screenshots` |
| 14 | `docs/diagrams` |
| 14 | `tools/tests` |
| 11 | `frontend` |
| 8 | `backend` |
| 8 | `data/manifests` |

### moundjiboucenna

- Non-merge commits on `origin/dev`: **8**

```text
f22eca5 | 2026-11-21 | F4.6: add CLI entry point, docs and decision record
2bbd5ce | 2026-11-21 | F4.6: add report formatting and saving
c63ede0 | 2026-11-21 | F4.6: add evaluation runner core
af4f659 | 2026-11-17 | F7.3: add test set loader, docs and decision record
3a05615 | 2026-11-17 | F7.3: add test question validation
e36927c | 2026-11-12 | F4.6: record D-006 metric definitions and update feature index
c890925 | 2026-11-12 | F4.6: add unit tests for retrieval evaluation metrics
37995f9 | 2026-11-12 | F4.6: add retrieval evaluation metrics
```

### AnasGT

- Non-merge commits on `origin/dev`: **5**

```text
4b2fea7 | 2026-11-17 | F2.1: tick boundary checklist (46 checked, 0 errors)
86c2988 | 2026-11-16 | fix: make feature index ordering OS-independent
c0c187e | 2026-11-16 | chore: mark shebang scripts executable (ruff EXE001)
5a74527 | 2026-11-16 | F4.1: label first BM25 results
e569787 | 2026-11-16 | F7.1: fill baseline error columns
```

### Souki-houcine-dev12

- Non-merge commits on `origin/dev`: **3**

```text
1ba5f83 | 2026-11-20 | chore: remove raw jurideazor-collector root folder post migration
efcb427 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring
f2670c0 | 2026-11-20 | Add complete Arabic and French OCR collector project
```

## Per-File First Commit and Blame Share

### `backend/app/f1_collect/joradp.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/joradp.py
2a8ee33 | Mohammed Akram Boufas | 2026-11-16 | F1.2: JORADP source config, robots and limiter

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/joradp.py (grouped by author)
 1643 Mohammed Akram Boufas
```

### `backend/app/f1_collect/ocr.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/ocr.py
90e2c33 | Mohammed Akram Boufas | 2026-11-16 | F1.3: OCR preprocessing and Tesseract wrapper

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/ocr.py (grouped by author)
  618 Mohammed Akram Boufas
  162 Souki-houcine-dev12
```

### `backend/app/f1_collect/ocr_eval.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/ocr_eval.py
644d010 | Mohammed Akram Boufas | 2026-11-16 | F1.3: OCR evaluation harness

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/ocr_eval.py (grouped by author)
  515 Mohammed Akram Boufas
```

### `backend/app/f1_collect/ocr_metrics.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/ocr_metrics.py
85eb0c8 | Mohammed Akram Boufas | 2026-11-16 | F1.3: OCR metrics

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/ocr_metrics.py (grouped by author)
  209 Mohammed Akram Boufas
```

### `backend/app/f1_collect/pdf_text.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/pdf_text.py
0c76903 | Mohammed Akram Boufas | 2026-11-10 | F1.3: extract PDF text and layer stats

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/pdf_text.py (grouped by author)
   96 Mohammed Akram Boufas
```

### `backend/app/f1_collect/issue_splitter.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/issue_splitter.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/issue_splitter.py (grouped by author)
  307 Souki-houcine-dev12
    6 Mohammed Akram Boufas
```

### `backend/app/f1_collect/jo_index.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/jo_index.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/jo_index.py (grouped by author)
  307 Souki-houcine-dev12
    6 Mohammed Akram Boufas
```

### `backend/app/f1_collect/layout.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f1_collect/layout.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/layout.py (grouped by author)
  276 Souki-houcine-dev12
   13 Mohammed Akram Boufas
```

### `backend/app/f2_structure/article_segmenter.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f2_structure/article_segmenter.py
77b386e | Mohammed Akram Boufas | 2026-11-10 | F2.1: article header detection and sequence selection

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/article_segmenter.py (grouped by author)
  724 Mohammed Akram Boufas
```

### `backend/app/f2_structure/loader.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f2_structure/loader.py
01d812a | Mohammed Akram Boufas | 2026-11-11 | F2.1: loader

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/loader.py (grouped by author)
  531 Mohammed Akram Boufas
```

### `backend/app/f2_structure/metadata.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f2_structure/metadata.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/metadata.py (grouped by author)
  181 Souki-houcine-dev12
    6 Mohammed Akram Boufas
```

### `backend/app/f2_structure/tree.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f2_structure/tree.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/tree.py (grouped by author)
  174 Souki-houcine-dev12
   12 Mohammed Akram Boufas
```

### `backend/app/f2_structure/validation.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f2_structure/validation.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/validation.py (grouped by author)
  231 Souki-houcine-dev12
    6 Mohammed Akram Boufas
```

### `backend/app/f4_retrieval/bm25.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f4_retrieval/bm25.py
5ffbc53 | Mohammed Akram Boufas | 2026-11-14 | F4.3: fusion and retrieval contracts

git blame -w -M -C --line-porcelain -- backend/app/f4_retrieval/bm25.py (grouped by author)
  222 Mohammed Akram Boufas
```

### `backend/app/f4_retrieval/dense.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f4_retrieval/dense.py
5ffbc53 | Mohammed Akram Boufas | 2026-11-14 | F4.3: fusion and retrieval contracts

git blame -w -M -C --line-porcelain -- backend/app/f4_retrieval/dense.py (grouped by author)
  842 Mohammed Akram Boufas
```

### `backend/app/f4_retrieval/f4_6_eval.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f4_retrieval/f4_6_eval.py
c63ede0 | moundjiboucenna | 2026-11-21 | F4.6: add evaluation runner core

git blame -w -M -C --line-porcelain -- backend/app/f4_retrieval/f4_6_eval.py (grouped by author)
  399 moundjiboucenna
```

### `backend/app/f5_reasoning/pipeline.py`

```text
git log --diff-filter=A --format="%h | %aN | %ad | %s" --date=short -- backend/app/f5_reasoning/pipeline.py
f9de5f4 | Mohammed Akram Boufas | 2026-11-14 | F5: reasoning, review and evaluation contracts

git blame -w -M -C --line-porcelain -- backend/app/f5_reasoning/pipeline.py (grouped by author)
  679 Mohammed Akram Boufas
```

## One sentence per member

- **Akram**: TO BE WRITTEN BY THE MEMBER
  - **AI tools**: TO BE WRITTEN BY THE MEMBER
- **Moundji**: TO BE WRITTEN BY THE MEMBER
  - **AI tools**: TO BE WRITTEN BY THE MEMBER
- **Souki/Houcine**: TO BE WRITTEN BY THE MEMBER
  - **AI tools**: TO BE WRITTEN BY THE MEMBER
- **Anas**: TO BE WRITTEN BY THE MEMBER
  - **AI tools**: TO BE WRITTEN BY THE MEMBER

## Attribution cross-check (raw)

```text
git log origin/dev --format="%h | %aN | %ad | %s" --date=short -- docs/results/llm_alone_baseline.md docs/results/bm25_first_look.md docs/results/f2_1_boundary_check.md data/questions/baseline_questions.txt
b9cd13a | Mohammed Akram Boufas | 2026-11-17 | Merge pull request #10 from AkramBFS/chore/baseline-human-columns
cbf12aa | Mohammed Akram Boufas | 2026-11-17 | Merge pull request #11 from AkramBFS/chore/bm25-first-look-labels
4b2fea7 | AnasGT | 2026-11-17 | F2.1: tick boundary checklist (46 checked, 0 errors)
5a74527 | AnasGT | 2026-11-16 | F4.1: label first BM25 results
e569787 | AnasGT | 2026-11-16 | F7.1: fill baseline error columns
d232113 | Mohammed Akram Boufas | 2026-11-15 | X3: demo forwards arguments
39b0dca | Mohammed Akram Boufas | 2026-11-15 | F4.1: search command and demo
57fd37d | Mohammed Akram Boufas | 2026-11-13 | X1: cli ask, baseline and cache sharing
188d36c | Mohammed Akram Boufas | 2026-11-10 | F2.1: unit reports, leftover furniture audit, and integration assertions
29a44c1 | Mohammed Akram Boufas | 2026-11-10 | docs: update F1/F2 readmes, D-004 decision record, and boundary checklist
```

```text
git log origin/chore/f1-text-inventory --format="%h | %aN | %ad | %s" --date=short -- data/labels docs/results
158ad43 | AnasGT | 2026-11-19 | F1.5: add JO 77 and 78 text inventory
b9cd13a | Mohammed Akram Boufas | 2026-11-17 | Merge pull request #10 from AkramBFS/chore/baseline-human-columns
cbf12aa | Mohammed Akram Boufas | 2026-11-17 | Merge pull request #11 from AkramBFS/chore/bm25-first-look-labels
4b2fea7 | AnasGT | 2026-11-17 | F2.1: tick boundary checklist (46 checked, 0 errors)
5a74527 | AnasGT | 2026-11-16 | F4.1: label first BM25 results
e569787 | AnasGT | 2026-11-16 | F7.1: fill baseline error columns
d232113 | Mohammed Akram Boufas | 2026-11-15 | X3: demo forwards arguments
39b0dca | Mohammed Akram Boufas | 2026-11-15 | F4.1: search command and demo
656baf5 | Mohammed Akram Boufas | 2026-11-14 | docs: D-009 contracts
188d36c | Mohammed Akram Boufas | 2026-11-10 | F2.1: unit reports, leftover furniture audit, and integration assertions
29a44c1 | Mohammed Akram Boufas | 2026-11-10 | docs: update F1/F2 readmes, D-004 decision record, and boundary checklist
4893748 | Mohammed Akram Boufas | 2026-11-08 | docs: initialize documentation structure, ADRs, clickthrough, and feature index
```
