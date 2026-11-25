"""Unit tests for standalone Colab embedding script (pure functions, no ML model)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from app.f4_retrieval.dense import HashingEmbedder, import_embeddings_report
from tests.f4_retrieval.test_dense import _build_fake_dense_db

from tools.colab import embed_corpus as colab_script


def test_read_jsonl_and_self_check_nearest(tmp_path: Path) -> None:
    """Verify read_jsonl parsing, validation, and 5-row nearest-neighbour self-check."""
    jsonl = tmp_path / "articles.jsonl"
    rows = [
        {"ref": "fake#1", "content_hash": "h1", "language": "fr", "text": "alpha"},
        {"ref": "fake#2", "content_hash": "h2", "language": "fr", "text": "beta"},
    ]
    jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    parsed = colab_script.read_jsonl(jsonl)
    assert parsed == rows

    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"ref": "fake#1"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="missing key"):
        colab_script.read_jsonl(bad)

    eye = np.eye(6, dtype=np.float32)
    assert colab_script.self_check_nearest(eye, sample_count=5) is True


def test_build_npz_payload_norm_guard_and_import_compatibility(tmp_path: Path) -> None:
    """Verify norm check refuses unnormalized rows and payload imports cleanly into SQLite."""
    db_file, _ = _build_fake_dense_db(tmp_path)
    from app.f4_retrieval.dense import export_articles_jsonl

    jsonl = tmp_path / "exported.jsonl"
    export_articles_jsonl(db_file, jsonl)
    records = colab_script.read_jsonl(jsonl)
    embedder = HashingEmbedder(16)
    vecs = embedder.encode([str(r["text"]) for r in records])

    payload = colab_script.build_npz_payload(
        records, vecs, model_name=embedder.name, max_length=1024
    )
    assert set(payload.keys()) == {
        "refs",
        "content_hashes",
        "languages",
        "vectors",
        "model",
        "dim",
        "recipe",
        "max_length",
    }
    assert payload["vectors"].dtype == np.float16
    assert str(payload["recipe"].item()) == "v1"

    npz_path = tmp_path / "colab.npz"
    with npz_path.open("wb") as fh:
        np.savez_compressed(fh, **payload)
    rep = import_embeddings_report(db_file, npz_path, model_name=embedder.name)
    assert rep.written == len(records) and rep.unmatched_rows == 0

    bad_vecs = vecs.copy()
    bad_vecs[0] *= 2.0
    with pytest.raises(ValueError, match="norm differs"):
        colab_script.build_npz_payload(
            records, bad_vecs, model_name=embedder.name, max_length=1024
        )
