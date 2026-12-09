# RAG versus graph, rerun on dated versions (F4.6, F3.3)

Teacher request (week 4): rerun the RAG-versus-graph table now that some articles have dated
versions. The Stage 2 table (`ontology_graph_retrieval_dev.md`) gave Hit@1 0.600 for all four
configurations, and the two dated questions (Q016, Q018) were never found.

## Setup

- Script: `tools/rag_graph_rerun.py` (no LLM call), k = 10, each question searched on its own
  `as_of_date`. Same four configurations as Stage 2: baseline, + ontology (Q2 expansion added to
  the query), + graph (`GraphService.expand` then `rank_by_norm`), and both.
- Database: loi 90-11 with dated versions of Arts. 73, 73-1, 73-4 (#67) and 42, 44 (#68).
- Retriever: **BM25 only**. The hybrid run needs the `bge-m3` model (2.3 GB) on this machine;
  the download was not possible here (about 17 KB/s). Rerun with `--retriever hybrid` where the
  model is cached.

      PYTHONPATH=backend python tools/rag_graph_rerun.py --retriever bm25

## 1. Same five questions as Stage 2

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

So 3 of the 4 dated questions of the test set are wrongly annotated (TODO(Lead): fix their
dates or turn them into "not yet in force" questions). The system is right not to return them.

## 2. Dated questions whose article existed on the date

Q019 (test set) and five draft questions written from the dated wordings (Q031, Q033, Q035,
Q038, Q040; draft, to be reviewed before they enter the test set). Q017 is kept as a control.

| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected ranks |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `baseline` | 0.714 | 0.714 | 0.714 | 0.714 | 0.714 | `[None, 1, 1, 1, 1, None, 1]` |
| `+ ontology` | 0.571 | 0.857 | 0.857 | 0.857 | 0.714 | `[None, 1, 1, 1, 1, 2, 2]` |
| `+ graph` | 0.714 | 0.714 | 0.714 | 0.714 | 0.714 | `[None, 1, 1, 1, 1, None, 1]` |
| `+ ontology + graph` | 0.571 | 0.857 | 0.857 | 0.857 | 0.714 | `[None, 1, 1, 1, 1, 2, 2]` |

Order: Q017, Q019, Q031, Q033, Q035, Q038, Q040. Without the 5 dated articles every one of these
would be `before_snapshot` (rank None): before week 4 only the 1997 consolidated text existed.

## Reading

- **Dated versions work.** 5 of the 6 well-posed dated questions find their article at rank 1,
  with the wording in force on that date (for example Art. 42 in 1993 returns the 1990 text).
- **Ontology** finds Q038 (1994, annulment request) that BM25 misses, but pushes Q040 from rank 1
  to rank 2 behind Art. 73-1: better Hit@3, worse Hit@1, same MRR.
- **Graph** changes nothing here: the dated relations all point from amending texts whose own
  articles are not loaded, so `expand` has nothing new to add.
- Seven questions are too few for a firm conclusion; the numbers show behaviour, not a ranking.
