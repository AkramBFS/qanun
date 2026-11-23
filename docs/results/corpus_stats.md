# Corpus Statistics

Generated deterministically by `python tools/run.py corpus-stats` (read-only DB).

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
| WIPO Lex | 1 | 35 | 178 |

## (c) Article Numbering Check (Native Read-Only DB)

Note: `python tools/run.py validate-law` requires a `--json` file (`articles` / `structure.articles`), not a SQLite DB; checks below query the DB read-only.

### `constitution-1996-extract`

- Check 1 (plain 1..max no gap): **FAIL** (max=59; missing=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=6 + sub=0 + suffix=0 = 6 vs total=6)
- Article numbers: 54, 55, 56, 57, 58, 59

### `loi-90-11`

- Check 1 (plain 1..max no gap): **PASS** (max=158, expected=158; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=14; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=158 + sub=6 + suffix=8 = 172 vs total=172)

## (d) `data/raw` PDF Inventory

| file | language | pages | mean_chars_p1_5 | type | bytes | sha256[:12] | ingested |
| --- | --- | ---: | ---: | --- | ---: | --- | --- |
| A1990001.pdf | Arabic | 48 | 0.0 | scan | 1795894 | `fcc957bd48ff` | no |
| A1990017.pdf | Arabic | 16 | 0.0 | scan | 622659 | `9999c31323eb` | no |
| A1990057.pdf | Arabic | 158 | 0.0 | scan | 6749199 | `52a7ad574195` | no |
| A1991068.pdf | Arabic | 57 | 0.0 | scan | 1990493 | `f9d1dc6a42e8` | no |
| A1994020.pdf | Arabic | 24 | 0.0 | scan | 1070528 | `e23aa4bf4e79` | no |
| A1996043.pdf | Arabic | 30 | 0.0 | scan | 1309940 | `e9d833d0ce72` | no |
| A1997003.pdf | Arabic | 24 | 0.0 | scan | 1108853 | `0dd3def7864e` | no |
| A2026077.pdf | Arabic | 34 | 3304.2 | text | 468832 | `fb3d27070e42` | no |
| A2026078.pdf | Arabic | 36 | 3436.0 | text | 498016 | `c8d34fbc22d4` | no |
| AConsti.pdf | Arabic | 44 | 1800.2 | text | 356228 | `6b4914ae40e3` | no |
| F1990017.pdf | French | 15 | 0.0 | scan | 958334 | `b7c60b8cee3d` | no |
| F1991020.pdf | French | 31 | 0.0 | scan | 1918697 | `9bf7ef867cc4` | no |
| F1994043.pdf | French | 32 | 0.0 | scan | 2223188 | `bc32d46bd6bc` | no |
| F1996043.pdf | French | 24 | 0.0 | scan | 1649447 | `4bacbe5021c5` | no |
| F1997003.pdf | French | 19 | 0.0 | scan | 1328057 | `8fe254d8c46e` | no |
| F2026078.pdf | French | 32 | 4222.2 | text | 296785 | `1705187acd85` | no |
| FConsti.pdf | French | 46 | 2494.8 | text | 234925 | `5135a33b772e` | no |
| loi90-11_1990.pdf | French | 35 | 1733.6 | text | 396104 | `c015de4dc224` | yes |

## (e) JO Text Inventory Labels

Source: `git: origin/chore/f1-text-inventory:data/labels/jo_text_inventory.csv`

Header: `fichier,page_debut,type,numero,date,titre,label,raison,mentionne_90_11,page_90_11,remarque`

Total rows: 87 | Non-empty `page_90_11` rows: 4

| label | count |
| --- | ---: |
| non_pertinent | 87 |

| mentionne_90_11 | count |
| --- | ---: |
| non | 83 |
| oui | 4 |
