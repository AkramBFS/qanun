# F5 Reasoning

## Purpose
Orchestrates the end-to-end Q0–Q8 legal question-answering pipeline: deterministic query normalization and language/date detection (Q0), LLM query analysis (Q1), ontology query expansion (Q2), hybrid BM25 + dense RRF retrieval with automatic BM25 fallback and `as_of` filtering (Q3), citation-graph expansion and norm-hierarchy ranking (Q4), deterministic forward-chaining rule evaluation and calendar arithmetic (Q5), schema-constrained claim generation via `LLMGateway` (Q6), deterministic citation/number verification with one retry (Q7), and answer composition with rule-based confidence and structured refusals (Q8).

## Input
- `AskRequest` (`question`, optional `as_of_date`, optional `language`, `debug` flag).
- Configured SQLite corpus (`article_version`, `fts_article`, `article_embedding`, `text_relation`, `rule_card`, `llm_cache`) and `Settings` (`PIPELINE_RETRIEVER`, `PIPELINE_MIN_TOP_SCORE`, `PIPELINE_CONTEXT_ARTICLES`).

## Output
- `Answer` model (`status` in `answered`, `refused`, `needs_clarification`, `retrieval_only`, `error`; deterministic `confidence` in `high`, `medium`, `low`, `insufficient`; `claims`; `cited_articles`; `confidence_reasons`; `limitations`; `derivation`; `refusal_reason`; `closest_articles`; `verification`; ordered Q0–Q8 `stages`; call counts and elapsed time).

## Key functions
- `F5.5` — `PipelineDeps`, `AnswerPipeline`, `AnswerPipeline.run`, `build_pipeline`, `main` in [pipeline.py](pipeline.py): Q0–Q8 orchestrator, default hybrid retrieval with BM25 fallback trace, Q4/Q5 wiring, real signal extraction (`score_margin`, `verifier_passed`, `retried`, `n_sources`, `interpretation_only`, `calculation_used`, `outside_snapshot`), and CLI entrypoint (`python tools/run.py ask`).
- `F5.5` — `ConfidenceScorer`, `ConfidenceScorer.score` in [confidence.py](confidence.py): deterministic rule table mapping `ConfidenceSignals` to `ConfidenceDecision` (never LLM self-reported).
- `F5.5` — `AnswerComposer.compose`, `AnswerComposer.clarification` in [composer.py](composer.py): verified answer assembly, citation filtering, snapshot/circulaire limitation notes, and clarification responses.
- `F5.6` — `AnswerComposer.refuse`, `AnswerComposer.retrieval_only` in [composer.py](composer.py): bilingual (`fr`/`ar`) refusal builders (`out_of_scope`, `no_result`, `threshold`, `unverified`) with closest articles + scores and E12 `retrieval_only` fallback.
- Waiting on teammates (`NotImplementedError` stubs, gracefully skipped in pipeline traces):
  - `F5.1` (`QueryAnalyzer` in [query_analyzer.py](query_analyzer.py), Owner: Anas)
  - `F5.2` (`AnswerGenerator` in [generator.py](generator.py), Owner: Anas)
  - `F5.3` (`CitationVerifier`, `normalize_for_match` in [verifier.py](verifier.py), Owner: Anas)
  - `F5.4` (`RuleEngine`, `load_rule_cards` in [rule_engine.py](rule_engine.py), and `elapsed`, `add_period`, `seniority_months` in [calculator.py](calculator.py), Owner: Moundji)

## Tests
- `backend/tests/f5_reasoning/test_pipeline.py`
- `backend/tests/f5_reasoning/test_confidence_composer.py`
- `backend/tests/f5_reasoning/test_contracts.py`

## Demo
- `python tools/run.py demo F=F5.5` (hybrid pipeline, confidence rules, fallback, refusal)
- `python tools/run.py demo F=F5.6` (all four refusal cases and E12 `retrieval_only` in FR/AR)

## Known limits
- Until `F5.1`–`F5.3` (Anas) and `F5.4` (Moundji) land on `dev`, real runs emit `status="skipped"` on Q1/Q5/Q6/Q7 and degrade safely to `retrieval_only` (or `refused` when `no_result` / `threshold` triggers).
- `PIPELINE_MIN_TOP_SCORE` remains `0.0` by default (see `D-023` in `docs/DECISIONS.md`): the `dev` set currently contains only 2 refusal questions, both in-vocabulary (`Q020`, `Q022`), which cannot justify a non-zero retrieval score cutoff across BM25 and RRF scales.
- `AnswerPipeline` uses `Q3`'s pre-Q4 retrieved hits (`ctx.q3_items`) for `score_margin` so Q4 graph additions do not distort retrieval separation.

## Owner
- `F5.5`, `F5.6`: Lead (Akram)
- `F5.1`, `F5.2`, `F5.3`: Anas
- `F5.4`: Moundji

## Buddy
- Anas / Moundji / Lead (per `.github/CODEOWNERS`)
