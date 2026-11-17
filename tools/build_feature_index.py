#!/usr/bin/env python3
"""Generate or verify docs/FEATURE_INDEX.md from @feature tags across the codebase."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

FEATURE_PATTERN = re.compile(r"^(?:#|//)\s*@feature\s+([A-Za-z0-9.]+)\b.*")
TESTS_PATTERN = re.compile(r"^(?:#|//)\s*@tests\s+(\S+.*)")
DEMO_PATTERN = re.compile(r"^(?:#|//)\s*@demo\s+(\S+.*)")


class TagEntry(NamedTuple):
    feature_id: str
    location: str
    tests: str
    demo: str


def scan_file_tags(file_path: Path, repo_root: Path) -> list[TagEntry]:
    """Extract @feature blocks from a single source file."""
    try:
        content = file_path.read_text(encoding="utf-8")
    except OSError:
        return []

    lines = content.splitlines()
    entries: list[TagEntry] = []
    rel_path = file_path.relative_to(repo_root).as_posix()

    for idx, line in enumerate(lines):
        line_clean = line.strip()
        match = FEATURE_PATTERN.match(line_clean)
        if match:
            feat_id = match.group(1)
            tests_ref = "-"
            demo_ref = "-"
            # Check following lines within 4 lines for @tests and @demo
            for next_idx in range(idx + 1, min(len(lines), idx + 5)):
                next_clean = lines[next_idx].strip()
                t_match = TESTS_PATTERN.match(next_clean)
                if t_match and tests_ref == "-":
                    tests_ref = t_match.group(1).strip()
                d_match = DEMO_PATTERN.match(next_clean)
                if d_match and demo_ref == "-":
                    demo_ref = d_match.group(1).strip()

            entries.append(
                TagEntry(
                    feature_id=feat_id,
                    location=f"{rel_path}:{idx + 1}",
                    tests=tests_ref,
                    demo=demo_ref,
                )
            )

    return entries


def scan_codebase_tags(repo_root: Path) -> dict[str, list[TagEntry]]:
    """Scan backend/app and frontend/src for feature tags."""
    tag_map: dict[str, list[TagEntry]] = {}
    search_dirs = [repo_root / "backend" / "app", repo_root / "frontend" / "src"]

    for s_dir in search_dirs:
        if not s_dir.is_dir():
            continue
        # Sort by POSIX string so ordering is case-sensitive on every OS
        # (WindowsPath comparison is case-insensitive, PosixPath is not).
        for path in sorted(s_dir.rglob("*"), key=lambda p: p.as_posix()):
            if path.is_file() and path.suffix in {".py", ".js", ".jsx", ".ts", ".tsx"}:
                if path.name == "__init__.py" or "demos" in path.parts:
                    continue
                entries = scan_file_tags(path, repo_root)
                for entry in entries:
                    tag_map.setdefault(entry.feature_id, []).append(entry)

    return tag_map


def build_markdown_table(repo_root: Path) -> str:
    """Construct markdown table listing all features and current code locations."""
    features_json_path = repo_root / "tools" / "features.json"
    with features_json_path.open("r", encoding="utf-8") as f:
        features_map: dict[str, str] = json.load(f)

    tagged_map = scan_codebase_tags(repo_root)

    lines: list[str] = [
        "# Feature Index",
        "",
        "Machine-generated mapping from feature IDs to code locations, tests, and demos.",
        "Regenerate using `python tools/run.py index` (do not edit manually).",
        "",
        "| Feature | Title | Location | Tests | Demo |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]

    for feat_id, title in features_map.items():
        if feat_id in tagged_map:
            entries = tagged_map[feat_id]
            locations = "<br>".join(e.location for e in entries)
            tests = (
                "<br>".join(dict.fromkeys(e.tests for e in entries if e.tests != "-"))
                or "-"
            )
            demos = (
                "<br>".join(dict.fromkeys(e.demo for e in entries if e.demo != "-"))
                or "-"
            )
            lines.append(f"| {feat_id} | {title} | {locations} | {tests} | {demos} |")
        else:
            lines.append(f"| {feat_id} | {title} | - | - | - |")

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate or verify docs/FEATURE_INDEX.md"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check if docs/FEATURE_INDEX.md is up to date without modifying it",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    index_file = repo_root / "docs" / "FEATURE_INDEX.md"
    generated_content = build_markdown_table(repo_root)

    if args.check:
        if not index_file.is_file():
            print(f"Error: {index_file} does not exist.", file=sys.stderr)
            return 1
        current_content = index_file.read_text(encoding="utf-8")
        if current_content != generated_content:
            print(
                "docs/FEATURE_INDEX.md is outdated. Run 'python tools/build_feature_index.py' to update.",
                file=sys.stderr,
            )
            return 1
        print("docs/FEATURE_INDEX.md is up to date.")
        return 0

    index_file.parent.mkdir(parents=True, exist_ok=True)
    with index_file.open("w", encoding="utf-8", newline="\n") as f:
        f.write(generated_content)
    print(f"Successfully generated {index_file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
