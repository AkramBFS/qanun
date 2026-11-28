# F5 Reasoning

## Purpose
Coordinates the multi-stage answer pipeline: query analysis, schema-constrained generation of legal claims via the course model (Groq openai/gpt-oss-120b), deterministic claim verification against cited text versions, execution of deterministic calculation rules, refusal handling, and final composition with calibrated confidence.

## Input
TODO

## Output
TODO

## Key functions
TODO

## Tests
TODO

## Demo
TODO

## Known limits
TODO

## Owner
TODO

## Buddy
TODO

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
