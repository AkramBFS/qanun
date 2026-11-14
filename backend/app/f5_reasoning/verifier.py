"""Deterministic citation and numeric verification contracts (Feature F5.3)."""

from collections.abc import Sequence
from pathlib import Path

from app.common.models import ArticleVersionView, GeneratedAnswer, VerificationReport


# @feature F5.3  normalize_for_match - normalizes legal prose for exact quote verification
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.3
def normalize_for_match(text: str) -> str:
    """Normalize legal text consistently for quote substring verification.

    Owner: Anas. Feature F5.3. Canonical normalization: Unicode NFC, lowercase, apostrophes
    unified, whitespace collapsed, Arabic diacritics and tatweel removed.
    Inputs: raw text string. Outputs: normalized string.
    Example: normalize_for_match("L’art.  33")
    """
    raise NotImplementedError("normalize_for_match: not implemented yet (Anas, F5.3)")


# @feature F5.3  CitationVerifier - deterministically checks claims, quotes, numbers, dates
# @tests   backend/tests/f5_reasoning/test_contracts.py
# @demo    make demo F=F5.3
class CitationVerifier:
    """Stub deterministic verifier ensuring generated claims match grounded corpus context.

    Owner: Anas. Feature F5.3.
    Inputs: db_path pointing to the corpus SQLite database.
    Outputs: CitationVerifier instance.
    Example: CitationVerifier(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store database path without opening connections."""
        self.db_path = db_path

    # @feature F5.3  CitationVerifier.verify - enforces six grounding checks on GeneratedAnswer
    # @tests   backend/tests/f5_reasoning/test_contracts.py
    # @demo    make demo F=F5.3
    def verify(
        self,
        generated: GeneratedAnswer,
        *,
        context: Sequence[ArticleVersionView],
        as_of: str,
        calc_outputs: Sequence[str] = (),
        attempt: int = 1,
    ) -> VerificationReport:
        """Verify generated claims and numbers against context and calc_outputs on as_of.

        Owner: Anas. Feature F5.3. Checks: (1) every cited ref in context; (2) version
        in force on as_of with reliable lookup; (3) normalized quote substring in article;
        (4) every number/date in cited article or calc_outputs; (5) every sentence mapped
        to a claim; (6) any newer version mentioned.
        """
        raise NotImplementedError("CitationVerifier.verify: not implemented yet (Anas, F5.3)")
