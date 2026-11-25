# Retrieval Evaluation Report: bm25_ablation_keep_negations

## Summary Metrics

| Label | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR |
| :--- | :--- | :--- | :--- | :--- | :--- |
| bm25_ablation_keep_negations | 6 | 0.000 | 0.500 | 0.667 | 0.304 |

## Per-Question Diagnostics

| ID | Level | Expected IDs | Rank of Expected | Top-3 Retrieved |
| :--- | :--- | :--- | :--- | :--- |
| 1 | direct | 40 | 4 | 44, 42, 43 |
| 2 | combined | 17, 14, 15, 16 | 2 | 21, 17, 19 |
| 3 | combined | 18, 19, 21 | 13 | 57, 83, 158 |
| 4 | combined | 13, 93, 112 | 2 | 11, 13, 2 |
| 5 | combined | 89, 85, 86, 87, 88, 82 | 2 | 107, 89, 6 |
| 6 | direct | - | - | - |
| 7 | combined | 88, 83, 27 | - | 42, 44, 40 |
