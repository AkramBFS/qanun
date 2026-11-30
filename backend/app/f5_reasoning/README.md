# F5 Reasoning

## Purpose
Coordinates the multi-stage answer pipeline: query analysis, schema-constrained generation of legal claims via the course model (Groq openai/gpt-oss-120b), deterministic claim verification against cited text versions, execution of deterministic calculation rules, refusal handling, and final composition with calibrated confidence.

## Input
TODO

## Output
TODO

## Key functions
- `# @feature F5.4  elapsed - computes calendar years, months, days between ISO dates`
- `# @feature F5.4  add_period - shifts an ISO date by exact calendar days, months or years`
- `# @feature F5.4  seniority_months - computes completed seniority months between ISO dates`
- `# @feature F5.4  RuleEngine - deterministic forward-chaining engine over RuleCards`
- `# @feature F5.4  missing_facts - identifies unresolved input fields needed by rules`
- `# @feature F5.4  load_rule_cards - loads RuleCards associated with article versions`

## Tests
- `backend/tests/f5_reasoning/test_calculator.py`
- `backend/tests/f5_reasoning/test_rule_engine.py`
- `backend/tests/f5_reasoning/test_contracts.py`

## Demo
`make demo F=F5.4`

## Known limits
- Calculation family (trial period, annual leave, or notice period) is to be decided by the team; the calculator and rule engine operate on generic calendar math and declarative rule cards without embedded statutory values.

## Owner
TODO

## Buddy
TODO
