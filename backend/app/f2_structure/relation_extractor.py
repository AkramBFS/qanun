"""Legal text relation extraction contract (Feature F2.4)."""

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.common.db import connect
from app.common.llm_gateway import LLMGateway
from app.common.llm_types import LLMError, LLMRequest
from app.common.models import AmendmentOperation, ProposedRelation
from app.common.prompts import load_prompt, prompt_label, render_prompt
from app.common.repository import (
    fetch_article_ids_by_ref,
    find_legal_text_id,
    insert_text_relation,
)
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
CONFIDENCE_LLM_FALLBACK = 0.6
CONFIDENCE_UNRESOLVED = 0.3

_REL_EXTRACT_TASK = "relation_extract"
_REL_EXTRACT_VERSION = 1


class _LLMRelationItem(BaseModel):
    """Single relation item returned by the cached LLM fallback."""

    model_config = ConfigDict(extra="ignore")
    to_ref_key: str | None = None
    to_article_number: str | None = None
    relation_type: RelationType = "cites"
    evidence: str = ""


class _LLMRelationsPayload(BaseModel):
    """Structured JSON wrapper returned by prompts/relation_extract.v1.txt."""

    model_config = ConfigDict(extra="ignore")
    relations: list[_LLMRelationItem] = Field(default_factory=list)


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
    r"(?:(?:pris(?:e|es)?\s+)?en\s+application|modalités\s+d'application|conditions\s+d'application"
    r"|pour\s+l'application|portant\s+application(?:\s+à\s+[^.;]{1,90}?)?"
    r"|relatif\s+à\s+l'application)"
    r"\s+(?:des?\s+|du\s+|de\s+l'|de\s+la\s+)?(?:dispositions\s+)?(?:de\s+la\s+|de\s+l'|des\s+|du\s+)?"
    r"(?:articles?\s[^.;]{0,80}?)?$",
    re.I,
)
_COORD_APP_RE = re.compile(
    r"\bet\s+(?:des?\s+|du\s+|de\s+l'|de\s+la\s+|aux?\s+)?(?:dispositions\s+)?"
    r"(?:de\s+la\s+|de\s+l'|des\s+|du\s+)?(?:articles?\s[^.;]{0,80}?)?$",
    re.I,
)
_NUMBERS = rf"{NUMBER}(?:\s*(?:,\s*et\b|,|\bet\b|\bou\b|\bà\b)\s*{NUMBER})*"
_RANGE_RE = re.compile(rf"(?P<first>{NUMBER})(?:\s+à\s+(?P<last>{NUMBER}))?", re.I)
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
_STRUCTURAL_BEFORE_LAW_RE = re.compile(
    r"\b(?:chapitre|titre|section|alinéa|annexe)\b[^.;]{0,40}?\s(?:de\s+la|du|de\s+l'|des)\s*$",
    re.I,
)
_UNNUMBERED_ARRETE_RE = re.compile(r"\barrêté(?:\s+interministériel)?\s+du\s+\d", re.I)
_UNNUMBERED_CHANGE_RE = re.compile(
    r"\b(?:est|sont)\s+(?P<verb>modifié(?:e|es|s)?|complété(?:e|es|s)?)\b", re.I
)
_OBJECT_CLAUSE_RE = re.compile(r"\ba\s+pour\s+objet\s+de\s+(?P<rest>.+)", re.I)
_SENTENCE_RE = re.compile(r"(?<!\bn)(?<!\bart)\.\s+(?=[A-ZÀ-Ý])|;\s+|\n\s*(?=Art)")


def _expand_range(first: str, last: str) -> list[str]:
    """Expand a simple numeric range like 22 à 26, or keep both ends when non-numeric.

    Inputs: canonical first and last numbers. Outputs: list of canonical numbers.
    Example: _expand_range("22", "24") -> ["22", "23", "24"]
    """
    start, end = (re.fullmatch(r"(\d+-)?(\d+)", num) for num in (first, last))
    if start and end and start[1] == end[1] and int(start[2]) <= int(end[2]):
        prefix = start[1] or ""
        return [f"{prefix}{val}" for val in range(int(start[2]), int(end[2]) + 1)]
    return [first, last]


def _numbers(raw: str) -> list[str]:
    """List the article numbers of a list, expanding ranges.

    Inputs: raw article number list. Outputs: unique canonical numbers in order.
    Example: _numbers("5, 7 à 8") -> ["5", "7", "8"]
    """
    found: list[str] = []
    for match in _RANGE_RE.finditer(raw):
        first = normalize_number(match["first"])
        if match["last"] is None:
            found.append(first)
        else:
            found.extend(_expand_range(first, normalize_number(match["last"])))
    return list(dict.fromkeys(found))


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
    Inputs: optional LLMGateway for cached fallback when regex rules find no relation.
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
            extra = _object_clause_relations(
                masked, raw, source_ref_key, known
            ) or _unnumbered_arrete_changes(masked, raw, source_ref_key)
            if extra:
                relations += extra
                continue
            cited = _citations(masked, raw, source_ref_key)
            relations += [_resolve(item, known) for item in cited]
        if not relations and self.gateway is not None and text.strip():
            relations += _llm_extract_relations(self.gateway, text, source_ref_key, known)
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
    """Propose the abrogation of whole texts: "La loi n° X est abrogée" or "notamment ...".

    Inputs: masked and verbatim sentence, abrogating text, known keys. Outputs: proposals.
    Example: "La loi n° 00-99 est abrogée." -> one 'abrogates' relation without article
    """
    predicate = _LAW_ABROGATED_RE.search(masked)
    if predicate is None:
        return []
    notamment = re.search(r"\bnotamment\b", masked, re.I)
    if notamment:
        return _notamment_abrogations(masked[notamment.end() :], raw, source, known)
    if re.search(r"\barticles?\b|chapitre|titre|section|alinéa|annexe|contraires?", masked, re.I):
        return []
    subject = masked[: predicate.start()]
    place = subject if find_laws(subject) else masked[predicate.end() :]
    laws = [law for law in find_laws(place) if law.ref_key and law.ref_key != source]
    if laws:
        return [
            _relation(
                source,
                law.ref_key if law.ref_key in known else None,
                None,
                "abrogates",
                raw,
                CONFIDENCE_WHOLE_TEXT if law.ref_key in known else CONFIDENCE_UNRESOLVED,
            )
            for law in laws
        ]
    if _UNNUMBERED_ARRETE_RE.search(masked):
        return [_relation(source, None, None, "abrogates", raw, CONFIDENCE_UNRESOLVED)]
    return []


def _notamment_abrogations(
    tail: str, raw: str, source: str, known: set[str]
) -> list[ProposedRelation]:
    """Extract whole-text abrogations listed after 'notamment' in an abrogation clause.

    Skips laws preceded by an article list or structural part (handled as partial amendments).
    Inputs: text after 'notamment', verbatim sentence, source key, known keys. Outputs: proposals.
    Example: "l'ordonnance n° 71-74, les articles 1 à 5 de la loi n° 78-12" -> ordonnance-71-74
    """
    relations: list[ProposedRelation] = []
    for law in find_laws(tail):
        if not law.ref_key or law.ref_key == source:
            continue
        before = tail[: law.start]
        if _ARTICLES_BEFORE_RE.search(before) or _STRUCTURAL_BEFORE_LAW_RE.search(before):
            continue
        key = law.ref_key if law.ref_key in known else None
        confidence = CONFIDENCE_WHOLE_TEXT if key else CONFIDENCE_UNRESOLVED
        relations.append(_relation(source, key, None, "abrogates", raw, confidence))
    return relations


def _object_clause_relations(
    masked: str, raw: str, source: str, known: set[str]
) -> list[ProposedRelation]:
    """Extract modify/complete/abrogate proposals from 'a pour objet de ...' clauses.

    Inputs: masked and verbatim sentence, source key, known keys. Outputs: proposals.
    Example: "La présente loi a pour objet de modifier la loi n° 00-99." -> 'modifies' loi-00-99
    """
    match = _OBJECT_CLAUSE_RE.search(masked)
    if match is None:
        return []
    rest = match["rest"]
    kinds: list[RelationType] = []
    if re.search(r"\bmodifier\b", rest, re.I):
        kinds.append("modifies")
    if re.search(r"\bcompl[ée]ter\b", rest, re.I):
        kinds.append("completes")
    if re.search(r"\babroger\b", rest, re.I):
        kinds.append("abrogates")
    if not kinds:
        return []
    relations: list[ProposedRelation] = []
    for law in find_laws(rest):
        if not law.ref_key or law.ref_key == source:
            continue
        before = rest[: law.start]
        articles = _ARTICLES_BEFORE_RE.search(before)
        numbers: list[str | None] = list(_numbers(articles["list"])) if articles else [None]
        key = law.ref_key if law.ref_key in known else None
        confidence = CONFIDENCE_WHOLE_TEXT if key else CONFIDENCE_UNRESOLVED
        for kind in kinds:
            for number in numbers:
                relations.append(_relation(source, key, number, kind, raw, confidence))
    return relations


def _unnumbered_arrete_changes(masked: str, raw: str, source: str) -> list[ProposedRelation]:
    """Flag whole-text modifications or completions of date-only arrêtés as unresolved.

    Inputs: masked and verbatim sentence, source key. Outputs: proposals.
    Example: "L'arrêté du 1er juin 2026 est modifié comme suit :" -> unresolved 'modifies'
    """
    if find_laws(masked) or not _UNNUMBERED_ARRETE_RE.search(masked):
        return []
    change = _UNNUMBERED_CHANGE_RE.search(masked)
    if change is None:
        return []
    kind: RelationType = "modifies" if change["verb"].lower().startswith("modif") else "completes"
    return [_relation(source, None, None, kind, raw, CONFIDENCE_UNRESOLVED)]


def _citations(masked: str, raw: str, source: str) -> list[ProposedRelation]:
    """Propose 'cites' or 'applies' for each law named in a sentence.

    Inputs: masked and verbatim sentence, citing text. Outputs: proposals with raw keys.
    Example: "l'article 5 de la loi n° 00-99" -> 'cites' article 5 of "loi-00-99"
    """
    relations = []
    in_application = False
    for law in find_laws(masked):
        if not law.ref_key or law.ref_key == source:
            continue
        kind, numbers = _citation_details(masked, law, in_application=in_application)
        in_application = kind == "applies"
        relations += [
            _relation(source, law.ref_key, number, kind, raw, CONFIDENCE_CITATION)
            for number in numbers
        ]
    return relations


def _citation_details(
    masked: str, law: LawMention, *, in_application: bool = False
) -> tuple[RelationType, list[str | None]]:
    """Read what precedes a law: article numbers and "en application de".

    Inputs: masked sentence, law mention, whether the previous law was an application target.
    Outputs: (type, article numbers or [None]).
    Example: "en application de l'article 5 de la loi n° 00-99" -> ("applies", ["5"])
    """
    before = masked[: law.start]
    articles = _ARTICLES_BEFORE_RE.search(before)
    numbers: list[str | None] = list(_numbers(articles["list"])) if articles else [None]
    applies = bool(_APPLICATION_RE.search(before)) or (
        in_application and bool(_COORD_APP_RE.search(before))
    )
    return ("applies" if applies else "cites"), numbers


def _resolve(relation: ProposedRelation, known: set[str]) -> ProposedRelation:
    """Keep the target key only when the text is known.

    Inputs: proposal, known keys. Outputs: proposal. Example: unknown law -> to_ref_key None
    """
    if relation.to_ref_key in known:
        return relation
    return relation.model_copy(update={"to_ref_key": None, "confidence": CONFIDENCE_UNRESOLVED})


def _llm_extract_relations(
    gateway: LLMGateway, text: str, source_ref_key: str, known: set[str]
) -> list[ProposedRelation]:
    """Run cached LLM fallback when deterministic extraction finds no relation.

    Inputs: LLMGateway, cleaned excerpt, source ref_key, known target ref_keys.
    Outputs: validated ProposedRelation proposals with fixed deterministic confidence.
    Example: _llm_extract_relations(gw, excerpt, "dec-1", {"loi-90-11"})
    """
    safe_text = text[:2000].replace("<", "‹").replace(">", "›")
    prompt = render_prompt(
        load_prompt(_REL_EXTRACT_TASK, _REL_EXTRACT_VERSION),
        source_ref_key=source_ref_key,
        known_ref_keys=", ".join(sorted(known)) or "(none)",
        text=safe_text,
    )
    req = LLMRequest(
        task=_REL_EXTRACT_TASK,
        prompt=prompt,
        prompt_version=prompt_label(_REL_EXTRACT_TASK, _REL_EXTRACT_VERSION),
        temperature=0.0,
    )
    try:
        res = gateway.generate_json(req, _LLMRelationsPayload)
    except LLMError:
        return []
    parsed = res.parsed
    if not isinstance(parsed, _LLMRelationsPayload):
        return []
    out: list[ProposedRelation] = []
    for item in parsed.relations[:10]:
        target = item.to_ref_key if item.to_ref_key in known else None
        art_num = normalize_number(item.to_article_number) if item.to_article_number else None
        conf = CONFIDENCE_LLM_FALLBACK if target else CONFIDENCE_UNRESOLVED
        evidence = item.evidence.strip() or text[:160].strip()
        out.append(_relation(source_ref_key, target, art_num, item.relation_type, evidence, conf))
    return out


# @feature F2.4  persist_proposed_relations - persists proposed and unresolved relations to SQLite
# @tests   backend/tests/f2_structure/test_relation_extractor.py
# @demo    make demo F=F2.4
def persist_proposed_relations(db_path: Path, proposals: Sequence[ProposedRelation]) -> int:
    """Persist proposed relations into text_relation, keeping unresolved targets (E07).

    Inputs: SQLite database path and sequence of ProposedRelation objects.
    Outputs: number of rows inserted into text_relation.
    Example: persist_proposed_relations(Path("data/db/jurideazor.sqlite"), proposals)
    """
    inserted = 0
    with connect(db_path) as conn:
        for prop in proposals:
            from_text_id = find_legal_text_id(conn, prop.from_ref_key)
            if from_text_id is None:
                continue
            to_text_id: int | None = None
            to_article_id: int | None = None
            if prop.to_ref_key and prop.to_article_number:
                resolved = fetch_article_ids_by_ref(conn, prop.to_ref_key, prop.to_article_number)
                if resolved is not None:
                    to_article_id, to_text_id = resolved
                else:
                    to_text_id = find_legal_text_id(conn, prop.to_ref_key)
            elif prop.to_ref_key:
                to_text_id = find_legal_text_id(conn, prop.to_ref_key)
            status = "unresolved" if (to_text_id is None and to_article_id is None) else "proposed"
            insert_text_relation(
                conn,
                from_text_id=from_text_id,
                relation_type=prop.relation_type,
                to_text_id=to_text_id,
                to_article_id=to_article_id,
                effective_date=prop.effective_date,
                evidence_snippet=prop.evidence_snippet,
                status=status,
            )
            inserted += 1
        conn.commit()
    return inserted
