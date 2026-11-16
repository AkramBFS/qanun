#!/usr/bin/env python3
"""Pre-commit hook to forbid committing secrets, sqlite databases, env files, or data PDFs."""

import re
import sys
from pathlib import Path

# Constructed to avoid matching the regex pattern definition itself
GEMINI_KEY_PATTERN = re.compile(r"AIza" + r"[A-Za-z0-9_-]{35}")
GROQ_KEY_PATTERN = re.compile(r"gsk" + r"_[A-Za-z0-9]{20,}")
FORBIDDEN_EXTENSIONS = {".sqlite", ".sqlite3", ".db"}


def check_file(file_path_str: str) -> list[str]:
    """Check a single file path for forbidden patterns."""
    errors: list[str] = []
    path = Path(file_path_str)

    # 1. Reject .env (allow .env.example or other .env.* templates)
    if path.name == ".env":
        errors.append(
            f"Forbidden file '{file_path_str}': .env must never be committed."
        )

    # 2. Reject database files
    if path.suffix.lower() in FORBIDDEN_EXTENSIONS:
        errors.append(
            f"Forbidden file '{file_path_str}': SQLite databases must never be committed."
        )

    # 3. Reject PDF files under data/
    posix_path = path.as_posix().lower()
    if posix_path.startswith("data/") and path.suffix.lower() == ".pdf":
        errors.append(
            f"Forbidden file '{file_path_str}': Raw PDFs under data/ must never be committed."
        )

    # 4. Check file content for API keys (skip binary or non-existent files)
    if path.is_file():
        # Skip checking the hook script itself and test fixtures dedicated to this check
        if path.name in {"forbid_secrets.py", "test_hooks.py"}:
            return errors
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            if GEMINI_KEY_PATTERN.search(content):
                errors.append(
                    f"Secret detected in '{file_path_str}': contains Google API key pattern (AIza...)."
                )
            if GROQ_KEY_PATTERN.search(content):
                errors.append(
                    f"Secret detected in '{file_path_str}': contains Groq API key pattern (gsk_...)."
                )
        except OSError:
            pass

    return errors


def main() -> int:
    files = sys.argv[1:]
    all_errors: list[str] = []

    for f in files:
        all_errors.extend(check_file(f))

    if all_errors:
        for err in all_errors:
            print(f"[SECURITY] {err}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
