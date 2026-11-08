#!/usr/bin/env python3
"""Lookup code locations for feature IDs or prefixes."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from build_feature_index import scan_codebase_tags


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Find code locations for a feature ID or prefix."
    )
    parser.add_argument(
        "feature", help="Feature ID (e.g., X3, F3.3) or prefix (e.g., F3, X)"
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open matched locations in VS Code using 'code -g <file:line>'",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    features_json_path = repo_root / "tools" / "features.json"
    with features_json_path.open("r", encoding="utf-8") as f:
        features_map: dict[str, str] = json.load(f)

    target_prefix = args.feature.strip()
    # Match exact ID or prefix
    matched_ids = [
        fid
        for fid in features_map
        if fid == target_prefix
        or fid.startswith(target_prefix + ".")
        or (not target_prefix.endswith(".") and fid.startswith(target_prefix))
    ]

    if not matched_ids:
        print(f"No features found matching '{target_prefix}'.", file=sys.stderr)
        return 1

    tagged_map = scan_codebase_tags(repo_root)
    found_any_code = False

    for fid in matched_ids:
        title = features_map[fid]
        if fid in tagged_map:
            found_any_code = True
            for entry in tagged_map[fid]:
                print(f"{entry.location}  [{fid}] {title}")
                if args.open:
                    code_bin = shutil.which("code")
                    if code_bin:
                        subprocess.run([code_bin, "-g", entry.location], check=False)
                    else:
                        print(
                            "Warning: 'code' binary not found on PATH; cannot open editor.",
                            file=sys.stderr,
                        )
        else:
            print(f"-  [{fid}] {title} (no code tagged yet)")

    return 0 if (found_any_code or matched_ids) else 1


if __name__ == "__main__":
    sys.exit(main())
