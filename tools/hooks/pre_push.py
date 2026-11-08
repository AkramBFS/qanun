#!/usr/bin/env python3
"""Pre-push hook to prevent accidental direct pushes to main or dev."""

import os
import sys

PROTECTED_BRANCHES = {"refs/heads/main", "refs/heads/dev"}


def _refuse_push(remote_ref: str) -> None:
    """Print clear error message for forbidden push to a protected branch."""
    print(
        f"\n[ERROR] Direct push to protected branch '{remote_ref}' is forbidden by AGENTS.md.\n"
        "All changes must go through pull requests targeting 'dev'.\n"
        "To override during repository bootstrap: ALLOW_PROTECTED_PUSH=1 git push ...\n",
        file=sys.stderr,
    )


def check_push(lines: list[str] | None = None) -> bool:
    """Validate push via PRE_COMMIT_REMOTE_BRANCH first, falling back to stdin lines.

    Returns True if push is allowed, False if rejected.
    """
    allow_override = os.environ.get("ALLOW_PROTECTED_PUSH") == "1"
    if allow_override:
        return True

    remote_branch = os.environ.get("PRE_COMMIT_REMOTE_BRANCH", "").strip()
    if remote_branch:
        if remote_branch in PROTECTED_BRANCHES:
            _refuse_push(remote_branch)
            return False
        return True

    for line in lines or []:
        parts = line.strip().split()
        if len(parts) >= 3:
            remote_ref = parts[2]
            if remote_ref in PROTECTED_BRANCHES:
                _refuse_push(remote_ref)
                return False
    return True


def check_push_lines(lines: list[str]) -> bool:
    """Validate push lines from git or pre-commit."""
    return check_push(lines)


def main() -> int:
    remote_branch = os.environ.get("PRE_COMMIT_REMOTE_BRANCH", "").strip()
    lines = [] if remote_branch or sys.stdin.isatty() else sys.stdin.readlines()
    if not check_push(lines):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
