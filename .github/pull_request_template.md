## What it does

<!-- Concise explanation of what this pull request introduces or changes. -->

## Why this approach

<!-- Rationale behind the implementation choices. Readable beats clever. -->

## What would break it

<!-- Edge cases, potential breaking assumptions, or environmental sensitivities. -->

## Feature IDs

<!-- List feature IDs implemented or touched, e.g. F3.3, X3 -->

## How I tested

<!-- Exact commands executed and their output summary. -->
- Command: `python tools/run.py test`
- Result:

- Command: `python tools/run.py lint`
- Result:

## Explain-back question for the buddy

<!-- One question the reviewer/buddy must be able to answer at oral defence. -->

## Checklist

- [ ] Tests pass offline (`python tools/run.py test`)
- [ ] Code formatting and linter pass (`python tools/run.py lint`)
- [ ] Tag contract block present above all public classes/functions/methods
- [ ] Feature index regenerated (`python tools/run.py index`)
- [ ] No secrets, sqlite files, or raw PDFs committed
- [ ] Relevant documentation under `docs/` updated
- [ ] Pull request targets `dev`
