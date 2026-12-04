# Multilingual DEV-Only Retrieval Evaluation

- **Split**: `dev` ONLY (never `heldout`).
- **Check set**: `data/questions/dev_multilingual_check.csv` (all EN/AR translations marked `UNREVIEWED` for Lead manual review).
- **Stored runs JSON**: `docs/results/multilingual_dev_runs.json`.
- **Model**: `openai/gpt-oss-120b` via `LLMGateway` (cached in SQLite `llm_cache`).
- **Real LLM calls**: before=43, after=43, delta=0.

## Hybrid Retrieval — All Scorable DEV Questions (n=13, matches EvalRunner)

| Run | Method | n | Hit@1 | Hit@3 | Hit@5 | MRR |
| --- | --- | --- | --- | --- | --- | --- |
| Original FR (raw) | hybrid | 13 | 0.615 | 0.769 | 0.769 | 0.705 |
| EN raw (no translation) | hybrid | 13 | 0.538 | 0.846 | 0.846 | 0.679 |
| EN translated (Q1 search_query_fr) | hybrid | 13 | 0.462 | 0.769 | 0.769 | 0.625 |
| AR raw (no translation) | hybrid | 13 | 0.615 | 0.769 | 0.846 | 0.699 |
| AR translated (Q1 search_query_fr) | hybrid | 13 | 0.538 | 0.769 | 0.769 | 0.649 |

## All Retrievers — Non-Dated Scorable DEV Questions (n=11)

| Run | Method | n | Hit@1 | Hit@3 | Hit@5 | MRR |
| --- | --- | --- | --- | --- | --- | --- |
| Original FR (raw) | hybrid | 11 | 0.727 | 0.909 | 0.909 | 0.833 |
| Original FR (raw) | bm25 | 11 | 0.455 | 0.727 | 0.818 | 0.594 |
| Original FR (raw) | dense | 11 | 0.636 | 1.000 | 1.000 | 0.818 |
| EN raw (no translation) | hybrid | 11 | 0.636 | 1.000 | 1.000 | 0.803 |
| EN raw (no translation) | bm25 | 11 | 0.091 | 0.091 | 0.091 | 0.091 |
| EN raw (no translation) | dense | 11 | 0.727 | 1.000 | 1.000 | 0.848 |
| EN translated (Q1 search_query_fr) | hybrid | 11 | 0.545 | 0.909 | 0.909 | 0.739 |
| EN translated (Q1 search_query_fr) | bm25 | 11 | 0.273 | 0.727 | 0.818 | 0.487 |
| EN translated (Q1 search_query_fr) | dense | 11 | 0.636 | 0.909 | 1.000 | 0.791 |
| AR raw (no translation) | hybrid | 11 | 0.727 | 0.909 | 1.000 | 0.826 |
| AR raw (no translation) | bm25 | 11 | 0.000 | 0.000 | 0.000 | 0.000 |
| AR raw (no translation) | dense | 11 | 0.727 | 0.909 | 1.000 | 0.826 |
| AR translated (Q1 search_query_fr) | hybrid | 11 | 0.636 | 0.909 | 0.909 | 0.767 |
| AR translated (Q1 search_query_fr) | bm25 | 11 | 0.455 | 0.636 | 0.818 | 0.589 |
| AR translated (Q1 search_query_fr) | dense | 11 | 0.636 | 0.909 | 0.909 | 0.758 |

## Out-of-Scope Refusal Check on DEV (Q020, Q022)

| External ID | Lang | in_scope | scope_reason | search_query_fr |
| --- | --- | --- | --- | --- |
| Q020_en | en | False | The question concerns French labour law, not Algerian labour law. | - |
| Q022_en | en | True | The question concerns dismissal and possible legal recourse in Algerian labour law. | licenciement abusif plainte chances de succès |
| Q020_ar | ar | False | La question porte sur le droit du travail en France, pas en Algérie. | - |
| Q022_ar | ar | True | Question porte sur un licenciement en Algérie et les recours en droit du travail. | licenciement par le manager la semaine dernière, déposer une plainte, chances de succès |

## Existing DEV Arabic Questions (Q026, Q028, Q030 — Diagnostic Only)

Expected Arabic articles (`constitution-2020-ar`) are not ingested yet.

| ID | Q1 lang | in_scope | search_query_fr | Hybrid raw top-3 | Hybrid translated top-3 |
| --- | --- | --- | --- | --- | --- |
| Q026 | ar | True | droit du salarié d'être assuré à la sécurité sociale en Algérie | constitution-1996-extract#56, loi-90-11#6, constitution-1996-extract#55 | loi-90-11#5, constitution-1996-extract#55, constitution-1996-extract#56 |
| Q028 | ar | True | interdiction du droit de grève dans certains secteurs en Algérie | constitution-1996-extract#57, loi-90-11#70, loi-90-11#69 | constitution-1996-extract#57, loi-90-11#64, loi-90-11#23 |
| Q030 | ar | True | travail des enfants en Algérie autorisation | loi-90-11#28, loi-90-11#15, loi-90-11#29 | loi-90-11#15, loi-90-11#26, loi-90-11#29 |

## Key Empirical Findings (DEV Only)

1. **French invariance (stored SQLite runs `#3` vs `#5` and `#6`)**: Recall@1 `0.615 -> 0.615 (+0.000)`, Recall@3 `0.769 -> 0.769 (+0.000)`, Recall@5 / Hit@5 `0.769 -> 0.769 (+0.000)`, MRR `0.705 -> 0.705 (+0.000)`, refusal accuracy `0.889 -> 0.889`, `0` real LLM calls.
2. **BM25 vs cross-lingual Dense (`BAAI/bge-m3`) trade-off (`n=11` non-dated DEV)**:
   - On **BM25**, Q1 French translation turns near-zero cross-lingual lexical matching into French-equivalent recall: EN Hit@5 `0.091 -> 0.818` (`+0.727`, MRR `0.091 -> 0.487`) and AR Hit@5 `0.000 -> 0.818` (`+0.818`, MRR `0.000 -> 0.589` vs FR BM25 `0.594`).
   - On **Hybrid** (`[bm25, dense]` RRF, `n=13`), untranslated EN (`0.538 / 0.846 / 0.679`) and AR (`0.615 / 0.846 / 0.699`) score higher than translated EN (`0.462 / 0.769 / 0.625`) and AR (`0.538 / 0.769 / 0.649`) because `BAAI/bge-m3` is natively cross-lingual (when BM25 returns 0 hits for raw AR, hybrid degenerates to pure dense) while BM25 pulls down paraphrase `Q013` (`EN: 1 -> 8`, `AR: 4 -> 10`) when `search_query_fr` uses generic `"licenciement"` instead of `"compression d'effectifs / recrutement"`.
   - On the 3 existing DEV Arabic questions (`Q026`, `Q028`, `Q030`), French translation promotes `loi-90-11#5` (social security) to rank 1 on `Q026` and `loi-90-11#15` (minimum employment age) to rank 1 on `Q030`.
3. **Decision (`D-028`)**: Keep `search_query_fr` for any question whose language is not indexed in SQLite (including Arabic today, so BM25 and BM25-only fallback remain functional rather than `0.000`), and switch Arabic automatically to the original Arabic question as soon as Arabic articles are indexed (`'ar' in list_corpus_languages(conn)`).
4. **Live end-to-end spot checks (`openai/gpt-oss-120b`, cached in SQLite, 8 real calls across 5 turns)**:
   - `Q003_en` (EN): `status="answered"`, `language="en"`, `verified=True`, verbatim French quotes, English prose and notices (`1` real Q6 call + `1` cached Q1).
   - `Q001_ar` (AR): `status="answered"`, `language="ar"`, `verified=True`, verbatim French quotes, Arabic prose and notices.
   - Spanish `"¿Tengo derecho a vacaciones anuales pagadas?"` (ES): `status="answered"`, `language="es"`, `verified=True`, verbatim French quotes, Spanish prose + cached LLM-localized Spanish limitations (`translate_fixed_messages.v1.txt`).
   - `Q020_en` (EN, France jurisdiction): `status="refused"`, `refusal_reason="out_of_scope"`, `language="en"`, `0` real calls (cached Q1).
   - `Q001_en` (EN): refused as `unverified` (`attempt=2`) because OCR'd `loi-90-11#40` in SQLite contains `"du l er juillet"` (letter `l`, not digit `1`), so the verifier correctly rejected `"du 1er juillet"` / `date:07-01` (corpus OCR issue owned by Souki `F1.3`/`F2.6`, not a multilingual bug).
