# LLM Prompts

Prompts sent to the generative model (Groq openai/gpt-oss-120b) are managed in this directory.

## Rules

- Prompts must live as versioned text files named `<name>.v<N>.txt` (e.g. `query_analysis.v1.txt`, `verify_claims.v1.txt`).
- Prompts must never be declared as inline string literals in code.
- Every prompt change requires bumping `<N>` to maintain auditability and reproducibility.
- Prompts contain only public legal text and instructions; never include credentials or private data.
