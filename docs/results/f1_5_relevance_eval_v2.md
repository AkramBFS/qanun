# F1.5 Relevance Filter Evaluation v2 (Frozen Out-of-Sample & Leakage Audit)

## 1. Frozen Code & Config Snapshot

Frozen before building `data/labels/relevance_eval_set_v2.csv` and scored once without modifying product code, thresholds (`high_threshold = 0.70`, `low_threshold = 0.25`), keyword lists, or `prompts/relevance_classify.v1.txt`:

- Branch base: `docs/week5-evidence` (`9944ab6fcb7428e080b081b7bbc6bbd98bfcb8ff`, branched from `origin/dev` `ff4f3de72e2822f7aab2644f29d20eb6cf6ba43f`).
- `backend/app/f1_collect/relevance.py`: commit `8e654c4866d42ed42bce7ec95dcb4ab9e5ced174` (`sha256[:16] = 1037a36987390a94`).
- `prompts/relevance_classify.v1.txt`: commit `8e654c4866d42ed42bce7ec95dcb4ab9e5ced174` (`sha256[:16] = 14852ae56a074f4f`).
- `backend/app/common/config.py`: commit `894ab4af5633ba59462d537144a527dd48763de1` (`sha256[:16] = 48ba4cace5e8ced9`).
- `backend/app/f1_collect/f1_5_splitter.py`: commit `8e654c4866d42ed42bce7ec95dcb4ab9e5ced174` (`sha256[:16] = a95cab98040c906d`).
- `backend/app/f1_collect/collection_pipeline.py`: commit `c63eda8abcc9fb6a47f852c62993ee13c928979c` (`sha256[:16] = d69ddb33bde604a3`).
- Runtime LLM settings (`LLM_MODE=real`, `LLM_MODEL=openai/gpt-oss-120b` via Groq, temperature `0.0`).

## 2. Leakage Audit of the Previous 102-Row Evaluation Set

**Result (plainly stated): Severe data leakage and rule overfitting invalidated the previous `P = R = F1 = 1.0000` result.**

Git timeline (`git log`):
1. `158ad43` (2026-11-19): `data/labels/jo_text_inventory.csv` (87 negative rows from `A2026077.pdf`, `A2026078.pdf`, `F2026078.pdf`) and `docs/results/jo_inventory_notes.md` were committed.
2. `3b6acaa` (2026-12-10 09:24): `prompts/relevance_classify.v1.txt` was committed.
3. `94d0121` (2026-12-10 22:59): `backend/app/f1_collect/relevance.py`, `data/labels/relevance_eval_set.csv` (those exact 87 negatives + 15 positives from `A1990017_p002.txt` and `loi90-11.manifest.json`), and `docs/results/f1_5_relevance_eval.md` were committed together.

Observed overlaps between the 102 rows (plus `jo_text_inventory.csv` / `jo_inventory_notes.md`) and the frozen F1.5 rules:
- **`_EXCLUSION_SIGNALS` (`30 / 33` signals matched in the 102 rows / inventory / notes)**:
  - Hyper-specific decree numbers lifted from `jo_text_inventory.csv` rows 32–33 (`raison` column) & `jo_inventory_notes.md`: `'07-308'` (`0.45`), `'08-05'` (`0.45`).
  - Specific enactment-title fragments from the 4 EPIC decrees (`JO-043`, `JO-044`, `JO-067`, `JO-068`) that cite Loi 90-11 in visas: `'انشاء الوكالة'` (`0.38`), `'انشاء الاركسترا'` (`0.38`, literally from JO-044's Philharmonic Orchestra), `'تنظيمها وسيرها'` (`0.35`), `"portant creation de l'"` (`0.38`), `'organisation et son fonctionnement'` (`0.35`). Their weights sum to `0.73`, lowering the capped `0.95` positive score (`90-11` + `relations de travail`) to **`0.22`**, just below `low_threshold = 0.25`.
  - Contract-agents rule from `JO-031`: `'الاعوان العاملين'` (`0.42`) subtracts from `'مناصب الشغل'` (`0.30`) + `'مدة العقد'` (`0.30`) = `0.60`, yielding **`0.18`** < `0.25`.
  - Civil-service & administrative categories from the remaining JO 77/78 rows: `'nomination'`, `'mettant fin aux fonctions'`, `'delegation de signature'`, `'transfert de credits'`, `'marches publics'`, `'mesures de grace'`, `'ratification'`, `'commissions administratives paritaires'`, `'commission de recours'`, `'corps des fonctionnaires'`, `'fonction publique'`, `'agents contractuels'`, `'ouvriers professionnels'`, and their exact Arabic counterparts (`'تعيين'`, `'انهاء مهام'`, `'تفويض الامضاء'`, `'تحويل اعتماد'`, `'الصفقات العمومية'`, `'اجراءات عفو'`, `'اللجان الادارية المتساوية الاعضاء'`, `'لجنة الطعن'`, `'اسلاك موظفي'`).
- **`_STRONG_POSITIVE` (`15 / 31` matched) & `_WEAK_POSITIVE` (`7 / 12` matched)**:
  - Rare one-off titles from `POS-001`..`POS-015` appear verbatim (`'الشروط العامة للعمل'` from POS-009, `'القانون الاساسي العام للعامل'` from POS-010, `'delai-conge'` from POS-013, `'duree legale de travail'` from POS-015, `'العطل السنوية'` from POS-007), pushing all 15 positives to `[0.72, 0.95] >= 0.70` (`high_threshold`).
- **`prompts/relevance_classify.v1.txt`**:
  - All 4 negative rules mirror the JO 77/78 inventory categories (`nominations / end of functions / delegations / commissions`, `budget transfers / banking / tax / land / pardons / treaties`, `fonction publique / fonctionnaires / agents contractuels`, and `creating an agency, center, or EPIC that merely cite Loi 90-11 in their preamble visas`).
- **Effect**: Every single one of the 102 rows landed outside `[0.25, 0.70)` (`15` in `high`, `87` in `low`, **`0` borderline**, **`0` LLM calls**).

## 3. Fresh Evaluation Set (`data/labels/relevance_eval_set_v2.csv`)

- **Size & balance**: **48 texts** (`24 pertinent`, `24 non_pertinent`; **30 French**, **18 Arabic**).
- **Sources & non-overlap**:
  - `3` non-overlapping rows from `data/interim/f1_5_candidates.csv` (`A1990001.pdf` OCR via `f1_5_splitter.py`; `A2026077.pdf`, `A2026078.pdf`, `F2026078.pdf` excluded for leakage).
  - `45` excerpts from unseen JORADP issues and pages (`F1991068`, `A1991068`, `F1991020`, `F1994020`, `A1994020`, `F1997003`, `A1997003` via Tesseract OCR; `F2018035`, `A2018035`, `F2021039`, `A2021039`, `F2021041`, `F2022049`, `A2022049`, `F2022054`, `F2023029`, `A2023029`, `F2023042`, `A2023042`, `F2023068`, `F2024011`, `A2026050`, `F2026053`, `F2026056` via PDF text layer).
  - `0` title or source overlap with the old 102-row set.
- **Hard cases included**:
  - *Hard positives*: amending/completing laws (`91-27`, `91-28`, `91-30`, `22-16`, `91-519`), abrogating/replacing laws (`23-02`, `23-08`, `94-77`), short enactments (`91-28`, `22-16`, `A2026050` placement accreditation), OCR noise (`1991`/`1994`/`1997` scanned JOs), and texts not citing `90-11` (`21-203`, `21-216`, `A2026050`).
  - *Hard near-topic negatives*: social security & retirement citing `90-11` and/or `SNMG` (`94-04` FR/AR, `94-05`, `26-257`, `26-258`), civil-service/military statutes using `"travailleurs"`, `"salaires"`, or `"97-03"` (`94-78`, `97-32`, `21-214`, `24-79`, `A2026050` youth-establishment hours, `Ord 21-06`), commercial/liberal professions (`18-08` FR/AR citing `90-11` art. 38, `91-08`, `97-33`), tax/public finance (`89-24`, `89-25`, `89-26`, `23-07` FR/AR, `91-523`), public procurement mentioning `"salaires"` (`91-434`), EPIC creation (`26-268`), and student scholarships mentioning `SNMG` (`23-380`).
- **Labelling & review status**:
  - `label_source = ai_proposed` for all 48 rows (proposed and quoted by the AI agent).
  - `human_verified`: **44 / 48 human-verified (`yes`)**; 4 rows left unverified/unsure (`V2-009`, `V2-010`, `V2-023`, `V2-024`). Filter code, thresholds, keywords, and prompt remain **frozen** (no tuning on the 10 errors).

## 4. Old-vs-New Comparison (Scored Once)

| Metric | Old 102-row set (leaked) | New 48-row v2 set (**honest**) |
| --- | ---: | ---: |
| Total texts | 102 | 48 |
| True Positives (TP) | 15 | 20 |
| False Positives (FP) | 0 | 6 |
| False Negatives (FN) | 0 | 4 |
| True Negatives (TN) | 87 | 18 |
| Precision | 1.0000 | 0.7692 |
| Precision Wilson 95% CI | [0.7961, 1.0000] | [0.5795, 0.8897] |
| Recall | 1.0000 | 0.8333 |
| Recall Wilson 95% CI | [0.7961, 0.9332] | [0.6415, 0.9332] |
| F1 | 1.0000 | 0.8000 |
| Accuracy | 1.0000 | 0.7917 |
| Bands (`high / borderline / low`) | `15 / 0 / 87` | `22 / 5 / 21` |
| Borderline LLM calls (real) | 0 | 5 (5949 in / 437 out tokens, 0 errors) |

**Which number is the honest one?**
The **new 48-row v2 result** (`Precision = 0.7692` [CI95: `0.5795`–`0.8897`], `Recall = 0.8333` [CI95: `0.6415`–`0.9332`], `F1 = 0.8000`) is the honest measurement of the frozen filter, with **44/48 labels human-verified** (`V2-009`, `V2-010`, `V2-023`, `V2-024` left unverified/unsure). The old `1.0000` score on 102 rows is an artifact of keyword/prompt leakage and cannot be reported as generalization evidence.

## 5. Every Misclassified Row on v2 (`6 FP + 4 FN = 10` errors)

All 5 borderline items routed to `LLMGateway` (`V2-009`, `V2-010`, `V2-019`, `V2-024`, `V2-034`) were classified **5/5 correctly**. All 10 errors occurred in the deterministic `keyword_high` (`>= 0.70`) and `keyword_low` (`< 0.25`) bands without invoking the LLM:

| ID | Error | Expected | Score | Band / Path | Matched Signals | Filter Reason / Output |
| --- | --- | --- | ---: | --- | --- | --- |
| V2-004 | **FN** | pertinent | 0.0000 | `low` / `keyword_low` | pos: —; neg: — | Low keyword score (0.00); no sufficient labour-law signal |
| V2-013 | **FN** | pertinent | 0.0000 | `low` / `keyword_low` | pos: —; neg: — | Low keyword score (0.00); no sufficient labour-law signal |
| V2-021 | **FN** | pertinent | 0.2200 | `low` / `keyword_low` | pos: المستخدم; neg: — | Low keyword score (0.22); no sufficient labour-law signal |
| V2-023 | **FN** | pertinent | 0.0000 | `low` / `keyword_low` | pos: —; neg: — | Low keyword score (0.00); no sufficient labour-law signal |
| V2-031 | **FP** | non_pertinent | 0.9500 | `high` / `keyword_high` | pos: relations de travail, salaire national minimum garanti, 90-11, salaire; neg: — | High keyword score (0.95): relations de travail, salaire national minimum garanti, 90-11 |
| V2-032 | **FP** | non_pertinent | 0.7800 | `high` / `keyword_high` | pos: علاقات العمل; neg: — | High keyword score (0.78): علاقات العمل |
| V2-033 | **FP** | non_pertinent | 0.9500 | `high` / `keyword_high` | pos: relations de travail, salaire national minimum garanti, 90-11, salaire; neg: — | High keyword score (0.95): relations de travail, salaire national minimum garanti, 90-11 |
| V2-036 | **FP** | non_pertinent | 0.8100 | `high` / `keyword_high` | pos: employeur, travailleur, salaire; neg: — | High keyword score (0.81): employeur, travailleur, salaire |
| V2-043 | **FP** | non_pertinent | 0.7800 | `high` / `keyword_high` | pos: علاقات العمل; neg: — | High keyword score (0.78): علاقات العمل |
| V2-048 | **FP** | non_pertinent | 0.9500 | `high` / `keyword_high` | pos: salaire national minimum garanti, salaire; neg: — | High keyword score (0.95): salaire national minimum garanti, salaire |

### Error Analysis (Diagnostic Only — Code Frozen)

- **6 False Positives (`high / keyword_high`, bypassed LLM)**:
  - `V2-031` (`94-04` FR), `V2-032` (`94-04` AR), `V2-033` (`94-05` FR): social-security and retirement laws cite `Loi 90-11` (`relations de travail` / `علاقات العمل`) in preamble visas and mention `salaire national minimum garanti`, hitting `0.78–0.95 >= 0.70`.
  - `V2-036` (`94-78` FR): civil-service indemnity decree uses `"statut type des travailleurs..."`, `"employeur"`, and `"salaires"`, hitting `0.81 >= 0.70` without triggering `"fonction publique"`.
  - `V2-043` (`18-08` AR): commercial-activities law incidentally references Art. 38 of `Loi 90-11` (`علاقات العمل`), hitting `0.78 >= 0.70`.
  - `V2-048` (`23-380` FR): student-scholarship decree uses `salaire national minimum garanti` (`0.72`) + `salaire` (`0.28`) as an income ceiling, hitting `0.95 >= 0.70`.
- **4 False Negatives (`low / keyword_low`, bypassed LLM)**:
  - `V2-004` (`91-28` AR OCR): `"النزاعات الفردية في العمل"` uses preposition `في` instead of `_STRONG_POSITIVE`'s `"النزاعات الفردية للعمل"` (`ل`), scoring `0.00`.
  - `V2-013` (`23-02` FR): union-rights law uses `"droit syndical"` and singular `"travailleur salarié"` rather than plural `"travailleurs salaries"`, scoring `0.00`.
  - `V2-021` (`18-10` AR): apprenticeship law matches only `"المستخدم"` (`0.22 < 0.25`), missing `"التمهين"` / `"عقد التمهين"`.
  - `V2-023` (`A2026050` AR): private worker-placement accreditation uses `"تنصيب العمال"` (absent from keyword list), scoring `0.00`.
