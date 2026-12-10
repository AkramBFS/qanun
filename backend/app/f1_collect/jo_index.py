"""Journal officiel (JORADP) archive catalog and legal citation index (Feature F1.1)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ARCHIVE_PATH = _REPO_ROOT / "data" / "manifests" / "journal-officiel-archive.csv"
DEFAULT_INDEX_PATH = _REPO_ROOT / "data" / "manifests" / "jo-ref-index.json"


# @feature F1.1  GazetteArchiveEntry - metadata for one issue in JORADP archive
# @tests   backend/tests/f1_collect/test_jo_index.py
# @demo    make demo F=F1.1
@dataclass(frozen=True)
class GazetteArchiveEntry:
    """Record describing one gazette issue across Arabic and French editions.

    Inputs:
        year: Publication year (1962..2026).
        issue: Official issue number.
        edition_fr: 1 if French edition exists, else 0.
        edition_ar: 1 if Arabic edition exists, else 0.
        url_fr: Direct download URL for French PDF if known.
        url_ar: Direct download URL for Arabic PDF if known.
        fully_probed: 1 if year probing is complete, else 0.

    Outputs:
        Immutable GazetteArchiveEntry instance.

    Example:
        >>> entry = GazetteArchiveEntry(1990, 17, 1, 1, "https://...", "https://...", 1)
        >>> entry.year
        1990
    """

    year: int
    issue: int
    edition_fr: int
    edition_ar: int
    url_fr: str
    url_ar: str
    fully_probed: int


# @feature F1.1  JoArchive - queryable repository of JORADP archive issues
# @tests   backend/tests/f1_collect/test_jo_index.py
# @demo    make demo F=F1.1
class JoArchive:
    """In-memory index of gazette issues loaded from archive CSV.

    Inputs:
        entries: Sequence of GazetteArchiveEntry objects.

    Outputs:
        JoArchive instance.

    Example:
        >>> archive = JoArchive([GazetteArchiveEntry(1990, 17, 1, 1, "", "", 1)])
        >>> len(archive)
        1
    """

    def __init__(self, entries: list[GazetteArchiveEntry]) -> None:
        """Initialize index maps from entry sequence."""
        self._entries = entries
        self._by_key: dict[tuple[int, int], GazetteArchiveEntry] = {
            (e.year, e.issue): e for e in entries
        }
        self._years: set[int] = {e.year for e in entries}

    def __len__(self) -> int:
        """Return total number of indexed issues."""
        return len(self._entries)

    # @feature F1.1  JoArchive.get_issue - retrieves archive entry by year and issue number
    # @tests   backend/tests/f1_collect/test_jo_index.py
    # @demo    make demo F=F1.1
    def get_issue(self, year: int, issue: int) -> GazetteArchiveEntry | None:
        """Retrieve archive metadata for a specific year and issue number."""
        return self._by_key.get((year, issue))

    # @feature F1.1  JoArchive.get_url - retrieves edition download URL
    # @tests   backend/tests/f1_collect/test_jo_index.py
    # @demo    make demo F=F1.1
    def get_url(self, year: int, issue: int, edition: str) -> str | None:
        """Return download URL for a year, issue and edition ('ar' or 'fr')."""
        if edition not in ("ar", "fr"):
            raise ValueError(f"Unsupported edition: {edition!r}")
        entry = self.get_issue(year, issue)
        if entry is None:
            return None
        url = entry.url_ar if edition == "ar" else entry.url_fr
        return url or None

    # @feature F1.1  JoArchive.available_years - lists sorted publication years in archive
    # @tests   backend/tests/f1_collect/test_jo_index.py
    # @demo    make demo F=F1.1
    def available_years(self) -> list[int]:
        """Return sorted list of years represented in the archive."""
        return sorted(self._years)


# @feature F1.1  JoRefIndex - cross-reference index mapping laws to citing gazettes
# @tests   backend/tests/f1_collect/test_jo_index.py
# @demo    make demo F=F1.1
class JoRefIndex:
    """Index mapping legal references (e.g. 90-11) to mentions across gazette issues.

    Inputs:
        raw_data: Parsed dictionary from jo-ref-index.json.

    Outputs:
        JoRefIndex instance.

    Example:
        >>> idx = JoRefIndex({"refs": {"90-11": [[2026, 56, "m"]]}})
        >>> idx.find_mentions("90-11")
        [(2026, 56, 'm')]
    """

    def __init__(self, raw_data: dict[str, Any]) -> None:
        """Store underlying index maps and coverage information."""
        self._data = raw_data
        self._refs: dict[str, list[list[Any]]] = raw_data.get("refs", {})
        self._coverage: dict[str, Any] = raw_data.get("coverage", {})

    # @feature F1.1  JoRefIndex.find_mentions - finds gazette issues citing a reference
    # @tests   backend/tests/f1_collect/test_jo_index.py
    # @demo    make demo F=F1.1
    def find_mentions(self, ref_key: str) -> list[tuple[int, int, str]]:
        """Look up all gazette issues that mention or amend a legal reference.

        Inputs:
            ref_key: Law or decree identifier, such as '90-11'.

        Outputs:
            List of (year, issue, kind) tuples.
        """
        cleaned = ref_key.strip().lower().removeprefix("loi-").removeprefix("loi ")
        raw_items = self._refs.get(cleaned, [])
        results: list[tuple[int, int, str]] = []
        for item in raw_items:
            if isinstance(item, (list, tuple)) and len(item) >= 3:
                results.append((int(item[0]), int(item[1]), str(item[2])))
        return results

    # @feature F1.1  JoRefIndex.coverage - retrieves index coverage metadata
    # @tests   backend/tests/f1_collect/test_jo_index.py
    # @demo    make demo F=F1.1
    def coverage(self) -> dict[str, Any]:
        """Return coverage statistics including indexed years and issue counts."""
        return dict(self._coverage)

    # @feature F1.1  JoRefIndex.total_references - returns count of unique references indexed
    # @tests   backend/tests/f1_collect/test_jo_index.py
    # @demo    make demo F=F1.1
    def total_references(self) -> int:
        """Return number of unique legal text references indexed."""
        return len(self._refs)


# @feature F1.1  load_jo_archive - loads JORADP archive CSV file into JoArchive
# @tests   backend/tests/f1_collect/test_jo_index.py
# @demo    make demo F=F1.1
def load_jo_archive(path: Path | None = None) -> JoArchive:
    """Load gazette archive metadata from CSV file.

    Inputs:
        path: Path to journal-officiel-archive.csv (defaults to manifests path).

    Outputs:
        Populated JoArchive instance.

    Example:
        >>> archive = load_jo_archive(Path("data/manifests/journal-officiel-archive.csv"))
    """
    csv_path = path if path is not None else DEFAULT_ARCHIVE_PATH
    if not csv_path.is_file():
        return JoArchive([])
    entries: list[GazetteArchiveEntry] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                entries.append(
                    GazetteArchiveEntry(
                        year=int(row["year"]),
                        issue=int(row["issue"]),
                        edition_fr=int(row.get("edition_fr", 0)),
                        edition_ar=int(row.get("edition_ar", 0)),
                        url_fr=row.get("url_fr", ""),
                        url_ar=row.get("url_ar", ""),
                        fully_probed=int(row.get("year_fully_probed", 0)),
                    )
                )
            except (KeyError, ValueError):
                continue
    return JoArchive(entries)


# @feature F1.1  load_ref_index - loads reference citation JSON file into JoRefIndex
# @tests   backend/tests/f1_collect/test_jo_index.py
# @demo    make demo F=F1.1
def load_ref_index(path: Path | None = None) -> JoRefIndex:
    """Load legal citation cross-reference index from JSON file.

    Inputs:
        path: Path to jo-ref-index.json (defaults to manifests path).

    Outputs:
        Populated JoRefIndex instance.

    Example:
        >>> index = load_ref_index(Path("data/manifests/jo-ref-index.json"))
    """
    json_path = path if path is not None else DEFAULT_INDEX_PATH
    if not json_path.is_file():
        return JoRefIndex({})
    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return JoRefIndex(data)


# @feature F1.1  lookup_amendments - returns citing gazette issues for a legal text
# @tests   backend/tests/f1_collect/test_jo_index.py
# @demo    make demo F=F1.1
def lookup_amendments(
    ref_key: str,
    index_path: Path | None = None,
) -> list[tuple[int, int, str]]:
    """Convenience helper to retrieve citing gazettes from the reference index.

    Inputs:
        ref_key: Law reference like '90-11'.
        index_path: Optional custom path to jo-ref-index.json.

    Outputs:
        List of (year, issue, kind) tuples.

    Example:
        >>> mentions = lookup_amendments("90-11")
    """
    index = load_ref_index(index_path)
    return index.find_mentions(ref_key)


def _build_parser() -> argparse.ArgumentParser:
    """Create CLI parser for JO index queries."""
    parser = argparse.ArgumentParser(description="Query JORADP archive and reference index.")
    parser.add_argument("--ref", help="Look up gazettes mentioning a reference (e.g. 90-11)")
    parser.add_argument("--issue", help="Inspect archive issue metadata (format: YYYY:NUMBER)")
    parser.add_argument("--coverage", action="store_true", help="Print index coverage summary")
    return parser


# @feature F1.1  main - CLI entrypoint for JORADP archive and reference index inspection
# @tests   backend/tests/f1_collect/test_jo_index.py
# @demo    make demo F=F1.1
def main(argv: list[str] | None = None) -> int:
    """Query gazette archive entries or reference citations.

    Inputs:
        argv: Optional command-line arguments.

    Outputs:
        0 on success, non-zero on error.

    Example:
        >>> main(["--ref", "90-11"])
        0
    """
    args = _build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    archive = load_jo_archive()
    ref_index = load_ref_index()

    if args.coverage:
        cov = ref_index.coverage()
        print(f"Coverage: {cov.get('firstYear')}..{cov.get('lastYear')}")
        print(f"Total issues indexed: {cov.get('issuesIndexed')}")
        print(f"Unique references indexed: {ref_index.total_references()}")
        print(f"Archive issues cataloged: {len(archive)}")
        return 0

    if args.ref:
        mentions = ref_index.find_mentions(args.ref)
        print(f"Found {len(mentions)} citing issues for reference '{args.ref}':")
        for yr, iss, kind in mentions:
            url = archive.get_url(yr, iss, "fr") or archive.get_url(yr, iss, "ar") or "n/a"
            print(f"  Year {yr}, Issue {iss} ({kind}) -> {url}")
        return 0

    if args.issue:
        try:
            yr_str, iss_str = args.issue.split(":")
            entry = archive.get_issue(int(yr_str), int(iss_str))
            if entry is None:
                print(f"Issue {args.issue} not found in archive.")
                return 1
            print(
                f"Issue {entry.year}:{entry.issue} (FR: {entry.edition_fr}, AR: {entry.edition_ar})"
            )
            if entry.url_fr:
                print(f"  FR URL: {entry.url_fr}")
            if entry.url_ar:
                print(f"  AR URL: {entry.url_ar}")
            return 0
        except ValueError:
            print("Invalid format for --issue. Use YYYY:NUMBER.")
            return 2

    print("Please specify --ref, --issue, or --coverage.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
