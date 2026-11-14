"""Contract tests for F2 relation extraction, ontology tagging and review queue stubs."""

from pathlib import Path

import pytest

from app.common.models import ReviewDecision
from app.f2_structure.ontology_tagger import OntologyTagger
from app.f2_structure.relation_extractor import RelationExtractor
from app.f2_structure.review_queue import ReviewQueue
from tests.contract_utils import assert_params


def test_relation_extractor_contract() -> None:
    """Verify RelationExtractor signatures and Anas NotImplementedError stubs."""
    assert_params(RelationExtractor.__init__, ["gateway"])
    assert_params(RelationExtractor.extract_from_preamble, ["preamble", "main_ref_key"])
    assert_params(RelationExtractor.extract_from_text, ["text", "source_ref_key", "known_ref_keys"])
    extractor = RelationExtractor()
    with pytest.raises(NotImplementedError, match="Anas"):
        extractor.extract_from_preamble("Vu fake", main_ref_key="fake-dec")
    with pytest.raises(NotImplementedError, match="Anas"):
        extractor.extract_from_text("txt", source_ref_key="fake-a", known_ref_keys=[])


def test_ontology_tagger_contract(tmp_path: Path) -> None:
    """Verify OntologyTagger signatures and Moundji NotImplementedError stubs."""
    assert_params(OntologyTagger.__init__, ["db_path", "gateway"])
    assert_params(OntologyTagger.load_concepts_csv, ["path"])
    assert_params(OntologyTagger.tag_article, ["article_id"])
    assert_params(OntologyTagger.tag_all, ["only_untagged"])
    tagger = OntologyTagger(tmp_path / "fake.sqlite")
    for call in (
        lambda: tagger.load_concepts_csv(tmp_path / "concepts.csv"),
        lambda: tagger.tag_article(1),
        lambda: tagger.tag_all(),
    ):
        with pytest.raises(NotImplementedError, match="Moundji"):
            call()


def test_review_queue_contract(tmp_path: Path) -> None:
    """Verify ReviewQueue signatures and Souki NotImplementedError stubs."""
    assert_params(ReviewQueue.__init__, ["db_path"])
    assert_params(ReviewQueue.list_items, ["kind", "status", "limit"])
    assert_params(ReviewQueue.decide, ["kind", "item_id", "decision"])
    assert_params(ReviewQueue.progress, [])
    queue = ReviewQueue(tmp_path / "fake.sqlite")
    dec = ReviewDecision(decision="accept", reviewer="tester")
    for call in (
        lambda: queue.list_items(),
        lambda: queue.decide("relation", 1, dec),
        lambda: queue.progress(),
    ):
        with pytest.raises(NotImplementedError, match="Souki"):
            call()
