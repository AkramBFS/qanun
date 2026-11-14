"""Console demo for Feature F4.3: Reciprocal Rank Fusion."""

import sys

from app.f4_retrieval.fusion import rrf_fuse


def main() -> int:
    """Run deterministic RRF demo over two toy version-id rankings."""
    ranking_a = [101, 102, 103, 104]
    ranking_b = [103, 101, 105, 102]
    print(f"Ranking A (BM25 toy):  {ranking_a}")
    print(f"Ranking B (Dense toy): {ranking_b}")

    fused = rrf_fuse([ranking_a, ranking_b], k=60)
    print("RRF fused (k=60):")
    for rank, (version_id, score) in enumerate(fused, start=1):
        print(f"  #{rank}: version_id={version_id}, score={score:.5f}")

    print("F4.3 demo finished")
    return 0


if __name__ == "__main__":
    sys.exit(main())
