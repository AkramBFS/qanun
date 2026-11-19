# Embeddings Directory

This folder stores precomputed dense vector archives shared across the team for feature F4.2 (`BAAI/bge-m3`).

## What Lives Here

- `bge-m3.npz`: Compressed `float16` dense embeddings for the corpus, committed on purpose so teammates can run dense and hybrid retrieval without recomputing `BAAI/bge-m3` locally.

## How to Obtain Vectors

Choose any of these three routes:

1. **Import shared vectors**:
   `python tools/run.py import-embeddings`
2. **Compute locally on CPU/CUDA**:
   `python -m pip install -r backend/requirements-embed.txt`
   `python tools/run.py embed`
3. **Compute on Google Colab (GPU)**:
   1. Export the corpus text locally: `python tools/run.py export-articles`
   2. Upload `data/interim/articles_for_embedding.jsonl` and `tools/colab/embed_corpus.py` to a Colab runtime.
   3. Run in Colab:
      `!pip install sentence-transformers`
      `!python embed_corpus.py --in articles_for_embedding.jsonl --out bge-m3.npz`
   4. Download `bge-m3.npz` to `data/embeddings/bge-m3.npz` and run `python tools/run.py import-embeddings`.

## Matching Rule, Recipe Version, and Size Limit

- **Matching rule `(ref, content_hash)`**: Each row in the `.npz` is matched against the local SQLite database by `(ref, content_hash)` (never raw row IDs). An **unmatched** row is one whose article reference does not exist in the local database, whose article text (`content_hash`) changed since the archive was built, or whose norm is zero/non-finite; unmatched rows are skipped and reported without corrupting retrieval.
- **Recipe version**: `v1` (`<last heading label>\n<normalised content>` when a heading exists, else `<normalised content>`). Archives with a different `recipe`, `model`, or `dim` are rejected.
- **File size and pre-commit limit**: Approximately 0.37 MB for 178 articles in `float16`. The repository pre-commit limit (`check-added-large-files`) is `500` KB (`--maxkb=500`). When the Arabic edition is added, raise the limit for `data/embeddings/` or split the archive by language and tell the Lead.
