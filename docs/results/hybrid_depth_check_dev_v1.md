# Hybrid Retrieval Depth Check

hybrid pulls 3*k candidates from each retriever, so its ranking changes with k

| Q | best_vid | bm25_rank | dense_rank | d=10 | d=20 | d=30 | d=60 | d=100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q1 | 46 | 2 | 2 | 1 | 1 | 1 | 1 | 1 |
| Q3 | 49 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| Q5 | 57 | 6 | 1 | 2 | 2 | 2 | 2 | 2 |
| Q6 | 59 | 3 | 2 | 1 | 1 | 1 | 1 | 1 |
| Q8 | 50 | 1 | 2 | 1 | 1 | 1 | 1 | 1 |
| Q10 | 54 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| Q12 | 49 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| Q13 | 79 | 5 | 1 | 1 | 1 | 1 | 1 | 1 |
| Q15 | 33 | - | 2 | 4 | 5 | 6 | 7 | 7 |
| Q16 | - | - | - | - | - | - | - | - |
| Q18 | - | - | - | - | - | - | - | - |
| Q23 | 2 | 3 | 2 | 2 | 2 | 2 | 2 | 2 |
| Q25 | 4 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |

Reproduce: `python tools/run.py hybrid-depth-check --tests data/questions/pilot7.json`
