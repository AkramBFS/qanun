"""Contract tests for F4 retrieval, embedding, ontology and graph stubs."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.f4_retrieval.bm25 import Bm25Retriever, build_fts_query
from app.f4_retrieval.dense import (
    BgeM3Embedder,
    DenseRetriever,
    TextEmbedder,
    export_articles_jsonl,
    import_embeddings,
)
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f4_retrieval.retriever import Retriever
from tests.contract_utils import assert_params

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_bm25_contracts(tmp_path: Path) -> None:
    """Verify Bm25Retriever and build_fts_query signatures, protocol and Lead stubs."""
    assert_params(Retriever.search, ["query", "as_of", "k", "languages"])
    assert_params(build_fts_query, ["text"])
    assert_params(Bm25Retriever.__init__, ["db_path", "version_manager"])
    assert_params(Bm25Retriever.search, ["query", "as_of", "k", "languages"])

    bm25 = Bm25Retriever(tmp_path / "fake.sqlite")
    assert bm25.name == "bm25"
    assert isinstance(bm25, Retriever)
    assert isinstance(HybridRetriever([bm25]), Retriever)
    with pytest.raises(NotImplementedError, match="Lead"):
        build_fts_query("conge annuel")
    with pytest.raises(NotImplementedError, match="Lead"):
        bm25.search("conge annuel")


def test_dense_contracts(tmp_path: Path) -> None:
    """Verify DenseRetriever, TextEmbedder, BgeM3Embedder and Colab export/import contracts."""
    assert_params(TextEmbedder.encode, ["texts", "is_query"])
    assert_params(BgeM3Embedder.__init__, ["device", "max_length"])
    assert_params(BgeM3Embedder.encode, ["texts", "is_query"])
    assert_params(
        DenseRetriever.__init__, ["db_path", "embedder", "vectors_path", "version_manager"]
    )
    assert_params(DenseRetriever.search, ["query", "as_of", "k", "languages"])
    assert_params(export_articles_jsonl, ["db_path", "out_path", "languages"])
    assert_params(import_embeddings, ["db_path", "npz_path", "model_name"])

    embedder = BgeM3Embedder()
    assert (embedder.name, embedder.dim) == ("BAAI/bge-m3", 1024)
    dense = DenseRetriever(tmp_path / "db.sqlite", embedder, tmp_path / "v.npz")
    assert dense.name == "dense"
    assert isinstance(dense, Retriever)
    for call in (
        lambda: embedder.encode(["fake"]),
        lambda: dense.search("fake"),
        lambda: export_articles_jsonl(tmp_path / "db.sqlite", tmp_path / "out.jsonl"),
        lambda: import_embeddings(tmp_path / "db.sqlite", tmp_path / "v.npz", model_name="m"),
    ):
        with pytest.raises(NotImplementedError, match="Lead"):
            call()


def test_dense_does_not_import_numpy_at_module_import() -> None:
    """Verify importing app.f4_retrieval.dense does not load numpy into sys.modules."""
    env = {**os.environ, "PYTHONPATH": str(BACKEND_DIR)}
    code = "import app.f4_retrieval.dense; import sys; print('numpy' in sys.modules)"
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, env=env
    )
    assert proc.stdout.strip() == "False"


def test_ontology_and_graph_contracts(tmp_path: Path) -> None:
    """Verify OntologyService and GraphService signatures and Moundji stubs."""
    assert_params(OntologyService.__init__, ["db_path"])
    assert_params(OntologyService.expand, ["query", "language", "max_terms"])
    assert_params(GraphService.__init__, ["db_path"])
    assert_params(GraphService.neighbors, ["article_ref"])
    assert_params(GraphService.expand, ["items", "as_of"])
    assert_params(GraphService.rank_by_norm, ["items"])
    assert_params(GraphService.export, ["ref_key", "as_of"])

    ont = OntologyService(tmp_path / "fake.sqlite")
    graph = GraphService(tmp_path / "fake.sqlite")
    for call in (
        lambda: ont.expand("conge"),
        lambda: graph.neighbors("fake-law#1"),
        lambda: graph.expand([]),
        lambda: graph.rank_by_norm([]),
        lambda: graph.export(),
    ):
        with pytest.raises(NotImplementedError, match="Moundji"):
            call()
