# First End-to-End Run on the Real Model (dev split)

First run of the full answer chain on the real model: query analysis (Q1, F5.1), retrieval, generation as claims (Q6, F5.2) and deterministic verification (Q7, F5.3). Until now these stages were tested only with a scripted fake model; the earlier real calls (`multilingual_dev_eval.md`) covered query analysis for retrieval only.

## Setup

- Date: 2026-12-04. Model: `openai/gpt-oss-120b` through `LLMGateway` (`LLM_MODE=real`), no cache hit.
- Questions: the `dev` split of `data/questions/test_set_v1.csv`, 18 questions (15 FR, 3 AR). The held-out split was not run.
- Retriever: `bm25`, k = 10. Dense and hybrid were not used: the `bge-m3` vectors are not on this machine.
- Database: local copy of `data/db/jurideazor.sqlite` (loi 90-11 consolidated text, 178 article versions).
- Command: `LLM_MODE=real python tools/run.py eval --split dev --retriever bm25 --use-llm --name real-model-bm25-dev`
- Cost: 36 real calls (report count); 62,000 input and 11,600 output tokens in the call log; average latency 18 s for analysis and 30 s for generation (free tier).

## Results

| Metric | Value |
| :--- | :--- |
| Recall@1 / @3 / @5 | 0.500 / 0.688 / 0.750 (n = 16 scorable) |
| MRR | 0.596 |
| Citation validity (answers that passed the verifier) | **0.929** (13 of 14 answers) |
| Out-of-scope questions refused (`refusal_accuracy`) | **1.000** (2 of 2: Q020, Q022) |
| Answerable questions refused | **4 of 16** (Q012, Q016, Q018, Q028) |

`refusal_accuracy` counts only the questions that must be refused (D-027); the over-refusals are therefore listed apart.

## Per question

| ID | Level | Lang | Rank of expected | Refused | Verifier passed | Calls |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: |
| Q001 | direct | fr | 2 | no | yes | 3 |
| Q003 | direct | fr | 1 | no | yes | 2 |
| Q005 | direct | fr | 6 | no | yes | 3 |
| Q006 | direct | fr | 3 | no | yes | 3 |
| Q008 | combined | fr | 1 | no | yes | 2 |
| Q010 | combined | fr | 1 | no | yes | 2 |
| Q012 | combined | fr | 1 | **yes** (`no_result`) | - | 2 |
| Q013 | practical | fr | 5 | no | yes | 2 |
| Q015 | practical | fr | - | no | yes | 2 |
| Q016 | dated | fr | - | **yes** (`no_result`) | - | 1 |
| Q018 | dated | fr | - | **yes** (`no_result`) | - | 1 |
| Q020 | out_of_scope | fr | - | yes, expected | - | 1 |
| Q022 | out_of_scope | fr | - | yes, expected | - | 1 |
| Q023 | direct | fr | 3 | no | yes | 2 |
| Q025 | direct | fr | 1 | no | yes | 2 |
| Q026 | direct | ar | 1 | no | yes | 2 |
| Q028 | direct | ar | 1 | **yes** (`unverified`) | no | 3 |
| Q030 | direct | ar | 1 | no | yes | 2 |

## What the refusals show

- **Q016 and Q018 (dated, 1991 and 1993):** every article version in the database has an empty `valid_from`, because only the 1997 consolidated text is loaded. No version can be shown as in force in 1991 or 1993, so the system refuses instead of answering with the 1997 wording. This is the expected safe behaviour; answering needs the amendment history of 1991-1997 (week 4 task).
- **Q028 (Arabic):** the model's claim contained the word `moitié` (half), which the verifier did not find in article 25 (check `numbers_grounded`). The answer was retried once, then refused. The verifier did its job: a number word not grounded in the article never reaches the user.
- **Q012 (combined):** the expected article was ranked first, but the chain ended with `no_result`. To investigate: the question asks two amounts (normal leave and the minimum extra days in the South), which may need two articles.
- **Out of scope (Q020, Q022):** both refused by the query analysis, as expected.

## Limits

- 18 questions, one run, BM25 only: small sample, no variance measured.
- The model's output is not deterministic across days even at temperature 0; a second run may differ.
- Q015 is answered and verified although its expected article is not in the top 10: the verifier checks that each claim is grounded in the cited article, not that the cited article is the expected one.
