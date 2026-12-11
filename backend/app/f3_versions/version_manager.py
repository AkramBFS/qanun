"""Version lookup, diffing and relation timeline manager contract (Feature F3)."""

import sqlite3
from contextlib import closing
from pathlib import Path

from app.common.db import begin_immediate, connect
from app.common.models import (
    ArticleVersionView,
    Language,
    VersionDiff,
    VersionLookup,
    VersionStatus,
)
from app.common.repository import (
    fetch_abrogating_ref_key,
    fetch_article_versions,
    fetch_version_views,
    list_version_ids,
    rebuild_fts,
    resolve_article_ref,
)
from app.common.temporal import parse_iso_date, today_iso, version_reliably_in_force
from app.f3_versions.timeline import apply_relation_to_timeline
from app.f3_versions.word_diff import compute_word_diff


def _in_force_result(view: ArticleVersionView, on: str) -> tuple[bool, str]:
    """Apply the shared in-force rule to one version.

    Inputs: version view and ISO date. Outputs: (reliably in force, reason).
    Example: _in_force_result(view, "2025-01-01") -> (True, "in force")
    """
    return version_reliably_in_force(
        valid_from=view.valid_from,
        valid_to=view.valid_to,
        version_kind=view.version_kind,
        snapshot_not_before=view.snapshot_not_before,
        abrogated_on=view.abrogated_on,
        on=on,
    )


def _precedes_first_version(versions: list[ArticleVersionView], on: str) -> bool:
    """Tell whether on is before the article existed.

    An undated version hides the true start, so the first date proves it only when every
    version is dated or when the first dated version is the original text.
    Inputs: ordered versions and ISO date. Outputs: True when the article did not exist yet.
    Example: _precedes_first_version([view_from_1990], "1989-12-31") -> True
    """
    dated = [view for view in versions if view.valid_from is not None]
    if not dated or on >= dated[0].valid_from:
        return False
    return len(dated) == len(versions) or dated[0].version_kind == "original"


def _choose_status(
    versions: list[ArticleVersionView], on: str
) -> tuple[VersionStatus, bool, str, ArticleVersionView | None]:
    """Choose the lookup status of an article from its non-empty ordered versions.

    Inputs: ordered versions and ISO date. Outputs: (status, reliable, reason, version).
    Example: _choose_status([view], "2025-01-01") -> ("in_force", True, "in force", view)
    """
    results = [(view, *_in_force_result(view, on)) for view in versions]
    if results[0][2].startswith("abrogated on"):
        # abrogated_on belongs to the article, so every version gives the same answer.
        return "abrogated", True, results[0][2], None
    in_force = [(view, reason) for view, passed, reason in results if passed]
    if len(in_force) > 1:
        # E08 same-day JO tiebreak: prefer the version not superseded on the exact query day.
        non_superseded = [
            pair for pair in in_force if not (pair[0].valid_from == on and pair[0].valid_to == on)
        ]
        if len(non_superseded) == 1:
            return "in_force", True, non_superseded[0][1], non_superseded[0][0]
        reason = f"in force, but {len(in_force)} versions overlap; the latest is returned"
        return "in_force", False, reason, in_force[-1][0]
    if in_force:
        view, reason = in_force[0]
        return "in_force", True, reason, view
    if _precedes_first_version(versions, on):
        first = next(view.valid_from for view in versions if view.valid_from is not None)
        return (
            "not_yet_existing",
            True,
            f"{results[-1][2]}: first known version starts on {first}",
            None,
        )
    for view, _, reason in results:
        if reason.startswith("before snapshot"):
            return "before_snapshot", False, reason, view
    # Gap between dated versions or query after last valid_to without abrogation:
    # VersionStatus intentionally omits a separate 'expired' code, so return not_found + unreliable.
    return "not_found", False, f"{results[-1][2]}: no known version", None


# @feature F3.3  VersionManager - resolves temporal article versions, diffs and relations
# @tests   backend/tests/f3_versions/test_version_manager.py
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

    def _connect(self) -> sqlite3.Connection:
        """Open the corpus database, refusing to create an empty one by mistake.

        Outputs: open SQLite connection, to be closed by the caller.
        Example: with closing(vm._connect()) as conn: ...
        """
        if not Path(self.db_path).is_file():
            raise FileNotFoundError(f"database not found: {self.db_path}")
        return connect(self.db_path)

    def _abrogated_by(self, article_id: int) -> str | None:
        """Return the ref_key of the text that abrogated the article, when known.

        Inputs: article primary key. Outputs: ref_key or None.
        Example: vm._abrogated_by(5) -> "fake-law-2"
        """
        with closing(self._connect()) as conn:
            return fetch_abrogating_ref_key(conn, article_id)

    def _lookup_without_versions(self, article_ref: str, on: str) -> VersionLookup:
        """Build the not_found lookup of an unknown article or an article without text.

        Inputs: article reference and ISO date. Outputs: VersionLookup.
        Example: vm._lookup_without_versions("fake-law#99", "2025-01-01")
        """
        with closing(self._connect()) as conn:
            exists = resolve_article_ref(conn, article_ref) is not None
        return VersionLookup(
            status="not_found",
            article_ref=article_ref,
            as_of_date=on,
            reliable=not exists,
            reason="no known version of this article" if exists else "unknown article",
        )

    # @feature F3.3  VersionManager.as_of - resolves article version in force on a date
    # @tests   backend/tests/f3_versions/test_version_manager.py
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
        on_date = today_iso() if on is None else on
        parse_iso_date(on_date)
        versions = self.list_versions(article_ref)
        if not versions:
            return self._lookup_without_versions(article_ref, on_date)
        status, reliable, reason, version = _choose_status(versions, on_date)
        abrogated = status == "abrogated"
        later = [
            view.version_id
            for view in versions
            if not abrogated and view.valid_from is not None and view.valid_from > on_date
        ]
        return VersionLookup(
            status=status,
            article_ref=article_ref,
            as_of_date=on_date,
            reliable=reliable,
            reason=reason,
            version=version,
            superseded_by_version_id=later[0] if version is not None and later else None,
            abrogated_on=versions[0].abrogated_on if abrogated else None,
            abrogated_by=self._abrogated_by(versions[0].article_id) if abrogated else None,
            later_version_ids=later,
        )

    # @feature F3.3  VersionManager.list_versions - lists all versions of an article chronologically
    # @tests   backend/tests/f3_versions/test_version_manager.py
    # @demo    make demo F=F3.3
    def list_versions(self, article_ref: str) -> list[ArticleVersionView]:
        """List all known versions for article_ref in chronological order.

        Owner: Anas. Feature F3.3. Guarantees ordered version views matching ref.
        Inputs: article_ref ('<ref_key>#<number>'). Outputs: list[ArticleVersionView].
        Example: vm.list_versions("fake-law#33")
        """
        with closing(self._connect()) as conn:
            article_id = resolve_article_ref(conn, article_ref)
            if article_id is None:
                return []
            ids = [int(row["id"]) for row in fetch_article_versions(conn, article_id)]
            return fetch_version_views(conn, ids)

    # @feature F3.3  VersionManager.versions_in_force - returns reliable in-force version ids
    # @tests   backend/tests/f3_versions/test_version_manager.py
    # @demo    make demo F=F3.3
    def versions_in_force(
        self, on: str, *, languages: tuple[Language, ...] | None = None
    ) -> set[int]:
        """Return the set of version ids that as_of reports as in_force with reliable=True.

        Owner: Anas. Feature F3.3. Filters by languages when provided.
        Inputs: ISO date string on, optional language tuple. Outputs: set of version ids.
        Example: vm.versions_in_force("2025-01-01", languages=("fr",))
        """
        parse_iso_date(on)
        with closing(self._connect()) as conn:
            views = fetch_version_views(conn, list_version_ids(conn, languages=languages))
        return {view.version_id for view in views if _in_force_result(view, on)[0]}

    # @feature F3.4  VersionManager.diff - computes word-level diff between two versions
    # @tests   backend/tests/f3_versions/test_diff.py
    # @demo    make demo F=F3.4
    def diff(self, from_version_id: int, to_version_id: int) -> VersionDiff:
        """Compute word-level diff segments between two article version ids.

        Owner: Anas. Feature F3.4. Guarantees exact inserted/deleted word counts.
        Inputs: from_version_id and to_version_id. Outputs: VersionDiff. Raises ValueError
        for an unknown id or for versions of two different articles.
        Example: vm.diff(1, 2)
        """
        with closing(self._connect()) as conn:
            views = fetch_version_views(conn, [from_version_id, to_version_id])
        found = {view.version_id: view for view in views}
        for version_id in (from_version_id, to_version_id):
            if version_id not in found:
                raise ValueError(f"unknown version id: {version_id}")
        old, new = found[from_version_id], found[to_version_id]
        if old.article_id != new.article_id:
            raise ValueError("diff needs two versions of the same article")
        segments, inserted, deleted = compute_word_diff(old.content, new.content)
        return VersionDiff(
            from_version_id=from_version_id,
            to_version_id=to_version_id,
            segments=segments,
            inserted_words=inserted,
            deleted_words=deleted,
        )

    # @feature F3.2  VersionManager.apply_relation - updates timeline from a relation record
    # @tests   backend/tests/f3_versions/test_apply_relation.py
    # @demo    make demo F=F3.2
    def apply_relation(self, relation_id: int) -> list[int]:
        """Apply an amending or abrogating text_relation to close or create versions.

        Owner: Anas. Feature F3.2. Guarantees deterministic timeline updates without overlaps.
        The relation must be validated; its evidence_snippet holds the amending provision.
        All or nothing: on any doubt TimelineConflict is raised and nothing changes. Applying
        twice changes nothing and returns []. The search index is rebuilt; embeddings are not.
        Inputs: relation_id primary key. Outputs: list of affected article_version ids.
        Example: vm.apply_relation(7)
        """
        with closing(self._connect()) as conn:
            begin_immediate(conn)
            try:
                touched = apply_relation_to_timeline(conn, relation_id)
                if touched:
                    rebuild_fts(conn)
                conn.commit()
            except Exception:
                conn.rollback()
                raise
        return touched
