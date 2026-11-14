"""Evaluation comparison table formatting contract (Feature F7.4)."""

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
    raise NotImplementedError("comparison_table: not implemented yet (Moundji, F7.4)")
