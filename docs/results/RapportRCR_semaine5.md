**Brique visée**

Graphe de connaissances, suivi temporel des versions, raisonnement et intégration bout en bout (semaine 5)

**État d'avancement**

Léger retard (code, versions datées et tests verts sur `dev`, mais revues croisées PR, jugements humains sur les 30 relations, Constitution vérifiée et décret de rang 3 encore en attente)

**Ce qui a avancé**

```
Détails complets et tableaux bruts : docs/rapport_semaine5_details.md et docs/results/week5_evidence_log.md.

1) Versions datées d'articles réellement modifiés (F3.2, docs/results/dated_versions.md) : 4 articles modifiés (42, 44, 73, 73-4) suivis sur 2 rédactions successives chacun en base SQLite (1990-04-25..1996-07-09 puis 1996-07-10..en vigueur pour 42 et 44 ; 1990-04-25..1991-12-24 puis 1991-12-25..en vigueur pour 73 ; 1991-12-25..1996-07-09 puis 1996-07-10..en vigueur pour 73-4). Art. 73-1 a 1 seule version (inséré en 1991, jamais modifié) ; arts. 22-26 sont abrogés au 12/03/1997. Toutes les pages PDF citées existent dans F1990017.pdf (15 p.), F1991068.pdf (45 p.) et F1996043.pdf (24 p.). Critère « >= 3 articles modifiés » atteint (4 articles).

2) RAG vs graphe réexécuté sur Q008, Q010, Q012, Q016, Q018 (tools/rag_graph_rerun.py, k=10, docs/results/rag_graph_week5_rerun.md) :
- mode hybride (BM25 + bge-m3 hors ligne) : Hit@1 = Hit@5 = MRR = 1,000, rangs [1, 1, 1, 1, 1] dans les 4 configurations (sans expansion, +ontologie, +graphe, +les deux).
- mode BM25 seul : Hit@1 = 0,800, Hit@5 = 1,000, MRR = 0,900, rangs [1, 1, 2, 1, 1] dans les 4 configurations (Q012 au rang 2 derrière ordonnance-96-21#6).
Par rapport à la semaine 4 (0,600), Q016 (1991-06-01 -> 1998-06-01) et Q018 (1993-03-15 -> 1998-03-15) ont été réannotées dans le commit 2197faa (arts. 73-6 et 143 bis absents aux anciennes dates) ; Q008, Q010, Q012 sont inchangées. Aucun gain propre du graphe sur ces 5 questions.

3) Textes modificatifs, graphe et 30 relations : les 4 textes modificatifs (91-29, 94-03, 96-21, 97-02) ne sont plus des coquilles vides : 4, 2, 17 et 5 articles chargés (flags=["ocr_draft"], à relire). En base, text_relation compte 21 lignes dont 20 validées (8 modifies, 6 completes, 5 abrogates, 1 cites) et 1 rejetée. Le tableau de 30 relations (docs/results/relations_check_30.csv, PR #65) passe 27/30 contrôles mécaniques (3 échecs sur PDF scannés sans texte F1994020/F1996043), mais les 30 cases correcte restent vides : taux humain [NON VÉRIFIÉ : jugement humain requis].

4) F1.5 et F2.6 (Houcine, intégration Akram/Anas, éval v2 par agent IA) : l'audit du jeu initial (102 textes, 1,0000, 0 appel LLM) révèle une fuite (30/33 signaux d'exclusion repris des 87 négatifs JO 77/78). Un jeu neuf de 48 textes (24 pertinent, 24 non_pertinent ; 30 FR, 18 AR) a été constitué et pré-étiqueté par l'agent IA (label_source=ai_proposed, human_verified vide : relecture humaine en attente) dans data/labels/relevance_eval_set_v2.csv et scoré une fois sur code gelé (8e654c4) : TP=20, FP=6, FN=4, TN=18, Precision=0,7692 [IC95 0,5795-0,8897], Recall=0,8333 [0,6415-0,9332], F1=0,8000, 5 appels LLM (5/5 justes en zone limite ; 10 erreurs dans les bandes mots-clés). 18/18 tests F1.5+F2.6 verts ; ReviewQueue câblée sans mesure de débit/accord.

5) Outil de calcul, ontologie et refus (Moundji, Akram, Anas) : dispatcher calculator_tool (D-041, PR #66) ; interrupteur ONTOLOGY_INCLUDE_UNVERIFIED (PR #77, défaut D-034 à 0) ; question anglaise art. 52 (« one twelfth ») corrigée et vérifiée au 1er essai sur dev et fix/f5-3-fraction-numerator (PR #76) ; jeu dev étendu à 60 questions au total dans test_set_v1.csv (held-out intact et non lu ni exécuté).

6) Gouvernance, tests et coût : PR #61-#81 fusionnées (0 ouverte) mais 12 PRs signalées dans docs/results/week5_pr_review_audit.md pour auto-fusion ou absence d'approbation croisée. Sur origin/dev (ff4f3de) : 2053 tests backend/outils réussis (3 ignorés sans data/raw ou DB), 77 tests interface (18 fichiers) et lint/build verts. Sur fix/dev-green-after-f1-f2 (a6b5dc7) : 1984 tests backend/outils réussis (3 ignorés), 74 tests interface et lint/build verts. Journal llm_call_log en base : 99 appels réels réussis (156 355 jetons entrée, 34 771 sortie), 62 hits de cache réel.
```

**Ce qui bloque**

```
- Audit des revues PR : sur #61-#81, 12 PRs (#61-#64, #69, #70, #72, #73, #77-#81) ont fusionné sans approbation active d'un autre membre ou avec merger == author (docs/results/week5_pr_review_audit.md).
- Jugement humain des 30 relations : les 30 cases correcte de docs/results/relations_check_30.csv sont vides ([NON VÉRIFIÉ : jugement humain requis]).
- Constitution et décret : constitution-1996-extract reste marquée UNVERIFIED ORIGIN (D-039), AConsti.pdf/FConsti.pdf sont d'origine non vérifiée (0 article chargé), et aucun décret (norm_rank=3) n'est chargé en base. La démo hiérarchie des normes (Constitution + loi + décret) n'est donc pas exécutable sur sources réelles vérifiées. Règlement intérieur d'entreprise : source absente (hors textes publics).
- Ancien blocage suivi : « What about moral integrity ? » après une question sur les droits des travailleurs est toujours refusée (out_of_scope, Q0 condenseur garde la phrase sans contexte).
- Ancien blocage 1995 congé annuel : « En 1995, quelle était la durée du congé annuel payé en Algérie ? » reste refusée (no_result), l'art. 41 restant sans version datée 1990.
- Critère « >= 20 textes vérifiés à la main » pour F1.5 : non atteint à ce stade. Le jeu initial (102 textes, F1=1,0000) souffre de fuite de données. Le nouveau jeu de 48 textes (data/labels/relevance_eval_set_v2.csv, F1=0,8000 sur code gelé) a été construit et étiqueté par l'agent IA (label_source=ai_proposed) avec human_verified vide (0/48) : relecture humaine en attente via docs/results/f1_5_review_sheet.md.
- Les 28 versions d'articles des 4 textes modificatifs (91-29, 94-03, 96-21, 97-02) sont marquées ocr_draft en attente de relecture humaine ligne à ligne.
```

**Ce qui est prévu ensuite**

```
- Décisions et validations humaines avant gel final : revue croisée des PRs signalées, remplissage des 30 jugements correcte dans relations_check_30.csv, décision sur le chargement d'une Constitution officielle vérifiée + d'un décret exécutif (norm_rank=3), validation des rule_card et concepts ontologiques (décision sur ONTOLOGY_INCLUDE_UNVERIFIED).
- Correction du condenseur Q0 sur les suivis elliptiques courts (« What about moral integrity ? ») et chargement éventuel de la rédaction 1990 de l'art. 41.
- Exécution finale unique de l'évaluation sur le jeu held-out gelé après feu vert du Lead (non exécutée ni lue à ce stade).
```

**Résultat à montrer**

```
Résolution de deux blocages majeurs vérifiés en mode réel (openai/gpt-oss-120b) :
1) Versions datées (art. 42, 44, 73, 73-4) : en mode hybride (BM25 + bge-m3) sur les 5 questions Q008, Q010, Q012, Q016, Q018, les 5 articles attendus sortent au rang 1 (Hit@1 = 1,000, MRR = 1,000) après correction des dates de Q016 et Q018 vers 1998.
2) Refus sur fraction anglaise (art. 52) : « How does Law 90-11 regulate paid annual leave? » est désormais acceptée au 1er essai de vérification (Q7) sur dev et fix/f5-3-fraction-numerator, en citant loi-90-11#52 (« one twelfth » apparié à « au douzième ») et loi-90-11#42.
Limite assumée : la question de suivi « What about moral integrity ? » reste refusée (out_of_scope) et la démo hiérarchie des normes (Constitution + loi + décret) n'est pas lancée faute de Constitution vérifiée et de décret de rang 3.
```

**Lien vers une preuve**

```
https://github.com/AkramBFS/qanun/blob/docs/week5-evidence/docs/results/week5_evidence_log.md
(Tableaux associés sur la même branche : docs/results/dated_versions.md, docs/results/rag_graph_week5_rerun.md, docs/results/week5_pr_review_audit.md, docs/results/f1_5_relevance_eval_v2.md, docs/results/f1_5_review_sheet.md)
```

**Lien vers le dépôt ou le dernier commit**

```
https://github.com/AkramBFS/qanun (dev : ff4f3de)
```

**Qui a fait quoi**

*Mohammed Akram BOUFAS*

```
Commits de la semaine (10–11/12) : b6029b4 (F2.4 extracteur de relations, PR #73), 8e654c4, f541e3f (migration 0004 et SQL centralisé), c63eda8 (câblage API collecte F1.5 et revue F2.6, PR #78), 4a02c0e (hydratation corpus, timelines E08/P-001, arabic_loader, D-034), 3ab212e (calibration vérificateur/seuil refus dev, PR #79), 4005b15 (visionneuse PDF, filtre périmètre, langue réponse), 8b51ebd (stretch RDF/SPARQL et éval agentique), 05e829b (41 démos et rapport eval dev final, PR #80), plus fusions PR #65–#81. Partage réel : a repris ou complété des modules initialement écrits par Anas (amendment_text.py, timeline.py, number_extraction.py, art73_loader.py, test_set_v1.csv, tests F3/F5), Houcine (collection_pipeline.py, f1_5_splitter.py, issue_splitter.py, relevance.py, review_queue.py, extract_eval_candidates.py, tests F1.5/F2.6) et Moundji (test_ontology.py, concepts_fr.csv).
```

*Mohamed Elmoundji BOUCENNA*

```
Commits de la semaine (08/12 et 11/12) : f4c3206 (tableau de 30 relations docs/results/relations_check_30.csv/.md, PR #65), 8795b0d (dispatcher calculator_tool whitelisté, tests et D-041, PR #66), 5acbcce (interrupteur ONTOLOGY_INCLUDE_UNVERIFIED, tests et D-042/D-045, PR #77 intégrée via #81), ainsi que l'approbation des PRs #74, #75, #76 d'Anas. Partage réel : ses trois livrables touchent des fichiers initialement créés par Akram (calculator.py, ontology.py, README, DECISIONS.md, FEATURE_INDEX.md). Les 30 jugements humains correcte de relations_check_30.csv restent à remplir.
```

*Anas ALASMAR*

```
Commits de la semaine (09/12 et 11/12) : a7ca19e et e80bc30 (versions datées arts. 73, 73-1, 73-4 et 42, 44 : manifestes vérifiés, art73_loader.py, docs/results/articles_*.md, PR #67 et #68), 8a562fe/815c887/2ff51c9/cd02c5c (tools/rag_graph_rerun.py et rerun daté, PR #69), c12297c (jeu 30->40 questions, PR #70), a6b5dc7 (réparation CI dev après F1.5/F2.6, PR #74), 2197faa (synchro 60 questions et dates Q016/Q018, PR #75), 84cf1d0 (fraction « one » devant ordinal/tiers/quart/demi, PR #76). Partage réel : a touché des fichiers initialement créés par Akram (repository.py, routes.py, test_questions.py, test_set_v1.*.json, leave_refusal_diagnosis.md, CONTRATS/DECISIONS/FEATURE_INDEX) et par Houcine (réparation CI sur collection_pipeline.py, relevance.py, review_queue.py, issue_splitter.py).
```

*Houcine SOUKI (GitHub : Souki-houcine-dev12 / zinousouki5-code)*

```
Commits de la semaine (10/12 ; hors fenêtre, le 05/12 sur feature/F1 : 7ba48d1 et eb1a162) : 664059f et 3b6acaa (PR #71 : issue_splitter.py, jo_index.py, layout.py, ocr.py, metadata.py, tree.py, validation.py, prompts/relevance_classify.v1.txt et tests) ; 94d0121 (intégrée via PR #72 : collection_pipeline.py, f1_5_splitter.py, relevance.py, review_queue.py, migration 0003, extract_eval_candidates.py, data/labels/relevance_eval_set.csv, docs/results/f1_5_relevance_eval.md). Fini et mesuré : filtre F1.5 (1,0000 sur 102 textes initiaux biaisés par fuite ; F1=0,8000 sur 48 nouveaux textes pré-étiquetés par l'agent IA, relecture humaine en attente ; 18/18 tests F1.5/F2.6 verts) et persistance ReviewQueue F2.6. Implémenté mais non mesuré : découpage f1_5_splitter.py / collection_pipeline.py sur nouveaux JO et métriques humaines sur la file F2.6. Partage réel : a touché ocr.py, review_queue.py, test_headings.py, test_contracts.py, prompts/README.md (créés par Akram) ; Akram et Anas ont ensuite corrigé l'intégration API/SQLite/CI (8e654c4, c63eda8, a6b5dc7).
```

**Outils d'IA**

```
Akram : Gemini (Antigravity) et Claude (revue/consignes) ; relecture humaine et vérification directe par commandes cette semaine.
Agent IA (Gemini 4 Hydrogen dans Antigravity) : audit de fuite F1.5, constitution et pré-étiquetage (label_source=ai_proposed, human_verified vide : relecture humaine en attente) des 48 textes de data/labels/relevance_eval_set_v2.csv, scorage unique sur code gelé (docs/results/f1_5_relevance_eval_v2.md) et fiche de relecture (docs/results/f1_5_review_sheet.md).
Anas : Claude Code (transcription initiale des manifestes relue et confirmée par Anas contre les images JO le 09/12).
Moundji : [NON VÉRIFIÉ pour la semaine 5 : non déclaré dans les commits/docs ; semaine 4 : Gemini dans Antigravity].
Houcine : [NON VÉRIFIÉ pour la semaine 5 : non déclaré dans les commits/docs ; semaine 4 : Antigravity/Gemini + ChatGPT].
Modèle commun du système : openai/gpt-oss-120b via Groq (mode fake dans les tests CI).
```

**Question pour l'enseignant**

```
Le jeu dev et le corpus incluent désormais les versions datées de 4 articles modifiés (42, 44, 73, 73-4) et les 4 textes modificatifs (marqués ocr_draft). Pour la démo de hiérarchie des normes (Constitution + loi + décret), l'extrait constitutionnel actuel restant non vérifié et aucun décret (norm_rank=3) n'étant encore chargé, attendez-vous un chargement complet d'un décret exécutif et de la Constitution 2020 officielle avant la soutenance finale ?
```

**Note pour l'enseignant**

```
Toutes les preuves brutes, commandes, commits et alertes de revue sont consignées sur la branche docs/week5-evidence (docs/results/week5_evidence_log.md). Les 30 jugements humains de relations_check_30.csv et la revue croisée des 12 PRs signalées sont laissés explicitement à la validation de l'équipe sans être remplis automatiquement.
```
