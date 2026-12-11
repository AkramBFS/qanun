# Audit Git, PR et Répartition réelle (Semaine 5 : 2026-12-07 au 2026-12-11)

`origin/dev` HEAD au moment de l'audit : `ff4f3de72e2822f7aab2644f29d20eb6cf6ba43f` (2026-12-11 20:10:51 +0100).

## 1. Correspondance des auteurs (Git + GitHub)

| Membre | Identités Git (`name <email>`) | Login GitHub |
| --- | --- | --- |
| **Mohammed Akram BOUFAS** | `Mohammed Akram Boufas`, `Mohamed Akram Boufas` `<mohammed_akram.boufas@univ-constantine2.dz>` | `AkramBFS` |
| **Mohamed Elmoundji BOUCENNA** | `moundjiboucenna` `<mohamedelmoundjiboucenna@gmail.com>` | `moundjiboucenna` |
| **Anas ALASMAR** | `AnasGT` `<anasalasmar10@gmail.com>` | `AnasGT` |
| **Houcine SOUKI** | `Souki-houcine-dev12` `<zinousouki5@gmail.com>` | `zinousouki5-code` |

## 2. Audit des Pull Requests (#61–#81 ; 0 PR ouverte)

Aucune PR n'est ouverte (`gh pr list --state open` → `[]`). Règle auditée : toute PR où `mergedBy == author` ou sans revue `APPROVED` d'un membre distinct de l'auteur est signalée pour action humaine.

| PR | État | Branche (`head`) | Auteur | Fusionnée par (`mergedBy`) | Revues | Alerte / Action humaine |
| ---: | --- | --- | --- | --- | --- | --- |
| `#61` | MERGED | `feature/f2-5-f4-5-ontology-graph` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#62` | MERGED | `feature/f5-4-rule-cards` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#63` | MERGED | `feature/f7-2-stage4-compliance` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#64` | MERGED | `feature/f6-stage5-interface-fixes` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#65` | MERGED | `feature/f7-4-relations-check-30` | `moundjiboucenna` | `AkramBFS` | `AkramBFS: APPROVED` | OK (approuvée par Akram) |
| `#66` | MERGED | `feature/f5-4-calculator-tool` | `moundjiboucenna` | `AkramBFS` | `AkramBFS: APPROVED` | OK (approuvée par Akram) |
| `#67` | MERGED | `feature/f3-2-articles-73-versions` | `AnasGT` | `AkramBFS` | `AkramBFS: COMMENTED, APPROVED` | OK (approuvée par Akram) |
| `#68` | MERGED | `feature/f3-2-articles-42-44-versions` | `AnasGT` | `AkramBFS` | `AkramBFS: DISMISSED, APPROVED` | OK (approuvée par Akram) |
| `#69` | MERGED | `feature/f4-6-rag-graph-dated-rerun` | `AnasGT` | `AkramBFS` | `AkramBFS: DISMISSED` | **ALERTE** : aucune approbation active (`DISMISSED`) |
| `#70` | MERGED | `feature/f7-1-testset-40` | `AnasGT` | `AkramBFS` | `AkramBFS: COMMENTED` | **ALERTE** : aucune approbation (`COMMENTED` uniquement) |
| `#71` | MERGED | `houcine-f1-f2-integration-audit` | `zinousouki5-code` | `AkramBFS` | `zinousouki5-code: COMMENTED`, `AkramBFS: APPROVED` | OK (approuvée par Akram) |
| `#72` | MERGED | `fix/f1-f2-integration-audit` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation (contient le commit `94d0121` de Houcine) |
| `#73` | MERGED | `fix/f2-4-relation-extractor-gaps` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#74` | MERGED | `fix/dev-green-after-f1-f2` | `AnasGT` | `AkramBFS` | `moundjiboucenna: APPROVED` | OK (approuvée par Moundji ; fusionnée dans #81) |
| `#75` | MERGED | `feature/f7-1-testset-sync` | `AnasGT` | `AkramBFS` | `moundjiboucenna: APPROVED` | OK (approuvée par Moundji ; fusionnée dans #81) |
| `#76` | MERGED | `fix/f5-3-fraction-numerator` | `AnasGT` | `AkramBFS` | `moundjiboucenna: APPROVED` | OK (approuvée par Moundji ; fusionnée dans #81) |
| `#77` | MERGED | `feature/f4-4-ontology-policy-w5` | `moundjiboucenna` | `AkramBFS` | `[]` | **ALERTE** : 0 approbation d'un autre membre (intégrée dans #81) |
| `#78` | MERGED | `feature/m1-stabilize-schema-collect-review` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#79` | MERGED | `feature/m2-corpus-versions-reasoning` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#80` | MERGED | `feature/m3-ui-stretch-demos-eval` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |
| `#81` | MERGED | `feature/integrate-moundji-anas` | `AkramBFS` | `AkramBFS` | `[]` | **ALERTE** : `merger == author` et 0 approbation d'un autre membre |

## 3. Commits de la semaine (2026-12-07 au 2026-12-11, hors fusions) et partage réel

### Mohammed Akram BOUFAS
- `b6029b4` (2026-12-10, PR #73) : `backend/app/f2_structure/relation_extractor.py`, `backend/app/f3_versions/amendment_parser.py`, `backend/app/f3_versions/amendment_text.py`, `backend/tests/f2_structure/test_relation_extractor.py`, `docs/FEATURE_INDEX.md`.
  - *Partage réel* : touche `amendment_text.py` et `test_relation_extractor.py` (créés par Anas le 29/11).
- `8e654c4` (2026-12-11, PR #78) : stabilisation CI, tags, prompts UTF-8, `tools/smoke.py`, nettoyage PR #72 (27 fichiers).
  - *Partage réel* : touche `collection_pipeline.py`, `f1_5_splitter.py`, `issue_splitter.py`, `relevance.py`, `review_queue.py`, `extract_eval_candidates.py`, `test_collection_pipeline.py`, `test_jo_index.py`, `test_review_queue.py`, `prompts/relevance_classify.v1.txt` (créés par Houcine).
- `f541e3f` (2026-12-11, PR #78) : migration `0004_schema_completion.sql`, centralisation SQL dans `repository.py` (15 fichiers).
  - *Partage réel* : touche `art73_loader.py` (créé par Anas le 09/12).
- `c63eda8` (2026-12-11, PR #78) : câblage API de collecte (`collection_pipeline.py`, `deps.py`, `routes.py`) et tests F2.6 (11 fichiers).
  - *Partage réel* : touche `collection_pipeline.py`, `test_collection_pipeline.py`, `test_review_queue.py` (créés par Houcine le 10/12).
- `4a02c0e` (2026-12-11, PR #79) : hydratation corpus, timelines E08/P-001, chargeur arabe `arabic_loader.py`, politique `D-034` (21 fichiers).
  - *Partage réel* : touche `timeline.py`, `test_apply_relation.py`, `test_version_manager.py`, `test_relation_extractor.py` (créés par Anas) et `test_ontology.py`, `concepts_fr.csv` (créés par Moundji).
- `3ab212e` (2026-12-11, PR #79) : calibration du vérificateur (fractions), calculateur, seuil de refus `dev` (18 fichiers).
  - *Partage réel* : touche `number_extraction.py`, `test_number_extraction.py`, `test_verifier.py`, `test_set_v1.csv` (créés par Anas).
- `4005b15` (2026-12-11, PR #80) : endpoint/visionneuse PDF fac-similé, filtre de périmètre structuré, langue de réponse, recherche d'articles (20 fichiers).
- `8b51ebd` (2026-12-11, PR #80) : export RDF/SPARQL (`rdf_export.py`) et comparaison chaîne simple vs boucle agentique (`agentic_experiment.py`, 9 fichiers).
- `05e829b` (2026-12-11, PR #80) : 41 démos de fonctionnalités, `docs/results/final_eval_report.md`, `docs/results/corpus_stats.md` et documentation (24 fichiers).

### Anas ALASMAR
- `a7ca19e` (2026-12-09, PR #67) : `backend/app/f3_versions/art73_loader.py`, `data/manifests/loi-90-11-art73.verified.json`, `docs/results/articles_73_versions.md`, `repository.py`, `test_art73_loader.py`, `CONTRACTS.md`, `FEATURE_INDEX.md`.
  - *Partage réel* : touche `repository.py`, `CONTRACTS.md`, `FEATURE_INDEX.md` (créés par Akram).
- `e80bc30` (2026-12-09, PR #68) : `data/manifests/loi-90-11-art42-44.verified.json`, `docs/results/articles_42_44_versions.md`, `test_art42_44_manifest.py`.
- `8a562fe`, `815c887`, `2ff51c9`, `cd02c5c` (2026-12-09, PR #69) : `tools/rag_graph_rerun.py`, `tools/tests/test_rag_graph_rerun.py`, `docs/results/rag_graph_dated_rerun.md`.
- `c12297c` (2026-12-09, PR #70) : `data/questions/test_set_v1.csv` (30 → 40 questions), `backend/tests/f7_eval/test_questions.py`.
  - *Partage réel* : touche `test_questions.py` (créé par Akram le 25/11).
- `a6b5dc7` (2026-12-11, PR #74 / #81) : réparation CI `dev` après fusions F1.5/F2.6 (18 fichiers).
  - *Partage réel* : touche `routes.py`, `test_endpoints.py`, `test_migrate.py`, `test_api_contract.py`, `f2_structure/review_queue.py`, `test_contracts.py`, `CONTRACTS.md`, `FEATURE_INDEX.md`, `er.mmd` (créés par Akram) et `collection_pipeline.py`, `f1_5_splitter.py`, `issue_splitter.py`, `relevance.py`, `f1_collect/review_queue.py`, `extract_eval_candidates.py`, `test_collection_pipeline.py`, `test_jo_index.py`, `test_review_queue.py` (créés par Houcine).
- `2197faa` (2026-12-11, PR #75 / #81) : synchronisation jeu de test à 60 questions et correction des dates de `Q016`/`Q018` (`test_set_v1.csv`, `test_set_v1.dev.json`, `test_set_v1.heldout.json`, `articles_73_versions.md`, `rag_graph_dated_rerun.md`, `testset_v1_report.md`).
  - *Partage réel* : touche `test_set_v1.dev.json`, `test_set_v1.heldout.json`, `testset_v1_report.md` (créés par Akram le 25/11).
- `84cf1d0` (2026-12-11, PR #76 / #81) : lecture de `"one"` devant fraction anglaise (`number_extraction.py`, `test_number_extraction.py`, `FEATURE_INDEX.md`, `leave_refusal_diagnosis.md`).
  - *Partage réel* : touche `FEATURE_INDEX.md` et `leave_refusal_diagnosis.md` (créés par Akram).

### Mohamed Elmoundji BOUCENNA
- `f4c3206` (2026-12-08, PR #65) : `docs/results/relations_check_30.csv`, `docs/results/relations_check_30.md`.
- `8795b0d` (2026-12-08, PR #66) : `backend/app/f5_reasoning/calculator.py` (dispatcher `calculator_tool`), `test_calculator.py`, `f5_reasoning/README.md`, `DECISIONS.md` (`D-041`), `FEATURE_INDEX.md`.
  - *Partage réel* : touche `calculator.py`, `f5_reasoning/README.md`, `DECISIONS.md`, `FEATURE_INDEX.md` (créés par Akram).
- `5acbcce` (2026-12-11, PR #77 / #81) : `backend/app/f4_retrieval/ontology.py` (interrupteur `ONTOLOGY_INCLUDE_UNVERIFIED`), `test_ontology.py`, `f4_retrieval/README.md`, `DECISIONS.md`, `FEATURE_INDEX.md`.
  - *Partage réel* : touche `ontology.py`, `f4_retrieval/README.md`, `DECISIONS.md`, `FEATURE_INDEX.md` (créés par Akram).

### Houcine SOUKI
- *(Pour mémoire fin semaine 4, 2026-12-05, sur branche `feature/F1`, hors fenêtre Dec 7–11 : `7ba48d1` F2.6 review queue et `eb1a162` F1.5 collection pipeline.)*
- `664059f` (2026-12-10, PR #71) : `issue_splitter.py`, `jo_index.py`, `layout.py`, `ocr.py`, `metadata.py`, `tree.py`, `validation.py`, `test_ocr.py`, `test_headings.py`, `prompts/README.md`.
  - *Partage réel* : touche `ocr.py`, `test_ocr.py`, `test_headings.py`, `prompts/README.md` (créés par Akram).
- `3b6acaa` (2026-12-10, PR #71) : `test_issue_splitter.py`, `test_jo_index.py`, `test_metadata.py`, `test_validation.py`, `prompts/relevance_classify.v1.txt`.
- `94d0121` (2026-12-10, intégrée via PR #72 ouverte/fusionnée par Akram) : `collection_pipeline.py`, `f1_5_splitter.py`, `relevance.py`, `f1_collect/review_queue.py`, `f2_structure/review_queue.py`, `0003_review_queue.sql`, `extract_eval_candidates.py`, `test_collection_pipeline.py`, `test_contracts.py`, `test_review_queue.py`, `data/labels/relevance_eval_set.csv`, `docs/results/f1_5_relevance_eval.md` (+ artefacts `backend/.coverage`, `backend/requirements-current.txt`).
  - *Partage réel* : touche `f2_structure/review_queue.py` et `test_contracts.py` (créés par Akram le 14/11). Les corrections d'intégration API/SQLite/CI ont ensuite été effectuées par Akram (`8e654c4`, `c63eda8`) et Anas (`a6b5dc7`).
