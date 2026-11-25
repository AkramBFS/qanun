# BM25 Indexing Audit (F4.1)

Teacher request: audit BM25 indexing (normalisation, stop words, one row per article) before adding synonyms, and report before/after Hit@5 and MRR on the same pilot questions.

## Setup

- Corpus: SQLite database (`178` `article_version` rows across `loi-90-11` and `constitution-1996-extract`).
- Benchmark: `data/questions/pilot7.json` (6 scorable French questions + Q6 `should_refuse=true`; `k_retrieve=20`); levels in `pilot7.json` are provisional (`combined` if two or more expected articles) and carry no meaning.
- Evaluated code commits: baseline `7d61ed3`, optional `prefix_len` `ee00635`, audit runner `e4dac99`, `"qu"` fix `8cb557c`, depth-20 comparison & caveats.

## Indexing & Query Diagnosis (Read-Only DB Copy)

| Check | Expected | Observed | Status |
| --- | --- | --- | --- |
| One row per article | `fts_article == article_version` | `178 == 178`; `missing = 0` | OK |
| Case and accent folding | `durée`, `duree`, `DUREE` match equally | `unicode61 remove_diacritics 2`; all 3 MATCH `34` rows | OK |
| Apostrophe / elision splitting | Elisions stripped cleanly (`l'`, `d'`, `qu'`) | Single-char `l`/`d` dropped; `'qu'` (`doc=24/178`) leaked in `"qu'est-ce..."` | PROBLEM |
| Stop words filtered | Grammatical terms excluded, negations kept | 77 FR words filtered; `de=168`, `la=132`, `pas=18`, `sans=15`, `non=7` kept | OK (save `qu`) |
| Digits searchable | Numbers remain searchable | `"44"` -> 1 row; `tokenize_query("loi 90-11")` -> `['loi', '90', '11']` | OK |
| Sort direction | Most relevant row first | Raw `bm25()` sorted `ASC` (`-5.8216` first); negated to positive score | OK |
| Column weights | `body` weighted above `headings` | `(1.0, 0.5)`; `headings` non-empty on `172/178` rows | OK |

## Before / Ablation / After Measures (`docs/measures/*.json`)

Hit@k = at least one expected article in the top k (called Recall@k in D-010/D-015).

| label | n | Hit@1 | Hit@3 | Hit@5 | mrr | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bm25_before` | 6 | 0.0000 | 0.5000 | 0.6667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_ablation_nostop` | 6 | 0.1667 | 0.6667 | 0.8333 | 0.3750 | 4 | 1 | 3 | 3 | 3 | refuse | - |
| `bm25_ablation_keep_negations` | 6 | 0.0000 | 0.5000 | 0.6667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_prefix5` | 6 | 0.1667 | 0.3333 | 0.6667 | 0.3438 | 4 | 4 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix6` | 6 | 0.1667 | 0.5000 | 0.6667 | 0.3854 | 4 | 2 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix7` | 6 | 0.1667 | 0.5000 | 0.6667 | 0.3854 | 4 | 2 | 16 | 2 | 1 | refuse | - |
| `bm25_after_fix` | 6 | 0.0000 | 0.5000 | 0.6667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |

`prefix_len` default remains `None`: every tested value (`5, 6, 7`) improved only Q5 (`2->1`) and worsened Q3 (`13->16`), plus Q2 (`2->4`) at `5` (criterion required `>=2` improved and `0` worsened).

## Defect vs Genuine Vocabulary Mismatch

- **Indexing/stop-word defect (`8cb557c`)**: French elision fragment `"qu"` (`doc=24/178`) leaked into FTS5 queries from `"qu'est-ce..."`; adding `"qu"` to `FRENCH_STOPWORDS` fixes it. Because none of Q1–Q7 contain `"qu'"`, pilot metrics are unchanged (`before == after` on `pilot7.json`). Keeping `"pas"`/`"sans"` did not change any rank on the pilot.
- **Genuine vocabulary mismatch (top-5 misses in `bm25_before`)**:
  - **Q3** (`['cas', 'cdd', 'autorisé']`): expected `loi-90-11#12` (rank 13, body overlap `['cas']`), `#12 bis` (rank 15, body overlap `['cas']`), and `#14` (absent from top 20, overlap `[]`) state *"durée déterminée"* rather than `"cdd"` or `"autorisé"`.
  - **Q7** (`['employeur', 'renvoyer', 'jour', 'lendemain']`): expected `loi-90-11#73-5` (`"licenciement"`, `"délai-congé"`, overlap `[]`), `#20` (`"période d'essai"`, overlap `[]`), and `#73` (overlap `['employeur']` only) are all absent from top 20.
  - On the same 6 questions (`docs/results/retrieval_comparison_pilot7.md`, `k=20`), `bm25` reaches `Hit@5=0.667`, `MRR=0.304`, `dense` (`BAAI/bge-m3`) reaches `Hit@5=1.000`, `MRR=0.806`, and `hybrid` reaches `Hit@5=0.833`, `MRR=0.500`.

## Label caveat

1. The pilot labels were assigned by a human after looking at BM25's results (`docs/results/bm25_first_look.md`), so they are biased toward what BM25 returned and strict about the top-1.
2. For Q4 the rank-1 result `#5` is not in the expected set (`#7`, `#77`, `#94`), although `#5` lists the workers' right to health, safety and occupational medicine and `#7` lists the workers' duties.
3. `0/6` Top-1 therefore partly reflects labelling strictness; the final test set must be annotated from the legal text BEFORE looking at any system output, with graded relevance (`2` = answers the question, `1` = related).

## Limits

- Pilot sample size is `6` in-scope questions; a single rank flip (`Q3` in `nostop`) is noise and must not drive parameter tuning.
- No tuning was performed for the reported default numbers; synonyms were intentionally not added yet.
- Only full test-set evaluation (`F7.1` / `F4.6`) will provide reliable retrieval metrics.

## Observation

On the pilot (`k=20`), `hybrid` (equal-weight RRF, `k=60`) ranks below `dense` (`Hit@5` `0.833` vs `1.000`; `MRR` `0.500` vs `0.806`) because BM25's weaker ranking dilutes dense's top results (`Q1`: `dense` rank `1`, `hybrid` rank `3`; `Q7`: `dense` rank `1`, `hybrid` rank `-` / outside top 20). `n=6`, no tuning; to be re-measured on the final test set.

## Reproduce

```powershell
python tools/run.py bm25-audit --tests data\questions\pilot7.json --variants bm25_after_fix
$env:HF_HUB_OFFLINE="1"; python tools/run.py retrieval-compare --questions data\questions\pilot7.json --k 20 --out docs\results\retrieval_comparison_pilot7.md
$env:PYTHONPATH="backend"; .\.venv\Scripts\python.exe -m pytest backend/tests/f4_retrieval/test_bm25.py tools/tests/test_bm25_audit.py
```
