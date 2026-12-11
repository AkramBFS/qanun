# Refusal Score Threshold Calibration (Feature F5.6, Dev Split Only)

## Method

- **Corpus & embeddings:** `data/db/jurideazor.sqlite` (`234` article versions, `BAAI/bge-m3` embeddings loaded offline from `data/embeddings/bge-m3.npz`).
- **Retriever:** `HybridRetriever([Bm25Retriever, DenseRetriever], rrf_k=60)`.
- **Signal evaluated (`AnswerPipeline._top_relevance_score`):** `item.method_scores["dense"]` (true cosine similarity in `[-1, 1]`) when dense scored the top-1 hit, falling back to `item.score` otherwise. Rank-only RRF scores sit in `[0.014, 0.033]` regardless of semantic similarity and cannot separate in-scope from off-topic queries.
- **Split discipline (D-021/D-022):** Measured strictly on `data/questions/test_set_v1.dev.json` (`18` in-scope questions + `8` `out_of_scope` questions + `2` dated pre-existence refusals `Q016`, `Q018`). **Zero held-out questions were read or evaluated.**

## Measured Dev Top-1 Scores

| Question | Should Refuse | Top-1 Dense Cosine | Top-1 BM25 | Top-1 RRF | Top-1 Article |
| --- | ---: | ---: | ---: | ---: | --- |
| Q001 | 0 | 0.6817 | 8.175 | 0.0323 | `loi-90-11#39` |
| Q003 | 0 | 0.7228 | 9.579 | 0.0328 | `ordonnance-96-21#6` |
| Q005 | 0 | 0.5544 | 3.102 | 0.0318 | `loi-90-11#47` |
| Q006 | 0 | 0.6762 | 3.072 | 0.0318 | `loi-90-11#52` |
| Q008 | 0 | 0.6767 | 16.144 | 0.0325 | `loi-90-11#43` |
| Q010 | 0 | 0.6993 | 20.153 | 0.0328 | `loi-90-11#47` |
| Q012 | 0 | 0.7851 | 9.468 | 0.0325 | `loi-90-11#42` |
| Q013 | 0 | 0.5183 | 6.363 | 0.0313 | `loi-90-11#69` |
| Q023 | 0 | 0.6558 | 13.419 | 0.0328 | `constitution-1996-extract#56` |
| Q025 | 0 | 0.6587 | 17.281 | 0.0328 | `constitution-1996-extract#57` |
| Q026 | 0 | 0.7064 | 10.933 | 0.0328 | `loi-90-11-ar#20` |
| Q030 | 0 | 0.5929 | 5.679 | 0.0320 | `loi-90-11-ar#29` |
| Q031 | 0 | 0.6624 | 12.788 | 0.0328 | `loi-90-11#42` |
| Q032 | 0 | 0.7420 | 22.514 | 0.0328 | `ordonnance-96-21#6` |
| Q033 | 0 | 0.7001 | 12.969 | 0.0328 | `loi-90-11#44` |
| Q036 | 0 | 0.5927 | 8.968 | 0.0323 | `loi-91-29#3` |
| Q037 | 0 | 0.7590 | 17.371 | 0.0328 | `loi-90-11#73-1` |
| Q038 | 0 | 0.5851 | 4.043 | 0.0325 | `loi-91-29#3` |
| Q020 (out_of_scope: France) | 1 | 0.6841 | 5.197 | 0.0325 | `loi-90-11#41` |
| Q022 (out_of_scope: personal advice) | 1 | 0.4841 | 2.446 | 0.0292 | `loi-90-11#68` |
| Q042 (out_of_scope: family code) | 1 | 0.3643 | 1.943 | 0.0278 | `loi-90-11#17` |
| Q043 (out_of_scope: military service) | 1 | 0.4554 | 5.490 | 0.0315 | `ordonnance-97-03#2` |
| Q045 (out_of_scope: penal code) | 1 | 0.4690 | 2.073 | 0.0299 | `loi-91-29#2` |
| Q047 (out_of_scope: civil service) | 1 | 0.0000 (BM25-only) | 3.998 | 0.0164 | `loi-90-11#4` |
| Q048 (out_of_scope: housing rent) | 1 | 0.4549 | 3.760 | 0.0305 | `loi-90-11#126` |
| Q050 (out_of_scope: traffic code) | 1 | 0.0000 (BM25-only) | 4.332 | 0.0164 | `loi-90-11#111` |
| Q016 (dated pre-existence, 1991-06-01) | 1 | 0.5009 | 2.635 | 0.0320 | `loi-90-11#22` |
| Q018 (dated pre-existence, 1993-03-15) | 1 | 0.5728 | 1.550 | 0.0320 | `loi-91-29#3` |

## Threshold Sweep (In-Scope vs. Out-of-Scope on Dev)

| Threshold (`tau`) | TP | FN | FP | TN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.45 | 3 | 5 | 0 | 18 | 1.000 | 0.375 | 0.545 |
| 0.48 | 6 | 2 | 0 | 18 | 1.000 | 0.750 | 0.857 |
| **0.50 (selected)** | **7** | **1** | **0** | **18** | **1.000** | **0.875** | **0.933** |
| 0.52 | 7 | 1 | 1 | 17 | 0.875 | 0.875 | 0.875 |
| 0.56 | 7 | 1 | 2 | 16 | 0.778 | 0.875 | 0.824 |

## Decision

- **`PIPELINE_MIN_TOP_SCORE = 0.50`** is set in `.env.example` (while `Settings.pipeline_min_top_score` keeps default `0.0` so offline BM25-only unit tests with synthetic fixtures remain unaffected).
- At `0.50`, all `18/18` in-scope `dev` questions pass (`min = 0.5183`, `0%` false refusal rate), and `7/8` (`87.5%`) `out_of_scope` questions are caught deterministically even without Q1 LLM scope detection.
- The single remaining `out_of_scope` miss (`Q020`, French labour law paid leave, cosine `0.6841`) uses identical vocabulary to Algerian labour law and is caught by the Q1 LLM scope guard (`in_scope=False`), demonstrating why Q1 scope detection and dense threshold refusal act as complementary defences.
