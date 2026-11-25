# Retrieval Evaluation Report: bm25_ablation_nostop

## Summary Metrics

| Label | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR |
| :--- | :--- | :--- | :--- | :--- | :--- |
| bm25_ablation_nostop | 6 | 0.167 | 0.667 | 0.833 | 0.375 |

## Per-Question Diagnostics

| ID | Level | Expected IDs | Rank of Expected | Top-3 Retrieved |
| :--- | :--- | :--- | :--- | :--- |
| 1 | direct | 40 | 4 | 44, 42, 43 |
| 2 | combined | 17, 14, 15, 16 | 1 | 17, 18, 20 |
| 3 | combined | 18, 19, 21 | 3 | 57, 157, 18 |
| 4 | combined | 13, 93, 112 | 3 | 11, 106, 13 |
| 5 | combined | 89, 85, 86, 87, 88, 82 | 3 | 106, 107, 89 |
| 6 | direct | - | - | - |
| 7 | combined | 88, 83, 27 | - | 121, 90, 44 |
