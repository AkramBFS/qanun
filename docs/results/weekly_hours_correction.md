# Stage 1 — Weekly Hours Correction (`ordonnance-97-03` & `loi-90-11` Arts. 22–26)

Generated after completing Stage 1 on branch `feature/f3-2-ord-97-03-weekly-hours` (DB pre-Stage-1 backup: `data/db/jurideazor.pre-stage1-20261204.sqlite.bak`, SHA-256 `7BD6B28F38D2EB54B077B875E772B304D69EE733EAB8BEE8B516CD16A47A0DEC`).

## 1. Confirmed Sources and Timeline Effects

1. **`ordonnance-97-03` (`legal_text.id=7`):**
   - Source: `data/raw/F1997003.pdf` (JORADP n° 3 of `1997-01-12`, `source_document.id=18`, SHA-256 `8fe254d8c46e81a57a1d3e7f07668019b1280a95edb1b802e4c619450dca0501`), PDF pages `6–7` (printed JO pages `6–7`), visually verified and confirmed by Akram (`2026-12-04`).
   - Metadata: `date_signed = 1997-01-11`, `effective_date = 1997-03-12` (publication `1997-01-12` + 2 months per Art. 9), `valid_from = 1997-03-12`, `valid_to = NULL`, 10 articles (`1`–`10`, `article_version.id` `179`–`188`, `ordonnance-97-03#2` = `180`, `#6` = `184`, `#7` = `185`).
2. **`loi-90-11` Arts. 22–26 (`article_version.id` `29`–`33`, Option A1):**
   - Source: `data/raw/F1990017.pdf` (JORADP n° 17 of `1990-04-25`, SHA-256 `b7c60b8cee3d5a6ca2ef1e3df2e0263d9da823196220ed8597da4e6132d101d1`), PDF page `4` (printed JO page `490`).
   - Timeline: dated `version_kind='original'`, `valid_from='1990-04-25'`, then closed by `VersionManager.apply_relation` at `valid_to='1997-03-11'`, `abrogated_on='1997-03-12'`, `abrogated_by_text_id=7`.
3. **Relations (`text_relation`):**
   - Five validated article-level `abrogates` rows (`ordonnance-97-03` → `loi-90-11#22..#26`, `effective_date='1997-03-12'`, verbatim Art. 8 evidence snippet, `validated_by='Akram'`).
   - Existing text-level stub (`text_relation.id=5`, `ordonnance-97-03 modifies loi-90-11`) marked `status='rejected'`, `validated_by='Akram'`.
4. **Search Index & Incremental Embeddings (`BAAI/bge-m3`, dim `1024`):**
   - FTS5 rebuilt (`188` rows); `--only-missing` embedded `14/14` newly added or text-corrected versions without re-embedding the `174` untouched versions (`188/188` stored in SQLite and exported to `data/embeddings/bge-m3.npz`).
5. **Constitutional Snapshot Date Alignment:**
   - `constitution-1996-extract` (`legal_text.id=1`) had `"snapshot_not_before": "1996-12-07"` in `data/manifests/loi90-11.manifest.json`, while SQLite stored `NULL`. Syncing SQLite `snapshot_not_before = '1996-12-07'` ensures `1995-01-01` queries exclude post-1995 constitutional extracts (and prevents Q4 `GraphService.rank_by_norm` from pushing `loi-90-11#22` out of the 5-article generation context).

## 2. Before / After Real-Model Pipeline Demonstration

Real model (`openai/gpt-oss-120b` via Groq, `LLM_MODE=real`, `HF_HUB_OFFLINE=1`). Pre-Stage-1 total non-cached real backend calls: `72`; post-demo total: `80` (**`8` real backend calls used in Stage 1**; `71` since `2026-11-27`).

| Case | Question | `as_of_date` | Pre-Stage-1 | Post-Stage-1 | Cited / Verified |
| --- | --- | --- | --- | --- | --- |
| Undated current | `Quelle est la durée légale hebdomadaire du travail en Algérie ?` | `null` | Stored only abrogated 1990 `44 h` in `loi-90-11#22` | `answered` — **40 heures**, min. 5 jours ouvrables | `ordonnance-97-03#2` (`vid=180`, `valid_from=1997-03-12`), verified=True (attempt 1) |
| Dated pre-change | `En 1995, quelle était la durée légale hebdomadaire du travail en Algérie ?` | `1995-01-01` | Refused (`before_snapshot` — un-dated consolidated snapshot) | `answered` — **44 heures** | `loi-90-11#22` (`vid=29`, `1990-04-25`..`1997-03-11`), verified=True (attempt 1) |
| Dated pre-change (no 1995 source) | `En 1995, quelle était la durée du congé annuel payé en Algérie ?` | `1995-01-01` | Refused (`no_result` — un-dated consolidated snapshot) | `refused` (`no_result`) — does not present 1997 wording as 1995 law | `[]` |

Note on LLM-alone baseline (`docs/results/llm_alone_baseline.md` row #7): the baseline model's `40 heures par semaine` figure actually matches current `ordonnance-97-03#2` (the earlier human note checked against the abrogated 1990 `44 heures` wording); row #7 was updated while preserving all real model errors (omitted `ordonnance-97-03`, wrong art. 84/85/86, wrong `décret` kind, wrong overtime/night-work/rest-day figures).

## 3. Time Machine & Cross-Article Comparison (`GET /api/article`, `GET /api/diff`)

Verified against `data/db/jurideazor.sqlite`:

- `GET /api/article/loi-90-11/22?as_of=2026-12-04` → `status="abrogated"`, `abrogated_on="1997-03-12"`, `abrogated_by="ordonnance-97-03"`.
- `GET /api/article/loi-90-11/22?as_of=1995-01-01` → `status="in_force"`, `reliable=true`, `version_id=29`, `valid_from="1990-04-25"`, `valid_to="1997-03-11"` (`quarante quatre (44) heures`).
- `GET /api/article/ordonnance-97-03/2?as_of=2026-12-04` → `status="in_force"`, `reliable=true`, `version_id=180`, `valid_from="1997-03-12"`, `valid_to=null` (`quarante (40) heures`).
- `GET /api/article/ordonnance-97-03/2?as_of=1997-03-11` → `status="not_yet_existing"`.
- `GET /api/article/loi-90-11/41?as_of=1995-01-01` → `status="before_snapshot"`, `reliable=false`.
- `GET /api/diff?from_version_id=29&to_version_id=180` (Option B1 cross-article diff) → `200 OK`, `inserted_words=3`, `deleted_words=5` (`quarante quatre (44)` → `quarante (40)`).

## 4. DEV Retrieval Comparison Before vs After (No Held-Out Touched)

Approved DEV updates applied only to DEV files/rows (`Q015`: `loi-90-11#26` → `ordonnance-97-03#7` [`vid=185`]; `Q028`: `loi-90-11#25` → `ordonnance-97-03#6` [`vid=184`]):

| Method | Pre-Stage-1 (`n=11` FR) Hit@1 / Hit@3 / Hit@5 / MRR | Post-Stage-1 (`n=11` FR) Hit@1 / Hit@3 / Hit@5 / MRR | Delta |
| --- | --- | --- | --- |
| `bm25` | `0.455 / 0.727 / 0.818 / 0.594` | `0.455 / 0.727 / 0.818 / 0.594` | `0.000` across all |
| `dense` | `0.636 / 1.000 / 1.000 / 0.818` | `0.636 / 1.000 / 1.000 / 0.818` | `0.000` across all (`Q015` remains rank 2) |
| `hybrid` | `0.727 / 0.909 / 0.909 / 0.831` | `0.727 / 0.909 / 0.909 / 0.830` | Hit@k unchanged; MRR `-0.001` (`Q015` shifted rank `7 → 8` among new Ord. 97-03 candidates) |

On Arabic DEV `Q028` (skipped by `compare.py` while Arabic corpus ingestion is pending), standalone `dense` and `hybrid` both retrieve `ordonnance-97-03#6` (`vid=184`) at rank `1`.

## 5. Other Modified / Completed / Inserted Articles in `loi-90-11` (1991–1997) — Inventory Only (Not Loaded)

Derived strictly from `docs/results/amendments_1991_1997.md` and the extracted OCR texts in `data/amending_texts/` (OCR false-positive targets `6`, `3`, `11` in `ordonnance-96-21` are excluded as header/line artifacts):

| Amending Text (JO Source) | Operation | Affected `loi-90-11` Article(s) | Source Needed for Earlier Version (Before Change) | Loaded Now? |
| --- | --- | --- | --- | --- |
| `loi-91-29` (`F1991068.pdf` pp. 7–8, JO n° 68 `1991-12-25`) | modifies | `73` | Original 1990 wording in `data/raw/F1990017.pdf` (JO n° 17 `1990-04-25`) | No |
| `loi-91-29` (`F1991068.pdf` pp. 7–8) | inserts | `73-1`, `73-2`, `73-3`, `73-4`, `73-5`, `73-6` | None (did not exist before `loi-91-29` → `not_yet_existing`) | No |
| `decret-legislatif-94-03` (`F1994020.pdf` p. 5, JO n° 20 `1994-04-13`) | inserts | `87 bis` | None (did not exist before `decret-legislatif-94-03` → `not_yet_existing`) | No |
| `ordonnance-96-21` (`F1996043.pdf` pp. 6–8, JO n° 43 `1996-07-10`) | completes / modifies | `12`, `13`, `31`, `42`, `44`, `54`, `91`, `93`, `97`, `98`, `100`, `102`, `114`, `134` | Original 1990 wordings in `data/raw/F1990017.pdf` (JO n° 17 `1990-04-25`) | No |
| `ordonnance-96-21` (`F1996043.pdf` p. 8, Art. 18) | modifies (terminology addition) | `115`, `116`, `117`, `118`, `119`, `121`, `122`, `123`, `124`, `126`, `127`, `128`, `129`, `130`, `131`, `132`, `133` | Original 1990 wordings in `data/raw/F1990017.pdf` (JO n° 17 `1990-04-25`) | No |
| `ordonnance-96-21` (`F1996043.pdf` p. 7, Art. 9) | modifies / completes | `73-4` | Prior 1991 wording inserted by `loi-91-29` in `data/raw/F1991068.pdf` (JO n° 68 `1991-12-25`, pp. 7–8) | No |
| `ordonnance-96-21` (`F1996043.pdf` pp. 6–8) | inserts | `12 bis`, `93 bis`, `143 bis`, `146 bis` | None (did not exist before `ordonnance-96-21` → `not_yet_existing`) | No |
| `ordonnance-97-02` (`F1997003.pdf` pp. 5–6, JO n° 3 `1997-01-12`) | inserts | `52 bis`, `52 ter`, `52 quater` | None (did not exist before `ordonnance-97-02` → `not_yet_existing`) | No |
