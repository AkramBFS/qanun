=== HELD-OUT EVALUATION REPORT (FINAL — DO NOT USE FOR TUNING) ===

## [HELD-OUT] Held-out Split (FINAL — DO NOT USE FOR TUNING)

- **Run ID**: 13
- **Name**: `heldout-final-frozen-ai` | **Retriever**: `hybrid_graph` | **k**: 10 | **use_llm**: `True`

| Metric | Value |
| :--- | :--- |
| Recall@1 | 0.571 |
| Recall@3 | 0.857 |
| Recall@5 (Hit@5) | 0.857 |
| MRR | 0.706 |
| Scorable retrieval n | 14 |
| Citation validity | 1.000 |
| Refusal accuracy | 1.000 |
| Calculation accuracy | not computable (F5.4 rules/calculator waiting on F5.4) |
| Real LLM calls | 36 (cached hits: 0) |
| Skipped questions | 1 (unverified_origin (constitution-1996-extract): 1) |

### By Level

| Level | n | Recall@1 | Recall@3 | Recall@5 | MRR |
| :--- | ---: | :--- | :--- | :--- | :--- |
| combined | 2 | 0.500 | 0.500 | 0.500 | 0.550 |
| dated | 3 | 1.000 | 1.000 | 1.000 | 1.000 |
| direct | 7 | 0.429 | 0.857 | 0.857 | 0.611 |
| out_of_scope | 0 | not computable (no scorable retrieval questions) | not computable (no scorable retrieval questions) | not computable (no scorable retrieval questions) | not computable (no scorable retrieval questions) |
| practical | 2 | 0.500 | 1.000 | 1.000 | 0.750 |

### By Language

| Language | n | Recall@1 | Recall@3 | Recall@5 | MRR |
| :--- | ---: | :--- | :--- | :--- | :--- |
| ar | 2 | 0.000 | 1.000 | 1.000 | 0.333 |
| fr | 12 | 0.667 | 0.833 | 0.833 | 0.768 |

### Per-Question Results

| ID | Level | Lang | Status | Should Refuse | Refused | Rank | Citation Valid | LLM Calls | Top-3 Retrieved |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| Q002 | direct | fr | ok | False | False | 1 | - | 1 | loi-90-11#41, loi-90-11#44, loi-90-11#43 |
| Q004 | direct | fr | ok | False | False | 9 | True | 2 | loi-90-11#52, loi-90-11#52 bis, loi-90-11#72 |
| Q007 | direct | fr | ok | False | False | 2 | True | 2 | loi-90-11#56 bis 4, loi-90-11#73-6, loi-23-08#54 |
| Q009 | combined | fr | ok | False | False | 1 | True | 2 | loi-90-11#73-5, loi-90-11#70, loi-90-11#69 |
| Q011 | combined | fr | ok | False | True | 10 | True | 2 | loi-90-11#73-6, loi-90-11#52 bis, loi-91-29#3 |
| Q014 | practical | fr | ok | False | False | 2 | True | 2 | loi-90-11#73-6, loi-90-11#36, loi-90-11#33 |
| Q017 | dated | fr | ok | False | False | 1 | True | 2 | loi-90-11#52 bis, loi-90-11#52, ordonnance-97-02#2 |
| Q019 | dated | fr | ok | False | False | 1 | True | 3 | loi-90-11#73-4, ordonnance-96-21#9, loi-91-29#3 |
| Q021 | out_of_scope | fr | ok | True | True | - | - | 1 | decret-executif-21-204#20, loi-23-02#55, loi-23-02#152 |
| Q024 | direct | fr | skipped | False | - | - | - | 0 | - |
| Q027 | direct | ar | ok | False | False | 3 | - | 1 | loi-90-11-ar#32, loi-90-11-ar#31, loi-90-11#32 |
| Q029 | direct | ar | ok | False | False | 3 | True | 2 | loi-90-11-ar#21, loi-90-11-ar#29, loi-90-11#21 |
| Q034 | direct | fr | ok | False | False | 1 | - | 1 | loi-90-11#44, ordonnance-96-21#7, loi-90-11#43 |
| Q035 | dated | fr | ok | False | False | 1 | True | 3 | loi-90-11#73, loi-90-11#22, loi-90-11-ar#23 |
| Q039 | practical | fr | ok | False | False | 1 | True | 2 | loi-90-11#73-4, ordonnance-96-21#9, loi-90-11#73-3 |
| Q040 | direct | fr | ok | False | False | 1 | True | 2 | loi-90-11#73-4, loi-90-11#69, loi-90-11#70 |
| Q041 | out_of_scope | fr | ok | True | True | - | - | 1 | ordonnance-96-21#8, loi-90-11-ar#33, decret-executif-21-216#5 |
| Q044 | out_of_scope | fr | ok | True | True | - | - | 1 | loi-18-10#54, constitution-1996-extract#54, loi-90-11#82 |
| Q046 | out_of_scope | fr | ok | True | True | - | - | 1 | loi-22-16#3, loi-90-11-ar#30, loi-90-11#10 |
| Q049 | out_of_scope | fr | ok | True | True | - | - | 1 | loi-23-08#80, loi-23-08#79, loi-90-11#139 |
| Q051 | out_of_scope | fr | ok | True | True | - | - | 1 | loi-23-08#81, loi-23-08#30, loi-23-08#16 |
| Q054 | out_of_scope | fr | ok | True | True | - | - | 1 | loi-90-11#106, loi-91-29#3, loi-90-11#82 |
| Q056 | out_of_scope | ar | ok | True | True | - | - | 1 | loi-90-11#143, loi-23-02#99, loi-90-11#151 |
| Q059 | out_of_scope | ar | ok | True | True | - | - | 1 | loi-23-02#152, loi-23-02#151, loi-23-02#156 |
