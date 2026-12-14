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
from app.common.repository import (
    fetch_latest_version_id_for_article,
    resolve_article_ref,
    upsert_rule_card,
)
from app.f5_reasoning.calculator import calculator_tool

_CAP_RE = re.compile(r"annual_cap_days\s*=\s*(\d+(?:\.\d+)?)")
_START_KEYS = ("start_date", "hire_date", "employment_start_date", "work_start_date")
_END_KEYS = ("end_date", "reference_date", "employment_end_date", "work_end_date")
_MONTH_KEYS = ("months_worked", "worked_months", "seniority_months", "duration_months")

_WORD_NUMBERS: dict[str, int] = {
    "un": 1,
    "une": 1,
    "deux": 2,
    "trois": 3,
    "quatre": 4,
    "cinq": 5,
    "six": 6,
    "sept": 7,
    "huit": 8,
    "neuf": 9,
    "dix": 10,
    "onze": 11,
    "douze": 12,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}
_NUM_TOKEN_PAT = r"(?:\d+(?:[.,]\d+)?|" + "|".join(_WORD_NUMBERS.keys()) + r")"
_MONTHS_PHRASE_RE = re.compile(
    rf"\b({_NUM_TOKEN_PAT})\s+(?:mois|months?)\b",
    re.IGNORECASE,
)
_YEARS_PHRASE_RE = re.compile(
    rf"\b({_NUM_TOKEN_PAT})\s+(?:an|ans|ann[eé]es?|years?)\b",
    re.IGNORECASE,
)
_NORMAL_CONDITIONS_RE = re.compile(
    r"(?:conditions?\s+(?:normales?|ordinaires?)|normal\s+(?:working\s+)?conditions?|"
    r"شروط\s+العمل\s+العادية|الظروف\s+العادية)",
    re.IGNORECASE,
)
_OVERTIME_PHRASE_RE = re.compile(
    rf"\b({_NUM_TOKEN_PAT})\s+(?:heures?\s+suppl[eé]mentaires?|heures?\s+supp\.?|overtime\s+hours?)\b",
    re.IGNORECASE,
)


def _token_to_number(token: str) -> int | float | None:
    """Convert a digit string or FR/EN number word into int or float."""
    low = token.strip().lower()
    if low in _WORD_NUMBERS:
        return _WORD_NUMBERS[low]
    try:
        val = float(low.replace(",", "."))
    except ValueError:
        return None
    return int(val) if val == int(val) else val


def _extract_nl_facts(question: str, enriched: dict[str, Scalar]) -> None:
    """Extract canonical rule-card facts from natural-language phrasing without variable names."""
    if not question:
        return
    if "months_worked" not in enriched:
        m_mo = _MONTHS_PHRASE_RE.search(question)
        if m_mo:
            num = _token_to_number(m_mo.group(1))
            if num is not None:
                enriched["months_worked"] = num
        elif "شهرين" in question:
            enriched["months_worked"] = 2
        elif "شهر" in question and not re.search(r"\d", question):
            enriched["months_worked"] = 1
        else:
            m_yr = _YEARS_PHRASE_RE.search(question)
            if m_yr:
                num = _token_to_number(m_yr.group(1))
                if num is not None:
                    total = num * 12
                    enriched["months_worked"] = int(total) if total == int(total) else total
    if "working_conditions" not in enriched and _NORMAL_CONDITIONS_RE.search(question):
        enriched["working_conditions"] = "normal"
    if "overtime_hours" not in enriched:
        m_ot = _OVERTIME_PHRASE_RE.search(question)
        if m_ot:
            num = _token_to_number(m_ot.group(1))
            if num is not None:
                enriched["overtime_hours"] = num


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
    *,
    question: str = "",
) -> tuple[dict[str, Scalar], list[DerivationStep]]:
    """Derive canonical rule facts from ISO dates, fact aliases, and natural-language phrases.

    Inputs: extracted facts mapping and optional raw natural-language question.
    Outputs: (enriched facts dict, computation steps list). Never mutates input facts.
    Example: enrich_facts_with_dates({}, question="J'ai travaillé un mois complet")
    """
    enriched: dict[str, Scalar] = dict(facts)
    steps: list[DerivationStep] = []

    if "months_worked" not in enriched:
        for alias in _MONTH_KEYS[1:]:
            num = _parse_float(enriched.get(alias))
            if num is not None:
                enriched["months_worked"] = int(num) if num == int(num) else num
                break

    if "working_conditions" not in enriched:
        for val in enriched.values():
            if isinstance(val, str) and re.search(r"\bnormal|\bordinaire", val, re.IGNORECASE):
                enriched["working_conditions"] = "normal"
                break

    _extract_nl_facts(question, enriched)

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
            tool_res = calculator_tool("elapsed", {"start": start_val, "end": end_val})
        except ValueError:
            tool_res = None
        if tool_res is not None:
            dur = tool_res["result"]
            total_months = int(dur["total_months"])
            total_days = int(dur["total_days"])
            enriched["months_worked"] = total_months
            steps.append(
                DerivationStep(
                    kind="computation",
                    label="calculator_tool.elapsed",
                    inputs={"start_date": start_val, "end_date": end_val},
                    output=f"{total_months} mois ({total_days} jours)",
                    detail=str(tool_res["formula"]),
                )
            )
    return enriched, steps


def _compute_leave_steps(
    rule_id: int, rule_name: str, rate: float, note: str, facts_after: dict[str, Scalar]
) -> list[DerivationStep]:
    """Compute annual leave entitlement via calculator_tool('scale') with optional cap."""
    months = _parse_float(facts_after.get("months_worked"))
    if months is None:
        return []
    scaled = calculator_tool("scale", {"value": months, "factor": rate})
    raw_days = float(scaled["result"])
    cap_match = _CAP_RE.search(note)
    cap = float(cap_match.group(1)) if cap_match else None
    final_days = min(raw_days, cap) if cap is not None else raw_days
    facts_after["entitled_leave_days"] = (
        int(final_days) if final_days == int(final_days) else final_days
    )
    m_str, r_str, f_str = _fmt_num(months), _fmt_num(rate), _fmt_num(final_days)
    cap_detail = f", capped at {_fmt_num(cap)}" if cap is not None and raw_days > cap else ""
    return [
        DerivationStep(
            kind="computation",
            label=f"{rule_name}_calculation",
            rule_id=rule_id,
            inputs={"months_worked": m_str, "leave_days_per_month": r_str},
            output=f"{f_str} jours",
            detail=f"{scaled['formula']}{cap_detail} -> {f_str} jours",
        ),
        DerivationStep(
            kind="result",
            label="Congé annuel calculé",
            rule_id=rule_id,
            output=f"{f_str} jours calendaires ({m_str} mois x {r_str} jours/mois)",
            detail=f"Derived deterministically from {rule_name}",
        ),
    ]


def _compute_overtime_steps(
    rule_id: int, rule_name: str, rate: float, facts_after: dict[str, Scalar]
) -> list[DerivationStep]:
    """Compute minimum overtime surcharge via calculator_tool('scale') from fired card rate."""
    hours = _parse_float(facts_after.get("overtime_hours"))
    wage = _parse_float(facts_after.get("hourly_wage"))
    if hours is None or hours <= 0 or wage is None or wage <= 0:
        return []
    per_hour_res = calculator_tool("scale", {"value": wage, "factor": rate})
    per_hour = float(per_hour_res["result"])
    total_res = calculator_tool("scale", {"value": per_hour, "factor": hours})
    total_surcharge = float(total_res["result"])
    facts_after["min_overtime_hourly_surcharge"] = (
        int(per_hour) if per_hour == int(per_hour) else per_hour
    )
    facts_after["min_overtime_total_surcharge"] = (
        int(total_surcharge) if total_surcharge == int(total_surcharge) else total_surcharge
    )
    h_str, w_str, t_str = _fmt_num(hours), _fmt_num(wage), _fmt_num(total_surcharge)
    return [
        DerivationStep(
            kind="computation",
            label=f"{rule_name}_calculation",
            rule_id=rule_id,
            inputs={"overtime_hours": h_str, "hourly_wage": w_str, "rate": _fmt_num(rate)},
            output=f"{t_str}",
            detail=f"{per_hour_res['formula']}; {total_res['formula']}",
        ),
        DerivationStep(
            kind="result",
            label="Majoration minimale d'heures supplémentaires",
            rule_id=rule_id,
            output=f"{t_str} ({h_str} h x {_fmt_num(per_hour)}/h)",
            detail=f"Derived deterministically from {rule_name}",
        ),
    ]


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
        rate = _parse_float(concl.value)
        if rate is None:
            continue
        if concl.field == "leave_days_per_month":
            steps.extend(
                _compute_leave_steps(
                    fired.rule.id, fired.rule.name, rate, concl.note or "", facts_after
                )
            )
        elif concl.field == "overtime_min_surcharge_rate":
            steps.extend(_compute_overtime_steps(fired.rule.id, fired.rule.name, rate, facts_after))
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
    preserve_existing_validation: bool = False,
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
                vid = fetch_latest_version_id_for_article(conn, art_id)
                if vid is None:
                    raise ValueError(f"no article_version found for {item['article_ref']!r}")
                name = str(item["name"])
                is_val = name in approved
                reviewer = validated_by.strip() if is_val and validated_by else None
                conds_json = json.dumps(item["conditions"], ensure_ascii=False)
                concl_json = json.dumps(item["conclusion"], ensure_ascii=False)
                notes = str(item.get("notes") or "")
                rid = upsert_rule_card(
                    conn,
                    article_version_id=vid,
                    name=name,
                    conditions_json=conds_json,
                    conclusion_json=concl_json,
                    validated=is_val,
                    validated_by=reviewer,
                    notes=notes,
                    preserve_existing_validation=preserve_existing_validation,
                )
                loaded.append(
                    RuleCard(
                        id=rid,
                        article_version_id=vid,
                        name=name,
                        conditions=item["conditions"],
                        conclusion=item["conclusion"],
                        validated=is_val,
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
    parser.add_argument(
        "--preserve-validated",
        action="store_true",
        help="Keep existing validated=1 cards intact when syncing manifest",
    )
    ns = parser.parse_args(argv)

    db_path = ns.db if ns.db is not None else resolve_db_path(get_settings())
    cards = load_rule_cards_manifest(
        db_path,
        ns.manifest,
        approve_names=ns.approve,
        validated_by=ns.validated_by,
        preserve_existing_validation=ns.preserve_validated,
    )
    for card in cards:
        print(
            f"rule_card id={card.id} vid={card.article_version_id} "
            f"name={card.name} validated={card.validated}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
