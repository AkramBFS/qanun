#!/usr/bin/env python3
"""Validate that public code artifacts in backend/app carry required tag blocks."""

import ast
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

FEATURE_PATTERN = re.compile(r"^#\s*@feature\s+([A-Za-z0-9.]+)\b.*")
TESTS_PATTERN = re.compile(r"^#\s*@tests\s+\S+.*")
DEMO_PATTERN = re.compile(r"^#\s*@demo\s+\S+.*")


class TagViolation(NamedTuple):
    file_path: Path
    line: int
    message: str


def load_known_features(root_dir: Path) -> dict[str, str]:
    """Load known feature IDs from features.json."""
    features_path = root_dir / "tools" / "features.json"
    if not features_path.is_file():
        raise FileNotFoundError(f"Missing features map: {features_path}")
    with features_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def check_tag_block(
    lines: list[str],
    start_line: int,
    file_path: Path,
    known_features: dict[str, str],
    name: str,
) -> list[TagViolation]:
    """Check that 3 comment lines precede definition (1-indexed start_line)."""
    violations: list[TagViolation] = []
    # start_line is 1-indexed. The 3 lines immediately before are:
    # index: start_line - 2 (@demo)
    # index: start_line - 3 (@tests)
    # index: start_line - 4 (@feature)
    if start_line < 4:
        violations.append(
            TagViolation(
                file_path,
                start_line,
                f"Missing 3-line tag block before '{name}' (definition too close to top of file)",
            )
        )
        return violations

    line_feat = lines[start_line - 4].strip()
    line_tests = lines[start_line - 3].strip()
    line_demo = lines[start_line - 2].strip()

    feat_match = FEATURE_PATTERN.match(line_feat)
    if not feat_match:
        violations.append(
            TagViolation(
                file_path,
                start_line,
                f"Expected '# @feature <ID> <name> - <description>' on line {start_line - 3} for '{name}', found: {line_feat!r}",
            )
        )
    else:
        feat_id = feat_match.group(1)
        if feat_id not in known_features:
            violations.append(
                TagViolation(
                    file_path,
                    start_line - 3,
                    f"Unknown feature ID '{feat_id}' in @feature tag for '{name}'",
                )
            )

    if not TESTS_PATTERN.match(line_tests):
        violations.append(
            TagViolation(
                file_path,
                start_line,
                f"Expected '# @tests <path>' on line {start_line - 2} for '{name}', found: {line_tests!r}",
            )
        )

    if not DEMO_PATTERN.match(line_demo):
        violations.append(
            TagViolation(
                file_path,
                start_line,
                f"Expected '# @demo <command>' on line {start_line - 1} for '{name}', found: {line_demo!r}",
            )
        )

    return violations


def scan_file(file_path: Path, known_features: dict[str, str]) -> list[TagViolation]:
    """Scan one Python file for tag compliance on public classes, functions, and methods."""
    with file_path.open("r", encoding="utf-8") as f:
        source = f.read()

    lines = source.splitlines()
    try:
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError as e:
        return [TagViolation(file_path, e.lineno or 1, f"Syntax error: {e.msg}")]

    violations: list[TagViolation] = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.name.startswith("_"):
                start_line = (
                    node.decorator_list[0].lineno
                    if node.decorator_list
                    else node.lineno
                )
                violations.extend(
                    check_tag_block(
                        lines, start_line, file_path, known_features, node.name
                    )
                )
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            class_start = (
                node.decorator_list[0].lineno if node.decorator_list else node.lineno
            )
            violations.extend(
                check_tag_block(
                    lines, class_start, file_path, known_features, node.name
                )
            )
            # Check public methods
            for item in node.body:
                if isinstance(
                    item, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and not item.name.startswith("_"):
                    method_start = (
                        item.decorator_list[0].lineno
                        if item.decorator_list
                        else item.lineno
                    )
                    violations.extend(
                        check_tag_block(
                            lines,
                            method_start,
                            file_path,
                            known_features,
                            f"{node.name}.{item.name}",
                        )
                    )

    return violations


def scan_app_directory(repo_root: Path) -> list[TagViolation]:
    """Scan backend/app, skipping __init__.py, demos, and tests."""
    app_dir = repo_root / "backend" / "app"
    if not app_dir.is_dir():
        return [TagViolation(app_dir, 1, "Directory backend/app does not exist")]

    known_features = load_known_features(repo_root)
    all_violations: list[TagViolation] = []

    for path in sorted(app_dir.rglob("*.py")):
        if path.name == "__init__.py":
            continue
        # Skip demos directory
        if "demos" in path.parts:
            continue
        all_violations.extend(scan_file(path, known_features))

    return all_violations


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    violations = scan_app_directory(repo_root)
    if violations:
        for v in violations:
            try:
                rel_path = v.file_path.relative_to(repo_root)
            except ValueError:
                rel_path = v.file_path
            print(f"{rel_path}:{v.line}: {v.message}", file=sys.stderr)
        return 1
    print("Tag check passed: all public definitions carry valid tag blocks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
