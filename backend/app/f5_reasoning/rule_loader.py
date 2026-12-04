"""Rule card manifest loader and deterministic calculation derivations (Feature F5.4)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.models import DerivationStep, RuleCard, RuleTrace, Scalar
from app.common.repository import resolve_article_ref
from app.f5_reasoning.calculator import elapsed

_CAP_RE = re.compile(r"annual_cap_days\s*=\s*(\d+(?:\.\d+)?)")
_START_KEYS = ("start_date", "hire_date", "employment_start_date", "work_start_date")
_END_KEYS = ("end_date", "reference_date", "employment_end_date", "work_end_date")
_MONTH_KEYS = ("months_worked", "worked_months", "seniority_months", "duration_months")


def _parse_float(value: Scalar | None) -> float | None:
    """Convert numeric scalar (excluding bool) to float, or return None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        m = re.search(r"\d+(?:[.,]\d+)?", value)
        if m:
            return float(m.group(0).replace(",", "."))
    return None


def _fmt_num(val: float) -> str:
    """Format whole numbers without trailing .0, else compact decimal."""
    return str(int(val)) if val == int(val) else f"{val:g}"


# @feature F5.4  enrich_facts_with_dates - derives months_worked from ISO start/end dates
# @tests   backend/tests/f5_reasoning/test_rule_loader.py
# @demo    make demo F=F5.4
def enrich_facts_with_dates(
    facts: Mapping[str, Scalar],
) -> tuple[dict[str, Scalar], list[DerivationStep]]:
    """Derive canonical months_worked from start_date/end_date or numeric month aliases.

    Inputs: extracted facts mapping.
    Outputs: (enriched facts dict, computation steps list). Never mutates input facts.
    Example: enrich_facts_with_dates({"start_date": "2025-01-01", "end_date": "2025-07-01"})
    """
    enriched: dict[str, Scalar] = dict(facts)
    steps: list[DerivationStep] = []

    if "months_worked" not in enriched:
        for alias in _MONTH_KEYS[1:]:
            num = _parse_float(enriched.get(alias))
            if num is not None:
                enriched["months_worked"] = int(num) if num == int(num) else num
                break

    start_val = next(
        (str(enriched[k]) for k in _START_KEYS if isinstance(enriched.get(k), str)),
        None,
    )
    end_val = next(
        (str(enriched[k]) for k in _END_KEYS if isinstance(enriched.get(k), str)),
        None,
    )
    if start_val and end_val and "months_worked" not in enriched:
        try:
            dur = elapsed(start_val, end_val)
        except ValueError:
            dur = None
        if dur is not None:
            enriched["months_worked"] = dur.total_months
            steps.append(
                DerivationStep(
                    kind="computation",
                    label="calculator.elapsed",
                    inputs={"start_date": start_val, "end_date": end_val},
                    output=f"{dur.total_months} mois ({dur.total_days} jours)",
                    detail=(
                        f"Computed {dur.years}y {dur.months}m {dur.days}d "
                        f"= {dur.total_months} completed months."
                    ),
                )
            )
    return enriched, steps


# @feature F5.4  apply_rule_computations - runs deterministic Python arithmetic from fired rules
# @tests   backend/tests/f5_reasoning/test_rule_loader.py
# @demo    make demo F=F5.4
def apply_rule_computations(
    trace: RuleTrace,
    *,
    pre_steps: Sequence[DerivationStep] = (),
) -> RuleTrace:
    """Append deterministic arithmetic steps driven strictly by fired RuleCard values.

    Zero statutory numbers are hard-coded: rates and caps come solely from fired cards.
    Inputs: RuleTrace from forward_chain and optional pre-computed date steps.
    Outputs: updated RuleTrace with computation/result steps and facts_after.
    Example: apply_rule_computations(trace)
    """
    steps = list(pre_steps) + list(trace.steps)
    facts_after = dict(trace.facts_after)

    for fired in trace.fired:
        concl = fired.rule.conclusion
        if concl.field != "leave_days_per_month":
            continue
        rate = _parse_float(concl.value)
        months = _parse_float(facts_after.get("months_worked"))
        if rate is None or months is None:
            continue
        raw_days = months * rate
        cap_match = _CAP_RE.search(concl.note or "")
        cap = float(cap_match.group(1)) if cap_match else None
        final_days = min(raw_days, cap) if cap is not None else raw_days
        facts_after["entitled_leave_days"] = (
            int(final_days) if final_days == int(final_days) else final_days
        )
        m_str, r_str, f_str = _fmt_num(months), _fmt_num(rate), _fmt_num(final_days)
        cap_detail = f", capped at {_fmt_num(cap)}" if cap is not None and raw_days > cap else ""
        steps.append(
            DerivationStep(
                kind="computation",
                label=f"{fired.rule.name}_calculation",
                rule_id=fired.rule.id,
                inputs={"months_worked": m_str, "leave_days_per_month": r_str},
                output=f"{f_str} jours",
                detail=f"{m_str} * {r_str} = {_fmt_num(raw_days)}{cap_detail} -> {f_str} jours",
            )
        )
        steps.append(
            DerivationStep(
                kind="result",
                label="Congé annuel calculé",
                rule_id=fired.rule.id,
                output=f"{f_str} jours calendaires ({m_str} mois x {r_str} jours/mois)",
                detail=f"Derived deterministically from {fired.rule.name}",
            )
        )
    return trace.model_copy(update={"facts_after": facts_after, "steps": steps})


# @feature F5.4  load_rule_cards_manifest - imports proposed rule cards into SQLite rule_card
# @tests   backend/tests/f5_reasoning/test_rule_loader.py
# @demo    make demo F=F5.4
def load_rule_cards_manifest(
    db_path: Path,
    manifest_path: Path,
    *,
    approve_names: Sequence[str] = (),
    validated_by: str | None = None,
) -> list[RuleCard]:
    """Upsert rule cards from manifest JSON into SQLite, keeping unapproved cards validated=0.

    Only cards explicitly named in approve_names (with non-empty validated_by) get validated=1.
    Inputs: db_path, manifest_path, optional approve_names and validated_by reviewer.
    Outputs: list of loaded RuleCard models.
    Example: load_rule_cards_manifest(db_path, Path("data/manifests/rule_cards_proposed.json"))
    """
    approved = set(approve_names)
    if approved and not (validated_by and validated_by.strip()):
        raise ValueError("validated_by is required when approving rule cards")

    payload = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    entries = payload.get("rule_cards", [])
    loaded: list[RuleCard] = []

    conn = connect(db_path)
    try:
        with conn:
            for item in entries:
                art_id = resolve_article_ref(conn, str(item["article_ref"]))
                if art_id is None:
                    raise ValueError(f"article_ref not found in DB: {item['article_ref']!r}")
                ver_row = conn.execute(
                    "SELECT id FROM article_version WHERE article_id = ? "
                    "ORDER BY (valid_to IS NULL) DESC, COALESCE(valid_from, '') DESC, id DESC "
                    "LIMIT 1;",
                    (art_id,),
                ).fetchone()
                if ver_row is None:
                    raise ValueError(f"no article_version found for {item['article_ref']!r}")
                vid = int(ver_row["id"])
                name = str(item["name"])
                is_val = 1 if name in approved else 0
                reviewer = validated_by.strip() if is_val and validated_by else None
                conds_json = json.dumps(item["conditions"], ensure_ascii=False)
                concl_json = json.dumps(item["conclusion"], ensure_ascii=False)
                notes = str(item.get("notes") or "")

                existing = conn.execute(
                    "SELECT id FROM rule_card WHERE article_version_id = ? AND name = ?;",
                    (vid, name),
                ).fetchone()
                if existing is not None:
                    rid = int(existing["id"])
                    conn.execute(
                        "UPDATE rule_card SET conditions_json = ?, conclusion_json = ?, "
                        "validated = ?, validated_by = ?, notes = ? WHERE id = ?;",
                        (conds_json, concl_json, is_val, reviewer, notes, rid),
                    )
                else:
                    cur = conn.execute(
                        "INSERT INTO rule_card "
                        "(article_version_id, name, conditions_json, conclusion_json, "
                        "validated, validated_by, notes) VALUES (?, ?, ?, ?, ?, ?, ?);",
                        (vid, name, conds_json, concl_json, is_val, reviewer, notes),
                    )
                    rid = int(cur.lastrowid or 0)
                loaded.append(
                    RuleCard(
                        id=rid,
                        article_version_id=vid,
                        name=name,
                        conditions=item["conditions"],
                        conclusion=item["conclusion"],
                        validated=bool(is_val),
                        notes=notes,
                    )
                )
    finally:
        conn.close()
    return loaded


# @feature F5.4  main - CLI entrypoint for loading or approving proposed rule cards
# @tests   backend/tests/f5_reasoning/test_rule_loader.py
# @demo    make demo F=F5.4
def main(argv: list[str] | None = None) -> int:
    """Load proposed rule cards into SQLite (unvalidated unless --approve & --by are supplied).

    Inputs: optional CLI args (--manifest, --db, --approve, --by).
    Outputs: exit code 0.
    Example: main(["--manifest", "data/manifests/rule_cards_proposed.json"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m app.f5_reasoning.rule_loader")
    default_manifest = (
        Path(__file__).resolve().parents[3] / "data" / "manifests" / "rule_cards_proposed.json"
    )
    parser.add_argument("--manifest", type=Path, default=default_manifest)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--approve", action="append", default=[], help="Rule name approved by user")
    parser.add_argument("--by", dest="validated_by", default=None, help="Approving reviewer name")
    ns = parser.parse_args(argv)

    db_path = ns.db if ns.db is not None else resolve_db_path(get_settings())
    cards = load_rule_cards_manifest(
        db_path,
        ns.manifest,
        approve_names=ns.approve,
        validated_by=ns.validated_by,
    )
    for card in cards:
        print(
            f"rule_card id={card.id} vid={card.article_version_id} "
            f"name={card.name} validated={card.validated}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
