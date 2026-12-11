"""Offline unit tests for F1.5 bilingual labour-law relevance filter."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.common.migrate import db_init
from app.f1_collect.relevance import (
    RelevanceFilter,
    evaluate_relevance,
    load_labelled_texts,
    main,
    render_evaluation_markdown,
)


def test_deterministic_high_and_low_bands_fr_and_ar() -> None:
    """Strong FR/AR labour-law texts keep; nominations and budget transfers discard."""
    filt = RelevanceFilter()
    pos_fr = filt.classify(
        "Loi n° 90-11 relative aux relations de travail et au congé annuel.",
        title="Relations de travail",
        doc_type="Loi",
    )
    assert pos_fr.relevant is True
    assert pos_fr.band == "high"
    assert pos_fr.method == "keyword_high"
    assert pos_fr.score >= 0.70

    pos_ar = filt.classify(
        "قانون يتعلق بعلاقات العمل والمدة القانونية للعمل والعطل السنوية.",
        title="علاقات العمل",
        doc_type="قانون",
    )
    assert pos_ar.relevant is True
    assert pos_ar.band == "high"

    neg_fr = filt.classify(
        "Décret présidentiel portant nomination d'un directeur et transfert de crédits.",
        title="Nomination",
        doc_type="Décret présidentiel",
    )
    assert neg_fr.relevant is False
    assert neg_fr.band == "low"
    assert neg_fr.method == "keyword_low"

    neg_ar = filt.classify(
        "مرسوم رئاسي يتضمن تعيين مدير وإنهاء مهام وتحويل اعتماد.",
        title="تعيين",
        doc_type="مرسوم رئاسي",
    )
    assert neg_ar.relevant is False
    assert neg_ar.band == "low"


def test_borderline_uses_cached_llm_gateway_in_fake_mode(tmp_path: Path) -> None:
    """Borderline score calls LLMGateway once and hits SQLite llm_cache on repeat."""
    db_file = tmp_path / "rel_cache.sqlite"
    db_init(db_file)
    backend = FakeBackend(
        scripted={
            "relevance_classify": [
                '{"relevant": false, "reason": "EPIC creation citing 90-11 in visa only."}'
            ]
        }
    )
    gw = LLMGateway(backend=backend, db_path=db_file)
    filt = RelevanceFilter(gateway=gw)

    borderline_text = "Décret portant statut particulier de la loi 90-11."
    assert 0.25 <= filt.score(borderline_text) < 0.70

    first = filt.classify(borderline_text, title="Statut EPIC", doc_type="Décret exécutif")
    assert first.band == "borderline"
    assert first.method == "llm"
    assert first.relevant is False
    assert first.llm_called is True
    assert first.cached is False

    second = filt.classify(borderline_text, title="Statut EPIC", doc_type="Décret exécutif")
    assert second.method == "llm"
    assert second.relevant is False
    assert second.cached is True
    assert len(backend.calls) == 1


def test_borderline_without_gateway_uses_deterministic_fallback() -> None:
    """Without an LLMGateway, borderline texts fall back deterministically."""
    filt = RelevanceFilter(gateway=None)
    res = filt.classify("Disposition portant référence à la loi 90-11.")
    assert res.band == "borderline"
    assert res.method == "borderline_fallback"
    assert res.llm_called is False


def test_invalid_thresholds_raise() -> None:
    """Invalid threshold ordering raises ValueError."""
    with pytest.raises(ValueError):
        RelevanceFilter(low_threshold=0.8, high_threshold=0.3)


def test_load_evaluate_render_and_cli(tmp_path: Path) -> None:
    """Load labelled CSV, compute precision/recall/F1, render Markdown, and exercise CLI."""
    csv_path = tmp_path / "eval.csv"
    csv_path.write_text(
        "id,type,titre,extrait,label\n"
        "R001,Loi,Loi relative aux relations de travail,congé annuel,pertinent\n"
        "R002,Décret,Décret portant nomination,transfert de crédits,non_pertinent\n",
        encoding="utf-8",
    )
    items = load_labelled_texts(csv_path)
    assert len(items) == 2
    metrics = evaluate_relevance(items, RelevanceFilter())
    assert metrics.tp == 1 and metrics.tn == 1
    assert metrics.precision == 1.0 and metrics.recall == 1.0 and metrics.f1 == 1.0

    md = render_evaluation_markdown(metrics, dataset_label=csv_path.as_posix())
    assert "Precision" in md and "1.0000" in md

    out_md = tmp_path / "report.md"
    assert main(["--csv", str(csv_path), "--out", str(out_md)]) == 0
    assert out_md.is_file()
    assert main(["--csv", str(tmp_path / "missing.csv")]) == 1
