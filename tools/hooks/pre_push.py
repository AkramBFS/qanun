#!/usr/bin/env python3
"""Pre-push hook to prevent accidental direct pushes to main or dev."""

import os
import sys

PROTECTED_BRANCHES = {"refs/heads/main", "refs/heads/dev"}


def check_push_lines(lines: list[str]) -> bool:
    """Validate push lines from git. Returns True if push is allowed, False if rejected."""
    allow_override = os.environ.get("ALLOW_PROTECTED_PUSH") == "1"

    for line in lines:
        parts = line.strip().split()
        if len(parts) >= 3:
            remote_ref = parts[2]
            if remote_ref in PROTECTED_BRANCHES and not allow_override:
                print(
                    f"\n[ERROR] Direct push to protected branch '{remote_ref}' is forbidden by AGENTS.md.\n"
                    "All changes must go through pull requests targeting 'dev'.\n"
                    "To override during repository bootstrap: ALLOW_PROTECTED_PUSH=1 git push ...\n",
                    file=sys.stderr,
                )
                return False
    return True


def main() -> int:
    lines = sys.stdin.readlines()
    if not check_push_lines(lines):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
