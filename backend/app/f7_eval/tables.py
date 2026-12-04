"""Evaluation comparison table formatting contract (Feature F7.4)."""

import csv
import io
from collections.abc import Sequence
from typing import Literal

from app.common.models import RunReport


# @feature F7.4  comparison_table - formats evaluation RunReports as Markdown or CSV
# @tests   backend/tests/f7_eval/test_contracts.py
# @demo    make demo F=F7.4
def comparison_table(
    reports: Sequence[RunReport],
    *,
    fmt: Literal["markdown", "csv"] = "markdown",
) -> str:
    """Format multiple RunReport summaries into a report-ready Markdown or CSV table.

    Owner: Moundji. Feature F7.4. Includes hit@1/3/5, MRR, refusal_accuracy, citation_validity.
    Inputs: sequence of RunReport and output format ('markdown' or 'csv'). Outputs: table str.
    Example: comparison_table([bm25_report, hybrid_report], fmt="markdown")
    """
    if fmt not in ("markdown", "csv"):
        raise ValueError(f"Unknown format {fmt!r}, expected 'markdown' or 'csv'")

    headers = [
        "Run",
        "Retriever",
        "n",
        "Hit@1",
        "Hit@3",
        "Hit@5",
        "MRR",
        "Refusal Acc",
        "Citation Val",
    ]

    rows: list[list[str]] = []
    for r in reports:
        refusal_str = (
            f"{r.summary.refusal_accuracy:.3f}" if r.summary.refusal_accuracy is not None else "-"
        )
        citation_str = (
            f"{r.summary.citation_validity:.3f}" if r.summary.citation_validity is not None else "-"
        )
        rows.append(
            [
                r.config.name,
                r.config.retriever,
                str(r.summary.n),
                f"{r.summary.hit_at_1:.3f}",
                f"{r.summary.hit_at_3:.3f}",
                f"{r.summary.hit_at_5:.3f}",
                f"{r.summary.mrr:.3f}",
                refusal_str,
                citation_str,
            ]
        )

    if fmt == "csv":
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(headers)
        writer.writerows(rows)
        return out.getvalue()

    # Markdown format
    header_line = "| " + " | ".join(headers) + " |"
    aligns = [":---", ":---", ":---:", ":---:", ":---:", ":---:", ":---:", ":---:", ":---:"]
    sep_line = "| " + " | ".join(aligns) + " |"
    if not rows:
        return f"{header_line}\n{sep_line}\n"

    table_rows = ["| " + " | ".join(row) + " |" for row in rows]
    return f"{header_line}\n{sep_line}\n" + "\n".join(table_rows) + "\n"
