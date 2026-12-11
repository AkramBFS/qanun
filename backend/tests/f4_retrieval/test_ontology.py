"""Unit tests for F4.4 ontology query expansion service and concept hierarchy."""

import csv
import json
import re
from pathlib import Path

import pytest

from app.common.models import ExpansionResult
from app.f4_retrieval.ontology import OntologyService, _normalize_text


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


def test_concepts_csv_has_no_heldout_question_ids() -> None:
    """Ontology CSV source column must never cite any held-out question ID."""
    repo_root = Path(__file__).resolve().parents[3]
    heldout_path = repo_root / "data" / "questions" / "test_set_v1.heldout.json"
    csv_path = repo_root / "data" / "ontology" / "concepts_fr.csv"
    assert heldout_path.is_file()
    assert csv_path.is_file()

    heldout_items = json.loads(heldout_path.read_text(encoding="utf-8"))
    heldout_ids: set[str] = set()
    for item in heldout_items:
        if "external_id" in item and item["external_id"]:
            heldout_ids.add(str(item["external_id"]).upper())
        if "id" in item and item["id"] is not None:
            heldout_ids.add(f"Q{int(item['id']):03d}")
    assert heldout_ids, "Expected non-empty held-out question IDs"

    with open(csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            src = row.get("source", "")
            found_ids = {m.upper() for m in re.findall(r"\bQ\d{3}\b", src, re.IGNORECASE)}
            leaked = sorted(found_ids & heldout_ids)
            assert not leaked, (
                f"Row id={row['id']} ({row['label_fr']}) cites held-out question ID(s): {leaked}"
            )


def test_expand_excludes_draft_unverified_rows_by_default(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-034/D-045: expand excludes draft-unverified concepts by default unless opt-in is set."""
    monkeypatch.delenv("ONTOLOGY_INCLUDE_UNVERIFIED", raising=False)
    toy_csv = tmp_path / "unverified_toy.csv"
    toy_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,,terme racine,alias racine,UNVERIFIED,draft-unverified\n"
        "2,1,terme enfant,,UNVERIFIED,draft-unverified\n",
        encoding="utf-8",
    )
    service = OntologyService(tmp_path / "db.sqlite")
    service.load_csv(toy_csv)

    res_default = service.expand("question sur terme racine")
    assert res_default.added_terms == []

    service.include_unverified = True
    res_opt_in = service.expand("question sur terme racine")
    terms = [t.term for t in res_opt_in.added_terms]
    assert "alias racine" in terms
    assert "terme enfant" in terms


def test_load_db_populates_concepts_and_expands(tmp_path: Path) -> None:
    """OntologyService.load_db reads concepts and synonyms stored in SQLite."""
    from app.common.migrate import db_init
    from app.f2_structure.ontology_tagger import OntologyTagger

    db_path = tmp_path / "ont.sqlite"
    db_init(db_path)
    toy_csv = tmp_path / "toy_db.csv"
    toy_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,,conges,,loi-fake#1,draft\n"
        "2,1,conge annuel,conge paye,loi-fake#2,draft\n",
        encoding="utf-8",
    )
    OntologyTagger(db_path).load_concepts_csv(toy_csv)

    service = OntologyService(db_path)
    assert service.load_db() == 2
    res = service.expand("regles sur les conges")
    assert "conge annuel" in [t.term for t in res.added_terms]


def test_ontology_include_unverified_toggle_and_tree_integrity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ONTOLOGY_INCLUDE_UNVERIFIED=0 excludes draft-unverified rows without breaking tree."""
    toy_csv = tmp_path / "policy_toy.csv"
    toy_csv.write_text(
        "id,parent_id,label_fr,synonyms,source,status\n"
        "1,,racine verifiee,alias verifie,corpus:toy#1,draft\n"
        "2,1,noeud non verifie,alias non verifie,UNVERIFIED,draft-unverified\n"
        "3,2,petit enfant verifie,,corpus:toy#2,draft\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("ONTOLOGY_INCLUDE_UNVERIFIED", "1")
    svc_incl = OntologyService(tmp_path / "db.sqlite")
    svc_incl.load_csv(toy_csv)
    terms_incl = [t.term for t in svc_incl.expand("regles sur racine verifiee").added_terms]
    assert "noeud non verifie" in terms_incl
    assert "petit enfant verifie" in terms_incl
    assert [t.term for t in svc_incl.expand("question sur noeud non verifie").added_terms]

    monkeypatch.setenv("ONTOLOGY_INCLUDE_UNVERIFIED", "0")
    svc_excl = OntologyService(tmp_path / "db.sqlite")
    svc_excl.load_csv(toy_csv)
    assert len(svc_excl.nodes) == 3

    # draft-unverified node is neither matched nor returned as a descendant
    assert svc_excl.expand("question sur noeud non verifie").added_terms == []
    assert 2 not in svc_excl.descendants(1)
    assert 3 in svc_excl.descendants(1)

    terms_excl = [t.term for t in svc_excl.expand("regles sur racine verifiee").added_terms]
    assert "alias verifie" in terms_excl
    assert "noeud non verifie" not in terms_excl
    assert "alias non verifie" not in terms_excl
    assert "petit enfant verifie" in terms_excl


def test_concepts_csv_corpus_sources_well_formed() -> None:
    """Any row with source starting with 'corpus:' must list valid <ref_key>#<art> refs."""
    repo_root = Path(__file__).resolve().parents[3]
    csv_path = repo_root / "data" / "ontology" / "concepts_fr.csv"
    ref_re = re.compile(r"^[a-z0-9-]+#[a-z0-9-]+$", re.IGNORECASE)

    with open(csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            src = row.get("source", "").strip()
            if src.startswith("corpus:"):
                refs_part = src[len("corpus:") :].strip()
                refs = [r.strip() for r in re.split(r"[,;|]+", refs_part) if r.strip()]
                assert refs, f"Row id={row['id']} has empty corpus: source"
                for ref in refs:
                    assert ref_re.match(ref), (
                        f"Row id={row['id']} has malformed corpus ref {ref!r} in {src!r}"
                    )


def test_concepts_csv_excludes_heldout_origin_terms() -> None:
    """No concept label or synonym in concepts_fr.csv may match heldout_excluded_terms.txt."""
    repo_root = Path(__file__).resolve().parents[3]
    excluded_path = repo_root / "data" / "ontology" / "heldout_excluded_terms.txt"
    csv_path = repo_root / "data" / "ontology" / "concepts_fr.csv"
    assert excluded_path.is_file()
    assert csv_path.is_file()

    excluded = {
        _normalize_text(line)
        for line in excluded_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    assert excluded, "Expected non-empty held-out excluded terms list"

    with open(csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            label = row.get("label_fr", "").strip()
            syns = [s.strip() for s in row.get("synonyms", "").split("|") if s.strip()]
            for term in [label, *syns]:
                assert _normalize_text(term) not in excluded, (
                    f"Row id={row['id']} contains excluded held-out term: {term!r}"
                )
