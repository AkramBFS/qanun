"""Unit tests for Stage 3 rule card loader and deterministic duration computations (F5.4)."""

import json
import sqlite3
from pathlib import Path

import pytest

from app.common.migrate import db_init
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
)
from app.f5_reasoning.rule_engine import RuleEngine, load_rule_cards
from app.f5_reasoning.rule_loader import (
    apply_rule_computations,
    enrich_facts_with_dates,
    load_rule_cards_manifest,
)


def _seed_db(db_path: Path) -> None:
    """Create a minimal SQLite DB with loi-90-11#41 and ordonnance-97-03#2."""
    db_init(db_path)
    conn = sqlite3.connect(db_path)
    try:
        t1 = insert_legal_text(conn, ref_key="loi-90-11", kind="loi", norm_rank=2)
        a1 = insert_article(
            conn,
            legal_text_id=t1,
            unit_id=None,
            number="41",
            base_number=41,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=a1,
            content=(
                "Le congé rémunéré est calculé à raison de deux jours et demi par mois de "
                "travail sans que la durée globale ne puisse excéder trente jours calendaires "
                "par année de travail."
            ),
            paragraphs=[
                "Le congé rémunéré est calculé à raison de deux jours et demi par mois de "
                "travail sans que la durée globale ne puisse excéder trente jours calendaires "
                "par année de travail."
            ],
            valid_from="1990-04-25",
            valid_to=None,
        )
        t2 = insert_legal_text(conn, ref_key="ordonnance-97-03", kind="ordonnance", norm_rank=2)
        a2 = insert_article(
            conn,
            legal_text_id=t2,
            unit_id=None,
            number="2",
            base_number=2,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        insert_article_version(
            conn,
            article_id=a2,
            content=(
                "La durée légale hebdomadaire du travail est fixée à quarante (40) heures "
                "dans les conditions normales de travail."
            ),
            paragraphs=[
                "La durée légale hebdomadaire du travail est fixée à quarante (40) heures "
                "dans les conditions normales de travail."
            ],
            valid_from="1997-03-12",
            valid_to=None,
        )
        a3 = insert_article(
            conn,
            legal_text_id=t1,
            unit_id=None,
            number="32",
            base_number=32,
            sub_number=None,
            suffix=None,
            order_idx=2,
        )
        insert_article_version(
            conn,
            article_id=a3,
            content=(
                "Les heures supplémentaires effectuées donnent lieu au paiement d’une "
                "majoration qui ne peut en aucun cas être inférieure à 50% du salaire "
                "horaire normal."
            ),
            paragraphs=[
                "Les heures supplémentaires effectuées donnent lieu au paiement d’une "
                "majoration qui ne peut en aucun cas être inférieure à 50% du salaire "
                "horaire normal."
            ],
            valid_from="1990-04-25",
            valid_to=None,
        )
        conn.commit()
    finally:
        conn.close()


def test_load_proposed_rule_cards_unvalidated_by_default(tmp_path: Path) -> None:
    """Loading proposed manifest keeps all cards validated=False unless explicitly approved."""
    db_path = tmp_path / "rules.sqlite"
    _seed_db(db_path)
    manifest = (
        Path(__file__).resolve().parents[3] / "data" / "manifests" / "rule_cards_proposed.json"
    )
    assert manifest.is_file()

    cards = load_rule_cards_manifest(db_path, manifest)
    assert len(cards) == 3
    assert all(not c.validated for c in cards)
    assert (
        load_rule_cards(db_path, [c.article_version_id for c in cards], validated_only=True) == []
    )

    # Approval requires reviewer name
    with pytest.raises(ValueError, match="validated_by is required"):
        load_rule_cards_manifest(
            db_path, manifest, approve_names=["annual_leave_monthly_accrual"], validated_by=None
        )

    approved = load_rule_cards_manifest(
        db_path,
        manifest,
        approve_names=["annual_leave_monthly_accrual"],
        validated_by="Akram",
    )
    by_name = {c.name: c for c in approved}
    assert by_name["annual_leave_monthly_accrual"].validated is True
    assert by_name["legal_weekly_hours_normal"].validated is False
    assert by_name["overtime_min_surcharge"].validated is False

    # Re-syncing with preserve_existing_validation keeps prior human approval intact
    load_rule_cards_manifest(db_path, manifest, preserve_existing_validation=True)
    preserved = load_rule_cards(
        db_path, [c.article_version_id for c in approved], validated_only=True
    )
    assert [c.name for c in preserved] == ["annual_leave_monthly_accrual"]


def test_date_enrichment_and_leave_computation_with_cap(tmp_path: Path) -> None:
    """Dates derive months_worked via calculator.elapsed and compute leave days with 30-day cap."""
    db_path = tmp_path / "calc.sqlite"
    _seed_db(db_path)
    manifest = (
        Path(__file__).resolve().parents[3] / "data" / "manifests" / "rule_cards_proposed.json"
    )
    approved = load_rule_cards_manifest(
        db_path,
        manifest,
        approve_names=["annual_leave_monthly_accrual"],
        validated_by="Akram",
    )
    engine = RuleEngine()

    # 6 completed months -> 6 * 2.5 = 15 days
    enriched_6, pre_6 = enrich_facts_with_dates(
        {"start_date": "2025-01-01", "end_date": "2025-07-01"}
    )
    assert enriched_6["months_worked"] == 6
    trace_6 = apply_rule_computations(engine.forward_chain(enriched_6, approved), pre_steps=pre_6)
    assert trace_6.facts_after["entitled_leave_days"] == 15
    assert any(
        s.kind == "result" and "15 jours calendaires" in (s.output or "") for s in trace_6.steps
    )

    # 18 completed months -> 18 * 2.5 = 45, capped at 30 days from rule card note
    enriched_18, pre_18 = enrich_facts_with_dates(
        {"start_date": "2024-01-01", "end_date": "2025-07-01"}
    )
    assert enriched_18["months_worked"] == 18
    trace_18 = apply_rule_computations(
        engine.forward_chain(enriched_18, approved), pre_steps=pre_18
    )
    assert trace_18.facts_after["entitled_leave_days"] == 30
    assert json.loads(manifest.read_text(encoding="utf-8"))["status"] == "proposed"


def test_overtime_surcharge_calculation_uses_calculator_tool(tmp_path: Path) -> None:
    """Second corpus-verified family: loi-90-11#32 overtime surcharge via calculator_tool."""
    db_path = tmp_path / "overtime.sqlite"
    _seed_db(db_path)
    manifest = (
        Path(__file__).resolve().parents[3] / "data" / "manifests" / "rule_cards_proposed.json"
    )
    approved = load_rule_cards_manifest(
        db_path,
        manifest,
        approve_names=["overtime_min_surcharge"],
        validated_by="Akram",
    )
    trace = apply_rule_computations(
        RuleEngine().forward_chain({"overtime_hours": 4, "hourly_wage": 600}, approved)
    )
    # 600 * 0.5 = 300/h surcharge; 300 * 4 = 1200 total surcharge
    assert trace.facts_after["min_overtime_hourly_surcharge"] == 300
    assert trace.facts_after["min_overtime_total_surcharge"] == 1200
    assert any(
        s.kind == "computation" and "600.0 * 0.5 = 300.0" in (s.detail or "") for s in trace.steps
    )


def test_enrich_facts_extracts_natural_language_months_and_conditions() -> None:
    """Natural-language French/English/Arabic questions yield canonical facts without variables."""
    f1, _ = enrich_facts_with_dates(
        {}, question="J’ai travaillé un mois complet, combien de jours de congé payé ai-je gagnés ?"
    )
    assert f1["months_worked"] == 1

    f2, _ = enrich_facts_with_dates(
        {},
        question=(
            "Quelle est la durée légale hebdomadaire du travail dans les conditions "
            "normales de travail en Algérie ?"
        ),
    )
    assert f2["working_conditions"] == "normal"

    f3, _ = enrich_facts_with_dates({}, question="I worked six months, how much leave do I earn?")
    assert f3["months_worked"] == 6

    f4, _ = enrich_facts_with_dates({}, question="عملت شهر واحد كم يوم عطلة؟")
    assert f4["months_worked"] == 1
