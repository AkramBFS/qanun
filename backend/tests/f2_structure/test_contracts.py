import inspect

from app.f2_structure.review_queue import ReviewQueue


def test_review_queue_contract(tmp_path):
    assert list(inspect.signature(ReviewQueue.__init__).parameters) == [
        "self", "db_path"
    ]
    assert list(inspect.signature(ReviewQueue.list_items).parameters) == [
        "self", "kind", "status", "limit"
    ]
    assert list(inspect.signature(ReviewQueue.decide).parameters) == [
        "self", "kind", "item_id", "decision"
    ]
    assert list(inspect.signature(ReviewQueue.progress).parameters) == [
        "self"
    ]
    assert ReviewQueue(tmp_path / "queue.sqlite").db_path == tmp_path / "queue.sqlite"
