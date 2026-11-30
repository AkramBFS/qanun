"""Unit tests for F4.4 ontology query expansion service and concept hierarchy."""

import csv
from pathlib import Path

import pytest

from app.common.models import ExpansionResult
from app.f4_retrieval.ontology import OntologyService


def test_real_csv_loads_cleanly_and_without_cycles() -> None:
    """The committed labour law concept CSV loads without error, cycle, or missing source."""
    csv_path = Path(__file__).resolve().parents[3] / "data" / "ontology" / "concepts_fr.csv"
    assert csv_path.is_file()

    # Verify every row has non-empty id, label_fr, source, and status
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) >= 30, f"Expected around 40 concepts, found {len(rows)}"
    for row in rows:
        assert row["id"].strip(), "Missing id"
        assert row["label_fr"].strip(), f"Missing label_fr in row {row['id']}"
        assert row["source"].strip(), f"Missing legal source in row {row['id']}"
        assert row["status"].strip() in ("draft", "draft-unverified")

    # Service loads without cycle or unknown parent errors
    service = OntologyService(Path("fake.sqlite"))
    service.load_csv(csv_path)
    assert len(service.nodes) == len(rows)


def test_validated_concept_requires_verified_source(tmp_path: Path) -> None:
    """A concept marked validated without verified source raises ValueError."""
    bad_csv = tmp_path / "bad_validated.csv"
    bad_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,,contrat de travail,,UNVERIFIED,validated\n",
        encoding="utf-8",
    )
    service = OntologyService(tmp_path / "db.sqlite")
    with pytest.raises(ValueError, match="lacks verified source"):
        service.load_csv(bad_csv)


def test_tree_validation_unknown_parent_rejected(tmp_path: Path) -> None:
    """A concept referencing an unknown parent_id raises ValueError."""
    bad_csv = tmp_path / "bad_parent.csv"
    bad_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,,root,,test,draft\n"
        "2,999,orphan,,test,draft\n",
        encoding="utf-8",
    )
    service = OntologyService(tmp_path / "db.sqlite")
    with pytest.raises(ValueError, match="Unknown parent_id 999"):
        service.load_csv(bad_csv)


def test_tree_validation_cycle_rejected(tmp_path: Path) -> None:
    """A circular parent reference raises ValueError."""
    cycle_csv = tmp_path / "cycle.csv"
    cycle_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,2,node1,,test,draft\n"
        "2,1,node2,,test,draft\n",
        encoding="utf-8",
    )
    service = OntologyService(tmp_path / "db.sqlite")
    with pytest.raises(ValueError, match="Cycle detected"):
        service.load_csv(cycle_csv)


def test_synonym_to_label_and_accent_insensitivity(tmp_path: Path) -> None:
    """Synonym in query triggers expansion to the concept's label, ignoring accents."""
    toy_csv = tmp_path / "toy.csv"
    toy_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,,contrat de travail,,test,draft\n"
        "2,1,contrat à durée déterminée,CDD,test,draft\n",
        encoding="utf-8",
    )
    service = OntologyService(tmp_path / "db.sqlite")
    service.load_csv(toy_csv)

    # Query with synonym 'cdd' expands to label 'contrat a duree determinee'
    res = service.expand("quels cas pour un cdd ?")
    assert isinstance(res, ExpansionResult)
    terms = [t.term for t in res.added_terms]
    assert "contrat à durée déterminée" in terms

    # Accent-insensitive matching: unaccented query matches accented label
    res_unacc = service.expand("rupture du contrat a duree determinee")
    terms_unacc = [t.term for t in res_unacc.added_terms]
    assert "CDD" in terms_unacc


def test_parent_expands_to_children_but_child_does_not_expand_to_siblings(
    tmp_path: Path,
) -> None:
    """Parent concept expands down to all descendants; child does not expand to siblings."""
    toy_csv = tmp_path / "toy_tree.csv"
    toy_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,,conges,,test,draft\n"
        "2,1,conge annuel,,test,draft\n"
        "3,2,conge supplementaire,,test,draft\n"
        "4,1,conge de maladie,,test,draft\n",
        encoding="utf-8",
    )
    service = OntologyService(tmp_path / "db.sqlite")
    service.load_csv(toy_csv)

    # Query matching parent 'conges' expands to descendants: conge annuel, supplementaire, maladie
    res_parent = service.expand("regles sur les conges")
    parent_terms = [t.term for t in res_parent.added_terms]
    assert "conge annuel" in parent_terms
    assert "conge supplementaire" in parent_terms
    assert "conge de maladie" in parent_terms

    # Query matching child 'conge annuel' expands ONLY to descendant 'conge supplementaire'
    # MUST NOT expand to sibling 'conge de maladie' or ancestor 'conges'
    res_child = service.expand("duree du conge annuel")
    child_terms = [t.term for t in res_child.added_terms]
    assert "conge supplementaire" in child_terms
    assert "conge de maladie" not in child_terms
    assert "conges" not in child_terms


def test_no_match_returns_empty_expansion(tmp_path: Path) -> None:
    """Query with unrelated vocabulary returns empty added_terms list."""
    service = OntologyService(tmp_path / "db.sqlite")
    res = service.expand("astronomie et astrophysique")
    assert res.added_terms == []
