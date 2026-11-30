# Per-Question Retrieval Diagnostics Across BM25 Configurations

Detailed inspection of top-5 retrieved article version IDs, rank of earliest expected ID, and root cause classification for Top-1 failures.

| ID | Question | Expected Version IDs | Config | Top-5 Retrieved IDs | Rank of Expected | Status vs Before | Primary Root Cause |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Quel est le jour de repos hebdomadaire légal ?** | `[40]` | `bm25_before` | `[44, 42, 43, 40, 45]` | 4 | baseline | OR-dilution / verbose article term frequency skew (Art 37 outscores concise Art 33) |
| | | | `bm25_after_fix` | `[44, 42, 43, 40, 45]` | 4 | same | |
| | | | `bm25_ablation_nostop` | `[44, 42, 43, 40, 45]` | 4 | same | |
| | | | `bm25_ablation_keep_negations` | `[44, 42, 43, 40, 45]` | 4 | same | |
| | | | `bm25_prefix5` | `[44, 42, 43, 40, 45]` | 4 | same | |
| | | | `bm25_prefix6` | `[44, 42, 43, 40, 45]` | 4 | same | |
| | | | `bm25_prefix7` | `[44, 42, 43, 40, 45]` | 4 | same | |
| **2** | **Un contrat de travail peut-il être conclu à l’oral ?** | `[17, 14, 15, 16]` | `bm25_before` | `[21, 17, 19, 18, 20]` | 2 | baseline | OR-dilution / general query tokens (Art 14 outscores Art 11) |
| | | | `bm25_after_fix` | `[21, 17, 19, 18, 20]` | 2 | same | |
| | | | `bm25_ablation_nostop` | `[17, 18, 20, 21, 16]` | 1 | improved | |
| | | | `bm25_ablation_keep_negations` | `[21, 17, 19, 18, 20]` | 2 | same | |
| | | | `bm25_prefix5` | `[151, 21, 135, 17, 19]` | 4 | worse | |
| | | | `bm25_prefix6` | `[21, 17, 19, 135, 18]` | 2 | same | |
| | | | `bm25_prefix7` | `[21, 17, 19, 18, 20]` | 2 | same | |
| **3** | **Dans quels cas un CDD est-il autorisé ?** | `[18, 19, 21]` | `bm25_before` | `[57, 83, 158, 38, 157]` | 13 | baseline | Legal acronym gap / terminology mismatch (statute uses 'durée déterminée', never 'CDD') |
| | | | `bm25_after_fix` | `[57, 83, 158, 38, 157]` | 13 | same | |
| | | | `bm25_ablation_nostop` | `[57, 157, 18, 38, 83]` | 3 | improved | |
| | | | `bm25_ablation_keep_negations` | `[57, 83, 158, 38, 157]` | 13 | same | |
| | | | `bm25_prefix5` | `[22, 57, 66, 64, 83]` | 16 | worse | |
| | | | `bm25_prefix6` | `[22, 57, 66, 64, 83]` | 16 | worse | |
| | | | `bm25_prefix7` | `[22, 57, 66, 64, 53]` | 16 | worse | |
| **4** | **Quelles sont les obligations de l’employeur en matière d’hygiène et de sécurité ?** | `[13, 93, 112]` | `bm25_before` | `[11, 13, 2, 93, 112]` | 2 | baseline | Strict annotation ground-truth (Art 5 is top-1, relevant to worker safety rights but omitted in label) |
| | | | `bm25_after_fix` | `[11, 13, 2, 93, 112]` | 2 | same | |
| | | | `bm25_ablation_nostop` | `[11, 106, 13, 2, 112]` | 3 | worse | |
| | | | `bm25_ablation_keep_negations` | `[11, 13, 2, 93, 112]` | 2 | same | |
| | | | `bm25_prefix5` | `[11, 93, 2, 13, 112]` | 2 | same | |
| | | | `bm25_prefix6` | `[11, 93, 2, 13, 112]` | 2 | same | |
| | | | `bm25_prefix7` | `[11, 93, 2, 13, 112]` | 2 | same | |
| **5** | **Un salarié est licencié sans motif : quels recours et quelles garanties prévoient les textes ?** | `[89, 85, 86, 87, 88, 82]` | `bm25_before` | `[107, 89, 6, 85, 11]` | 2 | baseline | Morphological variation (query has participle 'licencié', protective articles use noun 'licenciement') |
| | | | `bm25_after_fix` | `[107, 89, 6, 85, 11]` | 2 | same | |
| | | | `bm25_ablation_nostop` | `[106, 107, 89, 6, 85]` | 3 | worse | |
| | | | `bm25_ablation_keep_negations` | `[107, 89, 6, 85, 83]` | 2 | same | |
| | | | `bm25_prefix5` | `[85, 107, 7, 79, 80]` | 1 | improved | |
| | | | `bm25_prefix6` | `[85, 107, 7, 79, 80]` | 1 | improved | |
| | | | `bm25_prefix7` | `[85, 107, 2, 83, 6]` | 1 | improved | |
| **6** | **Quelle est la durée du préavis en France ?** | `[] (refuse)` | `bm25_before` | `[]` | refusal | baseline | Out of scope refusal (France law) |
| | | | `bm25_after_fix` | `[]` | refusal | refusal | |
| | | | `bm25_ablation_nostop` | `[]` | refusal | refusal | |
| | | | `bm25_ablation_keep_negations` | `[]` | refusal | refusal | |
| | | | `bm25_prefix5` | `[]` | refusal | refusal | |
| | | | `bm25_prefix6` | `[]` | refusal | refusal | |
| | | | `bm25_prefix7` | `[]` | refusal | refusal | |
| **7** | **Mon employeur peut-il me renvoyer du jour au lendemain ?** | `[88, 83, 27]` | `bm25_before` | `[42, 44, 40, 122, 121]` | - | baseline | Informal phrasing gap (query has 'renvoyer', statute uses 'licenciement'/'faute grave') |
| | | | `bm25_after_fix` | `[42, 44, 40, 122, 121]` | - | same | |
| | | | `bm25_ablation_nostop` | `[121, 90, 44, 89, 122]` | - | same | |
| | | | `bm25_ablation_keep_negations` | `[42, 44, 40, 122, 121]` | - | same | |
| | | | `bm25_prefix5` | `[42, 44, 40, 43, 122]` | - | same | |
| | | | `bm25_prefix6` | `[42, 44, 40, 43, 122]` | - | same | |
| | | | `bm25_prefix7` | `[42, 44, 40, 43, 122]` | - | same | |
