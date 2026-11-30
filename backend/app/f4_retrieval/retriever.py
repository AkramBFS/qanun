"""Shared Retriever protocol contract (Features F4.1-F4.3)."""

from typing import Protocol, runtime_checkable

from app.common.models import CorpusLanguage, RetrievedArticle


# @feature F4.1-F4.3  Retriever - protocol implemented by BM25, dense and hybrid retrievers
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.1
@runtime_checkable
class Retriever(Protocol):
    """Protocol implemented by all retrieval strategies (BM25, dense, hybrid).

    Owner: Lead. Feature F4.1.
    Attributes: name identifier string ('bm25', 'dense', 'hybrid').
    Example: isinstance(retriever, Retriever)
    """

    name: str

    # @feature F4.1-F4.3  Retriever.search - searches corpus versions on an optional date
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.1
    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[CorpusLanguage, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Return ranked RetrievedArticle results matching query.

        Contract: results sorted by rank starting at 1, only versions in force on as_of
        (today when None) and with reliable lookup, at most k, only requested languages
        (both when None), deterministic for equal input.
        Example: retriever.search("duree conge", as_of="2025-01-01", k=5)
        """
        ...
