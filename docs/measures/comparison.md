# Retrieval Comparison: bm25_after_fix vs bm25_before

- **Baseline (Before)**: `bm25_before` (2026-11-23)
- **Comparison (After)**: `bm25_after_fix` (2026-11-23)

## Summary Metrics

| Config | n | Recall@1 | Recall@3 | Recall@5 (Hit@5) | MRR |
| :--- | :--- | :--- | :--- | :--- | :--- |
| bm25_before | 6 | 0.000 | 0.500 | 0.667 | 0.304 |
| bm25_after_fix | 6 | 0.000 | 0.500 | 0.667 | 0.304 |
| Delta (bm25_after_fix - bm25_before) | - | +0.000 | +0.000 | +0.000 | +0.000 |

## Per-Question Changes

| ID | Question | Rank Before | Rank After | Status |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Quel est le jour de repos hebdomadaire légal ? | 4 | 4 | same |
| 2 | Un contrat de travail peut-il être conclu à l’oral ? | 2 | 2 | same |
| 3 | Dans quels cas un CDD est-il autorisé ? | 13 | 13 | same |
| 4 | Quelles sont les obligations de l’employeur en matière d’hygiène et de sécurité ? | 2 | 2 | same |
| 5 | Un salarié est licencié sans motif : quels recours et quelles garanties prévoient les textes ? | 2 | 2 | same |
| 7 | Mon employeur peut-il me renvoyer du jour au lendemain ? | - | - | still missing |
