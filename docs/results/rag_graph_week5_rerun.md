# RAG vs Graphe — Réexécution Semaine 5 sur Q008, Q010, Q012, Q016, Q018

Exécuté sur `origin/dev` (`ff4f3de`) contre `data/db/jurideazor.sqlite` avec `tools/rag_graph_rerun.py` (`k=10`, sans appel LLM).

## 1. Mode `hybrid` (BM25 + `BAAI/bge-m3` RRF, `HF_HUB_OFFLINE=1`)

Commande :
```powershell
$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"; $env:PYTHONPATH="backend"
python tools/rag_graph_rerun.py --db data/db/jurideazor.sqlite --csv data/questions/test_set_v1.csv --retriever hybrid
```

Sortie brute :

| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected ranks |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `baseline` | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | `[1, 1, 1, 1, 1]` |
| `+ ontology` | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | `[1, 1, 1, 1, 1]` |
| `+ graph` | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | `[1, 1, 1, 1, 1]` |
| `+ ontology + graph` | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | `[1, 1, 1, 1, 1]` |

| Question | as_of_date | Expected | baseline | + ontology | + graph | + ontology + graph |
| --- | --- | --- | --- | --- | --- | --- |
| Q008 | today | loi-90-11#43, loi-90-11#41 | 1 (top: loi-90-11#43) | 1 (top: loi-90-11#43) | 1 (top: loi-90-11#43) | 1 (top: loi-90-11#43) |
| Q010 | today | loi-90-11#46, loi-90-11#47 | 1 (top: loi-90-11#47) | 1 (top: loi-90-11#47) | 1 (top: loi-90-11#47) | 1 (top: loi-90-11#47) |
| Q012 | today | loi-90-11#41, loi-90-11#42 | 1 (top: loi-90-11#42) | 1 (top: loi-90-11#42) | 1 (top: loi-90-11#42) | 1 (top: loi-90-11#42) |
| Q016 | 1998-06-01 | loi-90-11#73-6 | 1 (top: loi-90-11#73-6) | 1 (top: loi-90-11#73-6) | 1 (top: loi-90-11#73-6) | 1 (top: loi-90-11#73-6) |
| Q018 | 1998-03-15 | loi-90-11#143 bis | 1 (top: loi-90-11#143 bis) | 1 (top: loi-90-11#143 bis) | 1 (top: loi-90-11#143 bis) | 1 (top: loi-90-11#143 bis) |

## 2. Mode `bm25` seul

Commande :
```powershell
$env:PYTHONPATH="backend"
python tools/rag_graph_rerun.py --db data/db/jurideazor.sqlite --csv data/questions/test_set_v1.csv --retriever bm25
```

Sortie brute :

| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected ranks |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `baseline` | 0.800 | 1.000 | 1.000 | 1.000 | 0.900 | `[1, 1, 2, 1, 1]` |
| `+ ontology` | 0.800 | 1.000 | 1.000 | 1.000 | 0.900 | `[1, 1, 2, 1, 1]` |
| `+ graph` | 0.800 | 1.000 | 1.000 | 1.000 | 0.900 | `[1, 1, 2, 1, 1]` |
| `+ ontology + graph` | 0.800 | 1.000 | 1.000 | 1.000 | 0.900 | `[1, 1, 2, 1, 1]` |

| Question | as_of_date | Expected | baseline | + ontology | + graph | + ontology + graph |
| --- | --- | --- | --- | --- | --- | --- |
| Q008 | today | loi-90-11#43, loi-90-11#41 | 1 (top: loi-90-11#43) | 1 (top: loi-90-11#43) | 1 (top: loi-90-11#43) | 1 (top: loi-90-11#43) |
| Q010 | today | loi-90-11#46, loi-90-11#47 | 1 (top: loi-90-11#47) | 1 (top: loi-90-11#47) | 1 (top: loi-90-11#47) | 1 (top: loi-90-11#47) |
| Q012 | today | loi-90-11#41, loi-90-11#42 | 2 (top: ordonnance-96-21#6) | 2 (top: ordonnance-96-21#6) | 2 (top: ordonnance-96-21#6) | 2 (top: ordonnance-96-21#6) |
| Q016 | 1998-06-01 | loi-90-11#73-6 | 1 (top: loi-90-11#73-6) | 1 (top: loi-90-11#73-6) | 1 (top: loi-90-11#73-6) | 1 (top: loi-90-11#73-6) |
| Q018 | 1998-03-15 | loi-90-11#143 bis | 1 (top: loi-90-11#143 bis) | 1 (top: loi-90-11#143 bis) | 1 (top: loi-90-11#143 bis) | 1 (top: loi-90-11#143 bis) |

## 3. Comparaison avec la semaine 4 et changements d'annotations

- **Baseline semaine 4 (`docs/results/ontology_graph_retrieval_dev.md`)** : `Hit@1 = 0.600`, `Hit@5 = 0.600`, `MRR = 0.600` dans les 4 configurations (`[1, 1, 1, None, None]`), car `Q016` (`1991-06-01`) et `Q018` (`1993-03-15`) échouaient.
- **Évolution des annotations (`git log -p` sur `data/questions/test_set_v1.csv`)** :
  - `Q008`, `Q010`, `Q012` : **inchangées** depuis la semaine 4.
  - `Q016` et `Q018` : **modifiées** dans le commit `2197faa` (`2026-12-11`, fusionné via PR #75 / PR #81) :
    - `Q016` est passée de `"En juin 1991..."` (`as_of_date = 1991-06-01`) à `"En juin 1998..."` (`as_of_date = 1998-06-01`), parce que l'article `73-6` a été inséré par la loi `91-29` du `1991-12-25` et n'existait pas en juin 1991.
    - `Q018` est passée de `"En 1993..."` (`as_of_date = 1993-03-15`) à `"En 1998..."` (`as_of_date = 1998-03-15`), parce que l'article `143 bis` a été inséré par l'ordonnance `96-21` art. 20 du `1996-07-10` et n'existait pas en 1993.
- **Lecture honnête** : le passage de `0.600` à `1.000` en mode `hybrid` (ou `0.800` / `MRR 0.900` en mode `bm25`) s'explique d'abord par la correction des dates de `Q016` et `Q018` vers `1998` (après l'entrée en vigueur des textes modificatifs et la date de cliché `1997-01-11`). Sur ces 5 questions, les 4 configurations donnent exactement les mêmes rangs : aucun gain de l'ontologie ni du graphe n'est mesuré sur ce sous-ensemble de 5 questions (en revanche, sur les 16 questions `dev` notées de `docs/results/final_eval_report.md`, `hybrid` → `hybrid_ontology` passe de `Hit@1 = 0.562` à `0.625`).
