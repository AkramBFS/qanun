"""Legal text relation extraction contract (Feature F2.4)."""

import re
from collections.abc import Sequence
from typing import Literal

from app.common.llm_gateway import LLMGateway
from app.common.models import AmendmentOperation, ProposedRelation
from app.f3_versions.amendment_parser import parse_amendment_text
from app.f3_versions.amendment_text import (
    NUMBER,
    LawMention,
    clean_text,
    find_laws,
    mask_quotes,
    normalize_number,
)

RelationType = Literal["modifies", "abrogates", "completes", "applies", "cites"]

# Fixed confidence table. Nothing here comes from a model.
CONFIDENCE_VISA = 0.9
CONFIDENCE_CITATION = 0.8
CONFIDENCE_WHOLE_TEXT = 0.7
CONFIDENCE_UNRESOLVED = 0.3

_RELATION_BY_KIND: dict[str, RelationType] = {
    "modify": "modifies",
    "complete": "completes",
    "insert": "completes",
    "abrogate": "abrogates",
}
# A key that no text can have: operations found for it name no law at all.
_NO_LAW = "unnamed-law"
_VISA_RE = re.compile(r"(?:^|[;\n])\s*-?\s*(Vu\s[^;]*)", re.I)
_APPLICATION_RE = re.compile(
    r"(?:en\s+application|modalités\s+d'application|conditions\s+d'application|pour\s+l'application)"
    r"\s+(?:des?\s+|du\s+|de\s+l'|de\s+la\s+)?(?:dispositions\s+)?(?:de\s+la\s+|de\s+l'|des\s+|du\s+)?"
    r"(?:articles?\s[^.;]{0,80}?)?$",
    re.I,
)
_NUMBERS = rf"{NUMBER}(?:\s*(?:,\s*et\b|,|\bet\b|\bou\b)\s*{NUMBER})*"
_ARTICLES_BEFORE_RE = re.compile(
    rf"\barticles?\s+(?P<list>{_NUMBERS})\s+(?:de\s+la|du|de\s+l')\s*$", re.I
)
_ARTICLES_AFTER_RE = re.compile(
    rf"notamment\s+(?:son|ses|en\s+son|en\s+ses)\s+articles?\s+(?P<list>{_NUMBERS})(?!\s*°|-\d)",
    re.I,
)
_LAW_ABROGATED_RE = re.compile(
    r"\b(?:est|sont|demeure(?:nt)?)\s+(?:et\s+demeure(?:nt)?\s+)?abrog[ée]e?s?\b(?!\s+et\s+remplac)",
    re.I,
)
_SENTENCE_RE = re.compile(r"(?<!\bn)(?<!\bart)\.\s+(?=[A-ZÀ-Ý])|;\s+|\n\s*(?=Art)")


def _numbers(raw: str) -> list[str]:
    """List the article numbers of a list. Example: _numbers("5, 7 bis") -> ["5", "7 bis"]."""
    found = re.finditer(NUMBER, raw, re.I)
    return list(dict.fromkeys(normalize_number(match.group()) for match in found))


def _relation(
    source: str,
    target: str | None,
    article: str | None,
    kind: RelationType,
    evidence: str,
    confidence: float,
    date: str | None = None,
) -> ProposedRelation:
    """Build one proposal. Inputs: its fields. Outputs: ProposedRelation.

    Example: _relation("fake-b", "fake-a", "5", "cites", "Vu ...", 0.9)
    """
    return ProposedRelation(
        from_ref_key=source,
        to_ref_key=target,
        to_article_number=article,
        relation_type=kind,
        effective_date=date,
        evidence_snippet=evidence.strip(),
        confidence=confidence,
    )


def _unique(relations: Sequence[ProposedRelation]) -> list[ProposedRelation]:
    """Keep the first proposal for each (target, article, type), in order.

    Unresolved targets are kept apart by their evidence, since they may be different texts.
    Inputs: proposals. Outputs: proposals. Example: two identical citations -> one
    """
    seen: dict[tuple[str | None, ...], ProposedRelation] = {}
    for item in relations:
        target = item.to_ref_key or item.evidence_snippet
        seen.setdefault((target, item.to_article_number, item.relation_type), item)
    return list(seen.values())


def _check_french(text: str) -> None:
    """Refuse Arabic text, which the patterns cannot read. Example: _check_french("Vu") -> None."""
    if re.search("[ء-ي]", text):
        raise ValueError("Arabic relation extraction is not supported yet")


def _sentences(text: str) -> list[tuple[str, str]]:
    """Split text into (masked sentence, verbatim sentence) pairs, quotes being masked.

    Inputs: clean text. Outputs: pairs. Example: _sentences("A. B") -> [("A. ", "A."), ("B", "B")]
    """
    masked, _ = mask_quotes(text)
    cuts = [0, *(match.end() for match in _SENTENCE_RE.finditer(masked)), len(text)]
    pairs = zip(cuts, cuts[1:], strict=False)
    return [(masked[a:b], text[a:b].strip()) for a, b in pairs if text[a:b].strip()]


# @feature F2.4  RelationExtractor - extracts cites/modifies/abrogates relations from legal text
# @tests   backend/tests/f2_structure/test_relation_extractor.py
# @demo    make demo F=F2.4
class RelationExtractor:
    """Deterministic extractor proposing cross-text relations from preambles and article bodies.

    Owner: Anas. Feature F2.4.
    Inputs: optional LLMGateway, kept for a later fallback; no model is called today.
    Outputs: RelationExtractor instance.
    Example: RelationExtractor(gateway=None)
    """

    def __init__(self, gateway: LLMGateway | None = None) -> None:
        """Store optional LLM gateway."""
        self.gateway = gateway

    # @feature F2.4  RelationExtractor.extract_from_preamble - extracts visa relations from preamble
    # @tests   backend/tests/f2_structure/test_relation_extractor.py
    # @demo    make demo F=F2.4
    def extract_from_preamble(self, preamble: str, *, main_ref_key: str) -> list[ProposedRelation]:
        """Extract 'applies'/'cites' relation proposals from document preamble visas.

        Owner: Anas. Feature F2.4. Deterministic. A visa gives 'cites'; a visa naming articles
        gives one 'cites' per article; "en application de" gives 'applies'. A visa without a
        numbered text (the Constitution) is unresolved: to_ref_key is None.
        Inputs: preamble prose and main_ref_key. Outputs: list[ProposedRelation].
        Example: extractor.extract_from_preamble("Vu la loi...", main_ref_key="fake-dec")
        """
        text = clean_text(preamble)
        _check_french(text)
        relations: list[ProposedRelation] = []
        rest = text
        for match in _VISA_RE.finditer(text):
            visa = re.sub(r"\s+", " ", match[1]).strip()
            relations += self._visa_relations(visa, main_ref_key)
            rest = rest.replace(match[1], " ")
        for masked, raw in _sentences(rest):
            relations += [
                relation
                for relation in _citations(masked, raw, main_ref_key)
                if relation.relation_type == "applies"
            ]
        return _unique(relations)

    def _visa_relations(self, visa: str, main_ref_key: str) -> list[ProposedRelation]:
        """Build the proposals of one visa. Inputs: visa, citing text. Outputs: proposals.

        Example: "Vu la loi n° 00-99" -> one 'cites' relation to "loi-00-99"
        """
        # The text of the visa is the one named first; a later number is only a description.
        laws = [
            law
            for law in find_laws(visa)
            if re.fullmatch(r"Vu (?:l[ae] |l')?", visa[: law.start], re.I)
        ]
        articles = _ARTICLES_AFTER_RE.search(visa)
        if not laws:
            return [_relation(main_ref_key, None, None, "cites", visa, CONFIDENCE_UNRESOLVED)]
        target = laws[0].ref_key
        if target == main_ref_key:
            return []
        numbers: list[str | None] = list(_numbers(articles["list"])) if articles else [None]
        return [
            _relation(main_ref_key, target, number, "cites", visa, CONFIDENCE_VISA)
            for number in numbers
        ]

    # @feature F2.4  RelationExtractor.extract_from_text - extracts modifying/abrogating links
    # @tests   backend/tests/f2_structure/test_relation_extractor.py
    # @demo    make demo F=F2.4
    def extract_from_text(
        self,
        text: str,
        *,
        source_ref_key: str,
        known_ref_keys: Sequence[str],
    ) -> list[ProposedRelation]:
        """Extract proposed modify, abrogate, complete or cite relations from article text.

        Owner: Anas. Feature F2.4. Canonicalizes referenced texts against known_ref_keys: a text
        that is not known, or not named, gives to_ref_key None and a low confidence (E07).
        Quoted wording is not read for citations: it belongs to the amended text.
        Inputs: text, source_ref_key, known_ref_keys. Outputs: list[ProposedRelation].
        Example: extractor.extract_from_text("...", source_ref_key="fake-a", known_ref_keys=[])
        """
        text = clean_text(text)
        _check_french(text)
        pairs = _sentences(text)
        known = set(known_ref_keys) - {source_ref_key}
        named = {law.ref_key for masked, _ in pairs for law in find_laws(masked) if law.ref_key}
        relations: list[ProposedRelation] = []
        changed: set[str] = set()
        unnamed = parse_amendment_text(text, target_ref_key=_NO_LAW)
        for key in [*sorted(named - {source_ref_key}), _NO_LAW]:
            for operation in parse_amendment_text(text, target_ref_key=key):
                if key != _NO_LAW and operation in unnamed:
                    continue
                changed.add(operation.evidence)
                relations.append(_from_operation(operation, source_ref_key, key, known))
        for masked, raw in pairs:
            whole = _whole_text_abrogations(masked, raw, source_ref_key, known)
            relations += whole
            if whole or any(raw in evidence or evidence in raw for evidence in changed):
                continue  # a sentence that changes a text is not also a citation of it
            cited = _citations(masked, raw, source_ref_key)
            relations += [_resolve(item, known) for item in cited]
        return _unique(relations)


def _from_operation(
    operation: AmendmentOperation, source: str, key: str, known: set[str]
) -> ProposedRelation:
    """Turn one amendment operation into a proposal.

    Inputs: operation, amending text, amended key, known keys. Outputs: ProposedRelation.
    Example: an 'insert' operation gives a 'completes' relation
    """
    resolved = key in known
    return _relation(
        source,
        key if resolved else None,
        operation.target_number,
        _RELATION_BY_KIND[operation.kind],
        operation.evidence,
        operation.confidence if resolved else CONFIDENCE_UNRESOLVED,
        operation.effective_date,
    )


def _whole_text_abrogations(
    masked: str, raw: str, source: str, known: set[str]
) -> list[ProposedRelation]:
    """Propose the abrogation of whole texts: "La loi n° X est abrogée".

    Inputs: masked and verbatim sentence, abrogating text, known keys. Outputs: proposals.
    Example: "La loi n° 00-99 est abrogée." -> one 'abrogates' relation without article
    """
    predicate = _LAW_ABROGATED_RE.search(masked)
    if predicate is None:
        return []
    # An article, a chapter or "dispositions contraires" means that only a part is abrogated.
    if re.search(r"\barticles?\b|chapitre|titre|section|alinéa|annexe|dispositions", masked, re.I):
        return []
    subject = masked[: predicate.start()]
    place = subject if find_laws(subject) else masked[predicate.end() :]
    laws = [law for law in find_laws(place) if law.ref_key]
    if not laws or laws[0].ref_key == source:
        return []
    key = laws[0].ref_key if laws[0].ref_key in known else None
    confidence = CONFIDENCE_WHOLE_TEXT if key else CONFIDENCE_UNRESOLVED
    return [_relation(source, key, None, "abrogates", raw, confidence)]


def _citations(masked: str, raw: str, source: str) -> list[ProposedRelation]:
    """Propose 'cites' or 'applies' for each law named in a sentence.

    Inputs: masked and verbatim sentence, citing text. Outputs: proposals with raw keys.
    Example: "l'article 5 de la loi n° 00-99" -> 'cites' article 5 of "loi-00-99"
    """
    relations = []
    for law in find_laws(masked):
        if not law.ref_key or law.ref_key == source:
            continue
        kind, numbers = _citation_details(masked, law)
        relations += [
            _relation(source, law.ref_key, number, kind, raw, CONFIDENCE_CITATION)
            for number in numbers
        ]
    return relations


def _citation_details(masked: str, law: LawMention) -> tuple[RelationType, list[str | None]]:
    """Read what precedes a law: article numbers and "en application de".

    Inputs: masked sentence, law mention. Outputs: (type, article numbers or [None]).
    Example: "en application de l'article 5 de la loi n° 00-99" -> ("applies", ["5"])
    """
    before = masked[: law.start]
    articles = _ARTICLES_BEFORE_RE.search(before)
    numbers: list[str | None] = list(_numbers(articles["list"])) if articles else [None]
    applies = _APPLICATION_RE.search(before)
    return ("applies" if applies else "cites"), numbers


def _resolve(relation: ProposedRelation, known: set[str]) -> ProposedRelation:
    """Keep the target key only when the text is known.

    Inputs: proposal, known keys. Outputs: proposal. Example: unknown law -> to_ref_key None
    """
    if relation.to_ref_key in known:
        return relation
    return relation.model_copy(update={"to_ref_key": None, "confidence": CONFIDENCE_UNRESOLVED})
