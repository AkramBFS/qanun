# Week-3 Measures Pack

Generated on 2026-11-27. Each block below is copied verbatim from the file named above it.

## 1. Corpus per source

Source: `docs/results/corpus_stats.md`

## (a) Legal Texts in Database

| ref_key | kind | number | language | snapshot_not_before | articles | versions |
| --- | --- | --- | --- | --- | ---: | ---: |
| constitution-1996-extract | constitution | - | fr | - | 6 | 6 |
| decret-legislatif-94-03 | decret_legislatif | 94-03 | - | - | 0 | 0 |
| loi-90-11 | loi | 90-11 | fr | 1997-01-11 | 172 | 172 |
| loi-91-29 | loi | 91-29 | - | - | 0 | 0 |
| ordonnance-96-21 | ordonnance | 96-21 | - | - | 0 | 0 |
| ordonnance-97-02 | ordonnance | 97-02 | - | - | 0 | 0 |
| ordonnance-97-03 | ordonnance | 97-03 | - | - | 0 | 0 |

## (b) Corpus per Source

| source | documents | pages | articles |
| --- | ---: | ---: | ---: |
| JORADP | 2 | 63 | 0 |
| Local files | 17 | 670 | 0 |
| WIPO Lex | 1 | 35 | 178 |

## (c) Article Numbering Check (Native Read-Only DB)

Note: `python tools/run.py validate-law` requires a `--json` file (`articles` / `structure.articles`), not a SQLite DB; checks below query the DB read-only.

### `constitution-1996-extract`

- Check 1 (plain articles contiguous min..max): **PASS** (range 54..59, starts at 1: no, extract; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=6 + sub=0 + suffix=0 = 6 vs total=6)
- Article numbers: 54, 55, 56, 57, 58, 59

### `loi-90-11`

- Check 1 (plain articles contiguous min..max): **PASS** (range 1..158, starts at 1: yes, expected=158; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=14; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=158 + sub=6 + suffix=8 = 172 vs total=172)

## 2. Provenance

Source: `docs/results/provenance_check.md`

| local file | official URL | local sha256[:12] | official sha256[:12] | match |
| --- | --- | --- | --- | --- |
| A1990001.pdf | https://www.joradp.dz/FTP/jo-arabe/1990/A1990001.pdf | `fcc957bd48ff` | `fcc957bd48ff` | yes |
| A1990017.pdf | https://www.joradp.dz/FTP/jo-arabe/1990/A1990017.pdf | `9999c31323eb` | `9999c31323eb` | yes |
| A1990057.pdf | https://www.joradp.dz/FTP/jo-arabe/1990/A1990057.pdf | `52a7ad574195` | `52a7ad574195` | yes |
| A1991068.pdf | https://www.joradp.dz/FTP/jo-arabe/1991/A1991068.pdf | `f9d1dc6a42e8` | `f9d1dc6a42e8` | yes |
| A1994020.pdf | https://www.joradp.dz/FTP/jo-arabe/1994/A1994020.pdf | `e23aa4bf4e79` | `e23aa4bf4e79` | yes |
| A1996043.pdf | https://www.joradp.dz/FTP/jo-arabe/1996/A1996043.pdf | `e9d833d0ce72` | `e9d833d0ce72` | yes |
| A1997003.pdf | https://www.joradp.dz/FTP/jo-arabe/1997/A1997003.pdf | `0dd3def7864e` | `0dd3def7864e` | yes |
| A2026077.pdf | https://www.joradp.dz/FTP/jo-arabe/2026/A2026077.pdf | `fb3d27070e42` | `fb3d27070e42` | yes |
| A2026078.pdf | https://www.joradp.dz/FTP/jo-arabe/2026/A2026078.pdf | `c8d34fbc22d4` | `c8d34fbc22d4` | yes |
| AConsti.pdf | https://www.joradp.dz/FTP/jo-arabe/2020/A2020082.pdf | `6b4914ae40e3` | `778ba537b311` | no |
| F1990017.pdf | https://www.joradp.dz/FTP/jo-francais/1990/F1990017.pdf | `b7c60b8cee3d` | `b7c60b8cee3d` | yes |
| F1991020.pdf | https://www.joradp.dz/FTP/jo-francais/1991/F1991020.pdf | `9bf7ef867cc4` | `9bf7ef867cc4` | yes |
| F1994043.pdf | https://www.joradp.dz/FTP/jo-francais/1994/F1994043.pdf | `bc32d46bd6bc` | `bc32d46bd6bc` | yes |
| F1996043.pdf | https://www.joradp.dz/FTP/jo-francais/1996/F1996043.pdf | `4bacbe5021c5` | `4bacbe5021c5` | yes |
| F1997003.pdf | https://www.joradp.dz/FTP/jo-francais/1997/F1997003.pdf | `8fe254d8c46e` | `8fe254d8c46e` | yes |
| F2026078.pdf | https://www.joradp.dz/FTP/jo-francais/2026/F2026078.pdf | `1705187acd85` | `1705187acd85` | yes |
| FConsti.pdf | https://www.joradp.dz/FTP/jo-francais/2020/F2020082.pdf | `5135a33b772e` | `8c4254ec4bbe` | no |

## 3. Collection

Source: `docs/results/collect_first_run.log`

```text
# lines copied verbatim from data/interim/collect_log.jsonl on 2026-11-25
{"attempts": 1, "edition": "fr", "http_status": 200, "message": "downloaded", "number": 68, "sha256": "15c9472c1acfdd3bfbf7c8fc4ad3d9f4c89e4a48cbe5b6d97e9e1cc15a04de92", "size": 2507010, "status": "downloaded", "url": "https://www.joradp.dz/FTP/jo-francais/1991/F1991068.pdf", "year": 1991}
{"attempts": 1, "edition": "fr", "http_status": 200, "message": "downloaded", "number": 20, "sha256": "dd42ae5f66c4c7a4b2ce2ed621cad2f363f3e129d107f343fe3eae8062431eea", "size": 1156146, "status": "downloaded", "url": "https://www.joradp.dz/FTP/jo-francais/1994/F1994020.pdf", "year": 1994}
```

## 4. OCR

Source: `docs/results/ocr_arabic_eval.md`

## Setup

- Tesseract version: 5.4.0.20240606
- Reference pages: 2

| File | Page | Chars | Numeric tokens |
| --- | --- | --- | --- |
| A1990017_p002.txt | 2 | 2744 | 104 |
| A1990017_p005.txt | 5 | 2463 | 25 |
| **Total** | - | 5207 | 129 |

## Ranking (top 5 + baselines)

| Variant | CER | WER | Number recall | Number precision | Digit CER | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| d200_denoise_clahe_x1.5_psm3 | 0.212 | 0.284 | 0.981 | 0.995 | 0.140 | 26.40 |
| d200_deskew_otsu_psm3 | 0.125 | 0.214 | 0.971 | 0.995 | 0.111 | 29.14 |
| d200_autocontrast_psm3 | 0.129 | 0.216 | 0.962 | 0.985 | 0.126 | 27.00 |
| d200_gray_psm3 | 0.129 | 0.216 | 0.962 | 0.985 | 0.126 | 27.35 |
| d200_raw_psm3 | 0.129 | 0.216 | 0.962 | 0.985 | 0.126 | 28.81 |
| d300_raw_psm3 | 0.164 | 0.248 | 0.942 | 0.979 | 0.202 | 29.39 |

## Best variant per page

| Page | Best variant | CER | WER | Number recall | Digit CER |
| --- | --- | --- | --- | --- | --- |
| A1990017_p002.txt | d200_denoise_clahe_x1.5_psm3 | 0.124 | 0.209 | 0.962 | 0.026 |
| A1990017_p005.txt | d200_autocontrast_psm3 | 0.154 | 0.211 | 1.000 | 0.182 |

## Chosen preprocessing

Chosen preprocessing: `d200_denoise_clahe_x1.5_psm3` (rule: highest number recall, then lowest digit CER, then lowest CER, then fastest).

## 5. BM25 audit

Source: `docs/results/bm25_audit.md`

| label | n | Hit@1 | Hit@3 | Hit@5 | mrr | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bm25_before` | 6 | 0.0000 | 0.5000 | 0.6667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_ablation_nostop` | 6 | 0.1667 | 0.6667 | 0.8333 | 0.3750 | 4 | 1 | 3 | 3 | 3 | refuse | - |
| `bm25_ablation_keep_negations` | 6 | 0.0000 | 0.5000 | 0.6667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_prefix5` | 6 | 0.1667 | 0.3333 | 0.6667 | 0.3438 | 4 | 4 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix6` | 6 | 0.1667 | 0.5000 | 0.6667 | 0.3854 | 4 | 2 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix7` | 6 | 0.1667 | 0.5000 | 0.6667 | 0.3854 | 4 | 2 | 16 | 2 | 1 | refuse | - |
| `bm25_after_fix` | 6 | 0.0000 | 0.5000 | 0.6667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |

## 6. Retrieval on the pilot

Source: `docs/results/retrieval_comparison_pilot7.md`

| Method | n | Hit@1 | Hit@3 | Hit@5 | MRR |
| --- | --- | --- | --- | --- | --- |
| bm25 | 6 | 0.000 | 0.500 | 0.667 | 0.304 |
| dense | 6 | 0.667 | 1.000 | 1.000 | 0.806 |
| hybrid | 6 | 0.333 | 0.833 | 0.833 | 0.500 |

## 7. Test set v1

Source: `docs/results/testset_v1_report.md`

# Test Set v1 Report

Source: `data/questions/test_set_v1.csv` (30 questions).

## Language x Level

| Language | direct | combined | practical | dated | out_of_scope | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| fr | 10 | 5 | 3 | 4 | 3 | 25 |
| ar | 5 | 0 | 0 | 0 | 0 | 5 |
| Total | 15 | 5 | 3 | 4 | 3 | 30 |

## Level x Split

| Level | dev | heldout | Total |
| --- | ---: | ---: | ---: |
| direct | 9 | 6 | 15 |
| combined | 3 | 2 | 5 |
| practical | 2 | 1 | 3 |
| dated | 2 | 2 | 4 |
| out_of_scope | 2 | 1 | 3 |
| Total | 18 | 12 | 30 |

## Unresolved References

Questions with unresolved references are omitted from both JSON files:

| external_id | split | language | unresolved refs |
| --- | --- | --- | --- |
| Q026 | dev | ar | constitution-2020-ar#66 |
| Q027 | heldout | ar | constitution-2020-ar#69 |
| Q028 | dev | ar | constitution-2020-ar#70 |
| Q029 | heldout | ar | constitution-2020-ar#68 |
| Q030 | dev | ar | constitution-2020-ar#66 |

## Scorable Questions per Split

Criteria: French (`fr`), no `as_of_date`, `should_refuse` is false, all refs resolved.

- `dev`: 11
- `heldout`: 7
- Total scorable: 18

Held-out questions were not evaluated.

## 8. Retrieval on the dev split

Source: `docs/results/retrieval_comparison_dev_v1.md`

| Method | n | Hit@1 | Hit@3 | Hit@5 | MRR |
| --- | --- | --- | --- | --- | --- |
| bm25 | 11 | 0.455 | 0.727 | 0.818 | 0.594 |
| dense | 11 | 0.636 | 1.000 | 1.000 | 0.818 |
| hybrid | 11 | 0.727 | 0.909 | 0.909 | 0.831 |

## 9. Tests

Source: `python tools/run.py test`

```text
======================= 828 passed in 69.73s (0:01:09) ========================
Smoke PASSED: 0 page errors, 0 console errors, 0 raw translation keys.
```

## 10. Limits

- Only 2 hand-typed Arabic pages were measured.
- Pilot n=6 and dev n=11: one question moves a metric by 9 to 17 points.
- Held-out questions were not evaluated.
- Arabic questions are not scorable yet (Arabic text not ingested).
- OCR output must be validated by a human before use.

## 11. Reproduce

```powershell
.\.venv\Scripts\python.exe tools/run.py test
.\.venv\Scripts\python.exe tools/run.py corpus-stats --expected-max loi-90-11=158
.\.venv\Scripts\python.exe tools/run.py ocr-eval --reference data\ocr_reference --raw data\raw --lang ara --write-chosen
.\.venv\Scripts\python.exe tools/run.py bm25-audit --tests data\questions\pilot7.json --variants bm25_after_fix
.\.venv\Scripts\python.exe tools/run.py testset-build --csv data\questions\test_set_v1.csv --out data\questions --report docs\results\testset_v1_report.md
$env:HF_HUB_OFFLINE="1"; .\.venv\Scripts\python.exe tools/run.py retrieval-compare --questions data\questions\test_set_v1.dev.json --k 20 --out docs\results\retrieval_comparison_dev_v1.md
```
