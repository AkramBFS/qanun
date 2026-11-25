# Hybrid Retrieval Depth Check

hybrid pulls 3*k candidates from each retriever, so its ranking changes with k

| Q | best_vid | bm25_rank | dense_rank | d=10 | d=20 | d=30 | d=60 | d=100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Q1 | 40 | 4 | 1 | 3 | 3 | 3 | 3 | 3 |
| Q2 | 17 | 2 | 7 | 3 | 3 | 3 | 3 | 3 |
| Q3 | 18 | 13 | 2 | 4 | 3 | 3 | 3 | 3 |
| Q4 | 13 | 2 | 1 | 1 | 1 | 1 | 1 | 1 |
| Q5 | 89 | 2 | 11 | 1 | 1 | 1 | 1 | 1 |
| Q7 | 83 | 75 | 28 | 4 | 6 | 9 | 32 | 45 |

Reproduce: `python tools/run.py hybrid-depth-check --tests data/questions/pilot7.json`
