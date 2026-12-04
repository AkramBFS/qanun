"""Unified CLI search across BM25, dense and hybrid retrievers (Feature F4.1)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.common.app_logging import configure_logging
from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.models import CorpusLanguage
from app.common.repository import count_article_embeddings
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.common import format_result_line, validate_search_args
from app.f4_retrieval.dense import (
    BgeM3Embedder,
    DenseRetriever,
    EmbedderUnavailable,
    EmbeddingsMissing,
    make_embedder,
)
from app.f4_retrieval.fusion import HybridRetriever
from app.f4_retrieval.retriever import Retriever

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_VECTORS_PATH = REPO_ROOT / "data" / "embeddings" / "bge-m3.npz"


def _build_retrievers(db_path: Path) -> dict[str, Retriever]:
    """Build default bm25, dense and hybrid retrievers for db_path."""
    vm = VersionManager(db_path)
    bm25 = Bm25Retriever(db_path, version_manager=vm)
    dense = DenseRetriever(db_path, make_embedder(), DEFAULT_VECTORS_PATH, version_manager=vm)
    return {"bm25": bm25, "dense": dense, "hybrid": HybridRetriever([bm25, dense])}


def _parse_cli_args(
    argv: list[str] | None,
) -> tuple[str, str | None, int, str | None, tuple[CorpusLanguage, ...] | None]:
    """Parse CLI arguments for unified retrieval search."""
    parser = argparse.ArgumentParser(prog="python -m app.f4_retrieval.search_cli")
    parser.add_argument("query", help="Search query string")
    parser.add_argument("--method", choices=("bm25", "dense", "hybrid"), default=None)
    parser.add_argument("--k", type=int, default=10, help="Maximum results (1..100)")
    parser.add_argument("--as-of", dest="as_of", default=None, help="ISO date YYYY-MM-DD")
    parser.add_argument("--lang", choices=("fr", "ar", "both"), default="both")
    ns = parser.parse_args(argv)
    langs: tuple[CorpusLanguage, ...] | None = None if ns.lang == "both" else (ns.lang,)
    return ns.query, ns.method, ns.k, ns.as_of, langs


def _has_dense_embeddings(db_path: Path, dense_ret: Retriever | None) -> bool:
    """Return True if SQLite stores BGE-M3 (or configured dense) vectors or npz exists."""
    vec_path = getattr(dense_ret, "vectors_path", DEFAULT_VECTORS_PATH)
    if isinstance(vec_path, Path) and vec_path.is_file():
        return True
    model_names = [BgeM3Embedder.name]
    emb_name = getattr(getattr(dense_ret, "embedder", None), "name", None)
    if isinstance(emb_name, str) and emb_name not in model_names:
        model_names.append(emb_name)
    conn = connect(db_path)
    try:
        return any(count_article_embeddings(conn, name) > 0 for name in model_names)
    finally:
        conn.close()


def _pick_method(db_path: Path, requested: str | None, retrievers: dict[str, Retriever]) -> str:
    """Resolve explicit method or default to hybrid when embeddings exist else bm25."""
    if requested is not None:
        return requested
    if _has_dense_embeddings(db_path, retrievers.get("dense")):
        return "hybrid"
    print("dense embeddings not found: using bm25", file=sys.stderr)
    return "bm25"


# @feature F4.1  main - CLI entry point across BM25, dense and hybrid search
# @tests   backend/tests/f4_retrieval/test_search_cli.py
# @demo    make demo F=F4.1
def main(argv: list[str] | None = None) -> int:
    """Run CLI search using bm25, dense, or hybrid against the configured SQLite database.

    Owner: Lead. Feature F4.1.
    Inputs: Optional CLI argument list (defaults to sys.argv[1:]). Outputs: exit code 0 or 2.
    Example: main(["periode d'essai", "--method", "hybrid", "--k", "5"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()
    query, req_method, k, as_of, languages = _parse_cli_args(argv)
    try:
        validate_search_args(as_of, k, languages)
    except ValueError as exc:
        print(str(exc))
        return 2
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        print("database not found: run python tools/run.py db-init and db-load")
        return 2
    retrievers = _build_retrievers(db_path)
    method = _pick_method(db_path, req_method, retrievers)
    try:
        results = retrievers[method].search(query, as_of=as_of, k=k, languages=languages)
    except (EmbeddingsMissing, EmbedderUnavailable) as exc:
        print(str(exc))
        return 2
    if method == "hybrid" and "dense" in getattr(retrievers[method], "skipped", []):
        reasons = getattr(retrievers[method], "skip_reasons", {})
        reason = reasons.get("dense", "embeddings missing")
        if req_method == "hybrid":
            if "EmbedderUnavailable" in reason:
                print(reason)
            else:
                print(
                    "dense embeddings not found: "
                    "run 'python tools/run.py embed' or 'python tools/run.py import-embeddings'"
                )
            return 2
        print(f"dense unavailable ({reason}): using bm25", file=sys.stderr)
    if not results:
        print("no result")
        return 0
    for res in results:
        print(format_result_line(res, show_found_by=(method == "hybrid")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
