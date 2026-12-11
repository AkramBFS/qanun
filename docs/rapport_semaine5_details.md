# Détails du rapport — Semaine 5 (2026-12-11)

Ce document rassemble les détails chiffrés qui complètent la rubrique « Ce qui a avancé » de `docs/results/RapportRCR_semaine5.md` (voir aussi `docs/results/week5_evidence_log.md`).

## 1. Versions datées des articles modifiés (F3.2)

Source : `docs/results/dated_versions.md` (base `data/db/jurideazor.sqlite`, `origin/dev` `ff4f3de`).

- **Critère « au moins 3 articles modifiés suivis sur toutes leurs versions » : OUI (4 articles)** : `42`, `44`, `73` et `73-4` disposent chacun de **2 rédactions successives** datées (`1990-04-25`..`1996-07-09` puis `1996-07-10`..en vigueur pour `42` et `44` ; `1990-04-25`..`1991-12-24` puis `1991-12-25`..en vigueur pour `73` ; `1991-12-25`..`1996-07-09` puis `1996-07-10`..en vigueur pour `73-4`).
- `73-1` n'a qu'**1 seule version** (inséré par la loi `91-29` le `1991-12-25`, jamais modifié ensuite).
- Les articles `22` à `26` sont **abrogés** au `1997-03-12` (`ordonnance-97-03`, art. 8) et ne comptent pas comme articles modifiés.
- Toutes les pages PDF citées existent dans `data/raw/F1990017.pdf` (15 p.), `F1991068.pdf` (45 p.) et `F1996043.pdf` (24 p.).

## 2. Réexécution RAG vs Graphe sur Q008, Q010, Q012, Q016, Q018

Source : `docs/results/rag_graph_week5_rerun.md` (`tools/rag_graph_rerun.py`, `k=10`, sans appel LLM).

- **Mode `hybrid` (BM25 + `BAAI/bge-m3`, `HF_HUB_OFFLINE=1`)** : `Hit@1 = 1.000`, `Hit@3 = 1.000`, `Hit@5 = 1.000`, `Hit@10 = 1.000`, `MRR = 1.000`, rangs `[1, 1, 1, 1, 1]` dans les 4 configurations (`baseline`, `+ ontology`, `+ graph`, `+ ontology + graph`).
- **Mode `bm25` seul** : `Hit@1 = 0.800`, `Hit@3 = 1.000`, `Hit@5 = 1.000`, `Hit@10 = 1.000`, `MRR = 0.900`, rangs `[1, 1, 2, 1, 1]` dans les 4 configurations (`Q012` est au rang 2 derrière `ordonnance-96-21#6`).
- **Comparaison avec semaine 4 (`0.600` dans les 4 configs)** : `Q016` (`1991-06-01` → `1998-06-01`) et `Q018` (`1993-03-15` → `1998-03-15`) ont été réannotées dans le commit `2197faa` (`2026-12-11`, PR #75/#81) parce que les articles `73-6` (1991-12-25) et `143 bis` (1996-07-10) n'existaient pas aux anciennes dates ; `Q008`, `Q010`, `Q012` sont inchangées. Aucun gain différentiel de l'ontologie ou du graphe n'apparaît sur ces 5 questions.

## 3. Relations du graphe et contrôle de 30 relations (F2.4, F4.5, F7.4)

- Base `text_relation` : **21 lignes** (`20 validated` : `8 modifies`, `6 completes`, `5 abrogates`, `1 cites` ; `1 rejected` : doublon `modifies` `ordonnance-97-03`).
- Fichier `docs/results/relations_check_30.csv` (PR #65) : **30 lignes**. Contrôle mécanique : `27/30` phrases retrouvées dans le fichier cité, `3` échecs sur des PDF scannés sans couche texte (`F1994020.pdf`, `F1996043.pdf`, lignes `18`–`20`), et lignes `23`–`30` pointant vers le tableau Markdown `docs/results/amendments_1991_1997.md`.
- Colonne humaine `correcte` : **30/30 vides** (`[NON VÉRIFIÉ : jugement humain requis]`).

## 4. F1.5 (pertinence) et F2.6 (file de relecture)

- **Audit de fuite sur le jeu initial (`data/labels/relevance_eval_set.csv`, 102 textes)** : `87 non_pertinent` repris de `data/labels/jo_text_inventory.csv` (semaine 3) + `15 pertinent` assemblés depuis `A1990017_p002.txt` et `loi90-11.manifest.json`. L'historique Git (`158ad43`, `3b6acaa`, `94d0121`) et la comparaison de code montrent que **30/33** `_EXCLUSION_SIGNALS` (y compris `'07-308'`, `'08-05'`, `'انشاء الوكالة'`, `'انشاء الاركسترا'`, qui ramènent le score des 4 EPICs à `0.22 < 0.25`) et **15/31** `_STRONG_POSITIVE` proviennent directement de ces 102 textes/notes, et que les 4 règles négatives de `prompts/relevance_classify.v1.txt` en reprennent les catégories. Résultat biaisé : `P = R = F1 = 1.0000`, `0` appel LLM (`high=15`, `low=87`).
- **Jeu neuf v2 (`data/labels/relevance_eval_set_v2.csv`, 48 textes)** : `24 pertinent` + `24 non_pertinent` (`30` FR, `18` AR ; `3` issus de `f1_5_candidates.csv` sur `A1990001.pdf` + `45` issus de JO/pages non utilisés auparavant, 0 chevauchement avec les 102 textes). Étiquettes proposées par l'agent IA (`label_source=ai_proposed`), colonne `human_verified` vide (`0/48` : **relecture humaine en attente** via `docs/results/f1_5_review_sheet.md`).
- **Scorage unique sur code gelé (`8e654c4`, mode `real`, modèle `openai/gpt-oss-120b`, `docs/results/f1_5_relevance_eval_v2.md`)** : `TP=20, FP=6, FN=4, TN=18`, `Precision=0.7692` (Wilson 95% `[0.5795, 0.8897]`), `Recall=0.8333` (Wilson 95% `[0.6415, 0.9332]`), `F1=0.8000`, `Accuracy=0.7917`, bandes `high=22, borderline=5, low=21`, `5` appels LLM réels (`5949` in / `437` out tokens, `0` erreur, `5/5` justes en zone limite ; les `10` erreurs viennent des bandes mots-clés).
- Tests F1.5 + F2.6 : **18/18 réussis**. `ReviewQueue` (`F2.6`) est persistée en SQLite (`0003_review_queue.sql` + `0004_schema_completion.sql`) et câblée à l'API, sans mesure de débit ni d'accord ; `f1_5_splitter.py` n'a pas de mesure de précision/rappel sur les nouveaux JO.

## 5. Tests, lint, anciens blocages et Constitution

- `origin/dev` (`ff4f3de`) : **2053 tests backend/outils réussis, 3 ignorés** (car `data/raw` / `data/db` absents du worktree propre), **77 tests interface réussis** (18 fichiers Vitest), `ruff`, `check_tags.py`, `build_feature_index.py --check`, `eslint` et `vite build` verts.
- `fix/dev-green-after-f1-f2` (`a6b5dc7`) : **1984 tests backend/outils réussis, 3 ignorés**, **74 tests interface réussis**, lint et build verts.
- Anciens blocages recontrôlés (`LLM_MODE=real`, modèle `openai/gpt-oss-120b`, `HF_HUB_OFFLINE=1`) :
  - Art. 52 en anglais (`"How does Law 90-11 regulate paid annual leave?"`) : **résolu** sur `origin/dev` (`ff4f3de`) et sur `fix/f5-3-fraction-numerator` (`84cf1d0`) — `status=answered`, `cited=['loi-90-11#52', 'loi-90-11#42']`, `Q7` réussi au 1er essai.
  - Les 4 textes modificatifs (`91-29`, `94-03`, `96-21`, `97-02`) sont **chargés** (`4`, `2`, `17`, `5` articles, `is_stub=0`), marqués `ocr_draft` en attente de relecture.
  - Suivi `"What about moral integrity?"` : **toujours refusé** (`out_of_scope`, `standalone_question` non complétée par le condenseur LLM).
  - Question datée 1995 sur le congé annuel : **toujours refusée** (`no_result`, l'art. `41` n'ayant pas de version datée 1990).
- Constitution et hiérarchie des normes : `constitution-1996-extract` reste marquée `UNVERIFIED ORIGIN` (`D-039`), `AConsti.pdf`/`FConsti.pdf` ont une origine non vérifiée (`0` article chargé) et **aucun décret (`norm_rank=3`) n'est chargé** : la démo hiérarchie des normes (Constitution + loi + décret) n'est pas exécutée faute de sources complètes vérifiées. Règlement intérieur d'entreprise : `source absente (hors textes publics)`.
- Audit PR (`#61`–`#81`, `0` PR ouverte) : voir `docs/results/week5_pr_review_audit.md` (12 PRs signalées pour `merger == author` et/ou absence d'approbation d'un autre membre).
