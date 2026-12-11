"""Ontology query expansion service contract (Feature F4.4)."""

import csv
import os
import re
import sqlite3
import unicodedata
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from app.common.db import connect
from app.common.models import ExpandedTerm, ExpansionResult, Language
from app.common.repository import list_concepts_with_synonyms


def _normalize_text(text: str) -> str:
    """Normalize text by lowercasing, stripping diacritics, and normalizing apostrophes.

    Inputs: text string.
    Outputs: normalized lowercase string without accents.
    Example: _normalize_text("Congé d’été") -> "conge d'ete"
    """
    unified = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    nfd = unicodedata.normalize("NFD", unified)
    without_accents = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return without_accents.strip()


@dataclass
class _ConceptNode:
    """Internal representation of an ontology concept node."""

    id: int
    parent_id: int | None
    label_fr: str
    synonyms: list[str] = field(default_factory=list)
    source: str = ""
    status: str = "draft"


# @feature F4.4  OntologyService - expands queries with synonyms and concept hierarchy
# @tests   backend/tests/f4_retrieval/test_contracts.py
# @demo    make demo F=F4.4
class OntologyService:
    """Bilingual labour-law ontology query expansion service.

    Owner: Moundji. Feature F4.4.
    Loads from SQLite concept/concept_synonym tables when populated, falling back to
    data/ontology/concepts_fr.csv. Per D-034, draft-unverified rows are excluded from
    runtime expansion by default (set include_unverified=True to opt in).
    Inputs: db_path containing concept and concept_synonym tables.
    Outputs: OntologyService instance.
    Example: OntologyService(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Initialize service from SQLite concepts if populated, else concepts_fr.csv."""
        self.db_path = Path(db_path)
        self.nodes: dict[int, _ConceptNode] = {}
        self.children: dict[int, list[int]] = {}
        raw_flag = os.environ.get("ONTOLOGY_INCLUDE_UNVERIFIED", "0").strip().lower()
        self.include_unverified: bool = raw_flag in {"1", "true", "yes"}

        if self.load_db() == 0:
            default_csv = (
                Path(__file__).resolve().parents[3] / "data" / "ontology" / "concepts_fr.csv"
            )
            if default_csv.is_file():
                self.load_csv(default_csv)

    # @feature F4.4  OntologyService.load_db - loads concept hierarchy from SQLite tables
    # @tests   backend/tests/f4_retrieval/test_ontology.py
    # @demo    make demo F=F4.4
    def load_db(self) -> int:
        """Load ontology hierarchy from SQLite concept and concept_synonym tables.

        Inputs: none (uses self.db_path).
        Outputs: number of loaded concept nodes (0 if DB or concept rows are absent).
        Example: service.load_db()
        """
        if not self.db_path.is_file():
            return 0
        try:
            with closing(connect(self.db_path)) as conn:
                rows = list_concepts_with_synonyms(conn)
        except sqlite3.OperationalError:
            return 0
        if not rows:
            return 0
        nodes: dict[int, _ConceptNode] = {}
        children: dict[int, list[int]] = {}
        for row in rows:
            cid = int(row["id"])
            pid = row["parent_id"]
            syns = [str(s) for s in row.get("synonyms", []) if str(s).strip()]
            if row.get("label_ar"):
                syns.append(str(row["label_ar"]))
            nodes[cid] = _ConceptNode(
                id=cid,
                parent_id=int(pid) if pid is not None else None,
                label_fr=str(row["label_fr"]),
                synonyms=syns,
                source="sqlite:concept",
                status="draft",
            )
            if pid is not None:
                children.setdefault(int(pid), []).append(cid)
        self.nodes = nodes
        self.children = children
        return len(nodes)

    # @feature F4.4  OntologyService.load_csv - loads ontology hierarchy from CSV
    # @tests   backend/tests/f4_retrieval/test_ontology.py
    # @demo    make demo F=F4.4
    def load_csv(self, csv_path: Path) -> None:
        """Load and validate ontology concept hierarchy from a CSV file.

        Inputs: Path to concept CSV file.
        Outputs: None. Raises ValueError on unknown parents, cycles, or unverified 'validated'.
        Example: service.load_csv(Path("data/ontology/concepts_fr.csv"))
        """
        nodes: dict[int, _ConceptNode] = {}
        children: dict[int, list[int]] = {}

        with open(csv_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cid = int(row["id"].strip())
                pid_str = row.get("parent_id", "").strip()
                parent_id = int(pid_str) if pid_str else None
                label_fr = row["label_fr"].strip()
                syns_raw = row.get("synonyms", "").strip()
                synonyms = [s.strip() for s in syns_raw.split("|") if s.strip()]
                source = row.get("source", "").strip()
                status = row.get("status", "draft").strip()

                node = _ConceptNode(
                    id=cid,
                    parent_id=parent_id,
                    label_fr=label_fr,
                    synonyms=synonyms,
                    source=source,
                    status=status,
                )
                nodes[cid] = node
                if parent_id is not None:
                    children.setdefault(parent_id, []).append(cid)

        for cid, node in nodes.items():
            if node.parent_id is not None and node.parent_id not in nodes:
                raise ValueError(
                    f"Unknown parent_id {node.parent_id} for concept id {cid} ({node.label_fr})"
                )

        for cid in nodes:
            visited: set[int] = set()
            curr: int | None = cid
            while curr is not None:
                if curr in visited:
                    raise ValueError(f"Cycle detected in concept hierarchy starting at id {cid}")
                visited.add(curr)
                curr = nodes[curr].parent_id

        for cid, node in nodes.items():
            if node.status == "validated":
                if not node.source or "UNVERIFIED" in node.source.upper():
                    msg = (
                        f"Concept {cid} ({node.label_fr}) marked 'validated' "
                        f"but lacks verified source: {node.source!r}"
                    )
                    raise ValueError(msg)

        self.nodes = nodes
        self.children = children
        raw_flag = os.environ.get("ONTOLOGY_INCLUDE_UNVERIFIED", "0").strip().lower()
        self.include_unverified = raw_flag in {"1", "true", "yes"}

    # @feature F4.4  OntologyService.descendants - returns recursive descendant concept IDs
    # @tests   backend/tests/f4_retrieval/test_ontology.py
    # @demo    make demo F=F4.4
    def descendants(self, concept_id: int) -> set[int]:
        """Return all recursive descendant concept IDs for a given concept.

        Inputs: concept_id integer.
        Outputs: set of descendant integer concept IDs (excludes self, siblings, and ancestors).
        Example: service.descendants(17)
        """
        results: set[int] = set()
        seen: set[int] = set()
        queue = list(self.children.get(concept_id, []))
        while queue:
            child_id = queue.pop(0)
            if child_id not in seen:
                seen.add(child_id)
                node = self.nodes.get(child_id)
                if node is not None and self._is_eligible(node):
                    results.add(child_id)
                queue.extend(self.children.get(child_id, []))
        return results

    def _is_eligible(self, node: _ConceptNode) -> bool:
        """Return False for draft-unverified rows unless include_unverified is enabled (D-034)."""
        return self.include_unverified or node.status != "draft-unverified"

    # @feature F4.4  OntologyService.expand - returns deterministic expansion terms for query
    # @tests   backend/tests/f4_retrieval/test_contracts.py
    # @demo    make demo F=F4.4
    def expand(
        self,
        query: str,
        *,
        language: Language = "fr",
        max_terms: int = 8,
    ) -> ExpansionResult:
        """Expand query using matched ontology synonyms and downward child concepts.

        Owner: Moundji. Feature F4.4. Guarantees at most max_terms deduplicated terms without
        repeating tokens already present in query. Excludes draft-unverified rows per D-034.
        Example: service.expand("licenciement", language="fr", max_terms=8)
        """
        _ = language
        norm_query = _normalize_text(query)
        if not norm_query:
            return ExpansionResult(original=query, added_terms=[])

        matched_concept_ids: list[int] = []
        for cid, node in sorted(self.nodes.items()):
            if not self._is_eligible(node):
                continue
            candidates = [node.label_fr, *node.synonyms]
            for cand in candidates:
                norm_cand = _normalize_text(cand)
                if not norm_cand:
                    continue
                pattern = r"(?<!\w)" + re.escape(norm_cand) + r"(?!\w)"
                if re.search(pattern, norm_query):
                    matched_concept_ids.append(cid)
                    break

        added: list[ExpandedTerm] = []
        seen_terms: set[str] = set()

        for mid in matched_concept_ids:
            target_ids = [mid, *sorted(self.descendants(mid))]
            for tid in target_ids:
                if len(added) >= max_terms:
                    break
                node = self.nodes[tid]
                if not self._is_eligible(node):
                    continue
                relation = "synonym" if tid == mid else "child"
                for term in [node.label_fr, *node.synonyms]:
                    if len(added) >= max_terms:
                        break
                    norm_term = _normalize_text(term)
                    if not norm_term or norm_term in seen_terms:
                        continue
                    term_pattern = r"(?<!\w)" + re.escape(norm_term) + r"(?!\w)"
                    if re.search(term_pattern, norm_query):
                        continue
                    seen_terms.add(norm_term)
                    added.append(ExpandedTerm(term=term, concept=node.label_fr, relation=relation))

        return ExpansionResult(original=query, added_terms=added)
