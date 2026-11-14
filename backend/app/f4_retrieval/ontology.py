"""Ontology query expansion service contract (Feature F4.4)."""

from pathlib import Path

from app.common.models import ExpansionResult, Language


# @feature F4.4  OntologyService - expands queries with synonyms and concept hierarchy
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.4
class OntologyService:
    """Stub bilingual labour-law ontology query expansion service.

    Owner: Moundji. Feature F4.4.
    Inputs: db_path containing concept and concept_synonym tables.
    Outputs: OntologyService instance.
    Example: OntologyService(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store database path."""
        self.db_path = db_path

    # @feature F4.4  OntologyService.expand - returns deterministic expansion terms for query
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.4
    def expand(
        self,
        query: str,
        *,
        language: Language = "fr",
        max_terms: int = 8,
    ) -> ExpansionResult:
        """Expand query using matched ontology synonyms, child concepts, and parent concepts.

        Owner: Moundji. Feature F4.4. Guarantees at most max_terms deduplicated terms without
        repeating tokens already present in query.
        Example: service.expand("licenciement", language="fr", max_terms=8)
        """
        raise NotImplementedError("OntologyService.expand: not implemented yet (Moundji, F4.4)")
