"""Ontology concept loading and article tagging service (Feature F2.5)."""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMError, LLMRequest
from app.common.prompts import load_prompt, prompt_label, render_prompt
from app.common.repository import (
    fetch_article_tagging_text,
    insert_concept_synonym,
    list_articles_for_tagging,
    list_concepts_with_synonyms,
    replace_article_concepts,
    upsert_concept,
)
from app.f4_retrieval.ontology import OntologyService, _normalize_text

_CONCEPT_TAG_TASK = "concept_tag"
_CONCEPT_TAG_VERSION = 1


class _LLMConceptLabels(BaseModel):
    """Compact LLM schema for semantic concept tagging fallback."""

    model_config = ConfigDict(extra="ignore")
    labels: list[str] = Field(default_factory=list)


def _match_concepts(norm_text: str, concepts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return concept dicts whose normalized label or synonym matches norm_text."""
    if not norm_text:
        return []
    matched: list[dict[str, Any]] = []
    for concept in concepts:
        candidates = [concept["label_fr"], *concept["synonyms"]]
        for cand in candidates:
            norm_cand = _normalize_text(str(cand))
            if not norm_cand:
                continue
            pattern = r"(?<!\w)" + re.escape(norm_cand) + r"(?!\w)"
            if re.search(pattern, norm_text):
                matched.append(concept)
                break
    return matched


def _llm_tag_concepts(
    gateway: LLMGateway, text: str, concepts: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Invoke cached LLM semantic tagging fallback, keeping only stored concept labels."""
    by_norm = {_normalize_text(str(c["label_fr"])): c for c in concepts}
    allowed_str = ", ".join(str(c["label_fr"]) for c in concepts)
    safe_text = text[:1500].replace("<", "‹").replace(">", "›")
    prompt = render_prompt(
        load_prompt(_CONCEPT_TAG_TASK, _CONCEPT_TAG_VERSION),
        concepts=allowed_str,
        text=safe_text,
    )
    req = LLMRequest(
        task=_CONCEPT_TAG_TASK,
        prompt=prompt,
        prompt_version=prompt_label(_CONCEPT_TAG_TASK, _CONCEPT_TAG_VERSION),
        temperature=0.0,
    )
    try:
        res = gateway.generate_json(req, _LLMConceptLabels)
    except LLMError:
        return []
    parsed = res.parsed
    if not isinstance(parsed, _LLMConceptLabels):
        return []
    matched: list[dict[str, Any]] = []
    seen: set[int] = set()
    for raw_label in parsed.labels[:4]:
        concept = by_norm.get(_normalize_text(raw_label))
        if concept is not None and int(concept["id"]) not in seen:
            seen.add(int(concept["id"]))
            matched.append(concept)
    return matched


def _tag_with_conn(
    conn: sqlite3.Connection,
    article_id: int,
    concepts: list[dict[str, Any]],
    gateway: LLMGateway | None = None,
) -> list[str]:
    """Tag one article inside an open transaction and return matched concept labels."""
    text = fetch_article_tagging_text(conn, article_id)
    if not text:
        return []
    matched = _match_concepts(_normalize_text(text), concepts)
    source = "manual"
    if not matched and gateway is not None:
        matched = _llm_tag_concepts(gateway, text, concepts)
        source = "llm"
    replace_article_concepts(
        conn,
        article_id=article_id,
        concept_ids=[int(c["id"]) for c in matched],
        source=source,
    )
    return [str(c["label_fr"]) for c in matched]


# @feature F2.5  OntologyTagger - manages concept vocabulary and article concept tags
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
class OntologyTagger:
    """Service loading ontology concepts from CSV and tagging corpus articles.

    Owner: Moundji. Feature F2.5.
    Inputs: db_path to SQLite corpus and optional LLMGateway for semantic tagging fallback.
    Outputs: OntologyTagger instance.
    Example: OntologyTagger(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path, gateway: LLMGateway | None = None) -> None:
        """Store database path and optional LLM gateway."""
        self.db_path = Path(db_path)
        self.gateway = gateway

    # @feature F2.5  OntologyTagger.load_concepts_csv - imports concepts and synonyms from CSV
    # @tests   backend/tests/f2_structure/test_ontology_tagger.py
    # @demo    make demo F=F2.5
    def load_concepts_csv(self, path: Path) -> int:
        """Load curated labour-law concepts and bilingual synonyms into SQLite.

        Owner: Moundji. Feature F2.5. Guarantees idempotent upsert without duplicates.
        Inputs: CSV path. Outputs: number of concept rows loaded.
        Example: tagger.load_concepts_csv(Path("data/ontology/concepts_fr.csv"))
        """
        csv_path = Path(path)
        if not csv_path.is_file():
            raise FileNotFoundError(f"ontology CSV not found: {csv_path}")
        if not self.db_path.is_file():
            raise FileNotFoundError(f"database not found: {self.db_path}")

        validator = OntologyService.__new__(OntologyService)
        validator.db_path = self.db_path
        validator.nodes = {}
        validator.children = {}
        validator.load_csv(csv_path)

        csv_to_db_id: dict[int, int] = {}
        pending = dict(validator.nodes)

        conn = connect(self.db_path)
        try:
            with conn:
                while pending:
                    progressed = False
                    for cid in sorted(list(pending)):
                        node = pending[cid]
                        if node.parent_id is not None and node.parent_id not in csv_to_db_id:
                            continue
                        db_parent = (
                            csv_to_db_id[node.parent_id] if node.parent_id is not None else None
                        )
                        db_id = upsert_concept(
                            conn,
                            label_fr=node.label_fr,
                            parent_id=db_parent,
                            concept_id=node.id,
                        )
                        for term in node.synonyms:
                            insert_concept_synonym(conn, concept_id=db_id, term=term)
                        csv_to_db_id[cid] = db_id
                        del pending[cid]
                        progressed = True
                    if not progressed:
                        raise ValueError("Failed to resolve parent order for ontology concepts")
        finally:
            conn.close()
        return len(csv_to_db_id)

    # @feature F2.5  OntologyTagger.tag_article - assigns matching concept slugs to an article
    # @tests   backend/tests/f2_structure/test_ontology_tagger.py
    # @demo    make demo F=F2.5
    def tag_article(self, article_id: int) -> list[str]:
        """Tag a single article with ontology concept identifiers.

        Owner: Moundji. Feature F2.5. Deterministic keyword matching (validated=0).
        Inputs: article_id primary key. Outputs: assigned concept label list.
        Example: tagger.tag_article(42)
        """
        if not self.db_path.is_file():
            return []
        conn = connect(self.db_path)
        try:
            concepts = list_concepts_with_synonyms(conn)
            if not concepts:
                return []
            with conn:
                return _tag_with_conn(conn, article_id, concepts, gateway=self.gateway)
        finally:
            conn.close()

    # @feature F2.5  OntologyTagger.tag_all - tags untagged or all corpus articles in batch
    # @tests   backend/tests/f2_structure/test_ontology_tagger.py
    # @demo    make demo F=F2.5
    def tag_all(self, *, only_untagged: bool = True) -> int:
        """Run concept tagging across corpus articles in deterministic id order.

        Owner: Moundji. Feature F2.5. Skips already-tagged articles when only_untagged=True.
        Inputs: only_untagged flag. Outputs: number of newly tagged articles.
        Example: tagger.tag_all(only_untagged=True)
        """
        if not self.db_path.is_file():
            return 0
        conn = connect(self.db_path)
        try:
            concepts = list_concepts_with_synonyms(conn)
            if not concepts:
                return 0
            article_ids = list_articles_for_tagging(conn, only_untagged=only_untagged)
            tagged_count = 0
            with conn:
                for aid in article_ids:
                    if _tag_with_conn(conn, aid, concepts, gateway=self.gateway):
                        tagged_count += 1
            return tagged_count
        finally:
            conn.close()


# @feature F2.5  main - CLI entrypoint for populating ontology concepts and tagging articles
# @tests   backend/tests/f2_structure/test_ontology_tagger.py
# @demo    make demo F=F2.5
def main(argv: list[str] | None = None) -> int:
    """Load concepts CSV and tag articles in SQLite from the command line.

    Inputs: optional CLI args (--csv, --db, --retag).
    Outputs: exit code 0 on success.
    Example: main(["--csv", "data/ontology/concepts_fr.csv"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m app.f2_structure.ontology_tagger")
    default_csv = Path(__file__).resolve().parents[3] / "data" / "ontology" / "concepts_fr.csv"
    parser.add_argument("--csv", type=Path, default=default_csv)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--retag", action="store_true", help="Re-tag already tagged articles")
    ns = parser.parse_args(argv)

    db_path = ns.db if ns.db is not None else resolve_db_path(get_settings())
    tagger = OntologyTagger(db_path)
    loaded = tagger.load_concepts_csv(ns.csv)
    tagged = tagger.tag_all(only_untagged=not ns.retag)
    print(f"Loaded {loaded} concepts; tagged {tagged} articles in {db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
