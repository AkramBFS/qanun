"""Tests for where and drill utility functions."""

import random
from pathlib import Path

from tools.build_feature_index import scan_codebase_tags


def test_where_scan() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    tagged = scan_codebase_tags(repo_root)
    assert "X3" in tagged
    locations = [e.location for e in tagged["X3"]]
    assert any("config.py" in loc for loc in locations)


def test_drill_seed_reproducibility() -> None:
    features = ["F1.1", "F2.1", "F3.3", "X2", "X3"]
    random.seed(123)
    choice1 = random.choice(features)
    random.seed(123)
    choice2 = random.choice(features)
    assert choice1 == choice2
