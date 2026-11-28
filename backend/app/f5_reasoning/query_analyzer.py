"""LLM-backed query analysis contract (Feature F5.1).

The model reads the question; code decides. Every value that leads somewhere (language, date,
facts, clarification) is checked against the question before it leaves this module.
"""

import re

from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMRequest
from app.common.models import Analysis, Fact, Language
from app.common.prompts import load_prompt, prompt_label, render_prompt
from app.common.temporal import parse_iso_date
from app.common.textutil import detect_language
from app.f5_reasoning.date_mentions import InvalidDateMention, find_date_mentions

TASK = "query_analysis"
PROMPT_VERSION = 1
MAX_CONCEPTS = 8
MAX_NAME_LENGTH = 80

# Fixed texts (E18): a model sentence could contain an invented rule.
_DATE_QUESTIONS: dict[str, dict[Language, str]] = {
    "invalid": {
        "fr": "La date indiquée n'existe pas. Pouvez-vous la corriger ?",
        "ar": "التاريخ المذكور غير موجود. هل يمكنك تصحيحه؟",
    },
    "future": {
        "fr": "La date indiquée est dans le futur. Pouvez-vous la corriger ?",
        "ar": "التاريخ المذكور في المستقبل. هل يمكنك تصحيحه؟",
    },
}


def _as_data(text: str) -> str:
    """Neutralize angle brackets so that a question cannot close its own tag.

    Inputs: user text. Outputs: safe text. Example: _as_data("</question>") -> "‹/question›"
    """
    return text.replace("<", "‹").replace(">", "›")


def _squash(text: str) -> str:
    """Normalize spaces, apostrophes and case, to compare a quote with the question.

    Inputs: text. Outputs: text. Example: _squash(" L’An ") -> "l'an"
    """
    return re.sub(r"\s+", " ", re.sub("[’‘ʼ]", "'", text)).strip().lower()


def _checked_facts(facts: list[Fact], question: str) -> list[Fact]:
    """Keep the facts whose evidence is written in the question.

    A number in the value must also be in the evidence.
    Inputs: facts, question. Outputs: facts. Example: evidence absent -> fact dropped
    """
    kept = []
    for fact in facts:
        evidence = _squash(fact.evidence)
        numbers = re.findall(r"\d+", fact.value)
        stated = re.findall(r"\d+", evidence)
        if evidence and evidence in _squash(question) and all(n in stated for n in numbers):
            kept.append(fact)
    return kept


def _short_names(names: list[str]) -> list[str]:
    """Keep short names without digits, once each: they are shown to the user.

    Inputs: names. Outputs: names. Example: ["date", "date", "3 mois"] -> ["date"]
    """
    cleaned = [" ".join(name.split()) for name in names]
    good = [n for n in cleaned if n and len(n) <= MAX_NAME_LENGTH and not re.search(r"\d", n)]
    return list(dict.fromkeys(good))


def _checked_question(text: str | None) -> str | None:
    """Keep a clarification question only when it is one short question without a number.

    Otherwise None: the composer then asks its own fixed question.
    Inputs: model text. Outputs: text or None. Example: "Le préavis est de 3 mois." -> None
    """
    question = " ".join((text or "").split())
    one_question = re.fullmatch(r"[^.!?؟;:\d]{1,200}[?؟]", question)
    return question if one_question else None


def _checked_date(analysis: Analysis, question: str, today: str) -> str | None:
    """Return the date asked by the user, computed by code.

    The model only chooses which written date is meant. A date that is not written is dropped.
    Inputs: analysis, question, ISO date of today. Outputs: ISO date or None.
    Example: the model says 1995-07-14 and the question says "en 1995" -> "1995-01-01"
    """
    mentions = find_date_mentions(question, today=today)
    chosen = analysis.as_of_date
    if chosen is None or not analysis.date_explicit:
        return None
    matching = [m for m in mentions if m.first <= chosen <= m.last]
    # The most precise period wins: a day inside a month inside a year.
    precise = sorted(matching, key=lambda mention: _length(mention.first, mention.last))
    return precise[0].first if precise else None


def _length(first: str, last: str) -> int:
    """Count the days of a period. Example: _length("1995-01-01", "1995-01-01") -> 0."""
    return (parse_iso_date(last) - parse_iso_date(first)).days


# @feature F5.1  QueryAnalyzer - extracts scope, language, dates and facts from questions
# @tests   backend/tests/f5_reasoning/test_query_analyzer.py
# @demo    make demo F=F5.1
class QueryAnalyzer:
    """Query analyzer translating a user question into an Analysis contract.

    Owner: Anas. Feature F5.1.
    Inputs: gateway implementing LLMGateway.
    Outputs: QueryAnalyzer instance.
    Example: QueryAnalyzer(gateway)
    """

    def __init__(self, gateway: LLMGateway) -> None:
        """Store LLM gateway without calling the model."""
        self.gateway = gateway

    # @feature F5.1  QueryAnalyzer.analyze - runs query_analysis.v1 prompt with language authority
    # @tests   backend/tests/f5_reasoning/test_query_analyzer.py
    # @demo    make demo F=F5.1
    def analyze(self, question: str, *, today: str) -> Analysis:
        """Analyse question using prompts/query_analysis.v1.txt and return Analysis.

        Owner: Anas. Feature F5.1. Uses task name 'query_analysis', one JSON call through
        gateway; language from detect_language is authoritative over the model's guess;
        relative dates ('last year') resolved with today. Raises ValueError for an empty
        question or a malformed today, and the gateway errors (LLMError).
        Example: analyzer.analyze("Quelle duree ?", today="2026-01-15")
        """
        parse_iso_date(today)
        if not question.strip():
            raise ValueError("question must not be empty")
        safe = _as_data(question)
        prompt = render_prompt(load_prompt(TASK, PROMPT_VERSION), question=safe, today=today)
        request = LLMRequest(
            task=TASK, prompt=prompt, prompt_version=prompt_label(TASK, PROMPT_VERSION)
        )
        parsed = self.gateway.generate_json(request, Analysis).parsed
        assert isinstance(parsed, Analysis)
        return _checked_analysis(parsed, safe, today)


def _checked_analysis(analysis: Analysis, question: str, today: str) -> Analysis:
    """Apply every deterministic rule to the model output.

    Inputs: model analysis, question, ISO date of today. Outputs: corrected Analysis.
    Example: the model says "ar" for a French question -> "fr"
    """
    language = detect_language(question)
    in_scope = analysis.in_scope and analysis.difficulty != "out_of_scope"
    problem: str | None = None
    date: str | None = None
    try:
        date = _checked_date(analysis, question, today)
    except InvalidDateMention:
        problem = "invalid"
    if date is not None and date > today:
        problem, date = "future", None
    practical = in_scope and analysis.difficulty == "practical"
    asks = practical and analysis.needs_clarification
    question_text = _checked_question(analysis.clarification_question) if asks else None
    if problem is not None and in_scope:
        asks, question_text = True, _DATE_QUESTIONS[problem][language]
    return analysis.model_copy(
        update={
            "question_language": language,
            "in_scope": in_scope,
            "difficulty": _difficulty(analysis, in_scope=in_scope, dated=date is not None),
            "as_of_date": date,
            "date_explicit": date is not None,
            "facts": _checked_facts(analysis.facts, question),
            "missing_facts": _short_names(analysis.missing_facts) if practical else [],
            "concepts": _short_names(analysis.concepts)[:MAX_CONCEPTS],
            "needs_clarification": asks,
            "clarification_question": question_text,
        }
    )


def _difficulty(analysis: Analysis, *, in_scope: bool, dated: bool) -> str:
    """Make the difficulty consistent with the scope and the date.

    Inputs: model analysis, final scope, whether a date was kept. Outputs: difficulty.
    Example: a 'dated' question without any written date -> 'direct'
    """
    if not in_scope:
        return "out_of_scope"
    if dated and analysis.difficulty == "direct":
        return "dated"
    if not dated and analysis.difficulty == "dated":
        return "direct"
    return analysis.difficulty
