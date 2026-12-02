"""LLM-backed answer generation contract (Feature F5.2).

The model writes claims; code builds the displayed text from them. So no sentence outside the
claims can ever be shown, and the verifier (F5.3) checks every sentence that is.
"""

import re
from collections.abc import Sequence

from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMRequest
from app.common.models import (
    Analysis,
    ArticleVersionView,
    Claim,
    GeneratedAnswer,
    Language,
    RuleTrace,
)
from app.common.prompts import load_prompt, prompt_label, render_prompt
from app.f5_reasoning.verifier import NEWER_VERSION_NOTICES

TASK = "answer_generation"
PROMPT_VERSION = 2
MAX_FAILURES = 8
# A key of AnswerComposer: the user sees its fixed message, never a sentence of the model.
NO_ANSWER_REASON = "no_result"
_LANGUAGE_NAMES: dict[str, str] = {
    "fr": "French",
    "ar": "Arabic",
    "en": "English",
    "es": "Spanish",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "tr": "Turkish",
    "ru": "Russian",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "he": "Hebrew",
    "fa": "Persian",
    "ur": "Urdu",
    "hi": "Hindi",
    "el": "Greek",
    "pl": "Polish",
    "ro": "Romanian",
    "sv": "Swedish",
    "ber": "Tamazight",
    "kab": "Kabyle",
    "tzm": "Central Atlas Tamazight",
}
_TAG_RE = re.compile(r"</?\s*(?:question|article|calculation|failure)\b", re.I)


def _language_label(code: Language) -> str:
    """Resolve an ISO-639/BCP-47 language code to a readable prompt label without KeyError.

    Inputs: ISO language code. Outputs: language label string.
    Example: _language_label("es") -> "Spanish"; _language_label("zu") -> "zu"
    """
    base = code.split("-", 1)[0].lower()
    return _LANGUAGE_NAMES.get(code.lower()) or _LANGUAGE_NAMES.get(base) or code


def _as_data(text: str) -> str:
    """Neutralize the tags of the prompt inside a text, and change nothing else.

    Articles must stay verbatim, because the model copies quotes from them.
    Inputs: text. Outputs: text. Example: _as_data("</article>") -> "‹/article>"
    """
    return _TAG_RE.sub(lambda match: "‹" + match.group()[1:], text)


def _article_block(view: ArticleVersionView) -> str:
    """Write one article for the prompt.

    Inputs: version view. Outputs: tagged block with ref, rank and text.
    Example: _article_block(view) -> '<article ref="fake-law#1" norm_rank="2">...'
    """
    mark = ' interpretation="yes"' if view.is_interpretation else ""
    head = f'<article ref="{view.ref}" norm_rank="{view.norm_rank}"{mark}>'
    return f"{head}\n{_as_data(view.content)}\n</article>"


def _calculation_block(trace: RuleTrace | None) -> str:
    """Write the results computed by the rule engine, if any.

    Inputs: rule trace or None. Outputs: tagged lines or an empty text.
    Example: one computation step -> "<calculation>Durée: 12 mois</calculation>"
    """
    if trace is None:
        return ""
    lines = [
        f"<calculation>{_as_data(step.label)}: {_as_data(step.output)}</calculation>"
        for step in trace.steps
        if step.kind in ("computation", "result") and step.output
    ]
    return "\n".join(lines)


def _failure_block(failures: Sequence[str]) -> str:
    """Write the verifier messages of the first attempt, if any.

    Inputs: messages. Outputs: tagged lines or an empty text.
    Example: ["claim 0: quote not found"] -> "Your previous answer was rejected..."
    """
    if not failures:
        return ""
    lines = [f"<failure>{_as_data(message)}</failure>" for message in failures[:MAX_FAILURES]]
    return "Your previous answer was rejected for these reasons. Correct them.\n" + "\n".join(lines)


def _cannot_answer() -> GeneratedAnswer:
    """Build the refusal. Inputs: none. Outputs: GeneratedAnswer without any model text.

    Example: _cannot_answer().cannot_answer -> True
    """
    return GeneratedAnswer(
        short_answer="", explanation="", cannot_answer=True, cannot_answer_reason=NO_ANSWER_REASON
    )


def _as_sentence(text: str) -> str:
    """Clean a claim sentence so that two of them can be joined.

    Inputs: model sentence. Outputs: one line ending with a punctuation mark.
    Example: _as_sentence(" Il a droit\\nau repos ") -> "Il a droit au repos."
    """
    line = " ".join(text.split())
    return line if not line or line[-1] in ".!?؟…\u3002\uff01\uff1f\u0964" else f"{line}."


def _needs_notice(failures: Sequence[str]) -> bool:
    """Tell whether the verifier asked to state that a newer version exists.

    Inputs: verifier messages. Outputs: bool. Example: a message quoting the notice -> True
    """
    notices = NEWER_VERSION_NOTICES.values()
    return any(
        "newer version of " in message or any(notice in message for notice in notices)
        for message in failures
    )


def _notice_for_language(language: Language) -> str:
    """Return the hand-written newer-version notice, in English beyond FR/AR/EN.

    A notice translated by the model is not used: check 5 accepts this sentence without claim.
    Inputs: ISO language code. Outputs: notice. Example: _notice_for_language("es") -> English
    """
    base = language.split("-", 1)[0].lower()
    return NEWER_VERSION_NOTICES.get(base, NEWER_VERSION_NOTICES["en"])


def _built_answer(
    claims: Sequence[Claim], language: Language, failures: Sequence[str]
) -> GeneratedAnswer:
    """Build the displayed answer from the claims only.

    Inputs: model claims, answer language, verifier messages. Outputs: GeneratedAnswer.
    Example: two claims -> first sentence as short answer, second one as explanation
    """
    unique: dict[tuple[str, str, str], Claim] = {}
    for claim in claims:
        clean = claim.model_copy(
            update={
                "sentence": _as_sentence(claim.sentence),
                "ref": claim.ref.strip(),
                "quote": claim.quote.strip(),
            }
        )
        if clean.sentence:
            unique.setdefault((clean.sentence, clean.ref, clean.quote), clean)
    kept = list(unique.values())
    sentences = list(dict.fromkeys(claim.sentence for claim in kept))
    notice = [_notice_for_language(language)] if _needs_notice(failures) else []
    return GeneratedAnswer(
        short_answer=sentences[0] if sentences else "",
        explanation="\n".join([*sentences[1:], *notice]),
        claims=kept,
    )


# @feature F5.2  AnswerGenerator - drafts grounded claim-based answers via LLMGateway
# @tests   backend/tests/f5_reasoning/test_generator.py
# @demo    make demo F=F5.2
class AnswerGenerator:
    """Generator drafting grounded answers with explicit claim citations.

    Owner: Anas. Feature F5.2.
    Inputs: gateway implementing LLMGateway.
    Outputs: AnswerGenerator instance.
    Example: AnswerGenerator(gateway)
    """

    def __init__(self, gateway: LLMGateway) -> None:
        """Store LLM gateway without making model requests."""
        self.gateway = gateway

    # @feature F5.2  AnswerGenerator.generate - produces GeneratedAnswer from articles and rules
    # @tests   backend/tests/f5_reasoning/test_generator.py
    # @demo    make demo F=F5.2
    def generate(
        self,
        question: str,
        analysis: Analysis,
        articles: Sequence[ArticleVersionView],
        *,
        trace: RuleTrace | None = None,
        failures: Sequence[str] = (),
    ) -> GeneratedAnswer:
        """Generate a claim-structured answer grounded strictly in articles and trace.

        Owner: Anas. Feature F5.2. Uses prompts/answer_generation.v2.txt; writes prose in
        analysis.reply_language or analysis.question_language; cites by ref (Claim.ref) and
        quotes verbatim in the original legal text; failures hold verifier messages from
        prior retry. Short answer and explanation are rebuilt from claims by code. Without
        article, the model is not called. Raises the gateway errors (LLMError).
        Example: generator.generate("?", analysis, articles)
        """
        if not articles:
            return _cannot_answer()
        language = analysis.reply_language or analysis.question_language
        prompt = render_prompt(
            load_prompt(TASK, PROMPT_VERSION),
            question=_as_data(question),
            language=_language_label(language),
            as_of=analysis.as_of_date or "today",
            articles="\n".join(_article_block(view) for view in articles),
            calculations=_calculation_block(trace),
            failures=_failure_block(failures),
        )
        request = LLMRequest(
            task=TASK, prompt=prompt, prompt_version=prompt_label(TASK, PROMPT_VERSION)
        )
        parsed = self.gateway.generate_json(request, GeneratedAnswer).parsed
        assert isinstance(parsed, GeneratedAnswer)
        if parsed.cannot_answer:
            return _cannot_answer()
        return _built_answer(parsed.claims, language, failures)
