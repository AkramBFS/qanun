# Stage 3 — Proposed Rule Cards & Practical Case Demonstration (F5.4)

> **Validation Status:** Both proposed rule cards are stored in [rule_cards_proposed.json](../../data/manifests/rule_cards_proposed.json) and loaded into SQLite `rule_card` with **`validated = 0` (`validated_by = NULL`)** pending Akram's explicit approval.
> Once approved by Akram, flip `validated = 1` with:
> `python -m app.f5_reasoning.rule_loader --approve annual_leave_monthly_accrual --approve legal_weekly_hours_normal --by Akram`

## 1. Proposed Rule Cards (Verbatim Corpus Provenance)

| # | Name | Article ref (`vid`) | Source file & page | Verbatim source sentence | Conditions | Conclusion | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `annual_leave_monthly_accrual` | `loi-90-11#41` (`vid=48`) | `data/raw/F1990017.pdf`, p. 5 (JO p. 491; consolidated `loi90-11_1990.pdf` p. 10) | Art. 41. — Le congé rémunéré est calculé à raison de deux jours et demi par mois de travail sans que la durée globale ne puisse excéder trente jours calendaires par année de travail. | `months_worked >= 1` | `leave_days_per_month = 2.5` (`unit=days`, `note="annual_cap_days=30"`) | `proposed` (`validated=0`) |
| 2 | `legal_weekly_hours_normal` | `ordonnance-97-03#2` (`vid=180`) | `data/raw/F1997003.pdf`, p. 7 (JO p. 7) | Art. 2. — La durée légale hebdomadaire du travail est fixée à quarante (40) heures dans les conditions normales de travail. | `working_conditions == "normal"` | `legal_weekly_hours = 40` (`unit=hours`, `note="min_working_days=5"`) | `proposed` (`validated=0`) |

## 2. End-to-End Practical Case Demonstration (`LLM_MODE=real`)

Executed through `AnswerPipeline.run` (`2` real model calls, `llm_call_log` `80 -> 82`; `rule_card.validated` in `data/db/jurideazor.sqlite` kept at `0`, with `annual_leave_monthly_accrual` enabled strictly in-memory for the demonstration):

- **Question:** *"J'ai travaillé du 2025-01-01 au 2025-07-01 dans une entreprise algérienne. Combien de jours de congé annuel rémunéré ai-je acquis ?"*
- **Facts extracted (Q1):** `start_date = 2025-01-01`, `end_date = 2025-07-01`
- **Calendar duration (Python `calculator.elapsed`):** `0y 6m 0d = 6 completed months` (`181` days) -> `months_worked = 6`
- **Rule fired (`RuleEngine.forward_chain`):** `annual_leave_monthly_accrual` (`rule_id=1`, `loi-90-11#41`) -> `leave_days_per_month = 2.5`
- **Calculation done by code (`apply_rule_computations`):** `6 * 2.5 = 15 -> 15 jours calendaires (6 mois x 2.5 jours/mois)`
- **Cited answer (Q6, `openai/gpt-oss-120b`):**
  - `short_answer`: *"Vous avez acquis 15 jours de congé annuel rémunéré."*
  - `explanation`: *"Le nombre de jours acquis ne peut pas dépasser trente jours calendaires par année de travail."*
  - `cited_articles`: `loi-90-11#41` (`vid=48`) with verbatim quotes `"deux jours et demi par mois de travail"` and `"ne puisse excéder trente jours calendaires"`.
- **Verification (Q7, `CitationVerifier`):** `passed = true`, `attempt = 1`, `0` failed checks (`15`, `6`, `2.5` grounded via `calc_outputs` and `loi-90-11#41`).
