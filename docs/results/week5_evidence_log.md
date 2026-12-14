# Journal des preuves — Semaine 5 (2026-12-11)

Branche de documentation : `docs/week5-evidence` (créée depuis `origin/dev` `ff4f3de72e2822f7aab2644f29d20eb6cf6ba43f`).
Note d'entrée : le fichier brouillon `RapportRCR_semaine5.md` n'était pas joint ni présent sur le disque ; le rapport final (`docs/results/RapportRCR_semaine5.md`) reprend exactement la structure et l'ordre des rubriques du rapport de semaine 4 (`RapportRCR.md`).

---

## Tâche 1 — Orientation Git & PRs

- **Élément du rapport** : Dépôt (`origin/dev`), historique de la semaine (2026-12-07 à 2026-12-11), correspondance des auteurs, liste des PRs.
- **Commit vérifié** : `origin/dev` = `ff4f3de72e2822f7aab2644f29d20eb6cf6ba43f` (2026-12-11 20:10:51 +0100).
- **Commandes exécutées** :
  ```powershell
  git fetch --all
  git rev-parse origin/dev
  git log --all --since="2026-12-07 00:00:00 +0100" --until="2026-12-11 23:59:59 +0100" --format="%H|%an|%ae|%ad|%s" --date=iso
  gh pr list --state all --limit 100 --json number,title,state,author,mergedBy,reviews,headRefName,baseRefName,mergedAt,createdAt,mergeCommit
  gh pr list --state open --json number,title,author,headRefName,baseRefName,reviews
  ```
- **Fichier de sortie** : `docs/results/week5_pr_review_audit.md` (sections 1 et 3).
- **Extrait clé** :
  - `origin/dev` HEAD : `ff4f3de72e2822f7aab2644f29d20eb6cf6ba43f`.
  - PRs ouvertes : `[]` (`0` ouverte). PRs `#55`–`#81` toutes à l'état `MERGED`.
  - Correspondance : Akram (`AkramBFS`), Moundji (`moundjiboucenna`), Anas (`AnasGT`), Houcine (`Souki-houcine-dev12` / login GitHub `zinousouki5-code`).

---

## Tâche 2 — Audit des revues de PR (#61–#81)

- **Élément du rapport** : Gouvernance Git, PRs auto-fusionnées ou sans approbation d'un autre membre.
- **Commit vérifié** : GitHub API via `gh` sur `AkramBFS/qanun` au 2026-12-11 (`ff4f3de`).
- **Commande exécutée** : script `audit_prs.py` appelant `gh pr list --state all --limit 100` et `gh pr list --state open`.
- **Fichier de sortie** : `docs/results/week5_pr_review_audit.md` (section 2).
- **Extrait clé** :
  - Sur `#61`–`#73` : `#65`, `#66`, `#67`, `#68`, `#71` ont une approbation (`APPROVED`) d'un membre différent ; `#61`, `#62`, `#63`, `#64`, `#72`, `#73` ont `mergedBy == author` (`AkramBFS`) et `0` approbation ; `#69` a `AkramBFS: DISMISSED` (`0` approbation active) ; `#70` a `AkramBFS: COMMENTED` (`0` approbation).
  - Sur `#74`–`#81` : `#74`, `#75`, `#76` approuvées par `moundjiboucenna` (intégrées via `#81`) ; `#77` (`moundjiboucenna`) sans approbation ; `#78`, `#79`, `#80`, `#81` (`AkramBFS`) auto-fusionnées avec `0` approbation.

---

## Tâche 3 — Tableau des versions datées (`42`, `44`, `73`, `73-1`, `73-4`)

- **Élément du rapport** : Suivi temporel d'au moins 3 articles réellement modifiés, vérification des numéros/pages de JO.
- **Commit vérifié** : `ff4f3de` (`origin/dev`, inspecté en worktree propre `wt_dev`) + base locale `data/db/jurideazor.sqlite`.
- **Commandes exécutées** :
  ```powershell
  python inspect_db.py      # lecture seule SQLite sur article_version, legal_text, source_document
  python verify_t3_t5.py    # vérification des manifestes et existence des pages PDF via pymupdf
  ```
- **Fichier de sortie** : `docs/results/dated_versions.md`.
- **Extrait clé** :
  - `42`, `44`, `73`, `73-4` : **2 rédactions successives chacune** (`1990-04-25`..`1996-07-09` puis `1996-07-10`..NULL pour `42`, `44` ; `1990-04-25`..`1991-12-24` puis `1991-12-25`..NULL pour `73` ; `1991-12-25`..`1996-07-09` puis `1996-07-10`..NULL pour `73-4`).
  - `73-1` : **1 seule version** (`1991-12-25`..NULL, inséré par `loi-91-29`).
  - Toutes les pages PDF citées existent dans `data/raw/F1990017.pdf` (15 p.), `F1991068.pdf` (45 p.), `F1996043.pdf` (24 p.).
  - Critère « >= 3 articles modifiés » : **OUI** (4 articles : `42`, `44`, `73`, `73-4`).

---

## Tâche 4 — Réexécution RAG vs Graphe (`Q008`, `Q010`, `Q012`, `Q016`, `Q018`)

- **Élément du rapport** : Tableau RAG vs graphe sur les 5 questions `dev` combinées/datées et comparaison avec la semaine 4 (`0,600`).
- **Commit vérifié** : `ff4f3de` (`wt_dev`, avec copie de `data/embeddings/bge-m3.npz` et lecture de `data/db/jurideazor.sqlite`).
- **Commandes exécutées** :
  ```powershell
  $env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"; $env:PYTHONPATH="$wt_dev\backend"
  .venv\Scripts\python.exe "$wt_dev\tools\rag_graph_rerun.py" --db "data\db\jurideazor.sqlite" --csv "$wt_dev\data\questions\test_set_v1.csv" --retriever hybrid
  .venv\Scripts\python.exe "$wt_dev\tools\rag_graph_rerun.py" --db "data\db\jurideazor.sqlite" --csv "$wt_dev\data\questions\test_set_v1.csv" --retriever bm25
  git -C "$wt_dev" log -p -- data/questions/test_set_v1.csv data/questions/test_set_v1.dev.json
  ```
- **Fichier de sortie** : `docs/results/rag_graph_week5_rerun.md`.
- **Extrait clé** :
  - Mode `hybrid` (`BM25 + BAAI/bge-m3`) : `Hit@1 = 1.000`, `Hit@5 = 1.000`, `MRR = 1.000`, rangs `[1, 1, 1, 1, 1]` dans les 4 configurations (`baseline`, `+ ontology`, `+ graph`, `+ ontology + graph`).
  - Mode `bm25` : `Hit@1 = 0.800`, `Hit@5 = 1.000`, `MRR = 0.900`, rangs `[1, 1, 2, 1, 1]` dans les 4 configs (`Q012` rang 2 derrière `ordonnance-96-21#6`).
  - `git log -p` : `Q016` (`1991-06-01` → `1998-06-01`) et `Q018` (`1993-03-15` → `1998-03-15`) ont été réannotées dans `2197faa` (`2026-12-11`, PR #75/#81) ; `Q008`, `Q010`, `Q012` sont inchangées.

---

## Tâche 5 — Vérification mécanique des 30 relations et état du graphe

- **Élément du rapport** : Tableau des 30 relations, correspondance textuelle, taux humain, nombre de relations validées en base.
- **Commit vérifié** : `ff4f3de` (`wt_dev`) et `origin/feature/f7-4-relations-check-30` (aucune différence sur `relations_check_30.*`).
- **Commandes exécutées** :
  ```powershell
  git diff origin/feature/f7-4-relations-check-30..origin/dev -- docs/results/relations_check_30.csv docs/results/relations_check_30.md
  python verify_t3_t5.py    # contrôle mécanique de docs/results/relations_check_30.csv
  python inspect_db.py      # SELECT relation_type, status, COUNT(*) FROM text_relation
  ```
- **Extrait clé** :
  - `docs/results/relations_check_30.csv` : **30 lignes**, colonnes `['n', 'subject', 'predicate', 'object', 'source_sentence', 'source_path_line', 'auto_sentence_found', 'auto_object_number_in_sentence', 'correcte', 'remarque']`.
  - Colonne `correcte` : **30/30 vides** (`{ '': 30 }`) → taux de justesse humaine `[NON VÉRIFIÉ : les 30 cases correcte sont vides ; jugement humain requis]`.
  - Contrôle mécanique `source_sentence` dans le fichier source cité : **27/30 réussis** ; **3 échecs** (lignes `18`, `19`, `20` pointant vers les PDF scannés `data/raw/F1994020.pdf` [17 car. extraits] et `data/raw/F1996043.pdf` [23 car. extraits], sans couche texte). De plus, les lignes `23`–`30` citent des lignes du tableau Markdown `docs/results/amendments_1991_1997.md` plutôt que la phrase juridique source brute.
  - Base SQLite `text_relation` : **21 lignes au total**, dont **20 `validated`** (`8 modifies`, `6 completes`, `5 abrogates`, `1 cites`) et **1 `rejected`** (`modifies` doublon `ordonnance-97-03 -> loi-90-11`).

---

## Tâche 6 — Audit F1.5 (filtre de pertinence) et F2.6 (file de relecture)

- **Élément du rapport** : Contribution mesurée vs implémentée de Houcine (`F1.5`, `F2.6`).
- **Commit vérifié** : `ff4f3de` (`wt_dev`).
- **Commandes exécutées** :
  ```powershell
  python check_f1_5.py
  .venv\Scripts\python.exe -m pytest -c "$wt_dev\backend\pyproject.toml" "$wt_dev\backend\tests\f1_collect\test_relevance.py" "$wt_dev\backend\tests\f1_collect\test_collection_pipeline.py" "$wt_dev\backend\tests\f2_structure\test_review_queue.py" -v
  ```
- **Extrait clé** :
  - `data/labels/relevance_eval_set.csv` : **102 textes étiquetés** (`87 non_pertinent` repris de `data/labels/jo_text_inventory.csv` [semaine 3, Anas] + `15 pertinent` assemblés depuis `data/ocr_reference/A1990017_p002.txt` [9] et `data/manifests/loi90-11.manifest.json` [6]). Étiquettes assemblées depuis des sources curées existantes, **pas** générées par LLM, mais **pas** issues d'une nouvelle annotation manuelle de `f1_5_candidates.csv` non plus.
  - Métriques recalculées (identiques à `docs/results/f1_5_relevance_eval.md`) : `TP=15, FP=0, FN=0, TN=87`, `Precision=1.0000`, `Recall=1.0000`, `F1=1.0000`, `Accuracy=1.0000`, bandes `high=15, low=87`, `llm_calls=0` (mots-clés déterministes couvrant exactement ces 102 textes).
  - Tests F1.5 + F2.6 : **18 passed, 0 failed** (`test_relevance.py`: 5, `test_collection_pipeline.py`: 6, `test_review_queue.py`: 7).
  - **Fini et mesuré** : `RelevanceFilter` (F1.5) évalué sur 102 textes et tests unitaires verts ; `ReviewQueue` (F2.6) persistant en SQLite et câblé à l'API (`review_decision`, `boundary_review`). **Implémenté mais non mesuré** : découpage automatique `f1_5_splitter.py` / `collection_pipeline.py` sur nouveaux JO (aucune métrique de précision/rappel sur les candidats extraits par `extract_eval_candidates.py`), et aucun taux d'accord/débit mesuré sur la file `F2.6`.

---

## Tâche 7 — État des tests et du lint (`origin/dev` vs `fix/dev-green-after-f1-f2`)

- **Élément du rapport** : Qualité logicielle et état CI.
- **Commits vérifiés** : `ff4f3de` (`origin/dev`, worktree `wt_dev`) et `a6b5dc7` (`origin/fix/dev-green-after-f1-f2`, worktree `wt_fix_dev_green`).
- **Commandes exécutées** :
  ```powershell
  $env:LLM_MODE="fake"; pytest -c backend/pyproject.toml backend/tests tools/tests
  ruff check backend tools; ruff format --check backend tools
  python tools/check_tags.py; python tools/build_feature_index.py --check
  npm run lint; npm run test; npm run build   # dans frontend/
  ```
- **Résultats exacts** :
  - **`origin/dev` (`ff4f3de`)** :
    - Backend + tools (`pytest`, `LLM_MODE=fake`) : **2053 passed, 3 skipped, 0 failed** (`2056 collected` ; 3 ignorés car `data/raw` / `data/db` absents du worktree : `test_loader_real.py`, `test_real_document.py`, `test_bm25.py`).
    - Lint backend/tools : `ruff check` OK, `ruff format --check` OK (`279 files already formatted`), `check_tags.py` OK, `build_feature_index.py --check` OK.
    - Interface (`vitest run`) : **77 passed, 0 failed** (`18` fichiers de test) ; `eslint .` OK ; `vite build` OK.
  - **`origin/fix/dev-green-after-f1-f2` (`a6b5dc7`)** :
    - Backend + tools (`pytest`, `LLM_MODE=fake`) : **1984 passed, 3 skipped, 0 failed** (`1987 collected`).
    - Lint backend/tools : `ruff check` OK, `ruff format --check` OK (`256 files already formatted`), `check_tags.py` OK, `build_feature_index.py --check` OK.
    - Interface (`vitest run`) : **74 passed, 0 failed** (`18` fichiers de test) ; `eslint .` OK ; `vite build` OK.

---

## Tâche 8 — Vérification des 5 anciens blocages

- **Élément du rapport** : Ce qui avance vs Ce qui bloque (modèle réel `openai/gpt-oss-120b`, `HF_HUB_OFFLINE=1`, copie temporaire `jurideazor_t8.sqlite`).
- **Commits vérifiés** : `ff4f3de` (`origin/dev`) et `84cf1d0` (`origin/fix/f5-3-fraction-numerator`).
- **Commandes exécutées** : `python -u run_t8_blockers.py` et `python check_t8_db.py`.
- **Résultats exacts** :
  1. **Question de suivi (`"What about moral integrity?"` après `"What are the fundamental rights of workers?"`) sur `origin/dev`** : **ÉCHEC (toujours refusée)**. Tour 1 : `answered` (`loi-90-11#5`, `loi-90-11#6`). Tour 2 : `Q0` détecte `follow_up=True` (`method=llm`, 1 appel réel), mais `standalone_question` reste `'What about moral integrity?'`, d'où `Q1` (`in_scope=False`) → `status=refused`, `refusal_reason=out_of_scope` (`closest=['loi-90-11#7', 'constitution-1996-extract#59', 'loi-90-11#84']`).
  2. **Question anglaise art. 52 (`"How does Law 90-11 regulate paid annual leave?"`)** : **RÉUSSITE** sur `origin/dev` (`ff4f3de`) et sur `fix/f5-3-fraction-numerator` (`84cf1d0`) : `status=answered`, `cited=['loi-90-11#52', 'loi-90-11#42']`, `Q7: attempt 1: passed`, `short_answer="Paid annual leave indemnity equals one twelfth of the total remuneration received during the reference year."` (`llm=0`, servi depuis `llm_cache`). Sur la phrase de diagnostic, `extract_numbers` donne `['1/12']` sur `origin/dev` (D-043) et `['12']` sur `84cf1d0`.
  3. **Question datée 1995 sur le congé annuel (`"En 1995, quelle était la durée du congé annuel payé en Algérie ?"`, `as_of_date="1995-01-01"`) sur `origin/dev`** : **TOUJOURS REFUSÉE** (`status=refused`, `refusal_reason=no_result`, `cited=[]`, `Q6: 0 claim(s)`). Les arts. `42` et `44` ont bien une version 1990, mais l'art. `41` (durée de base 2,5 j/mois, plafond 30 j) reste en `consolidated_snapshot` sans `valid_from` et est écarté à la date 1995-01-01 (refus sûr).
  4. **4 textes modificatifs (`loi-91-29`, `decret-legislatif-94-03`, `ordonnance-96-21`, `ordonnance-97-02`)** : **CHARGÉS en base (`is_stub=0`)** : `loi-91-29` (`4` articles), `decret-legislatif-94-03` (`2` articles), `ordonnance-96-21` (`17` articles), `ordonnance-97-02` (`5` articles). Tous portent `flags_json=["ocr_draft"]` (issus de Tesseract OCR dans `data/amending_texts/`, en attente de relecture ligne à ligne).
  5. **Extrait de la Constitution** : voir tâche 9 (`UNVERIFIED ORIGIN`).

---

## Tâche 9 — Constitution et hiérarchie des normes

- **Élément du rapport** : Statut de la Constitution, démo hiérarchie des normes, règlement intérieur.
- **Commit vérifié** : `ff4f3de` (`origin/dev`) + `data/db/jurideazor.sqlite` + `data/raw/SOURCES.md`.
- **Commandes exécutées** : `python check_t8_db.py`, lecture de `data/raw/SOURCES.md` et `docs/results/provenance_check.md`.
- **Faits observés** :
  - **Constitution en base** : uniquement `constitution-1996-extract` (`legal_text.id=1`, `norm_rank=1`, 6 articles `54`–`59`, `snapshot_not_before='1996-12-07'`, page 1 de `loi90-11_1990.pdf` WIPO Lex). Marquée explicitement dans `legal_text.notes` : `"UNVERIFIED ORIGIN: Page 1 of the WIPO Lex PDF (unverified presidential decree 'n° 96438 du 26 Rajab 1417 correspondant au 7 décembre 1996', OCR typo for 96-438). Kept in the corpus marked unverified and excluded from evaluation scoring per D-039."`
  - **PDF Constitution brute (`data/raw/AConsti.pdf`, `FConsti.pdf`)** : `0` article chargé ; empreinte SHA-256 différente des PDF officiels `A2020082.pdf` et `F2020082.pdf` (`docs/results/provenance_check.md`), origine non vérifiée.
  - **Décret (`norm_rank=3`)** : **AUCUN décret (`decret` / `decret_executif` / `decret_presidentiel`) n'est chargé dans `legal_text`** (`decret-legislatif-94-03` a `norm_rank=2`, rang législatif).
  - **Conséquence** : la démonstration de bout en bout de la hiérarchie des normes (Constitution vérifiée + loi + décret) **n'a pas été exécutée** sur le corpus réel car deux sources requises manquent (Constitution vérifiée en vigueur et décret de rang 3).
  - **Règlement intérieur d'entreprise** : `source absente (hors textes publics)`.

---

## Tâche 10 — Qui a fait quoi et partage réel

- **Fichier de sortie** : `docs/results/week5_pr_review_audit.md` (section 3) et rubrique *Qui a fait quoi* de `docs/results/RapportRCR_semaine5.md`.
- **Commit vérifié** : `git log --no-merges origin/dev --since=2026-12-07 --until=2026-12-11` + `git log --reverse` sur chaque chemin modifié.

---

## Contrôle Held-Out (Règle dure n° 4)

- Aucune évaluation `--split heldout` n'a été exécutée.
- Aucun fichier ou ligne de question `heldout` n'a été lu ou inspecté (`data/questions/test_set_v1.heldout.json` non lu ; requêtes `test_set_v1.csv` filtrées sur `Q008, Q010, Q012, Q016, Q018` ou `split != 'heldout'`).

---

## Tâche 11 — Audit de fuite F1.5 et évaluation v2 hors-échantillon (Partie A)

- **Élément du rapport** : Remplacement du score biaisé F1.5 (`1.0000` sur 102 textes) par un audit de fuite et une évaluation gelée une passe sur 48 textes neufs.
- **Gel du code F1.5 avant construction et scorage** :
  - `docs/week5-evidence` base : `9944ab6fcb7428e080b081b7bbc6bbd98bfcb8ff` (depuis `origin/dev` `ff4f3de72e2822f7aab2644f29d20eb6cf6ba43f`).
  - `backend/app/f1_collect/relevance.py` : `8e654c4866d42ed42bce7ec95dcb4ab9e5ced174` (`sha256[:16]=1037a36987390a94`).
  - `prompts/relevance_classify.v1.txt` : `8e654c4866d42ed42bce7ec95dcb4ab9e5ced174` (`sha256[:16]=14852ae56a074f4f`).
  - `backend/app/common/config.py` : `894ab4af5633ba59462d537144a527dd48763de1` (`sha256[:16]=48ba4cace5e8ced9`).
  - `backend/app/f1_collect/f1_5_splitter.py` : `8e654c4866d42ed42bce7ec95dcb4ab9e5ced174` (`sha256[:16]=a95cab98040c906d`).
  - `backend/app/f1_collect/collection_pipeline.py` : `c63eda8abcc9fb6a47f852c62993ee13c928979c` (`sha256[:16]=d69ddb33bde604a3`).
- **Commandes exécutées** :
  ```powershell
  .venv\Scripts\python.exe "...\scratch\leakage_check.py"
  .venv\Scripts\python.exe "...\scratch\gen_f1_5_candidates.py"   # 158 candidats dans data/interim/f1_5_candidates.csv (dont A1990001.pdf p.1-6)
  .venv\Scripts\python.exe "...\scratch\build_eval_v2.py"           # 48 textes dans data/labels/relevance_eval_set_v2.csv
  .venv\Scripts\python.exe -u "...\scratch\score_frozen_once.py"    # scorage unique en mode real (openai/gpt-oss-120b)
  .venv\Scripts\python.exe "...\scratch\write_part_a_docs.py"
  ```
- **Fichiers générés / mis à jour** :
  - `data/labels/relevance_eval_set_v2.csv` (48 lignes : 24 `pertinent`, 24 `non_pertinent` ; 30 FR, 18 AR ; `label_source=ai_proposed`, `human_verified` vide `0/48`).
  - `docs/results/f1_5_relevance_eval_v2.md`
  - `docs/results/f1_5_review_sheet.md` (48 lignes, extraits <= 200 car., colonne `confirmé oui/non` vide).
  - `docs/results/RapportRCR_semaine5.md` (`Ce qui a avancé` = `3832` car. internes / `3863` car. section < `3900`).
- **Faits observés** :
  - **Fuite sur les 102 lignes** : `30/33` signaux de `_EXCLUSION_SIGNALS` (`'07-308'`, `'08-05'`, `'انشاء الوكالة'`, `'انشاء الاركسترا'`, `'الاعوان العاملين'`, etc.), `15/31` `_STRONG_POSITIVE`, `7/12` `_WEAK_POSITIVE` et les 4 règles négatives de `prompts/relevance_classify.v1.txt` proviennent des 102 textes et de `jo_text_inventory.csv` / `jo_inventory_notes.md`.
  - **Scores sur `v2` (48 textes, scorage unique gelé)** : `TP=20, FP=6, FN=4, TN=18`, `Precision=0.7692` (Wilson 95 % `[0.5795, 0.8897]`), `Recall=0.8333` (Wilson 95 % `[0.6415, 0.9332]`), `F1=0.8000`, `Accuracy=0.7917`, bandes `high=22, borderline=5, low=21`, `5` appels LLM réels (`5949` jetons entrée, `437` sortie, `0` erreur, `5/5` justes en zone limite). Erreurs : `6 FP` (`V2-031, V2-032, V2-033, V2-036, V2-043, V2-048` en `keyword_high`) et `4 FN` (`V2-004, V2-013, V2-021, V2-023` en `keyword_low`).
  - **Comparaison ancien jeu (102 textes)** : `TP=15, FP=0, FN=0, TN=87`, `Precision=1.0000` `[0.7961, 1.0000]`, `Recall=1.0000` `[0.7961, 1.0000]`, `F1=1.0000`, `0` appel LLM (`high=15, low=87`).
  - **Critère « >= 20 textes vérifiés à la main »** : **NON ATTEINT** (`human_verified` vide pour les 48 lignes ; relecture humaine en attente).
  - Note d'incident script : la 1re exécution de `score_frozen_once.py` a classé et affiché les 48 lignes et journalisé les 5 appels LLM dans `f1_5_eval_cache.sqlite`, puis a échoué à la lecture de `llm_call_log` (`no such column: prompt_tokens`) ; le script a été corrigé sur la requête `SELECT * FROM llm_call_log` uniquement (sans toucher ni au CSV ni au code F1.5, et en conservant le cache des 5 appels déjà effectués) pour produire `f1_5_v2_score_output.json`.

---

## Tâche 12 — Partie B : Audit des flux de démo UI et plan minimal (`docs/results/demo_flows_plan.md`)

- **Règles respectées** : aucune modification de code produit, seuil, prompt, règle ou composant UI ; aucune lecture de `data/questions/test_set_v1.heldout.json` ni de question `heldout`. Essais exécutés sur une copie temporaire hors dépôt (`scratch/db_demo_ro.sqlite`) en `LLM_MODE=real` (`openai/gpt-oss-120b`), `pipeline_retriever=hybrid`, `HF_HUB_OFFLINE=1`.
- **Constat mécanisme démo (B1)** : `starterQuestions` dans `frontend/src/pages/Home.jsx` (L535–564, clés `starter.q1..q4` dans `fr.json`/`en.json`) + grille `2x2` et accordéon « Plus d'exemples » (`primary: false`) déjà existants dans `frontend/src/components/ask/AskSurface.jsx` (L653–760).
- **Constat capacités (B2)** :
  - (a) Réponse + sources citées : `yes` (`AnswerSheet.jsx`, `CitationTab`).
  - (b) Trace du raisonnement : `partial` (`WorkLog.jsx` Q0–Q8, `DerivationLadder.jsx` Q5, `TimeMachineTab`, `ComparatifTab`, mais pas de vue dédiée du chemin graphe/conflits Q4 hors JSON brut, et sensibilité d'extraction Q1 -> Q5 sur `months_worked` / `working_conditions`).
  - (c) Comparatif modèle seul (LLM seul) : `no` (CLI `baseline` existe dans `llm_gateway.py` L833–954 et `docs/results/llm_alone_baseline.md`, aucune route API ni UI).
  - (d) Abstention hors corpus : `yes` (`TurnOutcomes.jsx` `RefusalCard`, déjà câblé via `starter-4`).
  - (e) Résultats d'évaluation : `partial` (`EvaluationPage` L993–1741 montre métriques, `dev`/`heldout`, comparaison ; mais les 12 runs en DB ont `use_llm=false`, `0` run `heldout`, aucune carte « Limites », et aucune vue de `f1_5_relevance_eval_v2.md` qui reste à `relecture humaine en attente`).
- **Exécutions réelles sur candidats hors held-out (B3)** :
  - `Q031` (`as_of=1993-01-01`) : `answered`, `confidence=medium`, `checks=11/11`, `llm_calls=3`, cite `loi-90-11#42` v1 (`191`, `1990-04-25 -> 1996-07-09`), Q4 `3 addition(s), 0 conflict(s)`.
  - `Q032` (`as_of=None`) : `answered`, `confidence=medium`, `checks=11/11`, `llm_calls=2`, cite `ordonnance-96-21#6` (`216`) + `loi-90-11#42` v2 (`49`, `1996-07-10 -> None`), Q4 `9 addition(s), 0 conflict(s)`.
  - `Q038` (`as_of=1994-03-01`) : `answered`, `confidence=medium`, `checks=11/11`, `llm_calls=3`, cite `loi-90-11#73-4` v1 (`190`, `1991-12-25 -> 1996-07-09`) + `loi-91-29#3` (`209`), Q4 `3 addition(s), 0 conflict(s)`.
  - `Q025` (`as_of=None`) : `answered`, `confidence=medium`, `checks=11/11`, `llm_calls=3`, cite `constitution-1996-extract#57` (`4`), Q4 `8 addition(s), 56 conflict(s); rank_by_norm: ok` (56 paires `Lex superior` rang 1 > rang 2 injectées dans `limitations`).
  - `Q008` exact, `Q012`, `BASELINE_7`, `BASELINE_8`, `Q008_TURN2`, `BASELINE_8_CLARIF` : `needs_clarification` (faits `months_worked` / `working_conditions` non extraits par Q1).
  - `Q008_WITH_FACTS` (*« ... soit 1 mois complet (months_worked = 1) ... »*) : `answered`, `confidence=medium`, `checks=11/11`, `llm_calls=2`, `Q5: 1 rule(s) fired, 0 missing fact(s)` (`annual_leave_monthly_accrual`, `1.0 * 2.5 = 2.5 jours`), `derivation=4` étapes, cite `loi-90-11#43` + `loi-90-11#41`.
  - `Q020` et `Q048` : `refused`, `refusal_reason=out_of_scope`, `llm_calls=1`, `Q4`/`Q5` non atteints.
- **Livrable** : `docs/results/demo_flows_plan.md` (modifications marquées `à valider avant implémentation`).
