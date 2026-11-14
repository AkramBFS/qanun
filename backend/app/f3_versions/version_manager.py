"""Version lookup, diffing and relation timeline manager contract (Feature F3)."""

from pathlib import Path

from app.common.models import ArticleVersionView, Language, VersionDiff, VersionLookup


# @feature F3.3  VersionManager - resolves temporal article versions, diffs and relations
# @tests   backend/tests/f3_versions/test_contracts.py
# @demo    make demo F=F3.3
class VersionManager:
    """Contract for resolving article versions across time, diffing and applying relations.

    Owner: Anas. Feature F3.3.
    Inputs: db_path pointing to the SQLite corpus database.
    Outputs: VersionManager instance.
    Example: VersionManager(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store the database path without opening connections."""
        self.db_path = db_path

    # @feature F3.3  VersionManager.as_of - resolves article version in force on a date
    # @tests   backend/tests/f3_versions/test_contracts.py
    # @demo    make demo F=F3.3
    def as_of(self, article_ref: str, on: str | None = None) -> VersionLookup:
        """Look up the version of article_ref on ISO date on (None uses today_iso).

        Owner: Anas. Feature F3.3. Guarantees: 'in_force' when is_in_force holds and not
        abrogated; 'abrogated' when abrogated_on <= on (version None, abrogated fields set);
        'not_yet_existing' before first known valid_from; 'before_snapshot' for consolidated
        snapshot with NULL valid_from and on < snapshot_not_before (returns version with
        reliable=False stating wording unknown); 'not_found' when missing.
        Example: vm.as_of("fake-law#33", on="2025-01-01")
        """
        raise NotImplementedError("VersionManager.as_of: not implemented yet (Anas, F3.3)")

    # @feature F3.3  VersionManager.list_versions - lists all versions of an article chronologically
    # @tests   backend/tests/f3_versions/test_contracts.py
    # @demo    make demo F=F3.3
    def list_versions(self, article_ref: str) -> list[ArticleVersionView]:
        """List all known versions for article_ref in chronological order.

        Owner: Anas. Feature F3.3. Guarantees ordered version views matching ref.
        Inputs: article_ref ('<ref_key>#<number>'). Outputs: list[ArticleVersionView].
        Example: vm.list_versions("fake-law#33")
        """
        raise NotImplementedError("VersionManager.list_versions: not implemented yet (Anas, F3.3)")

    # @feature F3.3  VersionManager.versions_in_force - returns reliable in-force version ids
    # @tests   backend/tests/f3_versions/test_contracts.py
    # @demo    make demo F=F3.3
    def versions_in_force(
        self, on: str, *, languages: tuple[Language, ...] | None = None
    ) -> set[int]:
        """Return the set of version ids that as_of reports as in_force with reliable=True.

        Owner: Anas. Feature F3.3. Filters by languages when provided.
        Inputs: ISO date string on, optional language tuple. Outputs: set of version ids.
        Example: vm.versions_in_force("2025-01-01", languages=("fr",))
        """
        raise NotImplementedError(
            "VersionManager.versions_in_force: not implemented yet (Anas, F3.3)"
        )

    # @feature F3.4  VersionManager.diff - computes word-level diff between two versions
    # @tests   backend/tests/f3_versions/test_contracts.py
    # @demo    make demo F=F3.4
    def diff(self, from_version_id: int, to_version_id: int) -> VersionDiff:
        """Compute word-level diff segments between two article version ids.

        Owner: Anas. Feature F3.4. Guarantees exact inserted/deleted word counts.
        Inputs: from_version_id and to_version_id. Outputs: VersionDiff.
        Example: vm.diff(1, 2)
        """
        raise NotImplementedError("VersionManager.diff: not implemented yet (Anas, F3.4)")

    # @feature F3.2  VersionManager.apply_relation - updates timeline from a relation record
    # @tests   backend/tests/f3_versions/test_contracts.py
    # @demo    make demo F=F3.2
    def apply_relation(self, relation_id: int) -> list[int]:
        """Apply an amending or abrogating text_relation to close or create versions.

        Owner: Anas. Feature F3.2. Guarantees deterministic timeline updates without overlaps.
        Inputs: relation_id primary key. Outputs: list of affected article_version ids.
        Example: vm.apply_relation(7)
        """
        raise NotImplementedError("VersionManager.apply_relation: not implemented yet (Anas, F3.2)")
