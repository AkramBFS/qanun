# F1.5 Relevance Filter Evaluation (SUPERSEDED — Leaked 102-Row Set)

> **SUPERSEDED / DO NOT REPORT:** This 102-row evaluation (`1.0000`) is invalidated by severe keyword/prompt data leakage from `data/labels/jo_text_inventory.csv` (30/33 exclusion signals matched the eval set). Report the frozen out-of-sample v2 evaluation in [`docs/results/f1_5_relevance_eval_v2.md`](f1_5_relevance_eval_v2.md) instead: **48 unseen texts (`44/48` human-verified), Precision `0.7692`, Recall `0.8333`, F1 `0.8000` (`5` borderline LLM calls)**.

Dataset (archived, leaked): `data/labels/relevance_eval_set.csv` (102 labelled texts).

## Metrics

| Metric | Value |
| --- | ---: |
| Total texts | 102 |
| True Positives (TP) | 15 |
| False Positives (FP) | 0 |
| False Negatives (FN) | 0 |
| True Negatives (TN) | 87 |
| Precision | 1.0000 |
| Recall | 1.0000 |
| F1 | 1.0000 |
| Accuracy | 1.0000 |
| Borderline LLM calls | 0 (cache hits: 0) |

## Score Bands

| Band | Count |
| --- | ---: |
| high | 15 |
| low | 87 |
