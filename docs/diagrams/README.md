# Architecture Diagrams

Diagram sources in this directory are written in [Mermaid](https://mermaid.js.org/) (`.mmd`).
They can be rendered natively in GitHub Markdown using ````mermaid ... ```` code fences.

## Exporting Images with Mermaid CLI

To render diagrams to PNG or SVG locally without committing generated image binaries:

```bash
# Using npx (do not install globally or add to repo dependencies):
npx @mermaid-js/mermaid-cli -i docs/diagrams/er.mmd -o docs/diagrams/er.png
npx @mermaid-js/mermaid-cli -i docs/diagrams/activity-s2-answer.mmd -o docs/diagrams/activity-s2-answer.svg
```

## Diagram Files

- `er.mmd`: Entity-relationship data model (generated from schema migrations via `python tools/gen_er.py`; do not edit by hand).
- `class-domain.mmd`: Core domain classes and dataclasses
- `class-services.mmd`: Service layer interfaces
- `activity-s1-ingestion.mmd`: JO ingestion activity diagram (Scenario S1)
- `activity-s2-answer.mmd`: Q0–Q8 answer pipeline activity diagram (Scenario S2)
