#!/usr/bin/env python3
"""Standalone Colab embedding script producing fp16 .npz archives for Jurideazor."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np


def read_jsonl(path: Path) -> list[dict[str, object]]:
    """Read UTF-8 JSONL records produced by export_articles_jsonl."""
    records: list[dict[str, object]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            item = json.loads(stripped)
            if not isinstance(item, dict):
                raise TypeError(f"Line {line_no} in {path} must be a JSON object")
            for key in ("ref", "content_hash", "language", "text"):
                if key not in item:
                    raise ValueError(f"Line {line_no} in {path} missing key {key!r}")
            records.append(item)
    return records


def token_length_stats(
    texts: Sequence[str], tokenizer: Any, max_length: int
) -> dict[str, int | float]:
    """Compute token count statistics using tokenizer before running model.encode."""
    if not texts:
        return {"count": 0, "max": 0, "above_max_length": 0, "mean": 0.0}
    lengths = [len(tokenizer.encode(t, add_special_tokens=True)) for t in texts]
    above = sum(1 for n in lengths if n > max_length)
    return {
        "count": len(lengths),
        "max": max(lengths),
        "above_max_length": above,
        "mean": sum(lengths) / len(lengths),
    }


def self_check_nearest(vectors_f32: np.ndarray, sample_count: int = 5) -> bool:
    """Verify up to sample_count evenly spaced rows retrieve themselves via dot product."""
    n = int(vectors_f32.shape[0])
    if n == 0:
        return False
    indices = np.linspace(0, n - 1, min(sample_count, n), dtype=int)
    for idx in indices:
        sims = vectors_f32 @ vectors_f32[int(idx)]
        if int(np.argmax(sims)) != int(idx):
            return False
    return True


def build_npz_payload(
    records: Sequence[Mapping[str, object]],
    vectors_f32: np.ndarray,
    *,
    model_name: str,
    max_length: int,
    recipe: str = "v1",
) -> dict[str, np.ndarray]:
    """Validate unit norms within 1e-3 and assemble fp16 .npz array mapping."""
    if not records:
        raise ValueError("Cannot build npz payload from empty records")
    mat = np.asarray(vectors_f32, dtype=np.float32)
    if mat.ndim != 2 or int(mat.shape[0]) != len(records):
        raise ValueError(
            f"vectors shape {mat.shape} does not match {len(records)} records"
        )
    norms = np.linalg.norm(mat, axis=1)
    if not np.all(np.isfinite(norms)) or float(np.max(np.abs(norms - 1.0))) > 1e-3:
        raise ValueError(
            "Refusing to write npz: row norm differs from 1.0 by more than 1e-3"
        )
    return {
        "refs": np.array([str(r["ref"]) for r in records], dtype=str),
        "content_hashes": np.array(
            [str(r["content_hash"]) for r in records], dtype=str
        ),
        "languages": np.array([str(r["language"]) for r in records], dtype=str),
        "vectors": mat.astype(np.float16),
        "model": np.array(model_name),
        "dim": np.array(int(mat.shape[1]), dtype=np.int64),
        "recipe": np.array(recipe),
        "max_length": np.array(int(max_length), dtype=np.int64),
    }


def _encode_texts(
    texts: Sequence[str], *, model_name: str, max_length: int, batch_size: int
) -> np.ndarray:
    """Load SentenceTransformer lazily, print token stats, and encode unit float32 vectors."""
    import torch
    from sentence_transformers import SentenceTransformer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(model_name, device=device)
    model.max_seq_length = max_length
    stats = token_length_stats(texts, model.tokenizer, max_length)
    print(
        f"Token stats (before encoding): count={stats['count']}, max={stats['max']}, "
        f"above_max_length={stats['above_max_length']}, mean={stats['mean']:.1f}"
    )
    vecs = model.encode(
        list(texts),
        batch_size=batch_size,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=True,
    )
    return np.asarray(vecs, dtype=np.float32)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse CLI arguments for standalone Colab corpus embedding."""
    parser = argparse.ArgumentParser(
        description="Embed exported Jurideazor articles into .npz."
    )
    parser.add_argument("--in", dest="in_path", type=Path, required=True)
    parser.add_argument("--out", dest="out_path", type=Path, required=True)
    parser.add_argument("--model", default="BAAI/bge-m3")
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--batch-size", type=int, default=16)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Read JSONL articles, encode with SentenceTransformer, validate norms, and write .npz."""
    args = _parse_args(argv)
    records = read_jsonl(args.in_path)
    texts = [str(r["text"]) for r in records]
    vecs = _encode_texts(
        texts,
        model_name=args.model,
        max_length=args.max_length,
        batch_size=args.batch_size,
    )
    norms = np.linalg.norm(vecs, axis=1)
    nn_ok = self_check_nearest(vecs, sample_count=5)
    print(
        f"Encoded dim={vecs.shape[1]}, norm_min={float(norms.min()):.6f}, "
        f"norm_max={float(norms.max()):.6f}, self_check_nearest={nn_ok}"
    )
    payload = build_npz_payload(
        records, vecs, model_name=args.model, max_length=args.max_length, recipe="v1"
    )
    args.out_path.parent.mkdir(parents=True, exist_ok=True)
    with args.out_path.open("wb") as fh:
        np.savez_compressed(fh, **payload)
    print(f"Wrote {len(records)} embeddings to {args.out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
