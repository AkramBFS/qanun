"""Relevance filter for Algerian labour law texts (Feature F1.5).

Two-stage classifier combining deterministic bilingual (FR/AR) keyword and
exclusion scoring with a cached LLMGateway decision for borderline texts.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.common.config import get_settings, resolve_db_path
from app.common.llm_backends import FakeBackend, GroqBackend
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMError, LLMRequest
from app.common.prompts import load_prompt, prompt_label, render_prompt

TASK = "relevance_classify"
PROMPT_VERSION = 1
DEFAULT_EVAL_CSV = Path("data/labels/relevance_eval_set.csv")
DEFAULT_REPORT_OUT = Path("docs/results/f1_5_relevance_eval.md")
_MAX_LLM_EXCERPT_CHARS = 1500
_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")

_STRONG_POSITIVE: tuple[tuple[str, float], ...] = (
    ("relations de travail", 0.78),
    ("relation de travail", 0.75),
    ("contrat de travail", 0.74),
    ("conge annuel", 0.72),
    ("duree legale de travail", 0.74),
    ("duree legale du travail", 0.74),
    ("inspection du travail", 0.74),
    ("conflits individuels de travail", 0.75),
    ("conflits collectifs de travail", 0.75),
    ("droit de greve", 0.70),
    ("licenciement", 0.65),
    ("delai-conge", 0.65),
    ("heures supplementaires", 0.65),
    ("repos hebdomadaire", 0.65),
    ("periode d'essai", 0.60),
    ("salaire national minimum garanti", 0.72),
    ("travailleurs salaries", 0.60),
    ("علاقات العمل", 0.78),
    ("علاقة العمل", 0.75),
    ("عقد العمل", 0.74),
    ("العطل السنوية", 0.72),
    ("المدة القانونية للعمل", 0.74),
    ("مفتشية العمل", 0.74),
    ("النزاعات الفردية للعمل", 0.75),
    ("النزاعات الجماعية للعمل", 0.75),
    ("حق الاضراب", 0.70),
    ("الساعات الاضافية", 0.65),
    ("الراحة الاسبوعية", 0.65),
    ("المدة التجريبية", 0.60),
    ("القانون الاساسي العام للعامل", 0.74),
    ("الشروط العامة للعمل", 0.72),
)

_WEAK_POSITIVE: tuple[tuple[str, float], ...] = (
    ("90-11", 0.42),
    ("11-90", 0.42),
    ("convention collective", 0.35),
    ("employeur", 0.28),
    ("travailleur", 0.25),
    ("preavis", 0.35),
    ("salaire", 0.28),
    ("مناصب الشغل", 0.30),
    ("مدة العقد", 0.30),
    ("المستخدم", 0.22),
    ("الاجراء", 0.28),
    ("اتفاقية جماعية", 0.35),
)

_EXCLUSION_SIGNALS: tuple[tuple[str, float], ...] = (
    ("nomination", 0.45),
    ("mettant fin aux fonctions", 0.50),
    ("delegation de signature", 0.50),
    ("transfert de credits", 0.55),
    ("marches publics", 0.45),
    ("mesures de grace", 0.50),
    ("ratification", 0.45),
    ("commissions administratives paritaires", 0.50),
    ("commission de recours", 0.45),
    ("corps des fonctionnaires", 0.50),
    ("fonction publique", 0.50),
    ("agents contractuels", 0.45),
    ("ouvriers professionnels", 0.40),
    ("07-308", 0.45),
    ("08-05", 0.45),
    ("portant creation de l'", 0.38),
    ("organisation et son fonctionnement", 0.35),
    ("تعيين", 0.45),
    ("انهاء مهام", 0.50),
    ("تفويض الامضاء", 0.50),
    ("تحويل اعتماد", 0.55),
    ("الصفقات العمومية", 0.45),
    ("اجراءات عفو", 0.50),
    ("التصديق على", 0.45),
    ("اللجان الادارية المتساوية الاعضاء", 0.50),
    ("لجنة الطعن", 0.45),
    ("اسلاك موظفي", 0.50),
    ("اعوان متعاقدين", 0.45),
    ("الاعوان العاملين", 0.42),
    ("العمال المهنيين", 0.40),
    ("انشاء الوكالة", 0.38),
    ("انشاء الاركسترا", 0.38),
    ("تنظيمها وسيرها", 0.35),
)


def _normalize_match_text(raw: str) -> str:
    """Fold case, Latin accents, Arabic alef/ya/diacritics and spaces for keyword matching."""
    nfkc = unicodedata.normalize("NFKC", raw)
    stripped = _ARABIC_DIACRITICS_RE.sub("", nfkc)
    decomposed = unicodedata.normalize("NFD", stripped)
    no_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    folded = no_marks.lower().replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    folded = folded.replace("ى", "ي").replace("’", "'").replace("–", "-")
    return " ".join(folded.split())


def _safe_tag_text(text: str) -> str:
    """Neutralize XML-like angle brackets before inserting legal text into prompts."""
    return text.replace("<", "‹").replace(">", "›")


# @feature F1.5  RelevanceDecision - structured LLM decision for borderline texts
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
class RelevanceDecision(BaseModel):
    """Structured JSON verdict returned by LLMGateway for borderline relevance checks.

    Inputs:
        relevant: True if text belongs to Algerian labour law (Loi 90-11 scope).
        reason: Short justification sentence.

    Outputs:
        Validated RelevanceDecision instance.

    Example:
        >>> RelevanceDecision(relevant=False, reason="EPIC creation citing 90-11 in visa only.")
        RelevanceDecision(relevant=False, reason='EPIC creation citing 90-11 in visa only.')
    """

    model_config = ConfigDict(extra="ignore")

    relevant: bool
    reason: str = ""


# @feature F1.5  RelevanceResult - full classification result for one legal text
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
class RelevanceResult(BaseModel):
    """Detailed output of RelevanceFilter.classify for a single gazette enactment.

    Inputs:
        relevant: Final keep/discard boolean decision.
        score: Deterministic keyword relevance score in [0.0, 1.0].
        band: Score band ('high', 'borderline', or 'low').
        method: Decision path ('keyword_high', 'keyword_low', 'llm', 'borderline_fallback').
        matched_positive: Matched positive labour-law signals.
        matched_negative: Matched exclusion/non-labour signals.
        reason: Human-readable explanation.
        cached: True when an LLM response was served from sqlite llm_cache.
        llm_called: True when borderline classification invoked LLMGateway.

    Outputs:
        Validated RelevanceResult instance.

    Example:
        >>> RelevanceResult(relevant=True, score=0.82, band="high", method="keyword_high").relevant
        True
    """

    model_config = ConfigDict(extra="forbid")

    relevant: bool
    score: float
    band: Literal["high", "borderline", "low"]
    method: Literal["keyword_high", "keyword_low", "llm", "borderline_fallback"]
    matched_positive: list[str] = Field(default_factory=list)
    matched_negative: list[str] = Field(default_factory=list)
    reason: str = ""
    cached: bool = False
    llm_called: bool = False


# @feature F1.5  RelevanceMetrics - precision, recall and confusion matrix over labelled texts
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
class RelevanceMetrics(BaseModel):
    """Evaluation summary over hand-labelled JORADP texts.

    Inputs:
        total, tp, fp, fn, tn, precision, recall, f1, accuracy, band_counts,
        llm_calls, cache_hits, errors.

    Outputs:
        Validated RelevanceMetrics instance.

    Example:
        >>> RelevanceMetrics(total=2, tp=1, fp=0, fn=0, tn=1, precision=1.0, recall=1.0,
        ...     f1=1.0, accuracy=1.0).f1
        1.0
    """

    model_config = ConfigDict(extra="forbid")

    total: int
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float
    recall: float
    f1: float
    accuracy: float
    band_counts: dict[str, int] = Field(default_factory=dict)
    llm_calls: int = 0
    cache_hits: int = 0
    errors: list[dict[str, str]] = Field(default_factory=list)


def _analyze_signals(combined: str) -> tuple[float, list[str], list[str]]:
    """Compute bounded keyword score and matched positive/negative terms."""
    pos_hits: list[str] = []
    pos_score = 0.0
    for term, weight in _STRONG_POSITIVE:
        if term in combined:
            pos_hits.append(term)
            pos_score += weight
    for term, weight in _WEAK_POSITIVE:
        if term in combined:
            pos_hits.append(term)
            pos_score += weight
    neg_hits = [term for term, _ in _EXCLUSION_SIGNALS if term in combined]
    neg_penalty = sum(weight for term, weight in _EXCLUSION_SIGNALS if term in combined)
    raw = max(0.0, min(1.0, min(0.95, pos_score) - min(0.75, neg_penalty)))
    return round(raw, 4), pos_hits, neg_hits


# @feature F1.5  RelevanceFilter - keyword + cached-LLM relevance filter for labour-law texts
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
class RelevanceFilter:
    """Two-stage relevance classifier for Algerian JORADP legal enactments.

    Owner: Souki. Feature F1.5.
    Inputs:
        gateway: Optional LLMGateway used strictly on borderline texts.
        high_threshold: Score at or above which text is kept deterministically.
        low_threshold: Score below which text is discarded deterministically.

    Outputs:
        RelevanceFilter instance with score(), classify(), and decide().

    Example:
        >>> f = RelevanceFilter()
        >>> f.decide("Loi relative aux relations de travail")
        True
    """

    def __init__(
        self,
        gateway: LLMGateway | None = None,
        *,
        high_threshold: float = 0.70,
        low_threshold: float = 0.25,
    ) -> None:
        """Validate thresholds and store optional LLMGateway without calling it."""
        if not (0.0 <= low_threshold <= high_threshold <= 1.0):
            raise ValueError(
                "Thresholds must satisfy 0.0 <= low_threshold <= high_threshold <= 1.0"
            )
        self.gateway = gateway
        self.high_threshold = high_threshold
        self.low_threshold = low_threshold

    # @feature F1.5  RelevanceFilter.score - deterministic keyword score in [0.0, 1.0]
    # @tests   backend/tests/f1_collect/test_relevance.py
    # @demo    make demo F=F1.5
    def score(self, text: str, *, title: str = "", doc_type: str = "") -> float:
        """Compute deterministic bilingual keyword relevance score in [0.0, 1.0].

        Inputs: text body/excerpt, optional title and document type.
        Outputs: float score in [0.0, 1.0].
        Example: RelevanceFilter().score("Loi relative aux relations de travail") >= 0.7
        """
        combined = _normalize_match_text(f"{doc_type} {title} {text}")
        val, _, _ = _analyze_signals(combined)
        return val

    # @feature F1.5  RelevanceFilter.classify - rules for high/low, LLM for borderline
    # @tests   backend/tests/f1_collect/test_relevance.py
    # @demo    make demo F=F1.5
    def classify(self, text: str, *, title: str = "", doc_type: str = "") -> RelevanceResult:
        """Classify a gazette text using keyword bands and cached LLM on borderline cases.

        Inputs: text excerpt, optional title and doc_type.
        Outputs: RelevanceResult with band, method, matched signals, and cache status.
        Example: RelevanceFilter().classify("Transfert de credits budgetaires").relevant
        """
        combined = _normalize_match_text(f"{doc_type} {title} {text}")
        sc, pos_hits, neg_hits = _analyze_signals(combined)
        if sc >= self.high_threshold:
            return RelevanceResult(
                relevant=True,
                score=sc,
                band="high",
                method="keyword_high",
                matched_positive=pos_hits,
                matched_negative=neg_hits,
                reason=f"High keyword score ({sc:.2f}): {', '.join(pos_hits[:3])}",
            )
        if sc < self.low_threshold:
            return RelevanceResult(
                relevant=False,
                score=sc,
                band="low",
                method="keyword_low",
                matched_positive=pos_hits,
                matched_negative=neg_hits,
                reason=f"Low keyword score ({sc:.2f}); no sufficient labour-law signal",
            )
        return self._classify_borderline(sc, pos_hits, neg_hits, text, title, doc_type)

    def _classify_borderline(
        self,
        sc: float,
        pos_hits: list[str],
        neg_hits: list[str],
        text: str,
        title: str,
        doc_type: str,
    ) -> RelevanceResult:
        """Classify a borderline-band text via cached LLMGateway or deterministic fallback."""
        if self.gateway is not None:
            try:
                prompt = render_prompt(
                    load_prompt(TASK, PROMPT_VERSION),
                    doc_type=_safe_tag_text(doc_type or "unknown"),
                    title=_safe_tag_text(title or "(no title)"),
                    text=_safe_tag_text(text[:_MAX_LLM_EXCERPT_CHARS]),
                )
                req = LLMRequest(
                    task=TASK,
                    prompt=prompt,
                    prompt_version=prompt_label(TASK, PROMPT_VERSION),
                    temperature=0.0,
                )
                res = self.gateway.generate_json(req, RelevanceDecision)
                dec = res.parsed
                assert isinstance(dec, RelevanceDecision)
                return RelevanceResult(
                    relevant=dec.relevant,
                    score=sc,
                    band="borderline",
                    method="llm",
                    matched_positive=pos_hits,
                    matched_negative=neg_hits,
                    reason=dec.reason or f"LLM borderline verdict ({dec.relevant})",
                    cached=res.cached,
                    llm_called=True,
                )
            except LLMError:
                pass
        fallback_keep = sc >= 0.50 and not neg_hits
        return RelevanceResult(
            relevant=fallback_keep,
            score=sc,
            band="borderline",
            method="borderline_fallback",
            matched_positive=pos_hits,
            matched_negative=neg_hits,
            reason=f"Borderline fallback ({sc:.2f}, neg={len(neg_hits)})",
        )

    # @feature F1.5  RelevanceFilter.decide - returns boolean relevance decision for one text
    # @tests   backend/tests/f1_collect/test_relevance.py
    # @demo    make demo F=F1.5
    def decide(self, text: str, *, title: str = "", doc_type: str = "") -> bool:
        """Return True if the legal text should be kept for labour-law indexing.

        Inputs: text body/excerpt, optional title and doc_type.
        Outputs: boolean keep decision.
        Example: RelevanceFilter().decide("Loi relative aux relations de travail")
        """
        return self.classify(text, title=title, doc_type=doc_type).relevant


# @feature F1.5  load_labelled_texts - loads hand-labelled JO inventory or eval CSV
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
def load_labelled_texts(csv_path: Path) -> list[dict[str, str]]:
    """Load hand-labelled legal texts from a UTF-8 CSV (supports jo_text_inventory or eval set).

    Inputs: csv_path to UTF-8 CSV containing 'titre' and 'label' ('pertinent'/'non_pertinent').
    Outputs: list of normalized item dicts with id, title, text, doc_type, label.
    Example: len(load_labelled_texts(Path("data/labels/jo_text_inventory.csv"))) == 87
    """
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        items: list[dict[str, str]] = []
        for idx, row in enumerate(reader, start=1):
            label = (row.get("label") or "").strip()
            if label not in ("pertinent", "non_pertinent"):
                raise ValueError(
                    f"Row {idx} has invalid label {label!r}; expected pertinent/non_pertinent"
                )
            title = (row.get("titre") or "").strip()
            extrait = (row.get("extrait") or "").strip()
            if not extrait and (row.get("mentionne_90_11") or "").strip() == "oui":
                extrait = "Vu la loi n° 90-11 relative aux relations de travail"
            items.append(
                {
                    "id": (row.get("id") or f"R{idx:03d}").strip(),
                    "title": title,
                    "text": extrait,
                    "doc_type": (row.get("type") or "").strip(),
                    "label": label,
                }
            )
    return items


# @feature F1.5  evaluate_relevance - computes precision, recall, F1 and errors on labelled texts
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
def evaluate_relevance(
    items: Sequence[Mapping[str, Any]],
    filt: RelevanceFilter,
) -> RelevanceMetrics:
    """Evaluate RelevanceFilter over hand-labelled items and compute precision/recall/F1.

    Inputs: sequence of dicts with title, text, doc_type, label; RelevanceFilter instance.
    Outputs: RelevanceMetrics with confusion counts, precision, recall, F1, and errors.
    Example: evaluate_relevance(
        [{"title": "Loi relations de travail", "label": "pertinent"}], RelevanceFilter()
    ).recall
    """
    tp = fp = fn = tn = llm_calls = cache_hits = 0
    bands: Counter[str] = Counter()
    errors: list[dict[str, str]] = []
    for item in items:
        expected = str(item["label"]) == "pertinent"
        res = filt.classify(
            str(item.get("text") or ""),
            title=str(item.get("title") or ""),
            doc_type=str(item.get("doc_type") or ""),
        )
        bands[res.band] += 1
        llm_calls += int(res.llm_called)
        cache_hits += int(res.cached)
        if res.relevant and expected:
            tp += 1
        elif res.relevant and not expected:
            fp += 1
            errors.append(
                {
                    "id": str(item.get("id", "")),
                    "kind": "FP",
                    "title": str(item.get("title", ""))[:80],
                    "reason": res.reason,
                }
            )
        elif not res.relevant and expected:
            fn += 1
            errors.append(
                {
                    "id": str(item.get("id", "")),
                    "kind": "FN",
                    "title": str(item.get("title", ""))[:80],
                    "reason": res.reason,
                }
            )
        else:
            tn += 1
    total = len(items)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    accuracy = (tp + tn) / total if total else 0.0
    return RelevanceMetrics(
        total=total,
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        accuracy=round(accuracy, 4),
        band_counts=dict(sorted(bands.items())),
        llm_calls=llm_calls,
        cache_hits=cache_hits,
        errors=errors,
    )


# @feature F1.5  render_evaluation_markdown - formats F1.5 precision/recall report as Markdown
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
def render_evaluation_markdown(metrics: RelevanceMetrics, *, dataset_label: str) -> str:
    """Render deterministic Markdown evaluation report for F1.5 relevance filtering.

    Inputs: RelevanceMetrics instance and dataset path label.
    Outputs: Markdown string ending with newline.
    Example: "Precision" in render_evaluation_markdown(metrics, dataset_label="x.csv")
    """
    lines = [
        "# F1.5 Relevance Filter Evaluation",
        "",
        f"Dataset: `{dataset_label}` ({metrics.total} labelled texts).",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Total texts | {metrics.total} |",
        f"| True Positives (TP) | {metrics.tp} |",
        f"| False Positives (FP) | {metrics.fp} |",
        f"| False Negatives (FN) | {metrics.fn} |",
        f"| True Negatives (TN) | {metrics.tn} |",
        f"| Precision | {metrics.precision:.4f} |",
        f"| Recall | {metrics.recall:.4f} |",
        f"| F1 | {metrics.f1:.4f} |",
        f"| Accuracy | {metrics.accuracy:.4f} |",
        f"| Borderline LLM calls | {metrics.llm_calls} (cache hits: {metrics.cache_hits}) |",
        "",
        "## Score Bands",
        "",
        "| Band | Count |",
        "| --- | ---: |",
    ]
    for band, cnt in sorted(metrics.band_counts.items()):
        lines.append(f"| {band} | {cnt} |")
    lines.append("")
    if metrics.errors:
        lines.extend(
            [
                "## Misclassifications",
                "",
                "| ID | Error | Title | Reason |",
                "| --- | --- | --- | --- |",
            ]
        )
        for err in metrics.errors:
            lines.append(f"| {err['id']} | {err['kind']} | {err['title']} | {err['reason']} |")
        lines.append("")
    return "\n".join(lines)


def _build_gateway(use_llm: bool, db_path: Path | None) -> LLMGateway | None:
    """Construct optional LLMGateway according to --use-llm and Settings."""
    if not use_llm:
        return None
    settings = get_settings()
    target_db = db_path if db_path is not None else resolve_db_path(settings)
    backend = (
        GroqBackend(
            api_key=settings.groq_api_key,
            model=settings.llm_model,
            timeout_s=settings.llm_timeout_s,
            reasoning_effort=settings.llm_reasoning_effort,
            native_schema=settings.llm_native_schema,
        )
        if settings.llm_mode == "real"
        else FakeBackend()
    )
    return LLMGateway(backend=backend, db_path=target_db)


def _build_parser() -> argparse.ArgumentParser:
    """Create CLI parser for F1.5 relevance evaluation."""
    parser = argparse.ArgumentParser(description="Evaluate F1.5 labour-law relevance filter.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_EVAL_CSV, help="Labelled CSV file")
    parser.add_argument("--out", type=Path, default=None, help="Optional Markdown report path")
    parser.add_argument(
        "--use-llm", action="store_true", help="Call LLMGateway on borderline texts"
    )
    parser.add_argument("--db", type=Path, default=None, help="SQLite DB path for LLM cache")
    return parser


# @feature F1.5  main - CLI entrypoint evaluating relevance filter precision and recall
# @tests   backend/tests/f1_collect/test_relevance.py
# @demo    make demo F=F1.5
def main(argv: list[str] | None = None) -> int:
    """Evaluate F1.5 relevance filter on a labelled CSV and print precision/recall.

    Inputs: optional argv list (--csv, --out, --use-llm, --db).
    Outputs: 0 on success, 1 if CSV is missing or invalid.
    Example: main(["--csv", "data/labels/relevance_eval_set.csv"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = _build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    if not args.csv.is_file():
        print(f"Error: CSV file not found: {args.csv}", file=sys.stderr)
        return 1
    items = load_labelled_texts(args.csv)
    filt = RelevanceFilter(gateway=_build_gateway(args.use_llm, args.db))
    metrics = evaluate_relevance(items, filt)
    report = render_evaluation_markdown(metrics, dataset_label=args.csv.as_posix())
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8", newline="\n")
    print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
