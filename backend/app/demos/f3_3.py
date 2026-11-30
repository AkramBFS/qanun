"""Console demo for Feature F3.3: one FAKE article at several dates."""

import tempfile
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.repository import insert_article, insert_article_version, insert_legal_text
from app.f3_versions.version_manager import VersionManager


def _build_fake_db(path: Path) -> None:
    """Create a FAKE article with two versions, abrogated in 2010."""
    db_init(path)
    with closing(connect(path)) as conn:
        law = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
        article = insert_article(
            conn,
            legal_text_id=law,
            unit_id=None,
            number="1",
            base_number=1,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        for body, start, end, kind in (
            ("Trois jetons bleus.", "1990-01-01", "1991-12-31", "original"),
            ("Cinq jetons bleus.", "1992-01-01", None, "amendment"),
        ):
            insert_article_version(
                conn,
                article_id=article,
                content=body,
                paragraphs=[body],
                valid_from=start,
                valid_to=end,
                version_kind=kind,
            )
        conn.execute("UPDATE article SET abrogated_on = '2010-01-01' WHERE id = ?", (article,))
        conn.commit()


def main() -> int:
    """Show every main status of as_of on FAKE data."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "fake.sqlite"
        _build_fake_db(path)
        manager = VersionManager(path)
        for ref, on in (
            ("fake-law#1", "1989-12-31"),
            ("fake-law#1", "1991-12-31"),
            ("fake-law#1", "1992-01-01"),
            ("fake-law#1", "2010-01-01"),
            ("fake-law#99", "2025-01-01"),
        ):
            found = manager.as_of(ref, on)
            text = found.version.content if found.version is not None else "-"
            print(f"{ref} on {on}: {found.status} | {found.reason} | {text}")
    print("F3.3 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
