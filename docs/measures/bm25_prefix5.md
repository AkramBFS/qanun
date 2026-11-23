# Retrieval Evaluation Report: bm25_prefix5

## Summary Metrics

| Label | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR |
| :--- | :--- | :--- | :--- | :--- | :--- |
| bm25_prefix5 | 6 | 0.167 | 0.333 | 0.667 | 0.344 |

## Per-Question Diagnostics

| ID | Level | Expected IDs | Rank of Expected | Top-3 Retrieved |
| :--- | :--- | :--- | :--- | :--- |
| 1 | direct | 40 | 4 | 44, 42, 43 |
| 2 | combined | 17, 14, 15, 16 | 4 | 151, 21, 135 |
| 3 | combined | 18, 19, 21 | 16 | 22, 57, 66 |
| 4 | combined | 13, 93, 112 | 2 | 11, 93, 2 |
| 5 | combined | 89, 85, 86, 87, 88, 82 | 1 | 85, 107, 7 |
| 6 | direct | - | - | - |
| 7 | combined | 88, 83, 27 | - | 42, 44, 40 |
