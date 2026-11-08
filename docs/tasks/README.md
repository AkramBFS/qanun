# Task Cards Workflow

Every engineering task in Jurideazor is scoped by a task card before any code is written.

## Workflow Rules

1. Each card targets exactly one feature or sub-feature ID from `tools/features.json`.
2. The card defines explicit inputs, outputs, acceptance test command, and a whitelist of files allowed to touch.
3. Feature work is executed on a dedicated branch branched from `dev`: `feature/<ID>-<slug>`.
4. When finished, the pull request description matches the task card and answers the five-line explanation.
5. Reviewer / buddy verifies the acceptance command and asks the explain-back question before approving.
