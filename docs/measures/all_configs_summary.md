# Comprehensive Retrieval Evaluation Matrix: All BM25 Configurations

Evaluated on `data/questions/pilot7.json` (6 scorable questions + 1 refusal question, k=20).

> **Methodological Note / Disclaimer**: Hyperparameter tuning and ablation analysis on this pilot evaluation set (6 scorable questions) are strictly exploratory diagnostic measures. Tuning stopword or prefix settings on the pilot set carries a risk of overfitting; official benchmark evaluation must be verified on the independent held-out evaluation set (`data/questions/test_set_v1.heldout.json`).

## Summary Metrics Across Configurations

| Configuration | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `bm25_before` | 6 | 0.000 | 0.500 | 0.667 | 0.304 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_after_fix` | 6 | 0.000 | 0.500 | 0.667 | 0.304 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_ablation_nostop` | 6 | 0.167 | 0.667 | 0.833 | 0.375 | 4 | 1 | 3 | 3 | 3 | refuse | - |
| `bm25_ablation_keep_negations` | 6 | 0.000 | 0.500 | 0.667 | 0.304 | 4 | 2 | 13 | 2 | 2 | refuse | - |
| `bm25_prefix5` | 6 | 0.167 | 0.333 | 0.667 | 0.344 | 4 | 4 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix6` | 6 | 0.167 | 0.500 | 0.667 | 0.385 | 4 | 2 | 16 | 2 | 1 | refuse | - |
| `bm25_prefix7` | 6 | 0.167 | 0.500 | 0.667 | 0.385 | 4 | 2 | 16 | 2 | 1 | refuse | - |

## Configuration Deltas Relative to Baseline (`bm25_before`)

| Configuration | Delta Recall@1 | Delta Recall@3 | Delta Recall@5 | Delta MRR | Net Q-Rank Trajectory |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `bm25_after_fix` | +0.000 | +0.000 | +0.000 | +0.000 | 0 improved, 0 worse, 5 same |
| `bm25_ablation_nostop` | +0.167 | +0.167 | +0.167 | +0.071 | 2 improved, 2 worse, 1 same |
| `bm25_ablation_keep_negations` | +0.000 | +0.000 | +0.000 | +0.000 | 0 improved, 0 worse, 5 same |
| `bm25_prefix5` | +0.167 | -0.167 | +0.000 | +0.039 | 1 improved, 2 worse, 2 same |
| `bm25_prefix6` | +0.167 | +0.000 | +0.000 | +0.081 | 1 improved, 1 worse, 3 same |
| `bm25_prefix7` | +0.167 | +0.000 | +0.000 | +0.081 | 1 improved, 1 worse, 3 same |

