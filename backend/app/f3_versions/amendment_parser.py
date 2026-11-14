"""Amendment text parsing contract (Feature F3.1)."""

from app.common.models import AmendmentOperation


# @feature F3.1  parse_amendment_text - extracts structured amendment operations from legal prose
# @tests   backend/tests/f3_versions/test_contracts.py
# @demo    make demo F=F3.1
def parse_amendment_text(
    text: str,
    *,
    target_ref_key: str,
    default_effective_date: str | None = None,
) -> list[AmendmentOperation]:
    """Parse an amending article body into structured modify/insert/abrogate operations.

    Owner: Anas. Feature F3.1. Real implementation extracts target numbers, operation kind,
    new content when present, and falls back to default_effective_date when implicit.
    Inputs: prose text, target_ref_key, optional default_effective_date.
    Outputs: list of AmendmentOperation records.
    Example: parse_amendment_text("...", target_ref_key="fake-law")
    """
    raise NotImplementedError("parse_amendment_text: not implemented yet (Anas, F3.1)")
