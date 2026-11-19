#!/usr/bin/env python3
"""Randomly select a feature with tagged code to explain at oral defence."""

import argparse
import json
import random
import sys
from pathlib import Path

from build_feature_index import scan_codebase_tags


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pick a random feature with tagged code for oral defence practice."
    )
    parser.add_argument(
        "--seed", type=int, help="Optional random seed for reproducible picks"
    )
    parser.add_argument(
        "--reveal",
        action="store_true",
        help="Also reveal the file locations of the chosen feature",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    features_json_path = repo_root / "tools" / "features.json"
    with features_json_path.open("r", encoding="utf-8") as f:
        features_map: dict[str, str] = json.load(f)

    tagged_map = scan_codebase_tags(repo_root)
    active_features = sorted([fid for fid in features_map if fid in tagged_map])

    if not active_features:
        print("No features with tagged code found in the codebase.", file=sys.stderr)
        return 1

    if args.seed is not None:
        random.seed(args.seed)

    chosen = random.choice(active_features)
    title = features_map[chosen]

    print(f"Feature: {chosen} - {title}")
    if args.reveal:
        for entry in tagged_map[chosen]:
            print(f"  Location: {entry.location}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
