"""Dense vector embedding and retrieval contracts (Feature F4.2)."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import re
import sqlite3
import sys
import threading
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

from app.common.app_logging import configure_logging
from app.common.config import Settings, get_settings, resolve_db_path
from app.common.db import connect
from app.common.models import ArticleVersionView, CorpusLanguage, RetrievedArticle
from app.common.repository import (
    count_article_embeddings,
    count_embeddings_by_model,
    count_rows,
    fetch_version_views,
    list_missing_embedding_version_ids,
    list_version_ids,
    list_version_keys,
    load_article_embeddings,
    upsert_article_embedding,
)
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.common import build_results, validate_search_args

if TYPE_CHECKING:
    import numpy as np

TEXT_RECIPE_VERSION = "v1"
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_ARABIC_MARKS_RE = re.compile(r"[\u0640\u064b-\u0652\u0670]")
_NPZ_REQUIRED_KEYS = frozenset(
    {"refs", "content_hashes", "languages", "vectors", "model", "dim", "recipe", "max_length"}
)


# @feature F4.2  EmbedderUnavailable - raised when local embedder dependencies are missing
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
class EmbedderUnavailable(Exception):
    """Raised when sentence-transformers or required ML runtime dependencies are missing.

    Owner: Lead. Feature F4.2.
    Inputs: message explaining install command. Outputs: exception instance.
    Example: raise EmbedderUnavailable("sentence-transformers is not installed")
    """

    def __init__(self, *args: object) -> None:
        """Initialise exception with optional error message arguments."""
        super().__init__(*args)


# @feature F4.2  EmbeddingsMissing - raised when no dense vectors exist in DB or npz
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
class EmbeddingsMissing(Exception):
    """Raised when neither SQLite nor vectors_path holds embeddings for the active model.

    Owner: Lead. Feature F4.2.
    Inputs: message pointing to 'python tools/run.py embed' or 'import-embeddings'.
    Example: raise EmbeddingsMissing("run 'python tools/run.py embed'")
    """

    def __init__(self, *args: object) -> None:
        """Initialise exception with optional error message arguments."""
        super().__init__(*args)


# @feature F4.2  ImportReport - summary counts returned by import_embeddings_report
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
@dataclass(frozen=True)
class ImportReport:
    """Summary counters produced by importing an .npz embedding archive into SQLite.

    Owner: Lead. Feature F4.2.
    Inputs: written, unmatched_rows, versions_without_vector, total_rows counts.
    Outputs: immutable ImportReport dataclass.
    Example: ImportReport(written=10, unmatched_rows=0, versions_without_vector=0, total_rows=10)
    """

    written: int
    unmatched_rows: int
    versions_without_vector: int
    total_rows: int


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


# @feature F4.2  embedding_text - formats an ArticleVersionView for dense embedding
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def embedding_text(view: ArticleVersionView) -> str:
    """Build normalised embedding text '<last heading>\\n<content>' or '<content>'.

    Owner: Lead. Feature F4.2. Collapses whitespace runs and newlines inside content.
    Inputs: ArticleVersionView. Outputs: non-empty string; ValueError on empty content.
    Example: embedding_text(view)
    """
    body = " ".join(view.content.split())
    if not body:
        raise ValueError(f"ArticleVersionView {view.version_id} has empty content")
    heading = " ".join(view.heading_path[-1].split()) if view.heading_path else ""
    return f"{heading}\n{body}" if heading else body


def _hash_tokens(text: str) -> list[str]:
    """Normalise NFC, lowercase, strip Arabic marks/accents, drop 1-char tokens."""
    nfc = _ARABIC_MARKS_RE.sub("", unicodedata.normalize("NFC", text)).lower()
    folded = "".join(
        ch for ch in unicodedata.normalize("NFD", nfc) if unicodedata.category(ch) != "Mn"
    )
    return [tok for tok in _TOKEN_RE.findall(folded) if len(tok) > 1]


def _hash_feature(feature: str, dim: int) -> tuple[int, float]:
    """Hash one token or bigram deterministically into (bucket_index, +1/-1 sign)."""
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    idx = int.from_bytes(digest[:7], "little") % dim
    sign = 1.0 if (digest[7] & 1) else -1.0
    return idx, sign


def _encode_one_hash(text: str, dim: int, np_mod: Any) -> Any:
    """Encode a single text string into an L2-normalised feature-hashing vector."""
    vec = np_mod.zeros(dim, dtype=np_mod.float32)
    tokens = _hash_tokens(text)
    for tok in tokens:
        idx, sign = _hash_feature(tok, dim)
        vec[idx] += sign
    for t0, t1 in zip(tokens, tokens[1:], strict=False):
        idx, sign = _hash_feature(f"{t0} {t1}", dim)
        vec[idx] += 0.5 * sign
    norm = float(np_mod.linalg.norm(vec))
    if norm > 0.0:
        vec /= norm
    return vec


# @feature F4.2  HashingEmbedder - deterministic feature-hashing embedder for offline tests
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
class HashingEmbedder:
    """Deterministic feature-hashing embedder for offline tests without ML weights.

    Owner: Lead. Feature F4.2.
    Inputs: dim positive integer embedding dimension (default 128).
    Outputs: HashingEmbedder instance conforming to TextEmbedder.
    Example: HashingEmbedder(128).encode(["texte test"], is_query=True)
    """

    def __init__(self, dim: int = 128) -> None:
        """Initialise hashing embedder dimension and identifier name."""
        if isinstance(dim, bool) or dim <= 0:
            raise ValueError(f"dim must be a positive integer, got {dim!r}")
        self.dim = dim
        self.name = f"hashing-{dim}"

    # @feature F4.2  HashingEmbedder.encode - hashes tokens and bigrams into float32 vectors
    # @tests   backend/tests/f4_retrieval/test_dense.py
    # @demo    make demo F=F4.2
    def encode(self, texts: Sequence[str], *, is_query: bool = False) -> np.ndarray:
        """Encode texts into L2-normalised float32 vectors of shape (len(texts), dim).

        Owner: Lead. Feature F4.2. Returns zero vector for empty or token-less text.
        Example: HashingEmbedder(128).encode(["bonjour monde"])
        """
        del is_query
        import numpy as np

        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.stack([_encode_one_hash(txt, self.dim, np) for txt in texts]).astype(np.float32)


# @feature F4.2  BgeM3Embedder - BAAI/bge-m3 embedder adapter
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
class BgeM3Embedder:
    """Lazy local multilingual embedder backed by BAAI/bge-m3 via sentence-transformers.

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
        self._lock = threading.Lock()
        self._model: Any = None

    def _load_model(self) -> Any:
        """Lazily import sentence_transformers and instantiate BAAI/bge-m3 once."""
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
            try:
                st_mod = importlib.import_module("sentence_transformers")
            except ImportError as exc:
                raise EmbedderUnavailable(
                    "sentence-transformers is not installed; "
                    "run: python -m pip install -r backend/requirements-embed.txt"
                ) from exc
            model = st_mod.SentenceTransformer(self.name, device=self.device)
            model.max_seq_length = self.max_length
            self._model = model
            return model

    # @feature F4.2  BgeM3Embedder.encode - encodes strings using BAAI/bge-m3
    # @tests   backend/tests/f4_retrieval/test_dense.py
    # @demo    make demo F=F4.2
    def encode(self, texts: Sequence[str], *, is_query: bool = False) -> np.ndarray:
        """Load BAAI/bge-m3 lazily on first call and return L2-normalized embeddings.

        Owner: Lead. Feature F4.2. Real implementation imports heavy ML libraries inside call.
        Example: embedder.encode(["text"], is_query=False)
        """
        del is_query
        import numpy as np

        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        model = self._load_model()
        vecs = model.encode(
            list(texts),
            batch_size=get_settings().embed_batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vecs, dtype=np.float32)


# @feature F4.2  make_embedder - builds BgeM3Embedder from application settings
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def make_embedder(settings: Settings | None = None) -> BgeM3Embedder:
    """Construct a BgeM3Embedder from Settings (or get_settings() when omitted).

    Owner: Lead. Feature F4.2.
    Inputs: optional Settings. Outputs: configured BgeM3Embedder instance.
    Example: make_embedder()
    """
    cfg = settings if settings is not None else get_settings()
    return BgeM3Embedder(device=cfg.embed_device, max_length=cfg.embed_max_length)


# @feature F4.2  DenseRetriever - NumPy cosine similarity retriever
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
class DenseRetriever:
    """Cosine-similarity dense retriever over precomputed SQLite or .npz article vectors.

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
        self._lock = threading.Lock()
        self._cache: tuple[Any, Any] | None = None

    # @feature F4.2  DenseRetriever.reload - clears cached vector matrix so next search reloads
    # @tests   backend/tests/f4_retrieval/test_dense.py
    # @demo    make demo F=F4.2
    def reload(self) -> None:
        """Drop cached embedding matrix so the next search reads fresh vectors from disk.

        Owner: Lead. Feature F4.2.
        Example: retriever.reload()
        """
        with self._lock:
            self._cache = None

    def _load_from_npz_readonly(self, conn: sqlite3.Connection) -> tuple[Any, Any] | None:
        """Match vectors_path rows in memory against DB keys without writing to SQLite."""
        import numpy as np

        if not self.vectors_path.is_file():
            return None
        refs, hashes, vectors, _ = _load_and_validate_npz(
            self.vectors_path, model_name=self.embedder.name
        )
        vid_by_key = {(ref, ch): vid for vid, ref, _, ch in list_version_keys(conn)}
        matched: list[tuple[int, Any]] = []
        for ref, ch, vec in zip(refs, hashes, vectors, strict=True):
            vid = vid_by_key.get((ref, ch))
            norm = float(np.linalg.norm(vec))
            if vid is not None and np.isfinite(norm) and norm > 0.0:
                matched.append((vid, (vec / norm).astype(np.float32)))
        if not matched:
            return None
        matched.sort(key=lambda pair: pair[0])
        ids = np.array([vid for vid, _ in matched], dtype=np.int64)
        return ids, np.stack([vec for _, vec in matched]).astype(np.float32)

    def _load_matrix(self) -> tuple[Any, Any]:
        """Load version_id vector matrix from SQLite, else read-only vectors_path fallback."""
        import numpy as np

        conn = connect(self.db_path)
        try:
            stored = load_article_embeddings(conn, self.embedder.name)
            if stored:
                ids = np.array([vid for vid, _ in stored], dtype=np.int64)
                mat = np.stack([np.frombuffer(b, dtype=np.float32) for _, b in stored])
                return ids, mat.astype(np.float32)
            fallback = self._load_from_npz_readonly(conn)
            if fallback is not None:
                return fallback
        finally:
            conn.close()
        raise EmbeddingsMissing(
            f"No embeddings found for {self.embedder.name!r}: "
            "run 'python tools/run.py embed' or 'python tools/run.py import-embeddings'"
        )

    def _ensure_loaded(self) -> tuple[Any, Any]:
        """Return cached (version_ids, matrix), loading lazily once under lock."""
        cached = self._cache
        if cached is not None:
            return cached
        with self._lock:
            if self._cache is None:
                self._cache = self._load_matrix()
            return self._cache

    def _rank_candidates(
        self, version_ids: Any, matrix: Any, q_vec: Any
    ) -> tuple[list[tuple[int, float]], dict[int, ArticleVersionView]]:
        """Score matrix against query vector, sort top 1000, and fetch ArticleVersionViews."""
        import numpy as np

        scores = np.clip(matrix @ q_vec, -1.0, 1.0)
        order = np.lexsort((version_ids, -scores))[:1000]
        candidates = [(int(version_ids[idx]), float(scores[idx])) for idx in order]
        if not candidates:
            return [], {}
        conn = connect(self.db_path)
        try:
            views = fetch_version_views(conn, [vid for vid, _ in candidates])
        finally:
            conn.close()
        return candidates, {view.version_id: view for view in views}

    # @feature F4.2  DenseRetriever.search - searches dense vector index filtered by date
    # @tests   backend/tests/f4_retrieval/test_dense.py
    # @demo    make demo F=F4.2
    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[CorpusLanguage, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Embed query and rank in-force article versions by cosine similarity.

        Owner: Lead. Feature F4.2. Guarantees Retriever contract: rank from 1, reliable
        in-force versions only on as_of, at most k, requested languages only, deterministic.
        Example: retriever.search("conge", k=10)
        """
        import numpy as np

        as_of_date = validate_search_args(as_of, k, languages)
        if not query.strip():
            return []
        version_ids, matrix = self._ensure_loaded()
        q_vec = np.asarray(self.embedder.encode([query], is_query=True), dtype=np.float32)[0]
        if float(np.linalg.norm(q_vec)) == 0.0:
            return []
        candidates, views_by_id = self._rank_candidates(version_ids, matrix, q_vec)
        return build_results(
            "dense",
            candidates,
            views_by_id,
            as_of=as_of_date,
            languages=languages,
            version_manager=self.version_manager,
            k=k,
        )


# @feature F4.2  export_articles_jsonl - exports article versions for external embedding
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def export_articles_jsonl(
    db_path: Path,
    out_path: Path,
    *,
    languages: tuple[CorpusLanguage, ...] | None = None,
) -> int:
    """Write one sorted JSON object per article version in deterministic list_version_ids order.

    Owner: Lead. Feature F4.2.
    Inputs: db_path, output JSONL file path, optional language filter. Outputs: lines written.
    Example: export_articles_jsonl(Path("corp.sqlite"), Path("articles.jsonl"))
    """
    conn = connect(db_path)
    try:
        keys = list_version_keys(conn, languages=languages)
        views = {v.version_id: v for v in fetch_version_views(conn, [row[0] for row in keys])}
    finally:
        conn.close()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as fh:
        for vid, ref, lang, c_hash in keys:
            payload = {
                "content_hash": c_hash,
                "language": lang,
                "ref": ref,
                "text": embedding_text(views[vid]),
                "version_id": vid,
            }
            fh.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    return len(keys)


def _embed_batch(
    conn: sqlite3.Connection,
    batch_ids: Sequence[int],
    embedder: TextEmbedder,
    np_mod: Any,
) -> int:
    """Encode and upsert one batch of article version vectors."""
    views = fetch_version_views(conn, batch_ids)
    texts = [embedding_text(view) for view in views]
    vecs = np_mod.asarray(embedder.encode(texts, is_query=False), dtype=np_mod.float32)
    for view, vec in zip(views, vecs, strict=True):
        upsert_article_embedding(
            conn,
            version_id=view.version_id,
            model=embedder.name,
            dim=embedder.dim,
            vector=vec.astype(np_mod.float32).tobytes(),
        )
    return len(views)


# @feature F4.2  embed_corpus - computes and stores corpus embeddings in SQLite
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def embed_corpus(
    db_path: Path,
    embedder: TextEmbedder,
    *,
    languages: tuple[CorpusLanguage, ...] | None = None,
    batch_size: int = 8,
    limit: int | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> int:
    """Compute embeddings for corpus versions and upsert them into article_embedding.

    Owner: Lead. Feature F4.2.
    Inputs: db_path, TextEmbedder, optional languages/limit, batch_size, progress callback.
    Outputs: total number of embedding rows written.
    Example: embed_corpus(Path("corp.sqlite"), HashingEmbedder(128), batch_size=8)
    """
    if isinstance(batch_size, bool) or batch_size < 1:
        raise ValueError(f"batch_size must be >= 1, got {batch_size!r}")
    if limit is not None and (isinstance(limit, bool) or limit < 1):
        raise ValueError(f"limit must be >= 1 or None, got {limit!r}")
    import numpy as np

    conn = connect(db_path)
    try:
        version_ids = list_version_ids(conn, languages=languages)
        if limit is not None:
            version_ids = version_ids[:limit]
        written, total = 0, len(version_ids)
        for start in range(0, total, batch_size):
            written += _embed_batch(conn, version_ids[start : start + batch_size], embedder, np)
            if progress is not None:
                progress(written, total)
        conn.commit()
        return written
    finally:
        conn.close()


# @feature F4.2  embed_missing_versions - embeds only versions lacking a stored vector
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def embed_missing_versions(
    db_path: Path,
    embedder: TextEmbedder,
    *,
    languages: tuple[CorpusLanguage, ...] | None = None,
    batch_size: int = 8,
    limit: int | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> int:
    """Compute and upsert embeddings only for article_versions missing a stored vector.

    Inputs: db_path, TextEmbedder, optional languages/limit, batch_size, progress callback.
    Outputs: number of newly embedded article versions (existing vectors untouched).
    Example: embed_missing_versions(Path("corp.sqlite"), HashingEmbedder(128))
    """
    if isinstance(batch_size, bool) or batch_size < 1:
        raise ValueError(f"batch_size must be >= 1, got {batch_size!r}")
    if limit is not None and (isinstance(limit, bool) or limit < 1):
        raise ValueError(f"limit must be >= 1 or None, got {limit!r}")
    import numpy as np

    conn = connect(db_path)
    try:
        version_ids = list_missing_embedding_version_ids(conn, embedder.name, languages=languages)
        if limit is not None:
            version_ids = version_ids[:limit]
        written, total = 0, len(version_ids)
        for start in range(0, total, batch_size):
            written += _embed_batch(conn, version_ids[start : start + batch_size], embedder, np)
            if progress is not None:
                progress(written, total)
        conn.commit()
        return written
    finally:
        conn.close()


def _write_npz_archive(
    out_path: Path,
    refs: list[str],
    hashes: list[str],
    langs: list[str],
    vecs: list[Any],
    *,
    model_name: str,
    max_length: int,
) -> None:
    """Stack float32 vectors, convert to fp16, and save compressed .npz archive."""
    import numpy as np

    matrix = np.stack(vecs).astype(np.float16)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as fh:
        np.savez_compressed(
            fh,
            refs=np.array(refs, dtype=str),
            content_hashes=np.array(hashes, dtype=str),
            languages=np.array(langs, dtype=str),
            vectors=matrix,
            model=np.array(model_name),
            dim=np.array(int(matrix.shape[1]), dtype=np.int64),
            recipe=np.array(TEXT_RECIPE_VERSION),
            max_length=np.array(max_length, dtype=np.int64),
        )


# @feature F4.2  dump_embeddings_npz - exports stored SQLite embeddings to compressed npz
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def dump_embeddings_npz(
    db_path: Path,
    out_path: Path,
    *,
    model_name: str,
    max_length: int = 1024,
) -> int:
    """Export stored float32 embeddings for model_name as a compressed fp16 .npz archive.

    Owner: Lead. Feature F4.2. Ordered by version_id. ValueError when no embeddings exist.
    Inputs: db_path, output npz path, model_name, max_length metadata. Outputs: row count.
    Example: dump_embeddings_npz(Path("corp.sqlite"), Path("vecs.npz"), model_name="BAAI/bge-m3")
    """
    import numpy as np

    conn = connect(db_path)
    try:
        stored = load_article_embeddings(conn, model_name)
        if not stored:
            raise ValueError(f"No embeddings stored for model {model_name!r}")
        key_by_vid = {vid: (ref, lang, ch) for vid, ref, lang, ch in list_version_keys(conn)}
    finally:
        conn.close()
    refs, langs, hashes, vecs = [], [], [], []
    for vid, blob in stored:
        ref, lang, ch = key_by_vid[vid]
        refs.append(ref)
        langs.append(lang)
        hashes.append(ch)
        vecs.append(np.frombuffer(blob, dtype=np.float32))
    _write_npz_archive(
        out_path, refs, hashes, langs, vecs, model_name=model_name, max_length=max_length
    )
    return len(stored)


def _load_and_validate_npz(
    npz_path: Path, *, model_name: str
) -> tuple[list[str], list[str], Any, int]:
    """Load an .npz embedding archive and validate metadata, dimension, and array lengths."""
    import numpy as np

    with np.load(npz_path, allow_pickle=False) as data:
        missing = sorted(_NPZ_REQUIRED_KEYS - set(data.files))
        if missing:
            raise ValueError(f"npz missing required arrays: {', '.join(missing)}")
        actual_model = str(data["model"].item())
        if actual_model != model_name:
            raise ValueError(f"npz model {actual_model!r} does not match {model_name!r}")
        actual_recipe = str(data["recipe"].item())
        if actual_recipe != TEXT_RECIPE_VERSION:
            raise ValueError(f"npz recipe {actual_recipe!r} != {TEXT_RECIPE_VERSION!r}")
        dim = int(data["dim"].item())
        vectors = np.asarray(data["vectors"], dtype=np.float32)
        refs = [str(x) for x in data["refs"]]
        hashes = [str(x) for x in data["content_hashes"]]
        langs = [str(x) for x in data["languages"]]
    if vectors.ndim != 2 or vectors.shape[1] != dim:
        raise ValueError(f"npz vectors shape {vectors.shape} does not match dim {dim}")
    if not (len(refs) == len(hashes) == len(langs) == int(vectors.shape[0])):
        raise ValueError("npz array lengths for refs, content_hashes, languages, vectors differ")
    return refs, hashes, vectors, dim


def _upsert_matched_vectors(
    conn: sqlite3.Connection,
    refs: list[str],
    hashes: list[str],
    vectors: Any,
    *,
    model_name: str,
    dim: int,
) -> tuple[int, int, int]:
    """Match (ref, content_hash) rows to DB versions, re-normalise, and upsert float32 bytes."""
    import numpy as np

    keys = list_version_keys(conn)
    vid_by_key = {(ref, c_hash): vid for vid, ref, _, c_hash in keys}
    written, unmatched = 0, 0
    for ref, c_hash, vec in zip(refs, hashes, vectors, strict=True):
        vid = vid_by_key.get((ref, c_hash))
        norm = float(np.linalg.norm(vec))
        if vid is None or not np.isfinite(norm) or norm <= 0.0:
            unmatched += 1
            continue
        unit = (vec / norm).astype(np.float32)
        upsert_article_embedding(
            conn, version_id=vid, model=model_name, dim=dim, vector=unit.tobytes()
        )
        written += 1
    conn.commit()
    missing = len(keys) - count_article_embeddings(conn, model_name)
    return written, unmatched, missing


# @feature F4.2  import_embeddings_report - imports npz embeddings and returns detailed counts
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def import_embeddings_report(db_path: Path, npz_path: Path, *, model_name: str) -> ImportReport:
    """Validate and import fp16 .npz embeddings into SQLite, returning ImportReport counts.

    Owner: Lead. Feature F4.2. Matches (ref, content_hash), re-normalises to float32, skips zeros.
    Inputs: db_path, npz_path, model_name. Outputs: ImportReport summary.
    Example: import_embeddings_report(Path("corp.sqlite"), Path("vecs.npz"), model_name="m")
    """
    refs, hashes, vectors, dim = _load_and_validate_npz(npz_path, model_name=model_name)
    conn = connect(db_path)
    try:
        written, unmatched, missing = _upsert_matched_vectors(
            conn, refs, hashes, vectors, model_name=model_name, dim=dim
        )
    finally:
        conn.close()
    return ImportReport(
        written=written,
        unmatched_rows=unmatched,
        versions_without_vector=missing,
        total_rows=len(refs),
    )


# @feature F4.2  import_embeddings - imports precomputed npz embeddings into SQLite metadata
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def import_embeddings(db_path: Path, npz_path: Path, *, model_name: str) -> int:
    """Store re-normalised float32 vectors from an .npz archive into article_embedding.

    Owner: Lead. Feature F4.2. Validates model, recipe, dim and matches (ref, content_hash).
    Inputs: db_path, npz_path, model_name. Outputs: count of imported embedding rows.
    Example: import_embeddings(Path("corp.sqlite"), Path("vecs.npz"), model_name="BAAI/bge-m3")
    """
    return import_embeddings_report(db_path, npz_path, model_name=model_name).written


_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_JSONL_PATH = _REPO_ROOT / "data" / "interim" / "articles_for_embedding.jsonl"
_DEFAULT_NPZ_PATH = _REPO_ROOT / "data" / "embeddings" / "bge-m3.npz"


def _make_embedder() -> TextEmbedder:
    """Create the default dense embedder from Settings (test monkeypatch hook)."""
    return make_embedder(get_settings())


def _parse_dense_cli(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI sub-commands for F4.2 dense embedding export/embed/dump/import/stats."""
    parser = argparse.ArgumentParser(prog="python -m app.f4_retrieval.dense")
    sub = parser.add_subparsers(dest="command", required=True)
    p_exp = sub.add_parser("export", help="Export articles as JSONL")
    p_exp.add_argument("--out", type=Path, default=_DEFAULT_JSONL_PATH)
    p_emb = sub.add_parser("embed", help="Compute and store corpus embeddings")
    p_emb.add_argument("--device", choices=("cpu", "cuda"), default=None)
    p_emb.add_argument("--batch-size", type=int, default=None)
    p_emb.add_argument("--limit", type=int, default=None)
    p_emb.add_argument("--only-missing", action="store_true", help="Embed only unembedded versions")
    p_dump = sub.add_parser("dump", help="Dump stored embeddings to fp16 .npz")
    p_dump.add_argument("--out", type=Path, default=_DEFAULT_NPZ_PATH)
    p_imp = sub.add_parser("import", help="Import fp16 .npz embeddings into SQLite")
    p_imp.add_argument("--in", dest="in_path", type=Path, default=_DEFAULT_NPZ_PATH)
    sub.add_parser("stats", help="Print version and stored embedding counts")
    return parser.parse_args(argv)


def _cli_embed(db_path: Path, ns: argparse.Namespace) -> int:
    """Execute the 'embed' CLI sub-command with periodic progress and timing."""
    cfg = get_settings()
    batch_size = ns.batch_size if ns.batch_size is not None else cfg.embed_batch_size
    if not 1 <= batch_size <= 64:
        print(f"batch_size must be between 1 and 64, got {batch_size}")
        return 2
    if ns.limit is not None and ns.limit < 1:
        print(f"limit must be >= 1, got {ns.limit}")
        return 2
    embedder = _make_embedder()
    if ns.device is not None and hasattr(embedder, "device"):
        embedder.device = ns.device
    last_bucket = 0

    def _on_progress(done: int, total: int) -> None:
        nonlocal last_bucket
        bucket = done // 20
        if done == total or bucket > last_bucket:
            last_bucket = bucket
            print(f"Embedded {done}/{total} article(s)")

    t0 = time.perf_counter()
    embed_fn = embed_missing_versions if getattr(ns, "only_missing", False) else embed_corpus
    try:
        written = embed_fn(
            db_path, embedder, batch_size=batch_size, limit=ns.limit, progress=_on_progress
        )
    except EmbedderUnavailable as exc:
        print(str(exc))
        return 2
    print(f"Embedded {written} article(s) in {time.perf_counter() - t0:.2f}s")
    return 0


def _cli_dump_or_import(db_path: Path, ns: argparse.Namespace) -> int:
    """Execute 'dump' or 'import' CLI sub-command."""
    model_name = _make_embedder().name
    if ns.command == "dump":
        try:
            count = dump_embeddings_npz(
                db_path, ns.out, model_name=model_name, max_length=get_settings().embed_max_length
            )
        except ValueError as exc:
            print(str(exc))
            return 2
        print(f"Dumped {count} embedding(s) to {ns.out}")
        return 0
    if not ns.in_path.is_file():
        print(f"embedding archive not found: {ns.in_path}")
        return 2
    try:
        rep = import_embeddings_report(db_path, ns.in_path, model_name=model_name)
    except ValueError as exc:
        print(str(exc))
        return 2
    print(
        f"Imported: written={rep.written}, unmatched_rows={rep.unmatched_rows}, "
        f"versions_without_vector={rep.versions_without_vector}, total_rows={rep.total_rows}"
    )
    return 0


def _cli_stats(db_path: Path) -> int:
    """Print article_version count and stored embedding counts per model."""
    conn = connect(db_path)
    try:
        versions = count_rows(conn, "article_version")
        rows = count_embeddings_by_model(conn)
    finally:
        conn.close()
    print(f"versions={versions}")
    if not rows:
        print("no embeddings stored")
        return 0
    for model, dim, cnt in rows:
        print(f"model={model} | dim={dim} | count={cnt}")
    return 0


# @feature F4.2  main - CLI entry point for dense embedding export, embed, dump, import, stats
# @tests   backend/tests/f4_retrieval/test_dense.py
# @demo    make demo F=F4.2
def main(argv: list[str] | None = None) -> int:
    """Run F4.2 dense embedding sub-commands against the configured SQLite database.

    Owner: Lead. Feature F4.2.
    Inputs: Optional CLI argument list (defaults to sys.argv[1:]). Outputs: exit code 0 or 2.
    Example: main(["stats"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()
    ns = _parse_dense_cli(argv)
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        print("database not found: run python tools/run.py db-init and db-load")
        return 2
    if ns.command == "export":
        count = export_articles_jsonl(db_path, ns.out)
        print(f"Exported {count} article(s) to {ns.out}")
        return 0
    if ns.command == "embed":
        return _cli_embed(db_path, ns)
    if ns.command in ("dump", "import"):
        return _cli_dump_or_import(db_path, ns)
    return _cli_stats(db_path)


if __name__ == "__main__":
    raise SystemExit(main())
