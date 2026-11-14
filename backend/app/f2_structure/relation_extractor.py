"""Legal text relation extraction contract (Feature F2.4)."""

from collections.abc import Sequence

from app.common.llm_gateway import LLMGateway
from app.common.models import ProposedRelation


# @feature F2.4  RelationExtractor - extracts cites/modifies/abrogates relations from legal text
# @tests   backend/tests/f2_structure/test_contracts.py
# @demo    make demo F=F2.4
class RelationExtractor:
    """Stub extractor proposing cross-text relations from preambles and article bodies.

    Owner: Anas. Feature F2.4.
    Inputs: optional LLMGateway for ambiguous prose extraction fallback.
    Outputs: RelationExtractor instance.
    Example: RelationExtractor(gateway=None)
    """

    def __init__(self, gateway: LLMGateway | None = None) -> None:
        """Store optional LLM gateway."""
        self.gateway = gateway

    # @feature F2.4  RelationExtractor.extract_from_preamble - extracts visa relations from preamble
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.4
    def extract_from_preamble(self, preamble: str, *, main_ref_key: str) -> list[ProposedRelation]:
        """Extract 'applies'/'cites' relation proposals from document preamble visas.

        Owner: Anas. Feature F2.4. Deterministic regex first, optional gateway fallback.
        Inputs: preamble prose and main_ref_key. Outputs: list[ProposedRelation].
        Example: extractor.extract_from_preamble("Vu la loi...", main_ref_key="fake-dec")
        """
        raise NotImplementedError(
            "RelationExtractor.extract_from_preamble: not implemented yet (Anas, F2.4)"
        )

    # @feature F2.4  RelationExtractor.extract_from_text - extracts modifying/abrogating links
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.4
    def extract_from_text(
        self,
        text: str,
        *,
        source_ref_key: str,
        known_ref_keys: Sequence[str],
    ) -> list[ProposedRelation]:
        """Extract proposed modify, abrogate, complete or cite relations from article text.

        Owner: Anas. Feature F2.4. Canonicalizes referenced texts against known_ref_keys.
        Inputs: text, source_ref_key, known_ref_keys. Outputs: list[ProposedRelation].
        Example: extractor.extract_from_text("...", source_ref_key="fake-a", known_ref_keys=[])
        """
        raise NotImplementedError(
            "RelationExtractor.extract_from_text: not implemented yet (Anas, F2.4)"
        )
