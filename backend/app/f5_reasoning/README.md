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
