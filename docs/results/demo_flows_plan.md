# Plan minimal des flux de démonstration UI (Partie B — Enquête & Plan)

> **Statut : En attente de validation (`à valider avant implémentation`).** Aucun fichier UI, prompt, seuil ou code produit n'a été modifié. Tous les essais ci-dessous ont été exécutés sur des copies en lecture seule de `data/db/jurideazor.sqlite` avec `LLM_MODE=real` (`openai/gpt-oss-120b`), `pipeline_retriever=hybrid` (`BAAI/bge-m3` hors-ligne), exclusivement sur des questions hors held-out (`test_set_v1.dev.json` et `data/questions/baseline_questions.txt`).

---

## B1 · Mécanisme existant des boutons de démo

- **Définition des entrées** : `frontend/src/pages/Home.jsx` (lignes `535–564`) définit le tableau `starterQuestions` contenant `4` objets `{ id, label, prompt, asOf, primary }` alimentés par les clés i18n `starter.q1.*` à `starter.q4.*` dans `frontend/src/i18n/fr.json` et `en.json` (lignes `739–746`).
- **Rendu & déclenchement** : `frontend/src/components/ask/AskSurface.jsx` (lignes `653–760`) affiche sous le champ de saisie :
  1. une grille `2×2` (`primaryExamples`, max 4 éléments avec `primary !== false`), et
  2. un accordéon déjà intégré *« Plus d'exemples »* (`extraExamples`, tous les éléments avec `primary === false`).
  Un clic appelle `handlePickExample(dq)` → `onSelectDemoQuestion(dq)` (`Home.jsx` lignes `1146–1149`) → `submitPrompt(dq.prompt, dq.asOf || null)`, qui fixe la date `as_of` si fournie et envoie la requête vers `POST /api/ask/stream` (et apparaît aussi dans la palette `CommandPalette`, `Home.jsx` ligne `1424`).
- **Comment ajouter un scénario de démo** : ajouter une entrée `{ id, label, prompt, asOf, primary: false }` dans `starterQuestions` (`Home.jsx`) avec ses clés i18n dans `fr.json`/`en.json` — sans nouveau composant.

---

## B2 · Vérification des 5 capacités attendues (état actuel du code)

| Capacité (guide enseignant) | Affichée aujourd'hui ? | Preuve (fichier et ligne, ou observation réelle) | Plus petit changement nécessaire si ≠ yes |
| --- | --- | --- | --- |
| **(a) Réponse du système + sources citées** | **yes** | `AnswerSheet.jsx` L329–582 (`short_answer`, exposants `ClaimMarker`, explication, articles cités triés par rang) ; clic ouvre `CitationTab` (`WorkbenchTabs.jsx` L42–360) avec passage surligné et référence JO. Vérifié en réel sur `Q031`, `Q032`, `Q038`, `Q025`. | Aucun (`starterQuestions` suffit). |
| **(b) Trace du raisonnement** *(règle, chemin graphe, versions et conflits)* | **partial** | `WorkLog.jsx` L27–634 affiche `Q0..Q8` et le calcul Q5 (`DerivationLadder.jsx` L16–224 si Q5 déclenche une règle). `TimeMachineTab` (L429–840) et `ComparatifTab` (L841–1123) montrent versions et diff. **Manques** : (1) `Q4` n'affiche ni chemin graphe ni ajouts/conflits autrement qu'en JSON brut replié (`WorkLog.jsx` L622–630) et puces dans `limitations` (`AnswerSheet.jsx` L601) ; (2) le graphe `GraphePage.jsx` est global au corpus, pas par question ; (3) en réel, `Q008` / `BASELINE_7` / `BASELINE_8` s'arrêtent en `needs_clarification` si Q1 n'extrait pas le fait exact (`months_worked=1` / `working_conditions=normal`). | **Small** (`WorkLog.jsx`) : ajouter un rendu structuré `stage.id === 'Q4'` dans `StageDetailInline` (ajouts graphe cliquables + conflits dédupliqués). *(Option zéro-code : ouvrir Q4 → « Détails de l'étape »).* |
| **(c) Comparaison avec le modèle seul (LLM seul)** | **no** | `llm_gateway.py` L833–954 fournit uniquement le CLI `baseline` (`docs/results/llm_alone_baseline.md`, 8 questions hors-RAG). `backend/app/api/routes.py` et `frontend/src/` n'ont aucun endpoint ni vue de comparaison LLM-seul vs système. | **Small** (moins cher) : afficher dans `AnswerSheet.jsx` un panneau repliable *« Comparer au LLM seul »* lisant les réponses réelles déjà enregistrées de `llm_alone_baseline.md` (ou **Medium** : endpoint live `POST /api/ask/baseline` + onglet UI). |
| **(d) Question hors corpus → abstention visible** | **yes** | `TurnOutcomes.jsx` L185–320 (`RefusalCard`) affiche badge `out_of_scope` / `no_result` / `unverified`, explication et `closest_articles` examinés. Déjà câblé sur `starter-4` (`Home.jsx` L558–563) et vérifié en réel sur `Q020` et `Q048`. | Aucun (`starterQuestions` suffit). |
| **(e) Résultats d'évaluation** *(questions neuves, métriques numériques, limites)* | **partial** | `AtelierPages.jsx` (`EvaluationPage`, L993–1741) affiche `Hit@1/@3/@5`, `MRR`, `Citation validity`, `Refusal accuracy`, filtres `dev` / `heldout` (questions neuves), détail par question et comparaison entre deux runs. **Manques** : (1) les 12 runs enregistrés dans `qa_run` sont tous `dev` avec `use_llm=false` (0 run `heldout`, donc `Citation validity` / `Refusal accuracy` = « Non calculable ») ; (2) aucun encart **Limites** ; (3) aucune vue pour `docs/results/f1_5_relevance_eval_v2.md` (`48` textes, `F1=0.8000`, `5` appels LLM), distincte de l'abstention QA et actuellement **`relecture humaine en attente`** (`human_verified` vide `0/48`). | **Small** (`AtelierPages.jsx`) : ajouter un bloc statique *« Limites connues & Évaluation F1.5 (collecte JO ≠ abstention QA) »* avec badge explicite **`relecture humaine en attente (0/48)`**, et exécuter 1 run `qa_run` `use_llm=true` quand décidé par l'équipe. |

---

## B3 · Meilleurs exemples de démo (hors held-out, observés en réel)

Aucune question seule du jeu `dev` ne déclenche à la fois une règle Q5, un changement de version datée, un conflit de normes et une abstention. Le **plus petit ensemble couvrant toutes les capacités** sur du matériel non held-out (`test_set_v1.dev.json` + `baseline_questions.txt` / `llm_alone_baseline.md`) est composé de **1 paire datée + 1 question de conflit/calcul + 1 hors-corpus** :

1. **Version datée + Time Machine + Comparatif (`Q031` vs `Q032`, `loi-90-11#42`)** :
   - **`Q031`** (`as_of="1993-01-01"`) : *« En 1993, je travaillais dans le Sud. À combien de jours de congé supplémentaire avais-je droit au minimum ? »*
     - **Sortie réelle** : `status=answered`, `confidence=medium`, `11/11` vérifications Q7, `3` appels LLM.
     - `short_answer` : *« Dans le Sud, vous avez droit à un congé supplémentaire d'au moins dix (10) jours par année de travail. »*
     - `cited` : `loi-90-11#42` (`version_id=191`, `1990-04-25 -> 1996-07-09`), `explanation` signale *« Une version plus récente de l'article 42 de la loi n° 90-11 existe. »*, `Q4` : `3 addition(s), 0 conflict(s); rank_by_norm: ok`. Ouvre directement `TimeMachineTab` + `ComparatifTab` (v1 `191` vs v2 `49`).
   - **`Q032`** (`as_of=None`, aujourd'hui) : *« Aujourd'hui, qui fixe les modalités d'octroi du congé supplémentaire des travailleurs des wilayas du Sud ? »*
     - **Sortie réelle** : `status=answered`, `confidence=medium`, `11/11` checks, `2` appels LLM.
     - `short_answer` : *« Ce sont les conventions ou accords collectifs qui fixent les modalités d’octroi du congé supplémentaire des travailleurs des wilayas du Sud. »*
     - `cited` : `ordonnance-96-21#6` (`version_id=216`, `1996-07-10 -> None`), `loi-90-11#42` (`version_id=49`, `1996-07-10 -> None`), `Q4` : `9 addition(s), 0 conflict(s)`.
2. **Conflit hiérarchique Q4 (`Constitution` rang 1 > `Loi`/`Ordonnance` rang 2) (`Q025`)** :
   - **`Q025`** (`as_of=None`) : *« Est-ce que la grève est permise dans tous les secteurs, même la défense nationale ? »*
     - **Sortie réelle** : `status=answered`, `confidence=medium`, `11/11` checks, `3` appels LLM, `cited` : `constitution-1996-extract#57` (`version_id=4`).
     - `Q4` : `8 addition(s), 56 conflict(s); rank_by_norm: ok`, `limitations` contient `56` notes `Hiérarchie des normes : constitution-1996-extract#54..57 prévaut sur loi-90-11 / ordonnance-* / decret-legislatif-94-03` (`Lex superior`). *(Limite observée : aucun conflit sémantique entre lois de même rang n'existe dans la base, et `rank_by_norm` émet toutes les paires rang 1 vs rang 2 récupérées).*
3. **Règle activée + calcul Q5 (`annual_leave_monthly_accrual`) + comparatif LLM seul** :
   - **`Q008`** exact (*« J’ai travaillé quatre semaines, combien de jours de congé ai-je gagnés ? »*) s'est arrêté en `needs_clarification` (`missing_facts: ['months_worked']`), tout comme `Q012`, `BASELINE_7`, `BASELINE_8` et même un tour 2 *« months_worked: 1 mois »*.
   - **Formulation explicite testée (`Q008_WITH_FACTS`)** : *« J’ai travaillé quatre semaines, soit 1 mois complet (months_worked = 1), combien de jours de congé ai-je gagnés ? »* → **`status=answered`**, `confidence=medium`, `11/11` checks, `2` appels LLM, **`Q5: 1 rule(s) fired, 0 missing fact(s)`**, `derivation` (`4` étapes : `months_worked=1` → `annual_leave_monthly_accrual` → `1.0 * 2.5 = 2.5 jours` → `2.5 jours calendaires`), `cited` : `loi-90-11#43` + `loi-90-11#41`.
   - Pour **(c) LLM seul**, `docs/results/llm_alone_baseline.md` (#8, *« Combien de jours de conge ai-je par an en Algerie ? »*) contient déjà une vraie réponse LLM-seul erronée (*« Article 81 … au moins 30 jours ouvrables »* au lieu de `loi-90-11#41` `2,5 jours/mois` et `30 jours calendaires` maximum), mais en l'état la question brute `#8` donne `needs_clarification` dans notre pipeline avant calcul Q5.
4. **Hors corpus / Abstention (`Q020` ou `starter-4`)** :
   - **`Q020`** : *« Je travaille en France, combien de jours de congé payé ai-je par an ? »* → `status=refused`, `refusal_reason=out_of_scope`, `1` appel LLM, `Q4`/`Q5` non atteints, `closest_articles` = `[loi-90-11#52, #42, #41]`. (`Q048` sur l'héritage produit également `refused / out_of_scope`).

---

## B4 · Modifications proposées (uniquement pour `partial` et `no`)

Toutes les modifications suivantes sont **`à valider avant implémentation`** :

1. **Boutons démo additionnels — `à valider avant implémentation`** *(extension mineure des boutons existants)*
   - **Fichiers** : `frontend/src/pages/Home.jsx` (`starterQuestions`), `frontend/src/i18n/fr.json`, `frontend/src/i18n/en.json`.
   - **Changement** : ajouter `Q032`, `Q025` et un exemple de calcul Q5 en `primary: false` dans « Plus d'exemples » (en conservant `Q031` daté et `Q020`/`starter-4` hors-périmètre).
   - **Taille** : `small`.

2. **Capacité (b) Trace Q4 graphe & conflits — `à valider avant implémentation`**
   - **Fichiers** : `frontend/src/components/turn/WorkLog.jsx` (`StageDetailInline`), `frontend/src/i18n/fr.json`, `frontend/src/i18n/en.json`.
   - **Changement** : ajouter un rendu lisible `stage.id === 'Q4'` affichant les articles ajoutés par le graphe (`graph_additions` cliquables) et le résumé dédupliqué de `conflicts` / `rank_by_norm` sans devoir ouvrir le JSON brut.
   - **Taille** : `small`.

3. **Capacité (c) Comparatif LLM seul vs Système — `à valider avant implémentation`**
   - **Option retenue recommandée (cheapest)** : charger les paires déjà générées de `docs/results/llm_alone_baseline.md` dans un petit panneau repliable *« Comparer au LLM seul »* dans `frontend/src/components/turn/AnswerSheet.jsx` (fichier statique JSON côté frontend + libellés i18n, `0` appel LLM supplémentaire). **Taille** : `small`.
   - **Alternative live** : exposer `POST /api/ask/baseline` dans `backend/app/api/routes.py` + `schemas.py` via `_baseline_request` et bouton dédié dans `AnswerSheet.jsx`. **Taille** : `medium`.

4. **Capacité (e) Limites & Évaluation F1.5 sur `EvaluationPage` — `à valider avant implémentation`**
   - **Fichiers** : `frontend/src/components/pages/AtelierPages.jsx` (`EvaluationPage`), `frontend/src/i18n/fr.json`, `frontend/src/i18n/en.json` (+ données statiques issues de `docs/results/f1_5_relevance_eval_v2.md`).
   - **Changement** : ajouter un encart *« Limites connues du système »* et un tableau synthétique séparé *« Filtre de pertinence F1.5 (collecte JO, ≠ abstention QA) »* affichant les scores réels (`48` textes, `P=0.7692`, `R=0.8333`, `F1=0.8000`, `5` appels LLM vs `102` lignes `1.0`) avec le statut explicite **`relecture humaine en attente (0/48 vérifiés)`**. Compléter hors code par un run `dev` avec `use_llm=true` dans `qa_run` avant le jury.
   - **Taille** : `small`.
