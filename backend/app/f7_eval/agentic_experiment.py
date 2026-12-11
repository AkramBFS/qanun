"""Simple chain vs. bounded agentic retrieval-loop experiment (Feature F7.2 stretch)."""

import argparse
import os
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from app.common.models import EvalQuestion, RetrievedArticle
from app.f4_retrieval.bm25 import Bm25Retriever
from app.f4_retrieval.dense import DenseRetriever, make_embedder
from app.f4_retrieval.fusion import HybridRetriever, rrf_fuse
from app.f4_retrieval.graph import GraphService
from app.f4_retrieval.ontology import OntologyService
from app.f4_retrieval.retriever import Retriever
from app.f7_eval.questions import assign_split, load_questions_csv


# @feature F7.2  StrategyMetrics - aggregate retrieval metrics for one strategy
# @tests   backend/tests/f7_eval/test_agentic_experiment.py
# @demo    make demo F=F7.2
@dataclass(frozen=True)
class StrategyMetrics:
    """Aggregate evaluation metrics for one retrieval strategy on a question split.

    Inputs: strategy name, question count, hit@1/3/5/10, MRR, average steps, average ms.
    Outputs: immutable StrategyMetrics dataclass.
    Example: StrategyMetrics("simple_chain", 15, 0.73, 0.87, 0.93, 0.93, 0.81, 1.0, 12.4)
    """

    name: str
    evaluated: int
    hit_at_1: float
    hit_at_3: float
    hit_at_5: float
    hit_at_10: float
    mrr: float
    avg_steps: float
    avg_latency_ms: float


# @feature F7.2  QuestionDelta - per-question rank comparison between simple chain and agentic loop
# @tests   backend/tests/f7_eval/test_agentic_experiment.py
# @demo    make demo F=F7.2
@dataclass(frozen=True)
class QuestionDelta:
    """Per-question rank and step trace comparing simple_chain vs bounded_agentic_loop.

    Inputs: external_id, expected_refs, chain_rank, agentic_rank, agentic_steps, actions.
    Outputs: immutable QuestionDelta dataclass.
    Example: QuestionDelta("Q001", ["loi-90-11#39"], 1, 1, 1, ("initial",))
    """

    external_id: str
    expected_refs: tuple[str, ...]
    chain_rank: int | None
    agentic_rank: int | None
    agentic_steps: int
    actions: tuple[str, ...]


# @feature F7.2  ChainVsAgenticReport - full comparison report of chain vs bounded agentic loop
# @tests   backend/tests/f7_eval/test_agentic_experiment.py
# @demo    make demo F=F7.2
@dataclass(frozen=True)
class ChainVsAgenticReport:
    """Complete side-by-side comparison report for simple_chain vs bounded_agentic_loop.

    Inputs: retriever label, chain metrics, agentic metrics, per-question deltas.
    Outputs: immutable ChainVsAgenticReport dataclass.
    Example: ChainVsAgenticReport("bm25", chain_m, agentic_m, deltas)
    """

    retriever_name: str
    chain: StrategyMetrics
    agentic: StrategyMetrics
    deltas: tuple[QuestionDelta, ...]


def _first_expected_rank(hits: Sequence[RetrievedArticle], expected: Sequence[str]) -> int | None:
    """Return 1-based rank of the first hit matching expected refs (including -ar parallel)."""
    wanted = set(expected)
    for ref in expected:
        if "#" in ref:
            rk, num = ref.split("#", 1)
            wanted.add(f"{rk}-ar#{num}")
    for idx, hit in enumerate(hits, start=1):
        if hit.ref in wanted:
            return idx
    return None


def _needs_refinement(hits: Sequence[RetrievedArticle], score_threshold: float) -> bool:
    """Decide from observable retrieval signals only whether to trigger another agentic step."""
    if len(hits) < 3:
        return True
    top = hits[0]
    if "dense" in top.method_scores:
        return float(top.method_scores["dense"]) < score_threshold or len(top.found_by) < 2
    return float(top.score) < score_threshold


def _fuse_candidates(
    first: Sequence[RetrievedArticle], second: Sequence[RetrievedArticle], k: int
) -> list[RetrievedArticle]:
    """Fuse two RetrievedArticle rankings via deterministic RRF without duplicates."""
    by_vid: dict[int, RetrievedArticle] = {}
    for item in (*first, *second):
        by_vid.setdefault(item.version_id, item)
    fused = rrf_fuse([[h.version_id for h in first], [h.version_id for h in second]], limit=k)
    return [
        by_vid[vid].model_copy(update={"rank": idx, "score": score})
        for idx, (vid, score) in enumerate(fused, start=1)
    ]


def _run_agentic_once(
    question: str,
    as_of: str | None,
    *,
    retriever: Retriever,
    ontology: OntologyService,
    graph: GraphService,
    k: int,
    max_steps: int,
    score_threshold: float,
) -> tuple[list[RetrievedArticle], tuple[str, ...]]:
    """Run one bounded hand-written agentic retrieval loop (max 3 deterministic steps)."""
    actions: list[str] = ["search"]
    hits = list(retriever.search(question, as_of=as_of, k=k))
    if max_steps <= 1 or not _needs_refinement(hits, score_threshold):
        return hits, tuple(actions)

    # Step 2: ontology synonym + hierarchy query expansion
    exp = ontology.expand(question)
    if exp.added_terms:
        actions.append("ontology_expand")
        expanded_q = " ".join([question, *(t.term for t in exp.added_terms)])
        exp_hits = retriever.search(expanded_q, as_of=as_of, k=k)
        hits = _fuse_candidates(hits, exp_hits, k=k)
        if max_steps <= 2 or not _needs_refinement(hits, score_threshold):
            return hits, tuple(actions)

    # Step 3: legal graph expansion + norm hierarchy ranking
    if hits and max_steps >= 3:
        actions.append("graph_expand")
        neighbors = graph.expand(hits, as_of=as_of)
        seen = {h.version_id for h in hits}
        combined = [*hits, *(n for n in neighbors if n.version_id not in seen)]
        ranked, _ = graph.rank_by_norm(combined)
        hits = list(ranked)[:k]
    return hits, tuple(actions)


def _summarize(
    name: str,
    ranks: Sequence[int | None],
    steps: Sequence[int],
    latencies_ms: Sequence[float],
) -> StrategyMetrics:
    """Compute Hit@1/3/5/10, MRR, average steps, and average latency ms."""
    n = len(ranks)
    if n == 0:
        return StrategyMetrics(name, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    hit = lambda cutoff: sum(1 for r in ranks if r is not None and r <= cutoff) / n  # noqa: E731
    mrr = sum((1.0 / r) if r is not None else 0.0 for r in ranks) / n
    return StrategyMetrics(
        name=name,
        evaluated=n,
        hit_at_1=hit(1),
        hit_at_3=hit(3),
        hit_at_5=hit(5),
        hit_at_10=hit(10),
        mrr=mrr,
        avg_steps=sum(steps) / n,
        avg_latency_ms=sum(latencies_ms) / n,
    )


# @feature F7.2  run_chain_vs_agentic - evaluates simple chain vs bounded agentic loop
# @tests   backend/tests/f7_eval/test_agentic_experiment.py
# @demo    make demo F=F7.2
def run_chain_vs_agentic(
    db_path: Path,
    questions: Sequence[EvalQuestion],
    *,
    retriever: Retriever,
    k: int = 10,
    max_steps: int = 3,
    score_threshold: float = 0.68,
) -> ChainVsAgenticReport:
    """Compare single-pass simple chain vs bounded agentic retrieval loop on scorable questions.

    Inputs: db_path, EvalQuestion sequence, Retriever, k, max_steps (1..3), score_threshold.
    Outputs: ChainVsAgenticReport with aggregate metrics and per-question deltas.
    Example: run_chain_vs_agentic(db_path, dev_questions, retriever=Bm25Retriever(db_path))
    """
    ontology = OntologyService(db_path)
    ontology.load_db()
    graph = GraphService(db_path)
    scorable = [q for q in questions if not q.should_refuse and q.expected_article_refs]

    chain_ranks: list[int | None] = []
    chain_ms: list[float] = []
    agentic_ranks: list[int | None] = []
    agentic_steps: list[int] = []
    agentic_ms: list[float] = []
    deltas: list[QuestionDelta] = []

    for q in scorable:
        t0 = time.perf_counter()
        c_hits = retriever.search(q.question, as_of=q.as_of_date, k=k)
        chain_ms.append((time.perf_counter() - t0) * 1000.0)
        c_rank = _first_expected_rank(c_hits, q.expected_article_refs)
        chain_ranks.append(c_rank)

        t1 = time.perf_counter()
        a_hits, actions = _run_agentic_once(
            q.question,
            q.as_of_date,
            retriever=retriever,
            ontology=ontology,
            graph=graph,
            k=k,
            max_steps=max_steps,
            score_threshold=score_threshold,
        )
        agentic_ms.append((time.perf_counter() - t1) * 1000.0)
        a_rank = _first_expected_rank(a_hits, q.expected_article_refs)
        agentic_ranks.append(a_rank)
        agentic_steps.append(len(actions))
        deltas.append(
            QuestionDelta(
                external_id=q.external_id,
                expected_refs=tuple(q.expected_article_refs),
                chain_rank=c_rank,
                agentic_rank=a_rank,
                agentic_steps=len(actions),
                actions=actions,
            )
        )

    return ChainVsAgenticReport(
        retriever_name=getattr(retriever, "name", type(retriever).__name__),
        chain=_summarize("simple_chain", chain_ranks, [1] * len(scorable), chain_ms),
        agentic=_summarize("bounded_agentic_loop", agentic_ranks, agentic_steps, agentic_ms),
        deltas=tuple(deltas),
    )


# @feature F7.2  render_chain_vs_agentic_markdown - renders comparison report as Markdown
# @tests   backend/tests/f7_eval/test_agentic_experiment.py
# @demo    make demo F=F7.2
def render_chain_vs_agentic_markdown(reports: Sequence[ChainVsAgenticReport]) -> str:
    """Render one or more ChainVsAgenticReport objects into a Markdown benchmark report.

    Inputs: sequence of ChainVsAgenticReport instances.
    Outputs: Markdown document with summary tables and per-question trace.
    Example: md = render_chain_vs_agentic_markdown([bm25_report, hybrid_report])
    """
    lines = [
        "# Simple Chain vs. Bounded Agentic Loop Evaluation (Stretch Experiment, Dev Split)",
        "",
        "Compares Jurideazor's fixed single-pass retrieval chain (`simple_chain`) against a "
        "hand-written bounded agentic controller (`bounded_agentic_loop`, max 3 steps: "
        "`search` -> conditional `ontology_expand` + RRF -> conditional `graph_expand` + "
        "norm ranking; zero orchestration frameworks).",
        "",
    ]
    for rep in reports:
        lines.extend(
            [
                f"## Retriever: `{rep.retriever_name}` (`n = {rep.chain.evaluated}` dev questions)",
                "",
                "| Strategy | Hit@1 | Hit@3 | Hit@5 | Hit@10 | MRR | Avg Steps | Avg ms |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for m in (rep.chain, rep.agentic):
            lines.append(
                f"| `{m.name}` | {m.hit_at_1:.3f} | {m.hit_at_3:.3f} | {m.hit_at_5:.3f} | "
                f"{m.hit_at_10:.3f} | {m.mrr:.3f} | {m.avg_steps:.2f} | {m.avg_latency_ms:.1f} |"
            )
        lines.extend(
            [
                "",
                "| Question | Expected | Chain Rank | Agentic Rank | Steps | Actions |",
                "| --- | --- | ---: | ---: | ---: | --- |",
            ]
        )
        for d in rep.deltas:
            cr = str(d.chain_rank) if d.chain_rank is not None else "miss"
            ar = str(d.agentic_rank) if d.agentic_rank is not None else "miss"
            lines.append(
                f"| {d.external_id} | `{', '.join(d.expected_refs)}` | {cr} | {ar} | "
                f"{d.agentic_steps} | `{', '.join(d.actions)}` |"
            )
        lines.append("")
    return "\n".join(lines)


def _load_dev_questions(csv_path: Path) -> list[EvalQuestion]:
    """Load scorable dev-split EvalQuestions from test_set_v1.csv (excluding D-039 constitution)."""
    all_q = assign_split(load_questions_csv(csv_path))
    return [
        q
        for q in all_q
        if q.split == "dev"
        and not q.should_refuse
        and q.expected_article_refs
        and not all(r.startswith("constitution-1996-extract#") for r in q.expected_article_refs)
    ]


# @feature F7.2  main - CLI entrypoint for simple chain vs bounded agentic loop experiment
# @tests   backend/tests/f7_eval/test_agentic_experiment.py
# @demo    make demo F=F7.2
def main(argv: list[str] | None = None) -> int:
    """Run the dev-only chain vs. bounded agentic experiment and write Markdown report.

    Inputs: optional CLI arguments (--db, --csv, --out, --with-hybrid).
    Outputs: exit code 0.
    Example: main(["--out", "docs/results/chain_vs_agentic_eval.md"])
    """
    parser = argparse.ArgumentParser(description="Simple chain vs bounded agentic loop benchmark")
    parser.add_argument("--db", type=Path, default=Path("data/db/jurideazor.sqlite"))
    parser.add_argument("--csv", type=Path, default=Path("data/questions/test_set_v1.csv"))
    parser.add_argument("--out", type=Path, default=Path("docs/results/chain_vs_agentic_eval.md"))
    parser.add_argument("--with-hybrid", action="store_true")
    args = parser.parse_args(argv)

    questions = _load_dev_questions(args.csv)
    bm25 = Bm25Retriever(args.db)
    reports = [run_chain_vs_agentic(args.db, questions, retriever=bm25, score_threshold=8.0)]
    if args.with_hybrid:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        dense = DenseRetriever(args.db, make_embedder(), Path("data/embeddings/bge-m3.npz"))
        hybrid = HybridRetriever([bm25, dense])
        reports.append(
            run_chain_vs_agentic(args.db, questions, retriever=hybrid, score_threshold=0.68)
        )
    md = render_chain_vs_agentic_markdown(reports)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8", newline="\n")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
