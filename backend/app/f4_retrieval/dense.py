"""Dense vector embedding and retrieval contracts (Feature F4.2)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from app.common.models import Language, RetrievedArticle
from app.f3_versions.version_manager import VersionManager

if TYPE_CHECKING:
    import numpy as np


# @feature F4.2  TextEmbedder - protocol for dense multilingual text embedders
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.2
@runtime_checkable
class TextEmbedder(Protocol):
    """Protocol for text embedding backends used by DenseRetriever.

    Owner: Lead. Feature F4.2.
    Attributes: name model identifier and dim output vector dimension.
    Example: embedder.encode(["hello"], is_query=True)
    """

    name: str
    dim: int

    # @feature F4.2  TextEmbedder.encode - encodes texts into normalized embedding matrix
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.2
    def encode(self, texts: Sequence[str], *, is_query: bool = False) -> np.ndarray:
        """Encode input strings into a float32 NumPy matrix of shape (len(texts), dim).

        Owner: Lead. Feature F4.2. Uses query prefix when is_query is True if required.
        Example: embedder.encode(["conge annuel"], is_query=True)
        """
        ...


# @feature F4.2  BgeM3Embedder - BAAI/bge-m3 embedder stub contract
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.2
class BgeM3Embedder:
    """Stub local multilingual embedder backed by BAAI/bge-m3.

    Owner: Lead. Feature F4.2.
    Inputs: torch device string and max_length token cap.
    Outputs: BgeM3Embedder instance.
    Example: BgeM3Embedder(device="cpu", max_length=1024)
    """

    name: str = "BAAI/bge-m3"
    dim: int = 1024

    def __init__(self, *, device: str = "cpu", max_length: int = 1024) -> None:
        """Store embedder runtime configuration lazily without loading model weights."""
        self.device = device
        self.max_length = max_length

    # @feature F4.2  BgeM3Embedder.encode - encodes strings using BAAI/bge-m3
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.2
    def encode(self, texts: Sequence[str], *, is_query: bool = False) -> np.ndarray:
        """Load BAAI/bge-m3 lazily on first call and return L2-normalized embeddings.

        Owner: Lead. Feature F4.2. Real implementation imports heavy ML libraries inside call.
        Example: embedder.encode(["text"], is_query=False)
        """
        raise NotImplementedError("BgeM3Embedder.encode: not implemented yet (Lead, F4.2)")


# @feature F4.2  DenseRetriever - NumPy cosine similarity retriever contract
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.2
class DenseRetriever:
    """Stub cosine-similarity dense retriever over precomputed article vectors.

    Owner: Lead. Feature F4.2.
    Inputs: db_path, TextEmbedder, vectors_path (.npz), and optional VersionManager.
    Outputs: DenseRetriever instance conforming to Retriever protocol.
    Example: DenseRetriever(db_path, embedder, vectors_path)
    """

    name: str = "dense"

    def __init__(
        self,
        db_path: Path,
        embedder: TextEmbedder,
        vectors_path: Path,
        version_manager: VersionManager | None = None,
    ) -> None:
        """Store database path, embedder, vector matrix path, and version manager."""
        self.db_path = db_path
        self.embedder = embedder
        self.vectors_path = vectors_path
        self.version_manager = version_manager

    # @feature F4.2  DenseRetriever.search - searches dense vector index filtered by date
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.2
    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[Language, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Embed query and rank in-force article versions by cosine similarity.

        Owner: Lead. Feature F4.2. Guarantees Retriever contract: rank from 1, reliable
        in-force versions only on as_of, at most k, requested languages only, deterministic.
        Example: retriever.search("conge", k=10)
        """
        raise NotImplementedError("DenseRetriever.search: not implemented yet (Lead, F4.2)")


# @feature F4.2  export_articles_jsonl - exports article versions for external embedding
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.2
def export_articles_jsonl(
    db_path: Path,
    out_path: Path,
    *,
    languages: tuple[Language, ...] | None = None,
) -> int:
    """Write one JSON object per article version (version_id, ref, language, text) for Colab.

    Owner: Lead. Feature F4.2. Guarantees deterministic order matching list_version_ids.
    Inputs: db_path, output JSONL file path, optional language filter. Outputs: count written.
    Example: export_articles_jsonl(Path("corp.sqlite"), Path("articles.jsonl"))
    """
    raise NotImplementedError("export_articles_jsonl: not implemented yet (Lead, F4.2)")


# @feature F4.2  import_embeddings - imports precomputed npz embeddings into SQLite metadata
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.2
def import_embeddings(db_path: Path, npz_path: Path, *, model_name: str) -> int:
    """Store vector metadata rows from a Colab .npz archive into article_embedding table.

    Owner: Lead. Feature F4.2. Validates vector dimension and existing version_ids.
    Inputs: db_path, npz_path, model_name. Outputs: count of imported embedding rows.
    Example: import_embeddings(Path("corp.sqlite"), Path("vecs.npz"), model_name="BAAI/bge-m3")
    """
    raise NotImplementedError("import_embeddings: not implemented yet (Lead, F4.2)")
