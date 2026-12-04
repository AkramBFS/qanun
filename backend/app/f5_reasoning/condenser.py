"""Stateless follow-up detection and question condensation for Q0 (Feature F5.1).

The condenser rewrites a context-dependent follow-up message into one standalone question
before Q1 runs. Previous answers are treated strictly as quoted context, never as evidence,
and any number invented by the model triggers deterministic validation failure.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.common.db import connect
from app.common.llm_budget import estimate_tokens
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMRequest
from app.common.models import Turn
from app.common.prompts import load_prompt, prompt_label, render_prompt
from app.common.repository import resolve_article_ref
from app.f5_reasoning.number_extraction import extract_numbers

TASK = "condense_question"
PROMPT_VERSION = 1
MAX_STANDALONE_LENGTH = 400
MAX_WEAK_TOKENS = 8
MAX_HISTORY_TOKENS = 600
MAX_HISTORY_ANSWER_CHARS = 300

SignalStrength = Literal["none", "weak", "strong"]
CondenseMethod = Literal["none", "llm", "deterministic"]

# First-token follow-up markers (lowercased, Latin accents folded, Arabic alefs bare).
FR_START_MARKERS: frozenset[str] = frozenset(
    {
        "et", "mais", "donc", "alors", "sinon", "aussi", "puis", "ensuite", "cependant",
        "pourtant", "toutefois", "pareil", "idem", "cela", "ca", "celui", "celle", "ceux",
        "celles", "ceci", "il", "elle", "ils", "elles", "lui", "leur", "leurs", "son", "sa",
        "ses", "pourquoi", "comment", "quand", "oui", "non",
    }
)  # fmt: skip
AR_START_MARKERS: frozenset[str] = frozenset(
    {
        "و", "وهل", "وما", "وكيف", "ومتى", "ولماذا", "وماذا", "لكن", "ولكن", "اما", "واما",
        "اذن", "ايضا", "كذلك", "هذا", "هذه", "ذلك", "تلك", "هؤلاء", "هو", "هي", "هم", "هن",
        "لماذا", "كيف", "متى", "نعم", "لا", "بالنسبة", "وبالنسبة",
    }
)  # fmt: skip
EN_START_MARKERS: frozenset[str] = frozenset(
    {
        "and", "but", "so", "also", "then", "however", "yet", "still", "it", "its", "they",
        "their", "them", "this", "that", "these", "those", "why", "how", "when", "yes", "no",
    }
)  # fmt: skip
ES_START_MARKERS: frozenset[str] = frozenset(
    {
        "y", "pero", "entonces", "tambien", "ademas", "sino", "eso", "esto", "esa", "esta",
        "esos", "estos", "su", "sus", "ellos", "ellas", "como", "cuando", "si", "no",
    }
)  # fmt: skip
STRONG_START_MARKERS: frozenset[str] = (
    FR_START_MARKERS | AR_START_MARKERS | EN_START_MARKERS | ES_START_MARKERS
)

# Multi-word follow-up phrases matched on folded space-normalized text.
FR_FOLLOW_UP_PHRASES: tuple[str, ...] = (
    "qu en est il", "et pour", "et si", "et dans", "et le", "et la", "et les", "et en",
    "dans ce cas", "en ce cas", "dans cette situation", "dans cette hypothese", "a ce sujet",
    "a propos de cela", "pour cela", "pour ca", "de meme", "meme chose", "cet article",
    "ce texte", "cette loi", "cette regle", "cette duree", "ce delai", "celui ci", "celle ci",
    "ceux ci", "par rapport a", "en plus",
)  # fmt: skip
AR_FOLLOW_UP_PHRASES: tuple[str, ...] = (
    "ماذا عن", "ما حكم ذلك", "في هذه الحالة", "في هذا الصدد", "بهذا الخصوص", "نفس الشيء",
    "هذه المادة", "هذا النص", "هذا القانون", "فيما يخص", "بالنسبة لذلك", "واذا كان",
    "وماذا عن", "وماذا لو",
)  # fmt: skip
EN_FOLLOW_UP_PHRASES: tuple[str, ...] = (
    "what about", "how about", "what if", "in that case", "in this case", "on this point",
    "regarding that", "regarding this", "about that", "about this", "this article",
    "that article", "this rule", "that rule", "this law", "that law", "same thing",
    "as well", "for them", "for it", "what else",
)  # fmt: skip
ES_FOLLOW_UP_PHRASES: tuple[str, ...] = (
    "y si", "que pasa con", "que hay de", "y respecto a", "y sobre", "en ese caso",
    "en este caso", "al respecto", "sobre eso", "sobre esto", "ese articulo", "este articulo",
    "esa regla", "esta regla", "esa ley", "esta ley", "lo mismo", "por que",
)  # fmt: skip
STRONG_FOLLOW_UP_PHRASES: tuple[str, ...] = (
    FR_FOLLOW_UP_PHRASES + AR_FOLLOW_UP_PHRASES + EN_FOLLOW_UP_PHRASES + ES_FOLLOW_UP_PHRASES
)

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
_ARABIC_MARKS_RE = re.compile(r"[\u064b-\u0652\u0640]")


# @feature F5.1  CondensedQuestion - flat JSON schema for follow-up condensation LLM output
# @tests   backend/tests/f5_reasoning/test_condenser.py
# @demo    make demo F=F5.1
class CondensedQuestion(BaseModel):
    """Flat LLM output schema returned by prompts/condense_question.v1.txt.

    Inputs: standalone_question string, is_follow_up boolean, optional short reason.
    Outputs: validated CondensedQuestion instance (JSON schema <= 800 chars).
    Example: CondensedQuestion(standalone_question='Fake?', is_follow_up=True)
    """

    model_config = ConfigDict(extra="ignore")

    standalone_question: str
    is_follow_up: bool
    reason: str = ""


# @feature F5.1  CondenseResult - immutable outcome of QuestionCondenser.condense
# @tests   backend/tests/f5_reasoning/test_condenser.py
# @demo    make demo F=F5.1
@dataclass(frozen=True)
class CondenseResult:
    """Result returned by QuestionCondenser.condense for Q0 trace and pipeline routing.

    Inputs: standalone_question, follow_up flag, method ('none'|'llm'|'deterministic'), note.
    Outputs: frozen CondenseResult instance.
    Example: CondenseResult(standalone_question='Fake?', follow_up=False, method='none')
    """

    standalone_question: str
    follow_up: bool
    method: CondenseMethod
    note: str = ""


def _as_data(text: str) -> str:
    """Neutralize angle brackets so quoted history or user input cannot close XML tags."""
    return text.replace("<", "‹").replace(">", "›")


def _fold_for_markers(text: str) -> str:
    """Fold case, Latin diacritics, apostrophes, and Arabic alefs/tashkeel for matching."""
    nfd = unicodedata.normalize("NFD", text.lower())
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    nfc = unicodedata.normalize("NFC", stripped)
    nfc = _ARABIC_MARKS_RE.sub("", re.sub("[أإآ]", "ا", nfc))
    return " ".join(_WORD_RE.findall(nfc))


def _cut_at_space(text: str, limit: int = MAX_STANDALONE_LENGTH) -> str:
    """Cut text to at most limit characters, breaking at the last space when possible."""
    if len(text) <= limit:
        return text
    clipped = text[:limit]
    space_idx = clipped.rfind(" ")
    return clipped[:space_idx].rstrip() if space_idx > 0 else clipped


# @feature F5.1  detect_follow_up_signal - classifies message dependency on conversation history
# @tests   backend/tests/f5_reasoning/test_condenser.py
# @demo    make demo F=F5.1
def detect_follow_up_signal(message: str, history: Sequence[Turn]) -> SignalStrength:
    """Classify whether message strongly, weakly, or not at all depends on history.

    Inputs: raw user message and ordered previous Turn records (oldest first).
    Outputs: 'strong', 'weak', or 'none'.
    Example: detect_follow_up_signal('What about executives?', [prev_turn]) -> 'strong'
    """
    if not history:
        return "none"
    if history[-1].answer_status == "needs_clarification":
        return "strong"
    folded = _fold_for_markers(message)
    tokens = folded.split()
    if not tokens:
        return "none"
    if tokens[0] in STRONG_START_MARKERS:
        return "strong"
    padded = f" {folded} "
    if any(f" {phrase} " in padded for phrase in STRONG_FOLLOW_UP_PHRASES):
        return "strong"
    if len(tokens) <= MAX_WEAK_TOKENS:
        return "weak"
    return "none"


def _format_turn(turn: Turn, *, answer_limit: int = MAX_HISTORY_ANSWER_CHARS) -> str:
    """Render one Turn in oldest-first French context format with capped answer length."""
    q_text = _as_data(turn.standalone_question or turn.question)
    lines = [f"Q : {q_text}", f"Statut : {turn.answer_status}"]
    if turn.clarification_question:
        lines.append(f"Demande de précision : {_as_data(turn.clarification_question)}")
    if turn.short_answer and answer_limit > 0:
        lines.append(f"R : {_as_data(turn.short_answer[:answer_limit])}")
    if turn.cited_refs:
        lines.append(f"Refs : {', '.join(_as_data(ref) for ref in turn.cited_refs)}")
    return "\n".join(lines)


# @feature F5.1  history_block - renders oldest-first conversation context within a token budget
# @tests   backend/tests/f5_reasoning/test_condenser.py
# @demo    make demo F=F5.1
def history_block(history: Sequence[Turn], max_tokens: int = MAX_HISTORY_TOKENS) -> str:
    """Format conversation history oldest-first while respecting an estimate_tokens budget.

    Drops oldest turns until the block fits within max_tokens; always keeps the last turn,
    truncating its answer excerpt if needed.
    Inputs: sequence of Turn objects and token budget (default 600).
    Outputs: formatted multi-line string (empty string if history is empty).
    Example: history_block([Turn(question='Fake?', answer_status='answered')])
    """
    if not history:
        return ""
    kept = list(history)
    rendered = "\n\n".join(_format_turn(turn) for turn in kept)
    while len(kept) > 1 and estimate_tokens(rendered) > max_tokens:
        kept.pop(0)
        rendered = "\n\n".join(_format_turn(turn) for turn in kept)
    if estimate_tokens(rendered) <= max_tokens:
        return rendered
    last = kept[-1]
    limit = min(len(last.short_answer), MAX_HISTORY_ANSWER_CHARS)
    while limit > 0 and estimate_tokens(rendered) > max_tokens:
        limit = max(0, limit - 40)
        rendered = _format_turn(last, answer_limit=limit)
    return rendered


def _resolved_cited_refs(history: Sequence[Turn], db_path: Path | None) -> list[str]:
    """Return cited_refs from history that resolve to an existing article in db_path."""
    refs = list(dict.fromkeys(ref for turn in history for ref in turn.cited_refs))
    if not refs or db_path is None or not db_path.is_file():
        return []
    try:
        with closing(connect(db_path)) as conn:
            return [ref for ref in refs if resolve_article_ref(conn, ref) is not None]
    except Exception:
        return []


def _allowed_numbers(message: str, history: Sequence[Turn], db_path: Path | None) -> set[str]:
    """Collect number/date tokens allowed in a condensed standalone question.

    Allowed sources: current message, previous user questions, and resolvable cited_refs.
    Explicitly excludes short_answer and clarification_question to prevent forged facts.
    """
    allowed: set[str] = set(extract_numbers(message))
    for turn in history:
        allowed.update(extract_numbers(turn.question))
    for ref in _resolved_cited_refs(history, db_path):
        allowed.update(extract_numbers(ref))
    return allowed


def _deterministic_merge(message: str, history: Sequence[Turn]) -> str:
    """Merge the previous turn question with message, collapsing whitespace to <= 400 chars."""
    prev = history[-1]
    base = (
        prev.question
        if prev.answer_status == "needs_clarification"
        else (prev.standalone_question or prev.question)
    )
    collapsed = " ".join(f"{base} {message}".split())
    return _cut_at_space(collapsed, MAX_STANDALONE_LENGTH)


def _validate_rewrite(
    parsed: CondensedQuestion,
    message: str,
    history: Sequence[Turn],
    db_path: Path | None,
) -> tuple[CondenseResult | None, str]:
    """Validate LLM CondensedQuestion; return (result, '') if accepted else (None, reason)."""
    if not parsed.is_follow_up:
        note = parsed.reason.strip() or "model marked standalone"
        return CondenseResult(message, False, "llm", note), ""
    raw = parsed.standalone_question
    if not raw or not raw.strip():
        return None, "empty rewrite"
    if "\n" in raw or "\r" in raw:
        return None, "multiline rewrite"
    cleaned = " ".join(raw.split())
    if len(cleaned) > MAX_STANDALONE_LENGTH:
        return None, "rewrite exceeds 400 chars"
    allowed = _allowed_numbers(message, history, db_path)
    invented = sorted({tok for tok in extract_numbers(cleaned) if tok not in allowed})
    if invented:
        return None, f"invented numbers: {', '.join(invented)}"
    return CondenseResult(cleaned, True, "llm", parsed.reason.strip()), ""


# @feature F5.1  QuestionCondenser - turns follow-up messages into standalone questions
# @tests   backend/tests/f5_reasoning/test_condenser.py
# @demo    make demo F=F5.1
class QuestionCondenser:
    """Condense context-dependent follow-up messages into standalone questions before Q1.

    Owner: Lead. Feature F5.1.
    Inputs: optional LLMGateway, use_llm flag (real mode), optional SQLite db_path.
    Outputs: CondenseResult without ever raising exceptions.
    Example: QuestionCondenser(gateway, use_llm=False).condense('And part-time?', history)
    """

    def __init__(
        self,
        gateway: LLMGateway | None = None,
        *,
        use_llm: bool = True,
        db_path: Path | None = None,
    ) -> None:
        """Store gateway, LLM mode toggle, and optional database path for ref validation."""
        self.gateway = gateway
        self.use_llm = use_llm
        self.db_path = db_path if db_path is not None else getattr(gateway, "_db_path", None)

    def _fallback(
        self, message: str, history: Sequence[Turn], signal: SignalStrength, reason: str
    ) -> CondenseResult:
        """Apply deterministic merge for strong signals; keep weak signals unchanged."""
        if signal == "strong":
            merged = _deterministic_merge(message, history)
            return CondenseResult(merged, True, "deterministic", reason)
        note = "weak signal, no model" if not reason else f"weak signal, {reason}"
        return CondenseResult(message, False, "none", note)

    # @feature F5.1  QuestionCondenser.condense - rewrites one follow-up message safely
    # @tests   backend/tests/f5_reasoning/test_condenser.py
    # @demo    make demo F=F5.1
    def condense(
        self,
        message: str,
        history: Sequence[Turn],
        *,
        db_path: Path | None = None,
    ) -> CondenseResult:
        """Condense message using history when a follow-up signal is present; never raises.

        Inputs: normalized user message, ordered Turn history, optional db_path override.
        Outputs: CondenseResult with standalone_question, follow_up, method, and note.
        Example: condenser.condense('What about executives?', [prev_turn])
        """
        signal = detect_follow_up_signal(message, history)
        if signal == "none":
            return CondenseResult(message, False, "none", "")
        if not self.use_llm or self.gateway is None:
            reason = "no model" if signal == "strong" else ""
            return self._fallback(message, history, signal, reason)
        active_db = db_path if db_path is not None else self.db_path
        try:
            prompt = render_prompt(
                load_prompt(TASK, PROMPT_VERSION),
                history=history_block(history),
                message=_as_data(message),
            )
            request = LLMRequest(
                task=TASK,
                prompt=prompt,
                temperature=0.0,
                prompt_version=prompt_label(TASK, PROMPT_VERSION),
            )
            parsed = self.gateway.generate_json(request, CondensedQuestion).parsed
            assert isinstance(parsed, CondensedQuestion)
        except Exception as exc:
            return self._fallback(message, history, signal, type(exc).__name__)
        result, fail_reason = _validate_rewrite(parsed, message, history, active_db)
        if result is not None:
            return result
        return self._fallback(message, history, signal, fail_reason)
