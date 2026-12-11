# LLM Prompts

Prompts sent to the generative model (Groq `openai/gpt-oss-120b`) are managed in this directory.

## Active prompts

- `condense_question.v1.txt` (`F5.1`): stateless follow-up condensation rewriting the latest user message into one standalone question from quoted conversation context (`D-029`).
- `query_analysis.v2.txt` (`F5.1`): multilingual query analysis returning `question_language`, optional `reply_language`, `search_query_fr`, scope, difficulty, facts, concepts, and clarification. (`query_analysis.v1.txt` is kept untouched for auditability.)
- `answer_generation.v2.txt` (`F5.2`): unified multilingual answer generator writing prose in the resolved reply language (numbers as digits) while keeping citation quotes verbatim in the original legal text. (`answer_generation.v1.txt` is kept untouched for auditability.)
- `translate_fixed_messages.v1.txt` (`F5.5`): one-time cached localization of fixed user-facing notices (disclaimer, refusal reasons, retrieval-only notice, newer-version notice) from English into languages beyond the hand-written FR/AR/EN sets.
- `relevance_classify.v1.txt` (`F1.5`): cached borderline relevance classifier deciding whether a gazette text belongs to Algerian labour law (Loi 90-11 and its amending/applying texts) or is out of scope (nominations, budget, fonction publique, EPIC visa-only mentions).
- `relation_extract.v1.txt` (`F2.4`): optional cached LLM fallback extracting explicit cross-text relations when deterministic regex/parser rules find none.
- `concept_tag.v1.txt` (`F2.5`): optional cached LLM semantic concept tagger selecting labels strictly from the stored ontology when keyword tagging matches none.

## Rules

- Prompts must live as versioned text files named `<name>.v<N>.txt` (e.g. `query_analysis.v2.txt`, `answer_generation.v2.txt`).
- Prompts must never be declared as inline string literals in code.
- Every prompt change requires bumping `<N>` to maintain auditability and reproducibility (never overwrite `.v1.txt`).
- Prompts contain only public legal text and instructions; never include credentials, private data, or invented legal facts.
