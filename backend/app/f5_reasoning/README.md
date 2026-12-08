# F5 Reasoning

## Purpose
Orchestrates the end-to-end Q0-Q8 legal question-answering pipeline: deterministic query normalization and language/date detection (Q0), LLM query analysis (Q1), ontology query expansion (Q2), hybrid BM25 + dense RRF retrieval with automatic BM25 fallback and `as_of` filtering (Q3), citation-graph expansion and norm-hierarchy ranking (Q4), deterministic forward-chaining rule evaluation and calendar arithmetic (Q5), schema-constrained claim generation via `LLMGateway` (Q6), deterministic citation/number verification with one retry (Q7), and answer composition with rule-based confidence and structured refusals (Q8).

## Input
- `AskRequest` (`question`, optional `as_of_date`, optional `language`, `debug` flag).
- Configured SQLite corpus (`article_version`, `fts_article`, `article_embedding`, `text_relation`, `rule_card`, `llm_cache`) and `Settings` (`PIPELINE_RETRIEVER`, `PIPELINE_MIN_TOP_SCORE`, `PIPELINE_CONTEXT_ARTICLES`).

## Output
- `Answer` model (`status` in `answered`, `refused`, `needs_clarification`, `retrieval_only`, `error`; deterministic `confidence` in `high`, `medium`, `low`, `insufficient`; `claims`; `cited_articles`; `confidence_reasons`; `limitations`; `derivation`; `refusal_reason`; `closest_articles`; `verification`; ordered Q0-Q8 `stages`; call counts and elapsed time).

## Key functions
- `F5.4` - `elapsed`, `add_period`, `seniority_months`, `seniority`, `parse_date`, `calculator_tool` in [calculator.py](calculator.py) (Owner: Moundji): pure Python, calendar-correct date arithmetic, clamping, seniority calculation, and whitelisted deterministic tool dispatcher (`elapsed`, `add_period`, `seniority_months`, `seniority`, `scale`).
- `F5.4` - `RuleEngine`, `load_rule_cards`, `missing_facts` in [rule_engine.py](rule_engine.py) (Owner: Moundji): forward-chaining rule engine over declarative RuleCards with conflict preservation and fixpoint termination.
- `F5.5` - `PipelineDeps`, `AnswerPipeline`, `AnswerPipeline.run`, `build_pipeline`, `main` in [pipeline.py](pipeline.py): Q0-Q8 orchestrator, default hybrid retrieval with BM25 fallback trace, Q4/Q5 wiring, real signal extraction (`score_margin`, `verifier_passed`, `retried`, `n_sources`, `interpretation_only`, `calculation_used`, `outside_snapshot`), and CLI entrypoint (`python tools/run.py ask`).
- `F5.5` - `ConfidenceScorer`, `ConfidenceScorer.score` in [confidence.py](confidence.py): deterministic rule table mapping `ConfidenceSignals` to `ConfidenceDecision` (never LLM self-reported).
- `F5.5` - `AnswerComposer.compose`, `AnswerComposer.clarification` in [composer.py](composer.py): verified answer assembly, citation filtering, snapshot/circulaire limitation notes, and clarification responses.
- `F5.6` - `AnswerComposer.refuse`, `AnswerComposer.retrieval_only` in [composer.py](composer.py): bilingual (`fr`/`ar`) refusal builders (`out_of_scope`, `no_result`, `threshold`, `unverified`) with closest articles + scores and E12 `retrieval_only` fallback.
- Implemented teammate stages (wired automatically into `AnswerPipeline`):
  - `F5.1` (`QueryAnalyzer` in [query_analyzer.py](query_analyzer.py), `find_date_mentions` in [date_mentions.py](date_mentions.py), Owner: Anas)
  - `F5.2` (`AnswerGenerator` in [generator.py](generator.py), Owner: Anas)
  - `F5.3` (`CitationVerifier`, `normalize_for_match` in [verifier.py](verifier.py), `extract_numbers` in [number_extraction.py](number_extraction.py), Owner: Anas)
- Waiting on teammate module (Feature F5.4 RuleEngine, Branch 4):
  - `RuleEngine`, `load_rule_cards` in [rule_engine.py](rule_engine.py) (Owner: Moundji)


## Tests
- `backend/tests/f5_reasoning/test_calculator.py`
- `backend/tests/f5_reasoning/test_rule_engine.py`
- `backend/tests/f5_reasoning/test_pipeline.py`
- `backend/tests/f5_reasoning/test_confidence_composer.py`
- `backend/tests/f5_reasoning/test_contracts.py`

## Demo
- `python tools/run.py demo F=F5.4`
- `python tools/run.py demo F=F5.5` (hybrid pipeline, confidence rules, fallback, refusal)
- `python tools/run.py demo F=F5.6` (all four refusal cases and E12 `retrieval_only` in FR/AR)

## Known limits
- Until `F5.4 RuleEngine` (Moundji) lands on `dev`, real runs emit `status="skipped"` on Q5 (`rules_and_calculator`) forward-chaining and `calculation_used` stays `False`.
- When candidate rule cards are absent in the corpus for retrieved articles, Q5 forward-chaining outputs empty derivations and `calculation_used` remains `False`.
- `PIPELINE_MIN_TOP_SCORE` remains `0.0` by default (see `D-023` in `docs/DECISIONS.md`): the `dev` set currently contains only 2 refusal questions, both in-vocabulary (`Q020`, `Q022`), which cannot justify a non-zero retrieval score cutoff across BM25 and RRF scales.
- `AnswerPipeline` uses `Q3`'s pre-Q4 retrieved hits (`ctx.q3_items`) for `score_margin` so Q4 graph additions do not distort retrieval separation.

## Owner
- `F5.5`, `F5.6`: Lead (Akram)
- `F5.1`, `F5.2`, `F5.3`: Anas
- `F5.4`: Moundji

## Buddy
- Anas / Moundji / Lead (per `.github/CODEOWNERS`)

## F5.3 Verifier (owner: Anas)
- **Input**: `GeneratedAnswer`, the article versions given to the generator, and a date.
- **Output**: `VerificationReport`, with one `CheckResult` per check and per claim.
- **Checks**: 1 `ref_exists`, 2 `in_force`, 3 `quote_substring`, 4 `numbers_grounded`,
  5 `sentences_mapped`, 6 `newer_version_stated`.
- **Tests**: `backend/tests/f5_reasoning/test_verifier.py` and `test_number_extraction.py`
- **Demo**: `python tools/run.py demo F=F5.3`
- **Contract for the generator (F5.2)**: the short answer and the explanation contain only
  sentences copied from the claims, plus the `NEWER_VERSION_NOTICES` sentence when needed.
- **Known limits**: check 4 compares values, not units or meaning ("15 jours" proves 15 in
  "15 mois"). A negation is not understood: an exact quote can support a false sentence.
  Roman numerals from 40 are not read, because "CDI" looks like one. A later abrogation is not
  a newer version for check 6. Some correct answers are refused on purpose: for example
  "1/3" when the article says "un tiers", or a number range written "10-15". Spelled-out
  number words in languages beyond FR/AR/EN/ES are not parsed (`D-028`; digits in all scripts
  are checked, and `answer_generation.v2.txt` instructs writing numbers as digits in prose).
  "15 may" followed by a listed verb is read as the number 15; otherwise as a date.
- **Choices to confirm**: TODO(Lead): `D-028` point 4 accepted newer-version notices translated
  by the model and read from `llm_cache`. Any cached sentence then passed check 5 without claim,
  so only the hand-written notices are accepted now. Confirm, and amend `D-028`.
  TODO(Lead): check 4 also accepts the asked date and the stored dates of the cited versions,
  because a dated answer has to name them. Check 3 asks for at least `MIN_QUOTE_WORDS` words,
  unless the quote is the whole article.

## F5.1 Query analysis (owner: Anas)
- **Key functions**: `QueryAnalyzer.analyze` (one JSON call, prompt `query_analysis.v2.txt`) and
  `find_date_mentions` (dates computed by code for FR/AR/EN/ES).
- **What code decides**: validated language normalization (non-Latin script guard + Latin model
  codes); scope and difficulty consistency; `search_query_fr` and optional `reply_language`;
  the date (the model only chooses among the dates written in the question); facts (their
  evidence must be in the question); clarification texts (short, no number, else the fixed text
  of the composer).
- **Tests**: `test_query_analyzer.py`, `test_date_mentions.py`. **Demo**: `make demo F=F5.1`
- **Known limits**: verified live on `openai/gpt-oss-120b` on the DEV multilingual check set
  (`docs/results/multilingual_dev_eval.md`). TODO(Lead): "en 1995" becomes 1995-01-01,
  but Q018 of the test set uses 1993-03-15 for "en 1993".

## F5.2 Answer generation (owner: Anas)
- **Key function**: `AnswerGenerator.generate` (one JSON call, `answer_generation.v2.txt`).
- **What code decides**: the displayed text is rebuilt from the claims, so a sentence outside
  them never appears; "cannot answer" carries a fixed localized reason, never a model sentence;
  the hand-written newer-version notice (FR/AR/EN, English otherwise) is added when the
  verifier asks for it.
- **Tests**: `test_generator.py` (alone, with the real verifier, and the whole pipeline).
  **Demo**: `make demo F=F5.2`
- **Known limits**: never run on the real model yet. The pipeline passes `trace=None` and no
  `calc_outputs`: TODO(Lead) when F5.4 is wired. In `LLM_MODE=fake` without a script, Q1 answers
  "out of scope", so the application refuses every question.

## Owner
- `F5.5`, `F5.6`: Lead (Akram)
- `F5.1`, `F5.2`, `F5.3`: Anas
- `F5.4`: Moundji

## Buddy
- Anas / Moundji / Lead (per `.github/CODEOWNERS`)

## F5.3 Verifier (owner: Anas)
- **Input**: `GeneratedAnswer`, the article versions given to the generator, and a date.
- **Output**: `VerificationReport`, with one `CheckResult` per check and per claim.
- **Checks**: 1 `ref_exists`, 2 `in_force`, 3 `quote_substring`, 4 `numbers_grounded`,
  5 `sentences_mapped`, 6 `newer_version_stated`.
- **Tests**: `backend/tests/f5_reasoning/test_verifier.py` and `test_number_extraction.py`
- **Demo**: `python tools/run.py demo F=F5.3`
- **Contract for the generator (F5.2)**: the short answer and the explanation contain only
  sentences copied from the claims, plus the `NEWER_VERSION_NOTICES` sentence when needed.
- **Known limits**: check 4 compares values, not units or meaning ("15 jours" proves 15 in
  "15 mois"). A negation is not understood: an exact quote can support a false sentence.
  Roman numerals from 40 are not read, because "CDI" looks like one. A later abrogation is not
  a newer version for check 6. Some correct answers are refused on purpose: for example
  "1/3" when the article says "un tiers", or a number range written "10-15".
- **Choices to confirm**: TODO(Lead): check 4 also accepts the asked date and the stored dates
  of the cited versions, because a dated answer has to name them. Check 3 asks for at least
  `MIN_QUOTE_WORDS` words, unless the quote is the whole article.

## F5.1 Query analysis (owner: Anas)
- **Key functions**: `QueryAnalyzer.analyze` (one JSON call, prompt `query_analysis.v1.txt`) and
  `find_date_mentions` (dates computed by code).
- **What code decides**: language; scope and difficulty consistency; the date (the model only
  chooses among the dates written in the question); facts (their evidence must be in the
  question); clarification texts (short, no number, else the fixed text of the composer).
- **Tests**: `test_query_analyzer.py`, `test_date_mentions.py`. **Demo**: `make demo F=F5.1`
- **Known limits**: never run on the real model yet. TODO(Lead): "en 1995" becomes 1995-01-01,
  but Q018 of the test set uses 1993-03-15 for "en 1993".

## F5.2 Answer generation (owner: Anas)
- **Key function**: `AnswerGenerator.generate` (one JSON call, `answer_generation.v1.txt`).
- **What code decides**: the displayed text is rebuilt from the claims, so a sentence outside
  them never appears; "cannot answer" carries a fixed reason, never a model sentence; the
  newer-version notice is added when the verifier asks for it.
- **Tests**: `test_generator.py` (alone, with the real verifier, and the whole pipeline).
  **Demo**: `make demo F=F5.2`
- **Known limits**: never run on the real model yet. The pipeline passes `trace=None` and no
  `calc_outputs`: TODO(Lead) when F5.4 is wired. In `LLM_MODE=fake` without a script, Q1 answers
  "out of scope", so the application refuses every question.
