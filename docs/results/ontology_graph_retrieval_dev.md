# Ontology & Graph Retrieval Comparison on Combined and Dated DEV Questions (Stage 2)

Measured offline (`k=10`, `HF_HUB_OFFLINE=1`, `0` LLM calls) against `data/db/jurideazor.sqlite` on the **5** `combined` and `dated` questions in `qa_test` (`split='dev'`): `Q008`, `Q010`, `Q012`, `Q016`, `Q018`.

## Summary Table (`k=10`, `n=5`)

| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected Ranks |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `baseline` (`HybridRetriever` BM25 + BGE-M3) | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |
| `+ ontology` (`OntologyService.expand` + Hybrid) | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |
| `+ graph` (Hybrid + `GraphService.expand` + `rank_by_norm`) | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |
| `+ ontology + graph` (Q2 + Q3 + Q4) | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |

**Measured delta:** `0.000` gain across Hit@1, Hit@3, Hit@5, Hit@10, and MRR.

## Per-Question Results

| Question | Level | `as_of_date` | Expected refs | Baseline rank | `+ ontology` rank & terms | `+ graph` rank & additions | `+ ontology + graph` rank |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `Q008` | `combined` | `None` | `loi-90-11#43`, `loi-90-11#41` | `1` (`#41`, `#43` at 2) | `1` (`ont_terms=[]`) | `1` (`graph_added=[]`, `conflicts=0`) | `1` |
| `Q010` | `combined` | `None` | `loi-90-11#46`, `loi-90-11#47` | `1` (`#47`, `#46` at 4) | `1` (`#47` at 1, `#46` dropped 4 → 5; `ont_terms=['conge paye', 'conge remunere', 'conge supplementaire', 'conge sud', 'indemnite de conge', 'indemnite afferente au conge annuel']`) | `1` (`graph_added=[]`, `conflicts=0`) | `1` (`#47` at 1, `#46` at 5) |
| `Q012` | `combined` | `None` | `loi-90-11#41`, `loi-90-11#42` | `1` (`#42`, `#41` at 3) | `1` (`ont_terms=[]`) | `1` (`graph_added=[]`, `conflicts=0`) | `1` |
| `Q016` | `dated` | `1991-06-01` | `loi-90-11#73-6` | `None` (0 hits) | `None` (`ont_terms=['salarie', 'licenciement', 'renvoyer', 'licenciement pour faute grave', "compression d'effectifs", 'licenciement economique', 'licenciement sans motif', 'licenciement abusif']`) | `None` (`graph_added=[]`, `conflicts=0`) | `None` |
| `Q018` | `dated` | `1993-03-15` | `loi-90-11#143 bis` | `None` (0 hits) | `None` (`ont_terms=['patron', 'organisme employeur']`) | `None` (`graph_added=[]`, `conflicts=0`) | `None` |

## Why There Is No Gain Here

1. The three `combined` DEV questions (`Q008`, `Q010`, `Q012`) already retrieve their primary expected article at **rank 1** under `HybridRetriever`, leaving no headroom on Hit@1/MRR. On `Q010`, ontology expansion on `conge annuel` injected `indemnite de conge`, pulling `loi-90-11#52` to rank 2 and shifting secondary expected `loi-90-11#46` from rank 4 to rank 5.
2. Both `dated` DEV questions (`Q016` as of `1991-06-01`, `Q018` as of `1993-03-15`) target articles (`loi-90-11#73-6`, `#143 bis`) still stored as `consolidated_snapshot` (`snapshot_not_before='1997-01-11'`), so only `loi-90-11#22..26` are reliably in force before 1997. Meanwhile the amending texts (`loi-91-29`, `ordonnance-96-21`) remain `is_stub=1` with `0` ingested articles in SQLite, so `GraphService.expand` adds `0` articles (`graph_added=[]`).
