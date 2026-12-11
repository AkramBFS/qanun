# F3 Versions

## Purpose
Parses legal amendments, maintains the temporal validity timeline (`valid_from` and `valid_to`), resolves point-in-time article versions (`as_of`), and computes granular text differences across successive versions.

## Input
- Validated amending `text_relation` rows (`modifies`, `completes`, `abrogates`) with `evidence_snippet` and effective dates, canonical article references (`<ref_key>#<number>`), ISO query dates (`as_of`), and version IDs for word-level comparison.

## Output
- Parsed `AmendmentOperation` objects (`F3.1`), closed/inserted `article_version` IDs (`F3.2`), temporal `VersionLookup` records with reliability flags (`F3.3`), and word-level `VersionDiff` segments (`F3.4`).

## Key functions
- `F3.1`: `parse_amendment_text` in `amendment_parser.py` and text helpers in `amendment_text.py`.
- `F3.2`: `apply_relation_to_timeline`, `TimelineConflict` in `timeline.py`, and manifest loaders (`art73_loader.py`, `ord_97_03_loader.py`).
- `F3.3`: `VersionManager.list_versions`, `VersionManager.as_of`, `VersionManager.versions_in_force` in `version_manager.py`.
- `F3.4`: `VersionManager.diff`, `compute_word_diff` in `word_diff.py`.

## Tests
- `backend/tests/f3_versions/test_amendment_parser.py`, `test_apply_relation.py`, `test_version_manager.py`, `test_diff.py`, `test_art73_loader.py`, `test_art42_44_manifest.py`, `test_ord_97_03_loader.py`, `test_contracts.py`.

## Demo
- `python tools/run.py demo F=F3.1`, `F=F3.2`, `F=F3.3`, `F=F3.4`.

## Known limits
- See per-feature sections below (`F3.1`–`F3.4`) for parser language scope, gap/overlap lookup semantics, and snapshot rules.

## Owner
- Anas (`@AnasGT`)

## Buddy
- Souki (`@zinousouki5-code`)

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

## F3.1 Amendment parser (owner: Anas)
- **Key functions**: `parse_amendment_text` (rules) on top of `amendment_text.py` (quotes,
  numbers, laws, dates). No model is called.
- **Tests**: `backend/tests/f3_versions/test_amendment_parser.py`. **Demo**: `make demo F=F3.1`
- **Safety rule**: when the new wording is not printed in full (dotted lines, partial change,
  unclear quote), `new_content` is None and `confidence` is 0.3. Nothing is guessed.
- **Confidence table**: 1.0 law named in the sentence; 0.7 law taken from the context; 0.3 doubt.
- **Known limits**: French only. The abrogation of a whole law has no `target_number`, so it is
  not returned. Written from general drafting patterns: not yet run on the real 1991 to 1997
  amending texts, which are missing from `data/raw`.

## F3.2 Timeline application (owner: Anas)
- **Key functions**: `VersionManager.apply_relation` (transaction) and `timeline.py` (rules).
- **Input**: a `text_relation` validated by a human, whose `evidence_snippet` is the amending
  provision. **Output**: ids of the changed versions.
- **Rule for the consolidated snapshot**: it already contains the amendments signed up to
  `snapshot_not_before`. When the amended wording equals the snapshot, the snapshot receives its
  start date. When it differs, the new version is placed before the snapshot.
- **Refused with TimelineConflict, nothing changed**: wording not printed in full, no date, two
  changes on one day, unknown previous wording, abrogated article, contradiction with the snapshot.
- **Tests**: `backend/tests/f3_versions/test_apply_relation.py`. **Demo**: `make demo F=F3.2`
- **Known limits**: the original 1990 wording must be loaded first. An amending text that was
  never collected leaves a wrong interval that the code cannot see. Embeddings of new versions
  must be computed again with the F4.2 tool.
