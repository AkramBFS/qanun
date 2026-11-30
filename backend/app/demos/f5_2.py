"""Console demo for Feature F5.2: an answer built from the claims of a scripted FAKE model."""

import json
import tempfile
from pathlib import Path

from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.migrate import db_init
from app.common.models import Analysis, ArticleVersionView
from app.f5_reasoning.generator import AnswerGenerator

_TEXT = "Le salarié fictif reçoit trois jetons bleus."


def _fake_view() -> ArticleVersionView:
    """Build one FAKE article version."""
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
        valid_from="1990-01-01",
        valid_to=None,
        version_kind="original",
        page_start=None,
        page_end=None,
        is_abrogated_marker=False,
        norm_rank=2,
        is_interpretation=False,
        text_kind="loi",
        is_consolidated=False,
        snapshot_not_before=None,
        source_document_id=None,
    )


def main() -> int:
    """Show that text invented outside the claims disappears."""
    claim = {"sentence": "Il reçoit 3 jetons", "ref": "fake-law#1", "quote": "trois jetons bleus"}
    model = {"short_answer": "Texte inventé.", "explanation": "Encore.", "claims": [claim]}
    refusal = model | {"cannot_answer": True, "cannot_answer_reason": "Règle inventée."}
    analysis = Analysis(question_language="fr", in_scope=True, difficulty="direct")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "fake.sqlite"
        db_init(path)
        backend = FakeBackend({"answer_generation": [json.dumps(model), json.dumps(refusal)]})
        generator = AnswerGenerator(LLMGateway(backend=backend, db_path=path))
        for question in ("Combien de jetons ?", "Quelle couleur ?"):
            result = generator.generate(question, analysis, [_fake_view()])
            print(f"{question} -> {result.short_answer!r}, reason={result.cannot_answer_reason}")
    print("F5.2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
