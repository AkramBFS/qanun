# Retrieval Evaluation Measures & Summaries

This folder stores official evaluation runs and diagnostic summaries for the retrieval engine.

## Artifacts

> **Methodological Disclaimer**: Choosing a variant on the same six answerable pilot questions (`data/questions/pilot7.json`) is tuning on the evaluation set. These figures are exploratory diagnostics only; the final evaluation figure must come from the independent held-out test set (`data/questions/test_set_v1.heldout.json`), which must not be evaluated now.

1. **Evaluation Run Reports (`*.json`, `*.md`)**:
   - `bm25_before.json`: Baseline BM25 retrieval measures ($n=6$, $k=20$) before indexing modifications.
   - `bm25_after_fix.json`: BM25 measures after adding the French elision fragment `"qu"` to `FRENCH_STOPWORDS` (see `docs/results/bm25_audit.md`); identical metrics to `bm25_before.json` on `pilot7.json`.
   - `bm25_ablation_nostop.json`: Ablation removing all stopword filters.
   - `bm25_ablation_keep_negations.json`: Ablation keeping negation particles.
   - `bm25_prefix5.json`, `bm25_prefix6.json`, `bm25_prefix7.json`: FTS5 prefix indexing ablations with lengths 5, 6, and 7.

2. **Comparative Matrices & Diagnostics**:
   - `all_configs_summary.md`: Side-by-side metric matrix (Recall@1, Recall@3, Recall@5, MRR) across all 7 configurations.
   - `per_question_diagnostics.md`: Detailed audit table tracking per-question top-5 retrieved version IDs, rank trajectories, and root-cause failure classifications.

## Regeneration

Comparative reports are generated directly from the committed JSON report artifacts in this directory using `app.f7_eval.f7_4_report`:
```bash
python -m app.f7_eval.f7_4_report docs/measures/bm25_before.json docs/measures/bm25_after_fix.json
```
