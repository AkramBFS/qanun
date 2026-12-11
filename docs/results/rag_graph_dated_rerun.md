# RAG versus graph, rerun on dated versions (F4.6, F3.3)

Teacher request (week 4): rerun the RAG-versus-graph table now that some articles have dated
versions. The Stage 2 table (`ontology_graph_retrieval_dev.md`) gave Hit@1 0.600 for all four
configurations, and the two dated questions (Q016, Q018) were never found.

## Setup

- Script: `tools/rag_graph_rerun.py` (no LLM call), k = 10, each question searched on its own
  `as_of_date`. Same four configurations as Stage 2: baseline, + ontology (Q2 expansion added to
  the query), + graph (`GraphService.expand` then `rank_by_norm`), and both.
- Database: loi 90-11 with dated versions of Arts. 73, 73-1, 73-4 (#67) and 42, 44 (#68).
- Retrievers: **hybrid** (BM25 + `bge-m3` dense, RRF), as in Stage 2, and **BM25 only**. The
  hybrid run was done on Google Colab (T4 GPU, 192 versions embedded in 72 s) with the same
  code and database, because the 2.3 GB model could not be downloaded on the local machine.

      PYTHONPATH=backend python -m app.f4_retrieval.dense embed
      PYTHONPATH=backend python tools/rag_graph_rerun.py --retriever hybrid
      PYTHONPATH=backend python tools/rag_graph_rerun.py --retriever bm25

## 1. Same five questions as Stage 2

Hybrid and BM25 give the same table:

| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected ranks |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `baseline` | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |
| `+ ontology` | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |
| `+ graph` | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |
| `+ ontology + graph` | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[1, 1, 1, None, None]` |

Nothing changes, and it cannot: the two dated questions ask about an article on a date before
the article existed.

| Question | as_of_date | Expected article | Inserted by (JO) | `as_of` status |
| --- | --- | --- | --- | --- |
| Q016 | 1991-06-01 | 73-6 | loi 91-29, 1991-12-25 | `before_snapshot` |
| Q018 | 1993-03-15 | 143 bis | ordonnance 96-21 (Art. 20), 1996-07-10 | `before_snapshot` |
| Q017 | 1995-01-01 | 52 bis | ordonnance 97-02, 1997-01-11 | (not in the five) |

So 3 of the 4 dated questions of the test set were wrongly annotated. The system is right not to
return them. Fixed after this run in `test_set_v1.csv`: each date now follows the inserting law
and the 1997-01-11 consolidated snapshot (Q016 1998-06-01, Q017 1999-01-01, Q018 1998-03-15).
The tables above were not rerun.

## 2. Dated questions whose article existed on the date

Q019 and three dated questions written from the dated wordings and added with the test set to
40 questions (Q031, Q033, Q038). Q017 is kept as a control. Q035 was also run, but the D-019 rule
put it in the held-out split, so its result is not reported here.

**Hybrid:**

| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected ranks |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `baseline` | 0.800 | 0.800 | 0.800 | 0.800 | 0.800 | `[None, 1, 1, 1, 1]` |
| `+ ontology` | 0.800 | 0.800 | 0.800 | 0.800 | 0.800 | `[None, 1, 1, 1, 1]` |
| `+ graph` | 0.800 | 0.800 | 0.800 | 0.800 | 0.800 | `[None, 1, 1, 1, 1]` |
| `+ ontology + graph` | 0.800 | 0.800 | 0.800 | 0.800 | 0.800 | `[None, 1, 1, 1, 1]` |

**BM25 only:**

| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected ranks |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `baseline` | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[None, 1, 1, 1, None]` |
| `+ ontology` | 0.600 | 0.800 | 0.800 | 0.800 | 0.700 | `[None, 1, 1, 1, 2]` |
| `+ graph` | 0.600 | 0.600 | 0.600 | 0.600 | 0.600 | `[None, 1, 1, 1, None]` |
| `+ ontology + graph` | 0.600 | 0.800 | 0.800 | 0.800 | 0.700 | `[None, 1, 1, 1, 2]` |

Order: Q017, Q019, Q031, Q033, Q038. Without the 5 dated articles every one of these
would be `before_snapshot` (rank None): before week 4 only the 1997 consolidated text existed.

## Reading

- **Dated versions work.** With hybrid retrieval all 4 well-posed dated questions find their
  article at rank 1, with the wording in force on that date (for example Art. 42 in 1993 returns
  the 1990 text). The only miss is Q017, whose article did not exist yet.
- **Dense retrieval matters for dated questions:** BM25 alone misses Q038 (1994, annulment
  request); hybrid finds it at rank 1.
- **Ontology** helps BM25 on Q038 (rank 2 instead of missed); with hybrid it changes nothing.
- **Graph** changes nothing here: the dated relations all point from amending texts whose own
  articles are not loaded, so `expand` has nothing new to add.
- Five questions are too few for a firm conclusion; the numbers show behaviour, not a ranking.
