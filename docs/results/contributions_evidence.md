# Contribution Evidence

## `git shortlog -sne origin/dev`

```text
   105	Mohamed Akram Boufas <mohammed_akram.boufas@univ-constantine2.dz>
    18	Mohammed Akram Boufas <mohammed_akram.boufas@univ-constantine2.dz>
     8	moundjiboucenna <mohamedelmoundjiboucenna@gmail.com>
     5	AnasGT <anasalasmar10@gmail.com>
     3	Souki-houcine-dev12 <zinousouki5@gmail.com>
```

## Per-File First Commit and Blame Share

### `backend/app/f1_collect/joradp.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/joradp.py
2a8ee33 | Mohamed Akram Boufas | 2026-11-16 | F1.2: JORADP source config, robots and limiter

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/joradp.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
 1643 author Mohamed Akram Boufas
```

### `backend/app/f1_collect/ocr.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/ocr.py
90e2c33 | Mohamed Akram Boufas | 2026-11-16 | F1.3: OCR preprocessing and Tesseract wrapper

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/ocr.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  618 author Mohamed Akram Boufas
  162 author Souki-houcine-dev12
```

### `backend/app/f1_collect/ocr_eval.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/ocr_eval.py
644d010 | Mohamed Akram Boufas | 2026-11-16 | F1.3: OCR evaluation harness

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/ocr_eval.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  515 author Mohamed Akram Boufas
```

### `backend/app/f1_collect/ocr_metrics.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/ocr_metrics.py
85eb0c8 | Mohamed Akram Boufas | 2026-11-16 | F1.3: OCR metrics

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/ocr_metrics.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  209 author Mohamed Akram Boufas
```

### `backend/app/f1_collect/pdf_text.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/pdf_text.py
0c76903 | Mohamed Akram Boufas | 2026-11-10 | F1.3: extract PDF text and layer stats

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/pdf_text.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
   96 author Mohamed Akram Boufas
```

### `backend/app/f1_collect/issue_splitter.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/issue_splitter.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/issue_splitter.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  307 author Souki-houcine-dev12
    6 author Mohamed Akram Boufas
```

### `backend/app/f1_collect/jo_index.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/jo_index.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/jo_index.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  307 author Souki-houcine-dev12
    6 author Mohamed Akram Boufas
```

### `backend/app/f1_collect/layout.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f1_collect/layout.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f1_collect/layout.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  276 author Souki-houcine-dev12
   13 author Mohamed Akram Boufas
```

### `backend/app/f2_structure/article_segmenter.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f2_structure/article_segmenter.py
77b386e | Mohamed Akram Boufas | 2026-11-10 | F2.1: article header detection and sequence selection

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/article_segmenter.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  724 author Mohamed Akram Boufas
```

### `backend/app/f2_structure/loader.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f2_structure/loader.py
01d812a | Mohamed Akram Boufas | 2026-11-11 | F2.1: loader

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/loader.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  531 author Mohamed Akram Boufas
```

### `backend/app/f2_structure/metadata.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f2_structure/metadata.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/metadata.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  181 author Souki-houcine-dev12
    6 author Mohamed Akram Boufas
```

### `backend/app/f2_structure/tree.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f2_structure/tree.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/tree.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  174 author Souki-houcine-dev12
   12 author Mohamed Akram Boufas
```

### `backend/app/f2_structure/validation.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f2_structure/validation.py
efcb427 | Souki-houcine-dev12 | 2026-11-20 | F1.3: integrate OCR layout detection, issue splitting, and bilingual legal structuring

git blame -w -M -C --line-porcelain -- backend/app/f2_structure/validation.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  231 author Souki-houcine-dev12
    6 author Mohamed Akram Boufas
```

### `backend/app/f4_retrieval/bm25.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f4_retrieval/bm25.py
5ffbc53 | Mohamed Akram Boufas | 2026-11-14 | F4.3: fusion and retrieval contracts

git blame -w -M -C --line-porcelain -- backend/app/f4_retrieval/bm25.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  222 author Mohamed Akram Boufas
```

### `backend/app/f4_retrieval/dense.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f4_retrieval/dense.py
5ffbc53 | Mohamed Akram Boufas | 2026-11-14 | F4.3: fusion and retrieval contracts

git blame -w -M -C --line-porcelain -- backend/app/f4_retrieval/dense.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  842 author Mohamed Akram Boufas
```

### `backend/app/f4_retrieval/f4_6_eval.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f4_retrieval/f4_6_eval.py
c63ede0 | moundjiboucenna | 2026-11-21 | F4.6: add evaluation runner core

git blame -w -M -C --line-porcelain -- backend/app/f4_retrieval/f4_6_eval.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  399 author moundjiboucenna
```

### `backend/app/f5_reasoning/pipeline.py`

```text
git log --diff-filter=A --format="%h | %an | %ad | %s" --date=short -- backend/app/f5_reasoning/pipeline.py
f9de5f4 | Mohamed Akram Boufas | 2026-11-14 | F5: reasoning, review and evaluation contracts

git blame -w -M -C --line-porcelain -- backend/app/f5_reasoning/pipeline.py | Select-String "^author " | Group-Object | Sort-Object Count -Descending | Format-Table Count,Name
Count Name
----- ----
  679 author Mohamed Akram Boufas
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
