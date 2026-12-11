# Simple Chain vs. Bounded Agentic Loop Evaluation (Stretch Experiment, Dev Split)

Compares Jurideazor's fixed single-pass retrieval chain (`simple_chain`) against a hand-written bounded agentic controller (`bounded_agentic_loop`, max 3 steps: `search` -> conditional `ontology_expand` + RRF -> conditional `graph_expand` + norm ranking; zero orchestration frameworks).

## Retriever: `bm25` (`n = 18` dev questions)

| Strategy | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Avg Steps | Avg ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `simple_chain` | 0.333 | 0.611 | 0.722 | 0.778 | 0.505 | 1.00 | 28.8 |
| `bounded_agentic_loop` | 0.333 | 0.667 | 0.778 | 0.833 | 0.524 | 1.17 | 42.0 |

| Question | Expected | Chain Rank | Agentic Rank | Steps | Actions |
| --- | --- | ---: | ---: | ---: | --- |
| Q001 | `loi-90-11#39` | 2 | 2 | 1 | `search` |
| Q003 | `loi-90-11#42` | 2 | 2 | 1 | `search` |
| Q005 | `loi-90-11#50` | 7 | 7 | 1 | `search` |
| Q006 | `loi-90-11#52` | 4 | 4 | 1 | `search` |
| Q008 | `loi-90-11#43, loi-90-11#41` | 1 | 1 | 1 | `search` |
| Q010 | `loi-90-11#46, loi-90-11#47` | 1 | 1 | 1 | `search` |
| Q012 | `loi-90-11#41, loi-90-11#42` | 2 | 2 | 1 | `search` |
| Q013 | `loi-90-11#69` | 5 | 5 | 1 | `search` |
| Q015 | `loi-90-11#26` | miss | miss | 2 | `search, graph_expand` |
| Q026 | `loi-90-11#20` | 1 | 1 | 1 | `search` |
| Q028 | `loi-90-11#25` | miss | miss | 1 | `search` |
| Q030 | `loi-90-11#28` | miss | miss | 1 | `search` |
| Q031 | `loi-90-11#42` | 1 | 1 | 1 | `search` |
| Q032 | `loi-90-11#42` | 2 | 2 | 1 | `search` |
| Q033 | `loi-90-11#44` | 1 | 1 | 1 | `search` |
| Q036 | `loi-90-11#73` | 2 | 2 | 1 | `search` |
| Q037 | `loi-90-11#73-1` | 1 | 1 | 1 | `search` |
| Q038 | `loi-90-11#73-4` | miss | 3 | 3 | `search, ontology_expand, graph_expand` |

## Retriever: `hybrid` (`n = 18` dev questions)

| Strategy | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Avg Steps | Avg ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `simple_chain` | 0.556 | 0.833 | 0.889 | 0.889 | 0.706 | 1.00 | 6906.8 |
| `bounded_agentic_loop` | 0.667 | 0.833 | 0.889 | 0.889 | 0.761 | 1.72 | 1942.2 |

| Question | Expected | Chain Rank | Agentic Rank | Steps | Actions |
| --- | --- | ---: | ---: | ---: | --- |
| Q001 | `loi-90-11#39` | 1 | 1 | 1 | `search` |
| Q003 | `loi-90-11#42` | 2 | 2 | 1 | `search` |
| Q005 | `loi-90-11#50` | 2 | 2 | 2 | `search, graph_expand` |
| Q006 | `loi-90-11#52` | 1 | 1 | 2 | `search, graph_expand` |
| Q008 | `loi-90-11#43, loi-90-11#41` | 1 | 1 | 2 | `search, graph_expand` |
| Q010 | `loi-90-11#46, loi-90-11#47` | 1 | 1 | 1 | `search` |
| Q012 | `loi-90-11#41, loi-90-11#42` | 1 | 1 | 1 | `search` |
| Q013 | `loi-90-11#69` | 1 | 1 | 2 | `search, graph_expand` |
| Q015 | `loi-90-11#26` | miss | miss | 2 | `search, graph_expand` |
| Q026 | `loi-90-11#20` | 1 | 1 | 1 | `search` |
| Q028 | `loi-90-11#25` | miss | miss | 2 | `search, graph_expand` |
| Q030 | `loi-90-11#28` | 5 | 5 | 2 | `search, graph_expand` |
| Q031 | `loi-90-11#42` | 1 | 1 | 3 | `search, ontology_expand, graph_expand` |
| Q032 | `loi-90-11#42` | 2 | 2 | 1 | `search` |
| Q033 | `loi-90-11#44` | 1 | 1 | 1 | `search` |
| Q036 | `loi-90-11#73` | 2 | 1 | 3 | `search, ontology_expand, graph_expand` |
| Q037 | `loi-90-11#73-1` | 1 | 1 | 1 | `search` |
| Q038 | `loi-90-11#73-4` | 2 | 1 | 3 | `search, ontology_expand, graph_expand` |
