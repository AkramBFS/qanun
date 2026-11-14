"""Ontology concept loading and article tagging contracts (Feature F2.5)."""

from pathlib import Path

from app.common.llm_gateway import LLMGateway


# @feature F2.5  OntologyTagger - manages concept vocabulary and article concept tags
# @tests   backend/tests/f2_structure/test_contracts.py
# @demo    make demo F=F2.5
class OntologyTagger:
    """Stub service loading ontology concepts from CSV and tagging corpus articles.

    Owner: Moundji. Feature F2.5.
    Inputs: db_path to SQLite corpus and optional LLMGateway for semantic tagging fallback.
    Outputs: OntologyTagger instance.
    Example: OntologyTagger(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path, gateway: LLMGateway | None = None) -> None:
        """Store database path and optional LLM gateway."""
        self.db_path = db_path
        self.gateway = gateway

    # @feature F2.5  OntologyTagger.load_concepts_csv - imports concepts and synonyms from CSV
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.5
    def load_concepts_csv(self, path: Path) -> int:
        """Load curated labour-law concepts and bilingual synonyms into SQLite.

        Owner: Moundji. Feature F2.5. Guarantees idempotent upsert without duplicates.
        Inputs: CSV path. Outputs: number of concept rows loaded.
        Example: tagger.load_concepts_csv(Path("data/fixtures/concepts.csv"))
        """
        raise NotImplementedError(
            "OntologyTagger.load_concepts_csv: not implemented yet (Moundji, F2.5)"
        )

    # @feature F2.5  OntologyTagger.tag_article - assigns matching concept slugs to an article
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.5
    def tag_article(self, article_id: int) -> list[str]:
        """Tag a single article with ontology concept identifiers.

        Owner: Moundji. Feature F2.5. Deterministic keyword matching plus optional gateway.
        Inputs: article_id primary key. Outputs: assigned concept slug list.
        Example: tagger.tag_article(42)
        """
        raise NotImplementedError("OntologyTagger.tag_article: not implemented yet (Moundji, F2.5)")

    # @feature F2.5  OntologyTagger.tag_all - tags untagged or all corpus articles in batch
    # @tests   backend/tests/f2_structure/test_contracts.py
    # @demo    make demo F=F2.5
    def tag_all(self, *, only_untagged: bool = True) -> int:
        """Run concept tagging across corpus articles in deterministic id order.

        Owner: Moundji. Feature F2.5. Skips already-tagged articles when only_untagged=True.
        Inputs: only_untagged flag. Outputs: number of newly tagged articles.
        Example: tagger.tag_all(only_untagged=True)
        """
        raise NotImplementedError("OntologyTagger.tag_all: not implemented yet (Moundji, F2.5)")
