"""Amendment text parsing contract (Feature F3.1)."""

import re
from dataclasses import dataclass, field
from typing import Literal

from app.common.models import AmendmentOperation
from app.common.temporal import parse_iso_date
from app.f3_versions.amendment_text import (
    MASK,
    NUMBER,
    clean_text,
    find_effective_dates,
    find_laws,
    is_complete_wording,
    mask_quotes,
    normalize_number,
    split_new_articles,
)

Kind = Literal["modify", "insert", "abrogate", "complete"]

# Confidence is a fixed table: it never comes from a model.
CONFIDENCE_CLEAR = 1.0
CONFIDENCE_CONTEXT = 0.7  # the law is not named in the sentence, or the date is ambiguous
CONFIDENCE_DOUBT = 0.3  # wording not printed in full, partial change, or number range

_PARTICIPLE = (
    r"(?:modifi|compl[ée]t|abrog|remplac|r[ée]dig|libell|ins[ée]r|ajout|cr[ée]|institu|introdui"
    r"|supprim)(?:[ée]e?s?|te?s?)"
)
_LINK = r"(?:\s*,\s*|\s+et\s+|\s*,?\s*ainsi\s+que\s+)"
# "est modifié et complété": a participle alone ("modifiée et complétée, relative à") is only
# a description of the law, so the verb "être" is required.
_PASSIVE_RE = re.compile(
    r"(?<!n')\b(?:est|sont|sera|seront|demeure(?:nt)?)\s+(?:et\s+demeure(?:nt)?\s+)?"
    rf"(?:(?:\w+ment|ainsi|désormais|aussi)\s+)?(?P<verbs>{_PARTICIPLE}(?:{_LINK}{_PARTICIPLE})*)"
    r"\b",
    re.I,
)
_ACTIVE_RE = re.compile(r"\b(?P<verbs>abrog(?:e|ent)|abroge)\b", re.I)
_LIST_ITEM = rf"{NUMBER}(?:\s*\([^)]*\))?"
_GROUP_RE = re.compile(
    rf"\b(?:articles?|art\.)\s+(?P<list>{_LIST_ITEM}"
    rf"(?:\s*(?:,?\s*\bet\b|,?\s*\bou\b|,?\s*ainsi\s+que|,|\bà\b)\s*(?:l'article\s+)?{_LIST_ITEM})*)",
    re.I,
)
_RANGE_RE = re.compile(rf"(?P<first>{NUMBER})(?:\s+à\s+(?P<last>{NUMBER}))?", re.I)
_PROVISION_RE = re.compile(
    rf"^[ ]*Art(?:icle)?[ ]*\.?[ ]*{NUMBER}[ ]*\.?[ ]*[‐-―:-]+[ ]*", re.I | re.M
)
# Groups after these words locate something or state a limit; they are not changed.
_NOT_TARGET_RE = re.compile(
    r"(?:contraires?\s+(?:à|aux)|après|avant|entre|[àa]\s+la\s+suite\s+de|conformément\s+(?:à|aux)|en\s+application\s+de"
    r"|en\s+vertu\s+de|au\s+sens\s+de|prévue?s?\s+(?:à|par|aux)|visée?s?\s+(?:à|par|aux)"
    r"|énoncée?s?\s+(?:à|par|aux)|citée?s?\s+(?:à|par|aux)|mentionnée?s?\s+(?:à|par|aux)"
    r"|sous\s+réserve\s+de|[àa]\s+l'exception\s+de|[àa]\s+l'exclusion\s+de|sauf|hormis|excepté)"
    r"\s*(?:s\s+|les?\s+|la\s+|l'|des?\s+|du\s+)*"
    r"(?:(?:dispositions?|alinéas?)\s+(?:de\s+l'|des?\s+|du\s+)?)?(?:l')?$",
    re.I,
)
# "modifiée par les dispositions des articles 2 et 3": these articles make the change.
_AGENT_RE = re.compile(
    r"par\s+(?:les?\s+)?(?:dispositions\s+)?(?:l'|de\s+l'|des\s+|les\s+)?\s*$", re.I
)
_NEW_ARTICLE_RE = re.compile(
    r"(?:\bpar\s+(?:l'|les)|\b(?:un(?:\s+nouvel)?|des|deux|trois|quatre|cinq|six|sept|huit))"
    r"(?:\s+nouveaux)?\s*$",
    re.I,
)
_PARTIAL_RE = re.compile(
    r"\balinéas?\b|\bparagraphes?\b|\btirets?\b|\bphrases?\b|\bmots?\b|\btermes?\b"
    r"|\bpoints?\b|\bin\s+fine\b|\bexpressions?\b",
    re.I,
)
_ADDED_PARAGRAPH_RE = re.compile(
    r"complétée?s?\s+(?:in\s+fine\s+)?par\s+(?:un|deux|trois|quatre|des|les)\s+"
    r"(?:nouve(?:l|au|aux)\s+)?(?:dernier\s+)?(?:alinéas?|paragraphes?)\b"
    r"|ajoutée?s?\s[^.;]*?\bun\s+(?:nouvel\s+|dernier\s+)?(?:alinéa|paragraphe)\b",
    re.I,
)
_POSITION_RE = re.compile(
    r"\b(?:après|avant|entre)\b|alinéas?\s+\d|\d+\s*(?:er|ème|e)\s+alinéa|\(\s*alinéa", re.I
)
_SENTENCE_END_RE = re.compile(
    rf"(?<!\bart)(?<!\bn)\.\s+(?=[A-ZÀ-Ý])|;\s+(?=[A-ZÀ-Ý])|(?<={MASK})[\s.;,]*\s(?=[A-ZÀ-Ý])"
)


@dataclass
class _Sentence:
    """One sentence of the amending text, outside quotes.

    Inputs: masked text, verbatim text, quoted passages. Outputs: _Sentence instance.
    Example: _Sentence("L'article 5 est abrogé", "L'article 5 est abrogé", [])
    """

    masked: str
    raw: str
    quotes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Target:
    """One article that a sentence changes.

    Inputs: article number, doubt flag for a number range, law key or None when not named.
    Outputs: _Target instance. Example: _Target("5", False, "loi-00-99")
    """

    number: str
    from_range: bool
    law: str | None


def _split_sentences(text: str) -> list[_Sentence]:
    """Split clean text into provisions, then sentences, keeping quotes with their sentence.

    Inputs: clean text. Outputs: sentences without their own "Art. 2. —" header.
    Example: len(_split_sentences("Art. 1. — A est b. C est d.")) -> 2
    """
    masked, quotes = mask_quotes(text)
    cuts = {0, len(text)}
    for match in _PROVISION_RE.finditer(masked):
        cuts.update((match.start(), match.end()))
    headers = {match.start() for match in _PROVISION_RE.finditer(masked)}
    cuts.update(match.end() for match in _SENTENCE_END_RE.finditer(masked))
    ordered = sorted(cuts)
    sentences = []
    for start, end in zip(ordered, ordered[1:], strict=False):
        if start in headers or not text[start:end].strip():
            continue
        inside = [body for first, _, body in quotes if start <= first < end]
        sentences.append(_Sentence(masked[start:end], text[start:end].strip(), inside))
    return sentences


def _expand_list(raw: str) -> list[tuple[str, bool]]:
    """Expand a list of article numbers.

    Only "5 à 8" and "73-1 à 73-6" are expanded; numbers from a range are marked as doubtful,
    because the text does not say whether "6 bis" belongs to it.
    Inputs: list text. Outputs: (number, from_range) pairs, without duplicates.
    Example: _expand_list("3, 5 à 6") -> [("3", False), ("5", True), ("6", True)]
    """
    found: dict[str, bool] = {}
    raw = re.sub(r"\([^)]*\)", "", raw)
    for match in _RANGE_RE.finditer(raw):
        first = normalize_number(match["first"])
        if match["last"] is None:
            found.setdefault(first, False)
            continue
        last = normalize_number(match["last"])
        for number in _range_numbers(first, last):
            found[number] = True
    return list(found.items())


def _range_numbers(first: str, last: str) -> list[str]:
    """List the numbers from first to last, or both ends when the range is not simple.

    Inputs: canonical numbers. Outputs: numbers. Example: ("73-1", "73-3") -> three numbers
    """
    start, end = (re.fullmatch(r"(\d+-)?(\d+)", number) for number in (first, last))
    if start and end and start[1] == end[1] and int(start[2]) <= int(end[2]):
        prefix = start[1] or ""
        return [f"{prefix}{value}" for value in range(int(start[2]), int(end[2]) + 1)]
    return [first, last]


def _kind_of(verbs: str, rest: str) -> Kind:
    """Choose the operation kind from the verbs of a sentence.

    Inputs: verb phrase and the text after it. Outputs: kind.
    Example: _kind_of("abrogé et remplacé", "") -> "modify"
    """
    words = verbs.lower()
    if re.search(r"remplac|modifi|rédig|libell", words):
        return "modify"
    if re.search(r"abrog|supprim", words):
        return "abrogate"
    if re.search(r"insér|ajout|cré|institu|introdui", words):
        return "insert"
    adds_article = re.match(
        r"\s+par\s+(?:[a-z']+\s+){0,2}?(?:nouveaux?\s+)?articles?\b|\s+par\s+l'article", rest, re.I
    )
    return "insert" if adds_article else "complete"


def _law_for(sentence: str, start: int, end: int) -> str | None:
    """Find the law an article list belongs to: the next law named, else the previous one.

    Inputs: masked sentence and offsets of the list. Outputs: ref_key, "" for the amending law
    itself, or None. Example: "l'article 5 de la loi n° 00-99" -> "loi-00-99"
    """
    laws = find_laws(sentence)
    following = [law for law in laws if law.start >= end]
    before = [law for law in laws if law.start < start]
    if following:
        return following[0].ref_key
    return before[-1].ref_key if before else None


def _targets(sentence: str, start: int, end: int, *, inserting: bool) -> list[_Target]:
    """List the articles changed in one part of a sentence.

    Inputs: masked sentence, offsets of the part, whether new articles are being added.
    Outputs: targets. Example: "L'article 5 ..." -> [_Target("5", False, None)]
    """
    targets: list[_Target] = []
    for group in _GROUP_RE.finditer(sentence, start, end):
        before = sentence[start : group.start()]
        if _NOT_TARGET_RE.search(before) or (not inserting and _AGENT_RE.search(before)):
            continue
        if inserting and not _NEW_ARTICLE_RE.search(before):
            continue
        law = _law_for(sentence, group.start(), group.end())
        targets += [_Target(n, ranged, law) for n, ranged in _expand_list(group["list"])]
    return targets


def _is_partial(sentence: str, kind: Kind) -> bool:
    """Tell whether a sentence changes only a part of its articles.

    Inputs: masked sentence, kind. Outputs: bool.
    Example: _is_partial("L'alinéa 2 de l'article 5 est abrogé", "abrogate") -> True
    """
    if kind == "complete" and _ADDED_PARAGRAPH_RE.search(sentence):
        return bool(_POSITION_RE.search(sentence))
    return bool(_PARTIAL_RE.search(sentence))


def _wordings(quotes: list[str]) -> dict[str | None, str | None]:
    """Map each quoted article number to its full wording, or None when it is doubtful.

    Inputs: quoted passages of one sentence. Outputs: number -> wording.
    Example: _wordings(["Art. 5. — Texte."]) -> {"5": "Texte."}
    """
    found: dict[str | None, str | None] = {}
    last: str | None = None
    for quote in quotes:
        for number, body in split_new_articles(quote):
            if number is None and last is not None:
                found[last] = None  # an unnumbered passage after an article: unclear limits
                continue
            complete = body if is_complete_wording(body) else None
            found[number] = None if number in found else complete
            last = number
    return found


def _new_content(
    target: _Target, kind: Kind, wordings: dict[str | None, str | None], *, single: bool
) -> str | None:
    """Pick the new wording of a target, or None when the text does not give it in full.

    Inputs: target, kind, quoted wordings, whether the sentence has one target only.
    Outputs: wording or None. Example: article 5 modified, {"5": "Texte."} -> "Texte."
    """
    if kind == "abrogate":
        return None
    if kind == "complete":
        # A numbered quote may be the whole article or only the addition: a human decides.
        return wordings.get(None) if single and len(wordings) == 1 else None
    if target.number in wordings:
        return wordings[target.number]
    return wordings.get(None) if single and len(wordings) == 1 else None


def _operations_of(
    sentence: _Sentence, target_ref_key: str, context: str | None
) -> list[AmendmentOperation]:
    """Extract the operations of one sentence, without their default date.

    Inputs: sentence, target law, law named earlier. Outputs: operations on the target law.
    Example: _operations_of(_Sentence("L'article 5 est abrogé", ...), "loi-00-99", None)
    """
    predicates = list(_PASSIVE_RE.finditer(sentence.masked))
    predicates = predicates or list(_ACTIVE_RE.finditer(sentence.masked))
    operations: list[AmendmentOperation] = []
    previous_end = 0
    for index, predicate in enumerate(predicates):
        is_last = index + 1 == len(predicates)
        limit = len(sentence.masked) if is_last else predicates[index + 1].start()
        kind = _kind_of(predicate["verbs"], sentence.masked[predicate.end() : limit])
        kind, found, used = _find_targets(sentence, kind, previous_end, predicate, limit)
        previous_end = used
        mine = [t for t in found if _belongs(t.law, target_ref_key, context)]
        operations += _build(sentence, kind, mine, several=len(found) > 1)
    return operations


def _find_targets(
    sentence: _Sentence, kind: Kind, start: int, predicate: re.Match[str], limit: int
) -> tuple[Kind, list[_Target], int]:
    """Find the articles changed by one predicate, before it or after it.

    Inputs: sentence, kind, end of the previous predicate, predicate, start of the next one.
    Outputs: (kind, targets, offset up to which the sentence has been used).
    Example: "Sont abrogés les articles 5 et 6" -> ("abrogate", two targets, end of sentence)
    """
    masked = sentence.masked
    if kind == "insert":
        new_articles = _targets(masked, predicate.end(), limit, inserting=True)
        tail = masked[predicate.end() : limit]
        targets_existing = _PARTIAL_RE.search(tail) or re.search(
            r"\b(?:aux\s+articles|à\s+l'article)\b", tail, re.I
        )
        if new_articles or not targets_existing:
            return "insert", new_articles, limit
        # "Il est ajouté à l'article 5 un alinéa": the article itself is completed.
        return "complete", _targets(masked, predicate.end(), limit, inserting=False), limit
    found = _targets(masked, start, predicate.start(), inserting=False)
    before = masked[start : predicate.start()]
    if found or _GROUP_RE.search(before):
        return kind, found, predicate.end()
    laws = find_laws(before)
    if any(law.ref_key for law in laws) and kind in ("modify", "complete"):
        return kind, _quoted_targets(sentence, laws[0].ref_key), predicate.end()
    if any(law.ref_key for law in laws):
        return kind, [], predicate.end()
    return kind, _targets(masked, predicate.end(), limit, inserting=False), limit


def _quoted_targets(sentence: _Sentence, law: str) -> list[_Target]:
    """List the quoted articles of "La loi X est modifiée comme suit", as doubtful targets.

    Inputs: sentence, law named in it. Outputs: targets.
    Example: quote "Art. 5. — A." -> [_Target("5", True, "loi-00-99")]
    """
    return [_Target(n, True, law) for n in _wordings(sentence.quotes) if n is not None]


def _belongs(law: str | None, target_ref_key: str, context: str | None) -> bool:
    """Tell whether an article list belongs to the target law.

    Inputs: law named with the list, target law, law named earlier. Outputs: bool.
    Example: _belongs(None, "loi-00-99", None) -> True
    """
    if law is not None:
        return law == target_ref_key
    return context is None or context == target_ref_key


def _build(
    sentence: _Sentence, kind: Kind, targets: list[_Target], *, several: bool
) -> list[AmendmentOperation]:
    """Build the operations of one predicate.

    Inputs: sentence, kind, targets, whether the list names several articles.
    Outputs: operations. Example: one abrogated article -> one 'abrogate' operation
    """
    if not targets:
        return []
    partial = _is_partial(sentence.masked, kind)
    wordings = _wordings(sentence.quotes)
    if kind in ("modify", "insert") and not partial:
        # A quoted article that the list does not name must reach a human, not be dropped.
        listed = {target.number for target in targets}
        extra = [n for n in wordings if n is not None and n not in listed]
        targets = targets + [_Target(n, True, targets[0].law) for n in extra]
    operations = []
    for target in targets:
        content = _new_content(target, kind, wordings, single=not several)
        effective_kind: Kind = kind
        if partial:
            # Changing one alinéa never abrogates or replaces the whole article.
            content = None
            effective_kind = "modify" if kind == "abrogate" else kind
        missing = effective_kind != "abrogate" and content is None
        doubt = missing or partial or target.from_range
        clear = CONFIDENCE_CLEAR if target.law is not None else CONFIDENCE_CONTEXT
        operations.append(
            AmendmentOperation(
                kind=effective_kind,
                target_number=target.number,
                new_content=content,
                effective_date=None,
                evidence=sentence.raw,
                confidence=CONFIDENCE_DOUBT if doubt else clear,
            )
        )
    return operations


def _date_operations(
    operations: list[AmendmentOperation],
    own_dates: list[str],
) -> list[AmendmentOperation]:
    """Give the operations of one sentence the date stated in it.

    Inputs: operations and dates of one sentence. Outputs: dated operations; two different
    dates are ambiguous, so no date is chosen. Example: one date -> that date everywhere
    """
    if len(set(own_dates)) == 1:
        return [op.model_copy(update={"effective_date": own_dates[0]}) for op in operations]
    if own_dates:
        return [op.model_copy(update={"confidence": CONFIDENCE_DOUBT}) for op in operations]
    return operations


# @feature F3.1  parse_amendment_text - extracts structured amendment operations from legal prose
# @tests   backend/tests/f3_versions/test_amendment_parser.py
# @demo    make demo F=F3.1
def parse_amendment_text(
    text: str,
    *,
    target_ref_key: str,
    default_effective_date: str | None = None,
) -> list[AmendmentOperation]:
    """Parse an amending article body into structured modify/insert/abrogate operations.

    Owner: Anas. Feature F3.1. Deterministic, French only. An operation whose wording is not
    printed in full has new_content None and a low confidence: nothing is ever guessed. Only
    operations on target_ref_key are returned. The date is the one stated in the sentence, else
    the one stated for the whole text, else default_effective_date. Raises ValueError for Arabic
    text, an unclosed quote, or an invalid date.
    Inputs: prose text, target_ref_key, optional default_effective_date.
    Outputs: list of AmendmentOperation records.
    Example: parse_amendment_text("...", target_ref_key="fake-law")
    """
    if default_effective_date is not None:
        parse_iso_date(default_effective_date)
    if re.search("[ء-ي]", text):
        raise ValueError("Arabic amending text is not supported yet")
    operations: list[AmendmentOperation] = []
    general_dates: list[str] = []
    ambiguous = False
    context: str | None = None
    for sentence in _split_sentences(clean_text(text)):
        found = _operations_of(sentence, target_ref_key, context)
        dates = find_effective_dates(sentence.masked)
        operations += _date_operations(found, dates)
        if dates and not found:
            general_dates += dates
            ambiguous = ambiguous or bool(_GROUP_RE.search(sentence.masked))
        named = [law.ref_key for law in find_laws(sentence.masked) if law.ref_key]
        context = named[0] if named else context
    return _apply_general_date(operations, general_dates, ambiguous, default_effective_date)


def _apply_general_date(
    operations: list[AmendmentOperation],
    general_dates: list[str],
    ambiguous: bool,
    default: str | None,
) -> list[AmendmentOperation]:
    """Fill the missing dates from the date of the whole text, else from the default.

    Inputs: operations, dates stated apart, ambiguity flag, default date. Outputs: operations.
    Example: no general date, default "2001-01-01" -> every missing date becomes the default
    """
    unclear = ambiguous or len(set(general_dates)) > 1
    date = general_dates[0] if general_dates and not unclear else default
    completed = []
    for operation in operations:
        if operation.effective_date is None:
            update: dict[str, object] = {"effective_date": date}
            if unclear or operation.confidence == CONFIDENCE_DOUBT:
                update["confidence"] = CONFIDENCE_DOUBT
            operation = operation.model_copy(update=update)
        completed.append(operation)
    return completed
