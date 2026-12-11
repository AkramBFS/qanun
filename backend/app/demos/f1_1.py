"""Offline console demo for Feature F1.1: Source registry and JO index."""

import sys
from pathlib import Path

from app.f1_collect.jo_index import load_jo_archive, load_ref_index, lookup_amendments


def main(argv: list[str] | None = None) -> int:
    """Inspect the JORADP source archive and statutory reference index offline.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repo_root = Path(__file__).resolve().parents[3]
    archive = load_jo_archive(repo_root / "data" / "manifests" / "journal-officiel-archive.csv")
    idx_path = repo_root / "data" / "manifests" / "jo-ref-index.json"
    ref_index = load_ref_index(idx_path)
    amendments = lookup_amendments("loi-90-11", index_path=idx_path)
    mentions_90_11 = ref_index.find_mentions("90-11")
    print(f"F1.1 JORADP archive entries: {len(archive)}")
    print(f"F1.1 JO reference index coverage: {ref_index.coverage()}")
    print(f"F1.1 Mentions of loi-90-11 in JO index: {len(mentions_90_11)}")
    print(f"F1.1 Amending references found for loi-90-11: {len(amendments)}")
    print("F1.1 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
