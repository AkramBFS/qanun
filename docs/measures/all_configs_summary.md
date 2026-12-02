# Comprehensive Retrieval Evaluation Matrix: All BM25 Configurations

Evaluated on `data/questions/pilot7.json` (6 scorable questions + 1 refusal question, k=20).

> **Methodological Note / Disclaimer**: Choosing a variant on the same six answerable questions (`data/questions/pilot7.json`) is tuning on the evaluation set. These figures are strictly exploratory diagnostic measures; the final evaluation figure must come from the independent held-out set (`data/questions/test_set_v1.heldout.json`), which must not be evaluated now.

## Summary Metrics Across Configurations

| Configuration | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `bm25_before` | 6 | 0.000 | 0.500 | 0.667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_after_fix` | 6 | 0.000 | 0.500 | 0.667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_ablation_nostop` | 6 | 0.167 | 0.667 | 0.833 | 0.3750 | 4 | 1 | 3 | 3 | 3 | refuse | - |
| `bm25_ablation_keep_negations` | 6 | 0.000 | 0.500 | 0.667 | 0.3045 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_prefix5` | 6 | 0.167 | 0.333 | 0.667 | 0.3438 | 4 | 4 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix6` | 6 | 0.167 | 0.500 | 0.667 | 0.3854 | 4 | 2 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix7` | 6 | 0.167 | 0.500 | 0.667 | 0.3854 | 4 | 2 | 16 | 2 | 1 | refuse | - |

## Configuration Deltas Relative to Baseline (`bm25_before`)

| Configuration | Delta Recall@1 | Delta Recall@3 | Delta Recall@5 | Delta MRR | Net Q-Rank Trajectory (6 scorable: Q1-Q5, Q7) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `bm25_after_fix` | +0.000 | +0.000 | +0.000 | +0.0000 | 0 improved, 0 worse, 5 same, 1 still missing (Q7) |
| `bm25_ablation_nostop` | +0.167 | +0.167 | +0.167 | +0.0705 | 2 improved (Q2, Q3), 2 worse (Q4, Q5), 1 same (Q1), 1 still missing (Q7) |
| `bm25_ablation_keep_negations` | +0.000 | +0.000 | +0.000 | +0.0000 | 0 improved, 0 worse, 5 same, 1 still missing (Q7) |
| `bm25_prefix5` | +0.167 | -0.167 | +0.000 | +0.0393 | 1 improved (Q5), 2 worse (Q2, Q3), 2 same (Q1, Q4), 1 still missing (Q7) |
| `bm25_prefix6` | +0.167 | +0.000 | +0.000 | +0.0809 | 1 improved (Q5), 1 worse (Q3), 3 same (Q1, Q2, Q4), 1 still missing (Q7) |
| `bm25_prefix7` | +0.167 | +0.000 | +0.000 | +0.0809 | 1 improved (Q5), 1 worse (Q3), 3 same (Q1, Q2, Q4), 1 still missing (Q7) |

