"""Console demo for Feature F5.3: citation verifier on FAKE data."""

import tempfile
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import ArticleVersionView, Claim, GeneratedAnswer
from app.common.repository import insert_article, insert_article_version, insert_legal_text
from app.f5_reasoning.verifier import NEWER_VERSION_NOTICES, CitationVerifier

_TEXT = "Le salarié fictif reçoit trois jetons bleus."


def _fake_view() -> ArticleVersionView:
    """Build one FAKE article version whose wording is unknown before 2001-01-01."""
    return ArticleVersionView(
        version_id=1,
        article_id=1,
        ref="fake-law#1",
        ref_key="fake-law",
        number="1",
        language="fr",
        content=_TEXT,
        paragraphs=[_TEXT],
        heading_path=[],
        valid_from=None,
        valid_to=None,
        version_kind="consolidated_snapshot",
        page_start=None,
        page_end=None,
        is_abrogated_marker=False,
        norm_rank=2,
        is_interpretation=False,
        text_kind="loi",
        is_consolidated=True,
        snapshot_not_before="2001-01-01",
        source_document_id=None,
    )


def _build_fake_db(path: Path) -> None:
    """Store the FAKE article; a second version starts on 2030-01-01."""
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
        for start in (None, "2030-01-01"):
            insert_article_version(
                conn, article_id=article, content=_TEXT, paragraphs=[_TEXT], valid_from=start
            )
        conn.commit()


def main() -> int:
    """Show one accepted answer and one rejection for each of the six checks."""
    good, quote, on = "Il reçoit 3 jetons.", "reçoit trois jetons", "2025-01-01"
    notice = NEWER_VERSION_NOTICES["fr"]
    cases = [
        ("Correct answer", "fake-law#1", quote, on, good, notice),
        ("1 Invented article", "fake-law#99", quote, on, good, ""),
        ("2 Date before snapshot", "fake-law#1", quote, "2000-01-01", good, notice),
        ("3 One word changed", "fake-law#1", "reçoit quatre jetons", on, good, notice),
        ("4 Invented number", "fake-law#1", quote, on, "Il reçoit 9 jetons.", notice),
        ("5 Sentence without claim", "fake-law#1", quote, on, good, f"Autre. {notice}"),
        ("6 Newer version hidden", "fake-law#1", quote, on, good, ""),
    ]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "fake.sqlite"
        _build_fake_db(path)
        verifier = CitationVerifier(path)
        for title, ref, quoted, as_of, sentence, explanation in cases:
            claim = Claim(sentence=sentence, ref=ref, quote=quoted)
            generated = GeneratedAnswer(
                short_answer=sentence, explanation=explanation, claims=[claim]
            )
            report = verifier.verify(generated, context=[_fake_view()], as_of=as_of)
            print(f"{title}: {'PASSED' if report.passed else 'REJECTED'} {report.failures}")
    print("F5.3 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
