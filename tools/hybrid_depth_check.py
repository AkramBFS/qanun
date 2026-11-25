"""Measure how RRF candidate depth d affects hybrid ranking of expected hits (Feature F4.3)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "backend") not in sys.path:
    sys.path.insert(0, str(REPO / "backend"))

from app.common.config import get_settings, resolve_db_path
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import DenseRetriever, make_embedder
from app.f4_retrieval.fusion import rrf_fuse
from app.f4_retrieval.retriever import Retriever
from app.f7_eval.f7_3_testset import load_tests

DEPTHS: tuple[int, ...] = (10, 20, 30, 60, 100)


def _first_hit(ids: Sequence[int], exp: set[int]) -> tuple[int | None, int | None]:
    """Return 1-based rank and version id of the first expected item in ids."""
    for pos, vid in enumerate(ids, start=1):
        if vid in exp:
            return pos, vid
    return None, None


def _rank(ids: Sequence[int], vid: int | None) -> str:
    """Format 1-based rank of vid inside ids, or '-' if absent."""
    return str(ids.index(vid) + 1) if vid is not None and vid in ids else "-"


# @feature F4.3  run_depth_check - evaluates RRF fused ranks across candidate depths
# @tests   tools/tests/test_hybrid_depth_check.py
# @demo    python tools/run.py hybrid-depth-check --tests data/questions/pilot7.json
def run_depth_check(
    tests: Sequence[dict[str, Any]], bm25: Retriever, dense: Retriever
) -> str:
    """Measure RRF fused ranks at each depth and source ranks at max depth."""
    cols = ["Q", "best_vid", "bm25_rank", "dense_rank", *(f"d={d}" for d in DEPTHS)]
    lines = [
        "# Hybrid Retrieval Depth Check",
        "",
        "hybrid pulls 3*k candidates from each retriever, so its ranking changes with k",
        "",
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join("---" for _ in cols) + " |",
    ]
    for q in (x for x in tests if not x["should_refuse"] and x["expected_version_ids"]):
        exp = {int(v) for v in q["expected_version_ids"]}
        qt, dt = str(q["question"]), q["as_of_date"]
        bm = [h.version_id for h in bm25.search(qt, as_of=dt, k=100)]
        dn = [h.version_id for h in dense.search(qt, as_of=dt, k=100)]
        hits = {
            d: _first_hit(
                [v for v, _ in rrf_fuse([bm[:d], dn[:d]], k=60, limit=None)], exp
            )
            for d in DEPTHS
        }
        best = hits[100][1]
        cells = [str(hits[d][0] or "-") for d in DEPTHS]
        row = [
            f"Q{q['id']}",
            str(best or "-"),
            _rank(bm, best),
            _rank(dn, best),
            *cells,
        ]
        lines.append("| " + " | ".join(row) + " |")
    cmd = "python tools/run.py hybrid-depth-check --tests data/questions/pilot7.json"
    return "\n".join([*lines, "", f"Reproduce: `{cmd}`", ""])


# @feature F4.3  main - CLI entry point for hybrid depth check
# @tests   tools/tests/test_hybrid_depth_check.py
# @demo    python tools/run.py hybrid-depth-check --tests data/questions/pilot7.json
def main(argv: list[str] | None = None) -> int:
    """Run hybrid RRF depth check on pilot questions and write Markdown report."""
    p = argparse.ArgumentParser(prog="python tools/hybrid_depth_check.py")
    p.add_argument("--tests", type=Path, default=REPO / "data/questions/pilot7.json")
    p.add_argument("--db", type=Path, default=None)
    p.add_argument("--vectors", type=Path, default=REPO / "data/embeddings/bge-m3.npz")
    p.add_argument(
        "--out", type=Path, default=REPO / "docs/results/hybrid_depth_check.md"
    )
    ns = p.parse_args(argv)
    db = ns.db if ns.db is not None else resolve_db_path(get_settings())
    if not ns.tests.is_file() or not db.is_file():
        return 1
    dense = DenseRetriever(db, make_embedder(), ns.vectors)
    md = run_depth_check(load_tests(ns.tests), Bm25Retriever(db), dense)
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    ns.out.write_text(md, encoding="utf-8", newline="\n")
    print(md, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
