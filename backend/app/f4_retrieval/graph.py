"""Knowledge-graph expansion and norm hierarchy ranking service (Feature F4.5)."""

import json
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.models import (
    ConflictNote,
    GraphData,
    GraphEdge,
    GraphNode,
    RetrievedArticle,
    TextRelationView,
)
from app.common.refs import format_article_ref, split_article_ref
from app.common.repository import (
    fetch_article_ids_by_ref,
    fetch_graph_expansion_candidates,
    fetch_graph_export_edges,
    fetch_graph_export_nodes,
    fetch_norm_rank_by_ref_key,
    fetch_relations_touching_article,
)

NORM_RANKS: dict[str, int] = {
    "constitution": 1,
    "loi": 2,
    "ordonnance": 2,
    "decret_legislatif": 2,
    "decret": 3,
    "decret_executif": 3,
    "decret_presidentiel": 3,
    "arrete": 4,
    "arrete_ministeriel": 4,
    "arrete_interministeriel": 4,
    "circulaire": 5,
}


def _infer_norm_rank(ref_key: str) -> tuple[int, str]:
    """Infer (norm_rank, kind) from ref_key prefix when absent from database.

    Inputs: ref_key slug string.
    Outputs: tuple of integer norm rank and kind string.
    Example: _infer_norm_rank("decret-executif-91-05") -> (3, "decret_executif")
    """
    lower = ref_key.lower().replace("-", "_")
    for kind, rank in NORM_RANKS.items():
        if lower.startswith(kind):
            return rank, kind
    if lower.startswith("ord"):
        return 2, "ordonnance"
    if lower.startswith("dec"):
        return 3, "decret"
    if lower.startswith("arr"):
        return 4, "arrete"
    if lower.startswith("circ"):
        return 5, "circulaire"
    return 2, "loi"


# @feature F4.5  GraphService - legal relation graph expansion and norm conflict resolution
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.5
class GraphService:
    """Legal relation graph traversal, norm ranking and export service.

    Owner: Moundji. Feature F4.5.
    Inputs: db_path to SQLite corpus containing text_relation and legal_text tables.
    Outputs: GraphService instance.
    Example: GraphService(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store database path."""
        self.db_path = Path(db_path)

    # @feature F4.5  GraphService.neighbors - returns outgoing/incoming relations for an article
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def neighbors(self, article_ref: str) -> list[TextRelationView]:
        """List direct legal relations touching article_ref.

        Owner: Moundji. Feature F4.5. Guarantees canonical ref keys and deterministic order.
        Inputs: article_ref ('<ref_key>#<number>'). Outputs: list[TextRelationView].
        Example: graph.neighbors("fake-law#33")
        """
        ref_key, number = split_article_ref(article_ref)
        if not self.db_path.is_file():
            return []
        with closing(connect(self.db_path)) as conn:
            ids = fetch_article_ids_by_ref(conn, ref_key, number)
            if not ids:
                return []
            return fetch_relations_touching_article(conn, ids[0], ids[1])

    # @feature F4.5  GraphService.expand - adds applying/modifying texts for retrieved hits
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def expand(
        self,
        items: Sequence[RetrievedArticle],
        *,
        as_of: str | None = None,
    ) -> list[RetrievedArticle]:
        """Add texts that apply or modify retrieved articles while respecting as_of reliability.

        Owner: Moundji. Feature F4.5. Expand adds texts applying/modifying retrieved hits.
        Inputs: retrieved articles and optional ISO date as_of. Outputs: added articles list.
        Example: graph.expand(hits, as_of="2025-01-01")
        """
        if not items or not self.db_path.is_file():
            return []

        existing_refs = {item.ref for item in items}
        existing_version_ids = {item.version_id for item in items}
        added: list[RetrievedArticle] = []
        base_score = min((it.score for it in items), default=0.5)

        with closing(connect(self.db_path)) as conn:
            for item in items:
                try:
                    ref_key, number = split_article_ref(item.ref)
                except ValueError:
                    continue
                ids = fetch_article_ids_by_ref(conn, ref_key, number)
                if not ids:
                    continue
                relations = fetch_relations_touching_article(conn, ids[0], ids[1])
                for rel in relations:
                    if rel.relation_type not in ("modifies", "completes", "applies"):
                        continue
                    if rel.status == "rejected":
                        continue
                    if as_of and rel.effective_date and rel.effective_date > as_of:
                        continue
                    cand_slug = rel.from_ref_key if rel.from_ref_key != ref_key else rel.to_ref_key
                    if not cand_slug:
                        continue
                    for cv in fetch_graph_expansion_candidates(conn, cand_slug, as_of=as_of):
                        vid = int(cv["version_id"])
                        c_ref = format_article_ref(str(cv["ref_key"]), str(cv["number"]))
                        if c_ref in existing_refs or vid in existing_version_ids:
                            continue
                        existing_refs.add(c_ref)
                        existing_version_ids.add(vid)
                        exp_score = round(max(0.01, base_score * 0.8), 4)
                        rank_num = len(items) + len(added) + 1
                        added.append(
                            RetrievedArticle(
                                version_id=vid,
                                ref=c_ref,
                                language="ar" if str(cv["language"]) == "ar" else "fr",
                                rank=rank_num,
                                score=exp_score,
                                found_by=["graph"],
                                method_scores={"graph": exp_score},
                                method_ranks={"graph": rank_num},
                                heading_path=[],
                                snippet=str(cv["content"])[:200] if cv["content"] else "",
                            )
                        )
        return added

    # @feature F4.5  GraphService.rank_by_norm - orders items and records norm conflicts
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def rank_by_norm(
        self, items: Sequence[RetrievedArticle]
    ) -> tuple[list[RetrievedArticle], list[ConflictNote]]:
        """Rank items by norm hierarchy and report any lower-norm conflicts.

        Owner: Moundji. Feature F4.5. Orders conflicts by norm_rank (lower number wins),
        and a circulaire (rank 5) never wins over a rule.
        Example: ranked, conflicts = graph.rank_by_norm(items)
        """
        if not items:
            return [], []

        item_norms: list[tuple[int, str, RetrievedArticle]] = []
        for it in items:
            try:
                ref_key, _ = split_article_ref(it.ref)
            except ValueError:
                ref_key = it.ref
            rank, kind = self._get_norm_rank(ref_key)
            item_norms.append((rank, kind, it))

        sorted_pairs = sorted(
            enumerate(item_norms),
            key=lambda t: (t[1][0], t[1][2].rank, t[0]),
        )
        ranked = [
            it.model_copy(update={"rank": new_rank})
            for new_rank, (_, (_, _, it)) in enumerate(sorted_pairs, start=1)
        ]

        conflicts: list[ConflictNote] = []
        seen_pairs: set[tuple[str, str]] = set()
        for i, (r_a, kind_a, it_a) in enumerate(item_norms):
            for j, (r_b, kind_b, it_b) in enumerate(item_norms):
                if i == j or r_a >= r_b:
                    continue
                pair = (it_a.ref, it_b.ref)
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                if r_b == 5:
                    reason = (
                        f"Circulaire ({it_b.ref}) is administrative interpretation only "
                        f"and cannot modify statutory rule ({it_a.ref})."
                    )
                else:
                    reason = (
                        f"Lex superior: {kind_a} (rank {r_a}) takes precedence over "
                        f"{kind_b} (rank {r_b})."
                    )
                conflicts.append(
                    ConflictNote(higher_ref=it_a.ref, lower_ref=it_b.ref, reason=reason)
                )

        conflicts.sort(key=lambda c: (c.higher_ref, c.lower_ref))
        return ranked, conflicts

    def _get_norm_rank(self, ref_key: str) -> tuple[int, str]:
        """Look up (norm_rank, kind) for a ref_key from database or fallback inference."""
        if self.db_path.is_file():
            try:
                with closing(connect(self.db_path)) as conn:
                    found = fetch_norm_rank_by_ref_key(conn, ref_key)
                    if found is not None:
                        return found
            except Exception:
                pass
        return _infer_norm_rank(ref_key)

    # @feature F4.5  GraphService.export - builds GraphData payload for UI visualization
    # @tests   backend/tests/f4_retrieval/test_graph.py
    # @demo    make demo F=F4.5
    def export(self, *, ref_key: str | None = None, as_of: str | None = None) -> GraphData:
        """Export legal text nodes and relation edges optionally scoped to ref_key and as_of.

        Owner: Moundji. Feature F4.5. Guarantees consistent node/edge ids without stubs dangling.
        Inputs: optional ref_key and ISO date as_of. Outputs: GraphData model.
        Example: graph.export(ref_key="fake-law")
        """
        if not self.db_path.is_file():
            return GraphData(nodes=[], edges=[])

        with closing(connect(self.db_path)) as conn:
            edge_rows = fetch_graph_export_edges(conn, as_of=as_of)
            node_rows = fetch_graph_export_nodes(conn)

        edges: list[GraphEdge] = []
        seen_edges: set[tuple[str, str, str, str, str | None]] = set()
        referenced_keys: set[str] = set()
        for row in edge_rows:
            src = str(row["from_ref_key"])
            tgt = str(row["to_ref_key"]) if row["to_ref_key"] else None
            if not tgt or (ref_key and src != ref_key and tgt != ref_key):
                continue
            key = (src, tgt, str(row["relation_type"]), str(row["status"]), row["effective_date"])
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edges.append(
                GraphEdge(
                    source=src,
                    target=tgt,
                    relation_type=str(row["relation_type"]),
                    status=str(row["status"]),
                    effective_date=row["effective_date"],
                )
            )
            referenced_keys.update((src, tgt))

        nodes_dict: dict[str, GraphNode] = {}
        for r in node_rows:
            rk = str(r["ref_key"])
            if ref_key and rk != ref_key and rk not in referenced_keys:
                continue
            nodes_dict[rk] = GraphNode(
                id=rk,
                label=str(r["title"]) if r["title"] else rk,
                kind=str(r["kind"]),
                norm_rank=int(r["norm_rank"]),
                is_stub=bool(r["is_stub"]),
            )

        for rk in referenced_keys:
            if rk not in nodes_dict:
                norm_rank, norm_kind = _infer_norm_rank(rk)
                nodes_dict[rk] = GraphNode(
                    id=rk, label=rk, kind=norm_kind, norm_rank=norm_rank, is_stub=True
                )

        return GraphData(
            nodes=sorted(nodes_dict.values(), key=lambda n: n.id),
            edges=sorted(edges, key=lambda e: (e.source, e.target, e.relation_type)),
        )

    # @feature F4.5  GraphService.export_triples - exports sourced relational triples
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def export_triples(
        self, *, ref_key: str | None = None, as_of: str | None = None
    ) -> list[dict[str, str]]:
        """Export legal relation triples with evidence sentences and status.

        Inputs: optional ref_key and as_of date.
        Outputs: list of triple dicts containing subject, predicate, object, evidence, status.
        Example: graph.export_triples(ref_key="loi-90-11")
        """
        if not self.db_path.is_file():
            default_fixture = (
                Path(__file__).resolve().parents[3]
                / "data"
                / "fixtures"
                / "legal_graph_triples.json"
            )
            if default_fixture.is_file():
                raw = json.loads(default_fixture.read_text(encoding="utf-8"))
                return [
                    item
                    for item in raw
                    if not ref_key or item["subject"] == ref_key or item["object"] == ref_key
                ]
            return []

        with closing(connect(self.db_path)) as conn:
            rows = fetch_graph_export_edges(conn, as_of=as_of)

        triples: list[dict[str, str]] = []
        for r in rows:
            src = str(r["from_ref_key"])
            tgt = str(r["to_ref_key"]) if r["to_ref_key"] else ""
            if not tgt or (ref_key and src != ref_key and tgt != ref_key):
                continue
            triples.append(
                {
                    "subject": src,
                    "predicate": str(r["relation_type"]),
                    "object": tgt,
                    "evidence": str(r["evidence_snippet"]) if r["evidence_snippet"] else "",
                    "status": str(r["status"]),
                }
            )
        return triples
