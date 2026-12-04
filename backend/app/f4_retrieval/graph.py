"""Knowledge-graph expansion and norm hierarchy ranking service (Feature F4.5)."""

import json
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from app.common.models import (
    ConflictNote,
    GraphData,
    GraphEdge,
    GraphNode,
    RetrievedArticle,
    TextRelationView,
)
from app.common.refs import format_article_ref, split_article_ref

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


def _get_article_ids(conn: sqlite3.Connection, ref_key: str, number: str) -> tuple[int, int] | None:
    """Look up (article_id, legal_text_id) for an article ref in SQLite."""
    row = conn.execute(
        "SELECT a.id, a.legal_text_id FROM article a "
        "JOIN legal_text lt ON lt.id = a.legal_text_id "
        "WHERE lt.ref_key = ? AND a.number = ?;",
        (ref_key, number),
    ).fetchone()
    if not row:
        return None
    return int(row[0]), int(row[1])


def _fetch_touching_relations(
    conn: sqlite3.Connection, article_id: int, legal_text_id: int
) -> list[TextRelationView]:
    """Fetch all incoming and outgoing relations touching an article or its parent text."""
    sql = (
        "SELECT tr.id, lt_from.ref_key AS from_ref_key, "
        "COALESCE(lt_to.ref_key, lt_art.ref_key) AS to_ref_key, "
        "lt_art.ref_key AS to_art_ref_key, a_to.number AS to_art_number, "
        "tr.relation_type, tr.effective_date, tr.status, tr.evidence_snippet "
        "FROM text_relation tr "
        "JOIN legal_text lt_from ON lt_from.id = tr.from_text_id "
        "LEFT JOIN legal_text lt_to ON lt_to.id = tr.to_text_id "
        "LEFT JOIN article a_to ON a_to.id = tr.to_article_id "
        "LEFT JOIN legal_text lt_art ON lt_art.id = a_to.legal_text_id "
        "WHERE tr.to_article_id = ? "
        "OR (tr.to_article_id IS NULL AND tr.to_text_id = ?) "
        "OR tr.from_text_id = ? "
        "ORDER BY tr.id ASC;"
    )
    rows = conn.execute(sql, (article_id, legal_text_id, legal_text_id)).fetchall()
    views: list[TextRelationView] = []
    for row in rows:
        art_ref = (
            format_article_ref(str(row["to_art_ref_key"]), str(row["to_art_number"]))
            if row["to_art_ref_key"] is not None and row["to_art_number"] is not None
            else None
        )
        views.append(
            TextRelationView(
                id=int(row["id"]),
                from_ref_key=str(row["from_ref_key"]),
                to_ref_key=row["to_ref_key"],
                to_article_ref=art_ref,
                relation_type=str(row["relation_type"]),
                effective_date=row["effective_date"],
                status=str(row["status"]),
                evidence_snippet=row["evidence_snippet"],
            )
        )
    return views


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

        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            ids = _get_article_ids(conn, ref_key, number)
            if not ids:
                return []
            article_id, legal_text_id = ids
            return _fetch_touching_relations(conn, article_id, legal_text_id)
        finally:
            conn.close()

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

        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            for item in items:
                try:
                    ref_key, number = split_article_ref(item.ref)
                except ValueError:
                    continue

                ids = _get_article_ids(conn, ref_key, number)
                if not ids:
                    continue
                art_id, text_id = ids
                relations = _fetch_touching_relations(conn, art_id, text_id)

                for rel in relations:
                    if rel.relation_type not in ("modifies", "completes", "applies"):
                        continue
                    if rel.status == "rejected":
                        continue
                    if as_of and rel.effective_date and rel.effective_date > as_of:
                        continue

                    # Target candidate text: modifying text (from_ref_key) or target text
                    candidate_slug = (
                        rel.from_ref_key if rel.from_ref_key != ref_key else rel.to_ref_key
                    )
                    if not candidate_slug:
                        continue

                    cand_row = conn.execute(
                        "SELECT id FROM legal_text WHERE ref_key = ?;", (candidate_slug,)
                    ).fetchone()
                    if not cand_row:
                        continue
                    cand_text_id = int(cand_row["id"])

                    # Fetch active versions in candidate legal text
                    sql_cand = (
                        "SELECT av.id AS version_id, lt.ref_key, a.number, "
                        "COALESCE(sd.language, 'fr') AS language, "
                        "av.content, av.valid_from, av.valid_to "
                        "FROM article_version av "
                        "JOIN article a ON a.id = av.article_id "
                        "JOIN legal_text lt ON lt.id = a.legal_text_id "
                        "LEFT JOIN source_document sd ON sd.id = lt.source_document_id "
                        "WHERE a.legal_text_id = ? "
                    )
                    params: list[Any] = [cand_text_id]
                    if as_of:
                        sql_cand += (
                            "AND av.valid_from <= ? AND (av.valid_to IS NULL OR av.valid_to > ?) "
                        )
                        params.extend([as_of, as_of])
                    sql_cand += "ORDER BY a.order_idx ASC, av.id ASC LIMIT 2;"

                    cand_versions = conn.execute(sql_cand, params).fetchall()
                    for cv in cand_versions:
                        vid = int(cv["version_id"])
                        c_ref = format_article_ref(str(cv["ref_key"]), str(cv["number"]))
                        if c_ref in existing_refs or vid in existing_version_ids:
                            continue

                        existing_refs.add(c_ref)
                        existing_version_ids.add(vid)
                        base_score = min([it.score for it in items], default=0.5)
                        expansion_score = round(max(0.01, base_score * 0.8), 4)
                        rank_num = len(items) + len(added) + 1

                        added.append(
                            RetrievedArticle(
                                version_id=vid,
                                ref=c_ref,
                                language="ar" if str(cv["language"]) == "ar" else "fr",
                                rank=rank_num,
                                score=expansion_score,
                                found_by=["graph"],
                                method_scores={"graph": expansion_score},
                                method_ranks={"graph": rank_num},
                                heading_path=[],
                                snippet=str(cv["content"])[:200] if cv["content"] else "",
                            )
                        )
        finally:
            conn.close()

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

        # Sort primarily by norm_rank (lower number = higher norm), secondarily by original rank
        sorted_pairs = sorted(
            enumerate(item_norms),
            key=lambda t: (t[1][0], t[1][2].rank, t[0]),
        )

        ranked: list[RetrievedArticle] = []
        for new_rank, (_, (_, _, it)) in enumerate(sorted_pairs, start=1):
            updated = it.model_copy(update={"rank": new_rank})
            ranked.append(updated)

        conflicts: list[ConflictNote] = []
        seen_conflict_pairs: set[tuple[str, str]] = set()

        for i, (r_a, kind_a, it_a) in enumerate(item_norms):
            for j, (r_b, kind_b, it_b) in enumerate(item_norms):
                if i != j and r_a < r_b:
                    pair = (it_a.ref, it_b.ref)
                    if pair in seen_conflict_pairs:
                        continue
                    seen_conflict_pairs.add(pair)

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
                        ConflictNote(
                            higher_ref=it_a.ref,
                            lower_ref=it_b.ref,
                            reason=reason,
                        )
                    )

        conflicts.sort(key=lambda c: (c.higher_ref, c.lower_ref))
        return ranked, conflicts

    def _get_norm_rank(self, ref_key: str) -> tuple[int, str]:
        """Look up (norm_rank, kind) for a ref_key from database or fallback inference."""
        if self.db_path.is_file():
            try:
                conn = sqlite3.connect(self.db_path)
                try:
                    row = conn.execute(
                        "SELECT norm_rank, kind FROM legal_text WHERE ref_key = ?;",
                        (ref_key,),
                    ).fetchone()
                    if row:
                        return int(row[0]), str(row[1])
                finally:
                    conn.close()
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
        return self._export_graph(ref_key=ref_key, as_of=as_of)

    def _export_graph(self, *, ref_key: str | None = None, as_of: str | None = None) -> GraphData:
        """Internal implementation of graph export for testing and visualization."""
        if not self.db_path.is_file():
            return GraphData(nodes=[], edges=[])

        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            sql_edges = (
                "SELECT tr.id, lt_from.ref_key AS from_ref_key, "
                "COALESCE(lt_to.ref_key, lt_art.ref_key) AS to_ref_key, "
                "tr.relation_type, tr.effective_date, tr.status, tr.evidence_snippet "
                "FROM text_relation tr "
                "JOIN legal_text lt_from ON lt_from.id = tr.from_text_id "
                "LEFT JOIN legal_text lt_to ON lt_to.id = tr.to_text_id "
                "LEFT JOIN article a_to ON a_to.id = tr.to_article_id "
                "LEFT JOIN legal_text lt_art ON lt_art.id = a_to.legal_text_id "
                "WHERE tr.status != 'rejected' "
            )
            params: list[Any] = []
            if as_of:
                sql_edges += "AND (tr.effective_date IS NULL OR tr.effective_date <= ?) "
                params.append(as_of)
            sql_edges += "ORDER BY tr.id ASC;"

            edge_rows = conn.execute(sql_edges, params).fetchall()
            edges: list[GraphEdge] = []
            seen_edges: set[tuple[str, str, str, str, str | None]] = set()
            referenced_keys: set[str] = set()

            for row in edge_rows:
                src = str(row["from_ref_key"])
                tgt = str(row["to_ref_key"]) if row["to_ref_key"] else None
                if not tgt:
                    continue
                if ref_key and src != ref_key and tgt != ref_key:
                    continue
                rel_type = str(row["relation_type"])
                status = str(row["status"])
                eff_date = row["effective_date"]
                edge_key = (src, tgt, rel_type, status, eff_date)
                if edge_key in seen_edges:
                    continue
                seen_edges.add(edge_key)
                edges.append(
                    GraphEdge(
                        source=src,
                        target=tgt,
                        relation_type=rel_type,
                        status=status,
                        effective_date=eff_date,
                    )
                )
                referenced_keys.add(src)
                referenced_keys.add(tgt)

            node_rows = conn.execute(
                "SELECT ref_key, title, kind, norm_rank, is_stub "
                "FROM legal_text ORDER BY ref_key ASC;"
            ).fetchall()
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

            # Resolve missing endpoints to prevent dangling edges
            for k in referenced_keys:
                if k not in nodes_dict:
                    norm = _infer_norm_rank(k)
                    nodes_dict[k] = GraphNode(
                        id=k,
                        label=k,
                        kind=norm[1],
                        norm_rank=norm[0],
                        is_stub=True,
                    )
        finally:
            conn.close()

        sorted_nodes = sorted(nodes_dict.values(), key=lambda n: n.id)
        sorted_edges = sorted(edges, key=lambda e: (e.source, e.target, e.relation_type))
        return GraphData(nodes=sorted_nodes, edges=sorted_edges)

    # @feature F4.5  GraphService.export_triples - exports sourced relational triples
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.5
    def export_triples(
        self, *, ref_key: str | None = None, as_of: str | None = None
    ) -> list[dict[str, str]]:
        """Export legal relation triples with evidence sentences and status.

        Inputs: optional ref_key and as_of date.
        Outputs: list of triple dicts containing subject, predicate, object, evidence, status.
        """
        if not self.db_path.is_file():
            # Fallback to committed legal triples fixture if database is missing
            default_fixture = (
                Path(__file__).resolve().parents[3]
                / "data"
                / "fixtures"
                / "legal_graph_triples.json"
            )
            if default_fixture.is_file():
                raw = json.loads(default_fixture.read_text(encoding="utf-8"))
                filtered: list[dict[str, str]] = []
                for item in raw:
                    if ref_key and item["subject"] != ref_key and item["object"] != ref_key:
                        continue
                    filtered.append(item)
                return filtered
            return []

        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            sql = (
                "SELECT lt_from.ref_key AS from_ref_key, "
                "COALESCE(lt_to.ref_key, lt_art.ref_key) AS to_ref_key, "
                "tr.relation_type, tr.evidence_snippet, tr.status "
                "FROM text_relation tr "
                "JOIN legal_text lt_from ON lt_from.id = tr.from_text_id "
                "LEFT JOIN legal_text lt_to ON lt_to.id = tr.to_text_id "
                "LEFT JOIN article a_to ON a_to.id = tr.to_article_id "
                "LEFT JOIN legal_text lt_art ON lt_art.id = a_to.legal_text_id "
                "WHERE tr.status != 'rejected' "
            )
            params: list[Any] = []
            if as_of:
                sql += "AND (tr.effective_date IS NULL OR tr.effective_date <= ?) "
                params.append(as_of)
            sql += "ORDER BY tr.id ASC;"
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        triples: list[dict[str, str]] = []
        for r in rows:
            src = str(r["from_ref_key"])
            tgt = str(r["to_ref_key"]) if r["to_ref_key"] else ""
            if not tgt:
                continue
            if ref_key and src != ref_key and tgt != ref_key:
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
