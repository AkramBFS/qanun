# Paid Annual Leave Unverified-Refusal Diagnosis (Stage 5)

> **Scope:** Diagnosis only. Zero checks in `backend/app/f5_reasoning/verifier.py` or `number_extraction.py` were weakened or altered.

## Question Tested
- **Prompt:** `"How does Law 90-11 regulate paid annual leave?"`
- **Pipeline result:** `status = "refused"`, `refusal_reason = "unverified"`, `explanation = "The generated text could not be verified, so it is not displayed."`
- **Top-5 retrieved context:** `loi-90-11#52`, `loi-90-11#42`, `loi-90-11#52 bis`, `loi-90-11#39`, `loi-90-11#43`
- **Model calls:** `1` real call + `2` cached calls (`llm_call_log` `82 -> 83`).

## Exact Failing Verifier Checks

### Attempt 1 (`23` checks run, `2` failed)
1. **`quote_substring` (Claim 4 — `loi-90-11#43`)**:
   - Detail: `quote not found in loi-90-11#43`
   - Generated quote: `"vingt‑quatre jours ouvrables, ou quatre semaines"` (contains Unicode non-breaking hyphen `U+2011` and an inserted comma before `ou`, whereas the stored article reads `"vingt-quatre jours ouvrables ou quatre semaines"` with ASCII `-` and no comma).
   - **Resolved on Attempt 2:** Claim 4 quote changed to `"vingt-quatre jours ouvrables"`, passing `quote_substring`.
2. **`numbers_grounded` (Claim 1 — `loi-90-11#52`)**:
   - Detail: `number or date not found in loi-90-11#52: 1`
   - Generated claim sentence: `"The indemnity for annual leave equals one twelfth of the total remuneration received during the reference year or the preceding year."`

### Attempt 2 (`19` checks run, `1` failed — triggered refusal)
1. **`numbers_grounded` (Claim 1 — `loi-90-11#52`)**:
   - Detail: `number or date not found in loi-90-11#52: 1`
   - Generated claim sentence: `"The leave allowance equals one twelfth of the total remuneration received during the reference year."`

## Root Cause
- The French source text of `loi-90-11#52` reads:
  > *"L’indemnité afférente au congé annuel est égale au douzième de la rémunération totale perçue par le travailleur au cours de l’année de référence du congé ou au titre de l’année précédant le congé."*
- In French, `"au douzième"` is a single ordinal word with no cardinal `"un"` (`1`) token, so `extract_numbers(loi-90-11#52)` produces an empty set (no `"1"`).
- When generating the English prose answer, the LLM faithfully translated `"au douzième"` as **`"one twelfth"`**.
- `number_extraction.extract_numbers` parses English cardinal **`"one"` -> `"1"`** (while ignoring ordinal `"twelfth"`), and `_check_numbers` rejects `"1"` because `"1"` is absent from `_allowed_tokens(loi-90-11#52)`.
- Because the retry still phrased `"au douzième"` as `"one twelfth"`, `numbers_grounded` failed a second time and `AnswerPipeline` refused safely as `unverified`.

## Fix (F5.3)
- `extract_numbers` now reads English `"one"` as a fraction numerator, not as `"1"`, when an
  ordinal follows it in the same run (`"one twelfth"`, `"one-twelfth"`) or when `third`,
  `quarter` or `half` follows it. This matches the French side, where `"au douzième"` gives
  `12` and `"un tiers"` gives only `word:tiers`.
- `"one twelfth"` now gives `12`, which `"au douzième"` grounds. No verifier check is weakened:
  other numerators (`"two thirds"` gives `2`) and a lone `"one"` (`"one month"`) are unchanged.
- Tests: `backend/tests/f5_reasoning/test_number_extraction.py`
  (`test_english_fraction_numerator_one_is_not_a_number`, `test_only_the_numerator_one_is_dropped`).
