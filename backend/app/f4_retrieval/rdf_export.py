"""RDF / Turtle knowledge graph export and read-only SPARQL runner (Feature F4.5 stretch)."""

import argparse
import re
from contextlib import closing
from pathlib import Path
from urllib.parse import quote

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, SKOS, XSD

from app.common.db import connect
from app.common.repository import (
    fetch_graph_export_edges,
    fetch_graph_export_nodes,
    fetch_rdf_article_concepts,
    fetch_rdf_articles,
    list_concepts_with_synonyms,
)

JURI = Namespace("https://jurideazor.local/vocab#")
RES = Namespace("https://jurideazor.local/resource/")

_MUTATION_RE = re.compile(
    r"\b(?:INSERT|DELETE|DROP|CLEAR|LOAD|CREATE|MOVE|COPY|ADD)\b", re.IGNORECASE
)


def _text_uri(ref_key: str) -> URIRef:
    """Return canonical resource URI for a legal_text ref_key."""
    return RES[f"text/{quote(ref_key, safe='-_')}"]


def _article_uri(ref_key: str, number: str) -> URIRef:
    """Return canonical resource URI for an article (<ref_key>#<number>)."""
    return RES[f"article/{quote(ref_key, safe='-_')}/{quote(number, safe='-_')}"]


def _concept_uri(concept_id: int) -> URIRef:
    """Return canonical SKOS concept resource URI."""
    return RES[f"concept/{concept_id}"]


def _add_texts_and_articles(graph: Graph, conn: object) -> None:
    """Populate legal_text and article triples into graph."""
    for node in fetch_graph_export_nodes(conn):  # type: ignore[arg-type]
        uri = _text_uri(str(node["ref_key"]))
        graph.add((uri, RDF.type, JURI.LegalText))
        graph.add((uri, JURI.refKey, Literal(str(node["ref_key"]))))
        graph.add((uri, JURI.kind, Literal(str(node["kind"]))))
        graph.add((uri, JURI.normRank, Literal(int(node["norm_rank"]), datatype=XSD.integer)))
        if node.get("title"):
            graph.add((uri, RDFS.label, Literal(str(node["title"]), lang="fr")))
    for art in fetch_rdf_articles(conn):  # type: ignore[arg-type]
        a_uri = _article_uri(str(art["ref_key"]), str(art["number"]))
        t_uri = _text_uri(str(art["ref_key"]))
        graph.add((a_uri, RDF.type, JURI.Article))
        graph.add((a_uri, JURI.belongsTo, t_uri))
        graph.add((a_uri, JURI.articleNumber, Literal(str(art["number"]))))
        if art.get("abrogated_on"):
            graph.add(
                (a_uri, JURI.abrogatedOn, Literal(str(art["abrogated_on"]), datatype=XSD.date))
            )


def _add_relations_and_concepts(graph: Graph, conn: object) -> None:
    """Populate text_relation predicates and SKOS ontology concepts into graph."""
    for edge in fetch_graph_export_edges(conn, as_of=None):  # type: ignore[arg-type]
        src_uri = _text_uri(str(edge["from_ref_key"]))
        tgt_ref = edge.get("to_ref_key")
        if not tgt_ref:
            continue
        tgt_uri = (
            _article_uri(str(tgt_ref), str(edge["to_article_number"]))
            if edge.get("to_article_number")
            else _text_uri(str(tgt_ref))
        )
        pred = JURI[str(edge["relation_type"])]
        graph.add((src_uri, pred, tgt_uri))

    for concept in list_concepts_with_synonyms(conn):  # type: ignore[arg-type]
        c_uri = _concept_uri(int(concept["id"]))
        graph.add((c_uri, RDF.type, SKOS.Concept))
        graph.add((c_uri, SKOS.prefLabel, Literal(str(concept["label_fr"]), lang="fr")))
        if concept.get("parent_id") is not None:
            graph.add((c_uri, SKOS.broader, _concept_uri(int(concept["parent_id"]))))
        for syn in concept.get("synonyms") or []:
            graph.add((c_uri, SKOS.altLabel, Literal(str(syn), lang="fr")))

    for link in fetch_rdf_article_concepts(conn):  # type: ignore[arg-type]
        a_uri = _article_uri(str(link["ref_key"]), str(link["number"]))
        graph.add((a_uri, JURI.hasConcept, _concept_uri(int(link["concept_id"]))))


# @feature F4.5  build_rdf_graph - builds an rdflib Graph from SQLite legal graph and ontology
# @tests   backend/tests/f4_retrieval/test_rdf_export.py
# @demo    make demo F=F4.5
def build_rdf_graph(db_path: Path) -> Graph:
    """Materialize legal texts, articles, relations, and SKOS concepts into an rdflib Graph.

    Inputs: path to initialized Jurideazor SQLite database.
    Outputs: populated rdflib.Graph bound to juri, res, skos, and rdfs prefixes.
    Example: g = build_rdf_graph(Path("data/db/jurideazor.sqlite"))
    """
    graph = Graph()
    graph.bind("juri", JURI)
    graph.bind("res", RES)
    graph.bind("skos", SKOS)
    graph.bind("rdfs", RDFS)
    with closing(connect(db_path)) as conn:
        _add_texts_and_articles(graph, conn)
        _add_relations_and_concepts(graph, conn)
    return graph


# @feature F4.5  export_rdf_turtle - serializes the legal knowledge graph as RDF Turtle
# @tests   backend/tests/f4_retrieval/test_rdf_export.py
# @demo    make demo F=F4.5
def export_rdf_turtle(db_path: Path) -> str:
    """Export the SQLite legal graph and SKOS ontology as a deterministic Turtle string.

    Inputs: path to Jurideazor SQLite database.
    Outputs: UTF-8 Turtle (.ttl) serialization string.
    Example: ttl = export_rdf_turtle(Path("data/db/jurideazor.sqlite"))
    """
    return str(build_rdf_graph(db_path).serialize(format="turtle"))


# @feature F4.5  run_sparql_select - executes a read-only SPARQL SELECT query over the graph
# @tests   backend/tests/f4_retrieval/test_rdf_export.py
# @demo    make demo F=F4.5
def run_sparql_select(db_path: Path, query: str) -> list[dict[str, str]]:
    """Run a read-only SPARQL SELECT query over the exported legal RDF graph.

    Inputs: SQLite database path and SPARQL SELECT query string.
    Outputs: list of variable-name to string-value row dicts.
    Raises: ValueError if query is not a read-only SELECT statement.
    Example: run_sparql_select(db_path, "SELECT ?t WHERE { ?t a juri:LegalText }")
    """
    stripped = query.strip()
    if not stripped or _MUTATION_RE.search(stripped) or "select" not in stripped.lower():
        raise ValueError("Only read-only SPARQL SELECT queries are permitted")
    graph = build_rdf_graph(db_path)
    result = graph.query(stripped)
    vars_list = [str(v) for v in (result.vars or [])]
    rows: list[dict[str, str]] = []
    for row in result:
        rows.append(
            {
                var: str(val) if val is not None else ""
                for var, val in zip(vars_list, row, strict=False)
            }
        )
    return rows


# @feature F4.5  main - CLI entrypoint for RDF Turtle export and SPARQL querying
# @tests   backend/tests/f4_retrieval/test_rdf_export.py
# @demo    make demo F=F4.5
def main(argv: list[str] | None = None) -> int:
    """Export RDF Turtle or run a read-only SPARQL SELECT query from the command line.

    Inputs: optional CLI arguments (--db, --out, --sparql). Outputs: exit code 0.
    Example: main(["--db", "data/db/jurideazor.sqlite"])
    """
    parser = argparse.ArgumentParser(description="Export Jurideazor knowledge graph to RDF/SPARQL")
    parser.add_argument("--db", type=Path, default=Path("data/db/jurideazor.sqlite"))
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--sparql", type=str, default=None)
    args = parser.parse_args(argv)
    if args.sparql:
        for row in run_sparql_select(args.db, args.sparql):
            print(row)
        return 0
    ttl = export_rdf_turtle(args.db)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(ttl, encoding="utf-8")
        print(f"Wrote {len(ttl)} bytes of RDF Turtle to {args.out}")
    else:
        print(ttl[:800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
