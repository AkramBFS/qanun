"""Rerun the RAG-versus-graph table on the combined and dated DEV questions (F4.6, F3.3).

Same four configurations as the Stage 2 table (docs/results/ontology_graph_retrieval_dev.md):
baseline hybrid retrieval, + ontology expansion (Q2), + graph expansion and norm ranking (Q4),
and both. Each question is searched on its own as_of_date, so dated versions matter.
No LLM call. Run from the repository root:

    PYTHONPATH=backend python tools/rag_graph_rerun.py --db data/db/jurideazor.sqlite
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IDS = ("Q008", "Q010", "Q012", "Q016", "Q018")
CONFIGS = ("baseline", "+ ontology", "+ graph", "+ ontology + graph")
CUTOFFS = (1, 3, 5, 10)


def first_ref_rank(refs: Sequence[str], expected: Sequence[str]) -> int | None:
    """Return the 1-based rank of the first expected article ref, or None when absent.

    Example: first_ref_rank(["law#2", "law#5"], ["law#5"]) -> 2
    """
    wanted = set(expected)
    for rank, ref in enumerate(refs, start=1):
        if ref in wanted:
            return rank
    return None


def summarize(ranks: Sequence[int | None]) -> dict[str, float]:
    """Compute Hit@1/3/5/10 and MRR from first-hit ranks (None counts as a miss).

    Example: summarize([1, None]) -> {"Hit@1": 0.5, ..., "MRR": 0.5}
    """
    total = len(ranks)
    if total == 0:
        return {**{f"Hit@{k}": 0.0 for k in CUTOFFS}, "MRR": 0.0}
    scores = {
        f"Hit@{k}": sum(1 for r in ranks if r is not None and r <= k) / total
        for k in CUTOFFS
    }
    scores["MRR"] = sum(1 / r for r in ranks if r is not None) / total
    return scores


def _search(question, config: str, services: dict, k: int) -> list[str]:
    """Run one configuration for one question and return the ranked refs."""
    query = question.question
    if "ontology" in config:
        terms = [
            t.term
            for t in services["ontology"].expand(query, language="fr").added_terms
        ]
        query = " ".join([query, *terms]) if terms else query
    hits = services["hybrid"].search(query, as_of=question.as_of_date, k=k)
    if "graph" in config:
        added = services["graph"].expand(hits, as_of=question.as_of_date)
        seen = {hit.version_id for hit in hits}
        combined = list(hits) + [a for a in added if a.version_id not in seen]
        hits, _ = services["graph"].rank_by_norm(combined)
    return [hit.ref for hit in hits]


def _services(db_path: Path, retriever: str) -> dict:
    """Build the retriever (hybrid or BM25 only), ontology and graph services of the pipeline."""
    from app.f3_versions.version_manager import VersionManager
    from app.f4_retrieval.bm25 import Bm25Retriever
    from app.f4_retrieval.compare import DEFAULT_VECTORS_PATH
    from app.f4_retrieval.dense import DenseRetriever, make_embedder
    from app.f4_retrieval.fusion import HybridRetriever
    from app.f4_retrieval.graph import GraphService
    from app.f4_retrieval.ontology import OntologyService

    vm = VersionManager(db_path)
    bm25 = Bm25Retriever(db_path, version_manager=vm)
    base = bm25
    if retriever == "hybrid":
        dense = DenseRetriever(
            db_path, make_embedder(), DEFAULT_VECTORS_PATH, version_manager=vm
        )
        base = HybridRetriever([bm25, dense])
    return {
        "hybrid": base,
        "ontology": OntologyService(db_path),
        "graph": GraphService(db_path),
    }


def _render(results: dict[str, list[int | None]], per_question: list[list[str]]) -> str:
    """Render the summary and per-question tables as Markdown."""
    lines = [
        "| Configuration | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Expected ranks |"
    ]
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | --- |")
    for config, ranks in results.items():
        s = summarize(ranks)
        cells = " | ".join(
            f"{s[key]:.3f}" for key in [*(f"Hit@{k}" for k in CUTOFFS), "MRR"]
        )
        lines.append(f"| `{config}` | {cells} | `{list(ranks)}` |")
    lines += ["", "| Question | as_of_date | Expected | " + " | ".join(CONFIGS) + " |"]
    lines.append("| --- | --- | --- |" + " --- |" * len(CONFIGS))
    lines += ["| " + " | ".join(row) + " |" for row in per_question]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Run the four configurations on the selected questions and print Markdown tables.

    Example: main(["--db", "data/db/jurideazor.sqlite"])
    """
    from app.f7_eval.questions import load_questions_csv

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--db", type=Path, default=REPO_ROOT / "data/db/jurideazor.sqlite"
    )
    parser.add_argument(
        "--csv", type=Path, default=REPO_ROOT / "data/questions/test_set_v1.csv"
    )
    parser.add_argument("--ids", default=",".join(DEFAULT_IDS))
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--retriever", choices=["hybrid", "bm25"], default="hybrid")
    args = parser.parse_args(argv)

    wanted = args.ids.split(",")
    by_id = {q.external_id: q for q in load_questions_csv(args.csv)}
    questions = [by_id[qid] for qid in wanted]
    services = _services(args.db, args.retriever)
    results: dict[str, list[int | None]] = {config: [] for config in CONFIGS}
    per_question = []
    for q in questions:
        row = [
            q.external_id,
            str(q.as_of_date or "today"),
            ", ".join(q.expected_article_refs),
        ]
        for config in CONFIGS:
            refs = _search(q, config, services, args.k)
            rank = first_ref_rank(refs, q.expected_article_refs)
            results[config].append(rank)
            row.append(f"{rank} (top: {refs[0] if refs else '-'})")
        per_question.append(row)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(_render(results, per_question))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
