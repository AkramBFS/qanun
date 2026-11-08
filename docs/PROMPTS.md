# Prompt Templates

Standard prompts used for AI coding assistance and oral defence preparation in Jurideazor.

---

## 1. Implement from Task Card

```text
Read AGENTS.md and task card <ID>.
Implement only what the card asks, only in the allowed files.
Add pytest tests.
End with the five-line explanation:
- What changed
- Why this approach
- What could break it
- How to test it
- One question the reviewer should be able to answer
```

---

## 2. Explain to Present

```text
Explain <file> as if I must present it to a professor at an oral defence:
- Purpose: what problem this file solves in Jurideazor.
- Data in and out: what structures/parameters enter and leave.
- The three key lines: the most critical algorithmic or logic lines and why they matter.
- One question he might ask: anticipating an exam question and providing the correct answer.
```

---

## 3. Tests from Docstring

```text
Write pytest tests for <function> from its docstring only:
- Test nominal behavior from the example in the docstring.
- Include at least two edge cases (e.g. empty inputs, boundary values).
- Include at least one failure case (e.g. raises expected exception).
- Ensure no external network calls are made.
```
