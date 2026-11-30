"""Console demo for Feature F6.4: Law Graph endpoint (live 501 state + Cytoscape payload)."""

from __future__ import annotations

import sys

from fastapi.testclient import TestClient

from app.api.deps import get_graph_service
from app.common.models import GraphData, GraphEdge, GraphNode
from app.main import create_app


class _DemoGraphService:
    """Fake GraphService returning a small FAKE norm-hierarchy GraphData payload."""

    def export(self, *, ref_key: str | None = None, as_of: str | None = None) -> GraphData:
        _ = ref_key, as_of
        return GraphData(
            nodes=[
                GraphNode(
                    id="fake-const",
                    label="Constitution FAKE",
                    kind="constitution",
                    norm_rank=1,
                ),
                GraphNode(id="fake-law", label="Loi FAKE 99-01", kind="loi", norm_rank=2),
                GraphNode(
                    id="fake-decree",
                    label="Décret FAKE 01-10",
                    kind="decret_executif",
                    norm_rank=3,
                ),
            ],
            edges=[
                GraphEdge(
                    source="fake-decree",
                    target="fake-law",
                    relation_type="applies",
                    status="validated",
                    effective_date="2001-05-01",
                ),
            ],
        )


def main(argv: list[str] | None = None) -> int:
    """Demonstrate live GET /api/graph status and Cytoscape GraphData contract."""
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("=== [Jurideazor] Feature F6.4 Demo: Law Graph API ===")

    app = create_app()
    tc = TestClient(app)
    live = tc.get("/api/graph")
    print(f"1) Live GET /api/graph: HTTP {live.status_code} -> {live.json()}")

    app.dependency_overrides[get_graph_service] = lambda: _DemoGraphService()
    try:
        sample = tc.get("/api/graph", params={"ref_key": "fake-law"}).json()
    finally:
        app.dependency_overrides.clear()

    print(
        f"2) Sample Cytoscape GraphData payload: "
        f"{len(sample['nodes'])} nodes, {len(sample['edges'])} edges"
    )
    for node in sample["nodes"]:
        print(f"   node: id={node['id']} rank={node['norm_rank']} kind={node['kind']}")
    for edge in sample["edges"]:
        print(f"   edge: {edge['source']} --{edge['relation_type']}--> {edge['target']}")
    print("UI route: http://localhost:5173/?page=graphe")
    print("F6.4 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
