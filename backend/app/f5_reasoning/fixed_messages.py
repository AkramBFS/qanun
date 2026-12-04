"""Hand-written FR/AR/EN and cached LLM-localized fixed notices (Features F5.5-F5.6)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from pydantic import BaseModel, ConfigDict

from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMError, LLMRequest
from app.common.models import Language
from app.common.prompts import load_prompt, prompt_label, render_prompt

TASK = "translate_fixed_messages"
PROMPT_VERSION = 1

ENGLISH_FALLBACK_NOTE = (
    "Fixed notices are shown in English because translation into {language} was unavailable."
)


# @feature F5.6  FixedMessagesBundle - schema for localized fixed notices and disclaimers
# @tests   backend/tests/f5_reasoning/test_confidence_composer.py
# @demo    make demo F=F5.6
class FixedMessagesBundle(BaseModel):
    """Structured bundle of fixed user-facing notices (refusals, disclaimers, dates, conflicts).

    Owner: Lead. Feature F5.6.
    Inputs: localized strings for every fixed system notice.
    Outputs: validated FixedMessagesBundle instance.
    Example: get_handwritten_messages("en").disclaimer
    """

    model_config = ConfigDict(extra="ignore")

    refusal_no_result: str
    refusal_threshold: str
    refusal_out_of_scope: str
    retrieval_only: str
    disclaimer: str
    snapshot_note: str
    interpretation_note: str
    unverified: str
    newer_version_notice: str
    clarification_default: str
    clarification_with_facts: str
    conflict_note: str
    date_invalid: str
    date_future: str


# Existing French and Arabic wording MUST stay byte-for-byte unchanged.
_HANDWRITTEN: dict[str, FixedMessagesBundle] = {
    "fr": FixedMessagesBundle(
        refusal_no_result="Je ne trouve pas de règle correspondante dans le corpus.",
        refusal_threshold=(
            "Les résultats sont trop éloignés de la question pour répondre avec fiabilité."
        ),
        refusal_out_of_scope=(
            "Cette question est hors du périmètre du corpus (droit du travail algérien)."
        ),
        retrieval_only=(
            "Le modèle n’est pas disponible : "
            "voici les articles les plus proches de votre question."
        ),
        disclaimer="Information uniquement, ce n’est pas un conseil juridique.",
        snapshot_note="Texte consolidé : la rédaction antérieure au {date} n’est pas connue.",
        interpretation_note=(
            "Une circulaire est une interprétation de l’administration, pas une règle de droit."
        ),
        unverified="Le texte généré n’a pas pu être vérifié : il n’est pas affiché.",
        newer_version_notice="Une version plus récente d'un article cité existe.",
        clarification_default=(
            "Pouvez-vous préciser votre situation pour que je puisse répondre ?"
        ),
        clarification_with_facts=("Pouvez-vous préciser les informations suivantes : {facts} ?"),
        conflict_note="Hiérarchie des normes : {higher} prévaut sur {lower} ({reason}).",
        date_invalid="La date indiquée n'existe pas. Pouvez-vous la corriger ?",
        date_future="La date indiquée est dans le futur. Pouvez-vous la corriger ?",
    ),
    "ar": FixedMessagesBundle(
        refusal_no_result="لا أجد قاعدة مطابقة في النصوص المتوفرة.",
        refusal_threshold="النتائج بعيدة جدا عن السؤال للإجابة بثقة.",
        refusal_out_of_scope="هذا السؤال خارج نطاق النصوص المتوفرة (قانون العمل الجزائري).",
        retrieval_only="النموذج غير متاح حاليا: هذه أقرب المواد إلى سؤالك.",
        disclaimer="هذه معلومات وليست استشارة قانونية.",
        snapshot_note="نص موحد: الصياغة قبل {date} غير معروفة.",
        interpretation_note="المنشور تفسير إداري وليس قاعدة قانونية ملزمة.",
        unverified="لم يتم التحقق من النص المولد، لذلك لا يُعرض.",
        newer_version_notice="توجد نسخة أحدث من مادة مذكورة.",
        clarification_default="هل يمكنك توضيح وضعيتك حتى أتمكن من الإجابة؟",
        clarification_with_facts="هل يمكنك توضيح المعلومات التالية: {facts}؟",
        conflict_note="تعارض نصوص: {higher} يعلو على {lower} ({reason}).",
        date_invalid="التاريخ المذكور غير موجود. هل يمكنك تصحيحه؟",
        date_future="التاريخ المذكور في المستقبل. هل يمكنك تصحيحه؟",
    ),
    "en": FixedMessagesBundle(
        refusal_no_result="I cannot find a matching rule in the available corpus.",
        refusal_threshold=(
            "The retrieved articles are too far from the question to answer reliably."
        ),
        refusal_out_of_scope=(
            "This question is outside the scope of the available corpus (Algerian labour law)."
        ),
        retrieval_only=(
            "The model is unavailable: here are the articles closest to your question."
        ),
        disclaimer="Information only, not legal advice.",
        snapshot_note="Consolidated text: wording prior to {date} is unknown.",
        interpretation_note=(
            "A circular is an administrative interpretation, not a binding rule of law."
        ),
        unverified="The generated text could not be verified, so it is not displayed.",
        newer_version_notice="A newer version of a cited article exists.",
        clarification_default="Could you clarify your situation so that I can answer?",
        clarification_with_facts="Could you clarify the following information: {facts}?",
        conflict_note="Hierarchy of norms: {higher} prevails over {lower} ({reason}).",
        date_invalid="The date mentioned does not exist. Could you correct it?",
        date_future="The date mentioned is in the future. Could you correct it?",
    ),
}

_REQUIRED_PLACEHOLDERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("snapshot_note", ("{date}",)),
    ("clarification_with_facts", ("{facts}",)),
    ("conflict_note", ("{higher}", "{lower}", "{reason}")),
)

_ACTIVE_BUNDLE: ContextVar[tuple[str, FixedMessagesBundle, bool] | None] = ContextVar(
    "jurideazor_fixed_messages", default=None
)


def _base_lang(language: Language) -> str:
    """Return lowercase primary ISO subtag for a language code."""
    return language.split("-", 1)[0].lower()


def _valid_bundle(bundle: FixedMessagesBundle) -> bool:
    """Verify every field is non-empty and required format placeholders were preserved."""
    data = bundle.model_dump()
    if any(not isinstance(val, str) or not val.strip() for val in data.values()):
        return False
    for field, placeholders in _REQUIRED_PLACEHOLDERS:
        if any(token not in data[field] for token in placeholders):
            return False
    return True


# @feature F5.6  get_handwritten_messages - returns hand-written FR/AR/EN fixed notices
# @tests   backend/tests/f5_reasoning/test_confidence_composer.py
# @demo    make demo F=F5.6
def get_handwritten_messages(language: Language) -> FixedMessagesBundle | None:
    """Return the hand-written FixedMessagesBundle for fr, ar, or en (or None for others).

    Owner: Lead. Feature F5.6.
    Inputs: ISO language code.
    Outputs: FixedMessagesBundle for fr/ar/en, else None.
    Example: get_handwritten_messages("en").disclaimer
    """
    return _HANDWRITTEN.get(_base_lang(language))


# @feature F5.6  resolve_fixed_messages - resolves or translates fixed notices via LLMGateway
# @tests   backend/tests/f5_reasoning/test_confidence_composer.py
# @demo    make demo F=F5.6
def resolve_fixed_messages(
    language: Language,
    *,
    gateway: LLMGateway | None = None,
) -> tuple[FixedMessagesBundle, bool]:
    """Return (FixedMessagesBundle, used_english_fallback) for any language code.

    FR, AR, and EN return hand-written strings with zero LLM calls. Other languages are
    translated once from English through LLMGateway (cached, counted, offline-replayable),
    falling back to English with used_english_fallback=True when unavailable.
    Inputs: ISO language code, optional LLMGateway.
    Outputs: (FixedMessagesBundle, used_english_fallback).
    Example: resolve_fixed_messages("en") -> (en_bundle, False)
    """
    direct = get_handwritten_messages(language)
    if direct is not None:
        return direct, False
    if gateway is None:
        return _HANDWRITTEN["en"], True
    source_json = json.dumps(_HANDWRITTEN["en"].model_dump(), ensure_ascii=False, indent=2)
    prompt = render_prompt(
        load_prompt(TASK, PROMPT_VERSION),
        target_language=language,
        source_json=source_json,
    )
    req = LLMRequest(task=TASK, prompt=prompt, prompt_version=prompt_label(TASK, PROMPT_VERSION))
    try:
        parsed = gateway.generate_json(req, FixedMessagesBundle).parsed
    except LLMError:
        return _HANDWRITTEN["en"], True
    if isinstance(parsed, FixedMessagesBundle) and _valid_bundle(parsed):
        return parsed, False
    return _HANDWRITTEN["en"], True


# @feature F5.6  active_fixed_messages - reads scoped localized bundle or hand-written default
# @tests   backend/tests/f5_reasoning/test_confidence_composer.py
# @demo    make demo F=F5.6
def active_fixed_messages(language: Language) -> tuple[FixedMessagesBundle, bool]:
    """Return the active scoped FixedMessagesBundle for language, else hand-written/English.

    Owner: Lead. Feature F5.6.
    Inputs: ISO language code.
    Outputs: (FixedMessagesBundle, used_english_fallback).
    Example: active_fixed_messages("fr") -> (fr_bundle, False)
    """
    scoped = _ACTIVE_BUNDLE.get()
    if scoped is not None and scoped[0].lower() == language.lower():
        return scoped[1], scoped[2]
    direct = get_handwritten_messages(language)
    if direct is not None:
        return direct, False
    return _HANDWRITTEN["en"], True


# @feature F5.6  using_fixed_messages - scopes a localized notice bundle to one pipeline turn
# @tests   backend/tests/f5_reasoning/test_confidence_composer.py
# @demo    make demo F=F5.6
@contextmanager
def using_fixed_messages(
    language: Language,
    bundle: FixedMessagesBundle,
    *,
    english_fallback: bool = False,
) -> Iterator[None]:
    """Temporarily bind a resolved FixedMessagesBundle for the current execution context.

    Owner: Lead. Feature F5.6.
    Inputs: language code, resolved bundle, english_fallback flag.
    Outputs: context manager resetting the ContextVar on exit.
    Example: with using_fixed_messages("es", es_bundle): ...
    """
    token = _ACTIVE_BUNDLE.set((language, bundle, english_fallback))
    try:
        yield
    finally:
        _ACTIVE_BUNDLE.reset(token)
