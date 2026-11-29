# F3 Versions

## Purpose
Parses legal amendments, maintains the temporal validity timeline (`valid_from` and `valid_to`), resolves point-in-time article versions (`as_of`), and computes granular text differences across successive versions.

## Input
TODO

## Output
TODO

## Key functions
TODO

## Tests
TODO

## Demo
TODO

## Known limits
TODO

## Owner
TODO

## Buddy
TODO

## F3.3 VersionManager lookups (owner: Anas)
- **Key functions**: `list_versions`, `as_of`, `versions_in_force`. The in-force rule itself
  lives in `app.common.temporal.version_reliably_in_force` and is never copied here.
- **Tests**: `backend/tests/f3_versions/test_version_manager.py`
- **Demo**: `python tools/run.py demo F=F3.3`
- **Known limits**: a gap between versions gives `not_found` with `reliable=False`, because the
  contract has no status for it. When versions overlap (bad data), `as_of` returns the latest
  with `reliable=False`, while `versions_in_force` still contains each of them.

## F3.4 Word diff (owner: Anas)
- **Key functions**: `VersionManager.diff` loads both versions, `compute_word_diff` compares.
- **Tests**: `backend/tests/f3_versions/test_diff.py`. **Demo**: `python tools/run.py demo F=F3.4`
- **Known limits**: spacing, line breaks and apostrophe style are not changes. Punctuation
  changes are shown but count no word. `difflib` gives a readable diff, not always the shortest.
