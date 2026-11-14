"""BM25 full-text retrieval contract (Feature F4.1)."""

from pathlib import Path

from app.common.models import Language, RetrievedArticle
from app.f3_versions.version_manager import VersionManager


# @feature F4.1  build_fts_query - converts user text into a safe FTS5 MATCH expression
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.1
def build_fts_query(text: str) -> str:
    """Turn free user text into a safe SQLite FTS5 MATCH expression.

    Owner: Lead. Feature F4.1. Guarantees quoting every token, joining with OR, dropping
    punctuation, keeping Arabic and accented Latin letters, returning empty string if empty.
    Inputs: free query text. Outputs: safe FTS5 MATCH query string.
    Example: build_fts_query("conge annuel")
    """
    raise NotImplementedError("build_fts_query: not implemented yet (Lead, F4.1)")


# @feature F4.1  Bm25Retriever - SQLite FTS5 BM25 retriever contract
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.1
class Bm25Retriever:
    """Stub SQLite FTS5 BM25 retriever conforming to Retriever protocol.

    Owner: Lead. Feature F4.1.
    Inputs: db_path to corpus SQLite and optional VersionManager for date filtering.
    Outputs: Bm25Retriever instance.
    Example: Bm25Retriever(Path("data/db/jurideazor.sqlite"))
    """

    name: str = "bm25"

    def __init__(self, db_path: Path, version_manager: VersionManager | None = None) -> None:
        """Store database path and optional version manager."""
        self.db_path = db_path
        self.version_manager = version_manager

    # @feature F4.1  Bm25Retriever.search - searches FTS5 index filtered by date and language
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.1
    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Search fts_article using build_fts_query and filter results via VersionManager.

        Owner: Lead. Feature F4.1. Guarantees Retriever contract (rank from 1, reliable
        in-force versions only on as_of, at most k, requested languages only, deterministic).
        Example: retriever.search("conge", k=10)
        """
        raise NotImplementedError("Bm25Retriever.search: not implemented yet (Lead, F4.1)")
