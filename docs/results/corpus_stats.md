# Corpus Statistics

Generated deterministically by `python tools/run.py corpus-stats` (read-only DB).

## (a) Legal Texts in Database

| ref_key | kind | number | language | snapshot_not_before | articles | versions |
| --- | --- | --- | --- | --- | ---: | ---: |
| constitution-1996-extract | constitution | - | fr | 1996-12-07 | 6 | 6 |
| decret-legislatif-94-03 | decret_legislatif | 94-03 | fr | - | 2 | 2 |
| loi-90-11 | loi | 90-11 | fr | 1997-01-11 | 172 | 176 |
| loi-90-11-ar | loi | 90-11 | ar | - | 14 | 14 |
| loi-91-29 | loi | 91-29 | fr | - | 4 | 4 |
| ordonnance-96-21 | ordonnance | 96-21 | fr | - | 17 | 17 |
| ordonnance-97-02 | ordonnance | 97-02 | fr | - | 5 | 5 |
| ordonnance-97-03 | ordonnance | 97-03 | fr | - | 10 | 10 |

## (b) Corpus per Source

| source | documents | pages | articles |
| --- | ---: | ---: | ---: |
| JORADP | 2 | 63 | 6 |
| Local files | 17 | 670 | 46 |
| WIPO Lex | 1 | 35 | 178 |

## (c) Article Numbering Check (Native Read-Only DB)

Note: `python tools/run.py validate-law` requires a `--json` file (`articles` / `structure.articles`), not a SQLite DB; checks below query the DB read-only.

### `constitution-1996-extract`

- Check 1 (plain articles contiguous min..max): **PASS** (range 54..59, starts at 1: no, extract; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=6 + sub=0 + suffix=0 = 6 vs total=6)
- Article numbers: 54, 55, 56, 57, 58, 59

### `decret-legislatif-94-03`

- Check 1 (plain articles contiguous min..max): **PASS** (range 1..2, starts at 1: yes; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=2 + sub=0 + suffix=0 = 2 vs total=2)

### `loi-90-11`

- Check 1 (plain articles contiguous min..max): **PASS** (range 1..158, starts at 1: yes; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=14; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=158 + sub=6 + suffix=8 = 172 vs total=172)

### `loi-90-11-ar`

- Check 1 (plain articles contiguous min..max): **PASS** (range 20..33, starts at 1: no, extract; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=14 + sub=0 + suffix=0 = 14 vs total=14)

### `loi-91-29`

- Check 1 (plain articles contiguous min..max): **PASS** (range 1..4, starts at 1: yes; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=4 + sub=0 + suffix=0 = 4 vs total=4)

### `ordonnance-96-21`

- Check 1 (plain articles contiguous min..max): **FAIL** (range 1..22, starts at 1: yes; missing=[3, 4, 13, 16, 19])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=17 + sub=0 + suffix=0 = 17 vs total=17)

### `ordonnance-97-02`

- Check 1 (plain articles contiguous min..max): **PASS** (range 1..5, starts at 1: yes; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=5 + sub=0 + suffix=0 = 5 vs total=5)

### `ordonnance-97-03`

- Check 1 (plain articles contiguous min..max): **PASS** (range 1..10, starts at 1: yes; missing=[])
- Check 2 (sub/suffix bases exist as plain): **PASS** (sub+suffix=0; orphans=[])
- Check 3 (order_idx 1..N & monotonic base): **PASS** (order_1_to_N=True; monotonic_base=True)
- Check 4 (count identity): **PASS** (plain=10 + sub=0 + suffix=0 = 10 vs total=10)

## (d) `data/raw` PDF Inventory

| file | language | pages | mean_chars_p1_5 | type | bytes | sha256[:12] | ingested |
| --- | --- | ---: | ---: | --- | ---: | --- | --- |
| A1990001.pdf | Arabic | 48 | 0.0 | scan | 1795894 | `fcc957bd48ff` | yes |
| A1990017.pdf | Arabic | 16 | 0.0 | scan | 622659 | `9999c31323eb` | yes |
| A1990057.pdf | Arabic | 158 | 0.0 | scan | 6749199 | `52a7ad574195` | yes |
| A1991068.pdf | Arabic | 57 | 0.0 | scan | 1990493 | `f9d1dc6a42e8` | yes |
| A1994020.pdf | Arabic | 24 | 0.0 | scan | 1070528 | `e23aa4bf4e79` | yes |
| A1996043.pdf | Arabic | 30 | 0.0 | scan | 1309940 | `e9d833d0ce72` | yes |
| A1997003.pdf | Arabic | 24 | 0.0 | scan | 1108853 | `0dd3def7864e` | yes |
| A2026077.pdf | Arabic | 34 | 3304.2 | text | 468832 | `fb3d27070e42` | yes |
| A2026078.pdf | Arabic | 36 | 3436.0 | text | 498016 | `c8d34fbc22d4` | yes |
| AConsti.pdf | Arabic | 44 | 1800.2 | text | 356228 | `6b4914ae40e3` | yes |
| F1990017.pdf | French | 15 | 0.0 | scan | 958334 | `b7c60b8cee3d` | yes |
| F1991020.pdf | French | 31 | 0.0 | scan | 1918697 | `9bf7ef867cc4` | yes |
| F1991068.pdf | French | 45 | 0.0 | scan | 2507010 | `15c9472c1acf` | yes |
| F1994020.pdf | French | 18 | 0.0 | scan | 1156146 | `dd42ae5f66c4` | yes |
| F1994043.pdf | French | 32 | 0.0 | scan | 2223188 | `bc32d46bd6bc` | yes |
| F1996043.pdf | French | 24 | 0.0 | scan | 1649447 | `4bacbe5021c5` | yes |
| F1997003.pdf | French | 19 | 0.0 | scan | 1328057 | `8fe254d8c46e` | yes |
| F2026078.pdf | French | 32 | 4222.2 | text | 296785 | `1705187acd85` | yes |
| FConsti.pdf | French | 46 | 2494.8 | text | 234925 | `5135a33b772e` | yes |
| loi90-11_1990.pdf | French | 35 | 1733.6 | text | 396104 | `c015de4dc224` | yes |

## (e) JO Text Inventory Labels

Source: `disk: data/labels/jo_text_inventory.csv`

Header: `fichier,page_debut,type,numero,date,titre,label,raison,mentionne_90_11,page_90_11,remarque`

Total rows: 87 | Non-empty `page_90_11` rows: 4

| label | count |
| --- | ---: |
| non_pertinent | 87 |

| mentionne_90_11 | count |
| --- | ---: |
| non | 83 |
| oui | 4 |
