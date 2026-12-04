"""Deterministic language and personal-data detection utilities (Feature X2)."""

import re
from typing import Literal

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+213|00213|0[234567]\d)(?:[\s.-]?\d){6,9}(?!\d)")
_LONG_ID_RE = re.compile(r"(?<!\d)\d{12,20}(?!\d)")
_LANG_CODE_RE = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{2,8})*$")
_LATIN_WORD_RE = re.compile(r"[a-z0-9àâäæçéèêëîïôœùûüÿñáíóúãõß]+")

_PERSIAN_CHARS = frozenset("پچژگیک")
_URDU_CHARS = frozenset("ٹڈڑےہں")
_LATIN_STOPWORDS: dict[str, frozenset[str]] = {
    "fr": frozenset(
        "le la les des du un une est sont quel quelle quels quelles que qui dans pour par "
        "sur avec sans travail salarié salarie employeur congé conge contrat préavis preavis "
        "période periode essai durée duree loi article licenciement salaire droit".split()
    ),
    "en": frozenset(
        "the is are what how when where does do can must should under law labor labour worker "
        "employee employer leave contract notice period days months years algerian salary wage "
        "termination dismissal trial probation maximum minimum work".split()
    ),
    "es": frozenset(
        "el los las del una qué que cuál cual cuáles cuales cómo como cuándo cuando dónde donde "
        "es son para por con sin trabajador empleador contrato despido licencia vacaciones ley "
        "artículo articulo días dias meses años anos salario preaviso laboral trabajo".split()
    ),
    "de": frozenset(
        "der die das und ist sind wie was wann für fur mit ohne arbeit arbeitnehmer arbeitgeber "
        "vertrag urlaub kündigung kundigung gesetz artikel tage monate jahre probezeit".split()
    ),
    "it": frozenset(
        "il lo gli della delle degli che quale quali come quando lavoro lavoratore datore "
        "contratto ferie licenziamento legge articolo giorni mesi anni periodo prova".split()
    ),
    "pt": frozenset(
        "os as dos das uma qual quais como quando para com sem trabalho trabalhador empregador "
        "contrato férias ferias demissão demissao lei artigo dias meses anos salário "
        "salario".split()
    ),
}
_ARABIZI_MARKERS = frozenset(
    "wach wech kifach chhal 3la 9anoun khedma khdem 3andi bghit chkoun machi 7a9 7ou9ou9 "
    "chahria 3otla tardiya".split()
)
_DIACRITIC_HINTS: tuple[tuple[str, frozenset[str]], ...] = (
    ("fr", frozenset("éèêëçàùôîœ")),
    ("es", frozenset("ñ¿¡")),
    ("de", frozenset("ßäöü")),
    ("pt", frozenset("ãõ")),
)


# @feature X2  normalize_language_code - validates and normalizes ISO-639/BCP-47 language codes
# @tests   backend/tests/common/test_textutil.py
# @demo    make demo F=X2
def normalize_language_code(value: str) -> str:
    """Validate and lowercase an ISO-639 / BCP-47 language code such as 'fr', 'en', or 'fr-dz'.

    Inputs: raw language string.
    Outputs: normalized lowercase code string. Raises ValueError on invalid codes.
    Example: normalize_language_code('EN') -> 'en'
    """
    if not isinstance(value, str):
        raise ValueError(f"language code must be a string, got {type(value).__name__}")
    code = value.strip().replace("_", "-").lower()
    if not _LANG_CODE_RE.fullmatch(code):
        raise ValueError(f"invalid language code: {value!r}")
    return code


def _count_scripts(text: str) -> tuple[dict[str, int], int, int, int]:
    """Count non-Latin script buckets, Latin letters, Persian markers, and Urdu markers."""
    counts: dict[str, int] = {}
    latin = persian = urdu = 0
    for ch in text:
        code = ord(ch)
        if ch in _URDU_CHARS:
            urdu += 1
        elif ch in _PERSIAN_CHARS:
            persian += 1
        if (
            0x0600 <= code <= 0x06FF
            or 0x0750 <= code <= 0x077F
            or 0xFB50 <= code <= 0xFDFF
            or 0xFE70 <= code <= 0xFEFF
        ):
            counts["ar"] = counts.get("ar", 0) + 1
        elif 0x0590 <= code <= 0x05FF:
            counts["he"] = counts.get("he", 0) + 1
        elif 0x0400 <= code <= 0x04FF:
            counts["ru"] = counts.get("ru", 0) + 1
        elif 0x0370 <= code <= 0x03FF:
            counts["el"] = counts.get("el", 0) + 1
        elif 0x0900 <= code <= 0x097F:
            counts["hi"] = counts.get("hi", 0) + 1
        elif 0xAC00 <= code <= 0xD7AF or 0x1100 <= code <= 0x11FF:
            counts["ko"] = counts.get("ko", 0) + 1
        elif 0x3040 <= code <= 0x30FF:
            counts["ja"] = counts.get("ja", 0) + 1
        elif 0x4E00 <= code <= 0x9FFF:
            counts["zh"] = counts.get("zh", 0) + 1
        elif 0x2D30 <= code <= 0x2D7F:
            counts["ber"] = counts.get("ber", 0) + 1
        elif 0x0041 <= code <= 0x005A or 0x0061 <= code <= 0x007A or 0x00C0 <= code <= 0x024F:
            latin += 1
    return counts, latin, persian, urdu


def _latin_language(text: str) -> str:
    """Guess a Latin-script language using lightweight stopwords and diacritic hints."""
    low = text.lower()
    tokens = _LATIN_WORD_RE.findall(low)
    if not tokens:
        return "fr"
    arabizi_hits = sum(1 for tok in tokens if tok in _ARABIZI_MARKERS)
    if arabizi_hits >= 2:
        return "ar"
    scores: dict[str, int] = {}
    for lang, words in _LATIN_STOPWORDS.items():
        scores[lang] = sum(2 for tok in tokens if tok in words)
    for lang, chars in _DIACRITIC_HINTS:
        if any(ch in chars for ch in low):
            scores[lang] = scores.get(lang, 0) + 2
    best_lang, best_score = max(scores.items(), key=lambda item: item[1])
    if best_score == 0 or scores["fr"] >= best_score:
        return "fr"
    return best_lang


# @feature X2  detect_language_offline - best-effort zero-dependency language guess
# @tests   backend/tests/common/test_textutil.py
# @demo    make demo F=X2
def detect_language_offline(text: str) -> str:
    """Guess an ISO-639 language code offline using Unicode scripts and Latin word hints.

    Used when the LLM is unavailable or when inferring qa_test language from text alone.
    Inputs: input text string.
    Outputs: lowercase ISO-639 language code (defaults to 'fr' on empty/neutral text).
    Example: detect_language_offline('What is the probation period?') -> 'en'
    """
    counts, latin, persian, urdu = _count_scripts(text)
    non_latin = sum(counts.values())
    total = non_latin + latin
    if total == 0:
        return "fr"
    if non_latin / total >= 0.4:
        if counts.get("ja", 0) > 0:
            return "ja"
        top = max(counts.items(), key=lambda item: item[1])[0]
        if top == "ar":
            if urdu > 0:
                return "ur"
            if persian > 0:
                return "fa"
        return top
    return _latin_language(text)


# @feature X2  detect_language - detects French or Arabic from script letter ratio
# @tests   backend/tests/common/test_textutil.py
# @demo    make demo F=X2
def detect_language(text: str) -> Literal["fr", "ar"]:
    """Detect whether text is primarily Arabic or French using character script counts.

    Inputs:
        text: Input text string.

    Outputs:
        'ar' when arabic / (arabic + latin) >= 0.4, else 'fr' (including empty/no letters).

    Example:
        >>> detect_language('Contrat de travail')
        'fr'
    """
    arabic = 0
    latin = 0
    for ch in text:
        code = ord(ch)
        if (
            0x0600 <= code <= 0x06FF
            or 0x0750 <= code <= 0x077F
            or 0xFB50 <= code <= 0xFDFF
            or 0xFE70 <= code <= 0xFEFF
        ):
            arabic += 1
        elif 0x0041 <= code <= 0x005A or 0x0061 <= code <= 0x007A or 0x00C0 <= code <= 0x00FF:
            latin += 1
    total = arabic + latin
    if total == 0:
        return "fr"
    return "ar" if arabic / total >= 0.4 else "fr"


# @feature X2  detect_personal_data - detects PII category names without echoing values (E22)
# @tests   backend/tests/common/test_textutil.py
# @demo    make demo F=X2
def detect_personal_data(text: str) -> list[str]:
    """Detect personal-data categories (email, phone, national_id_or_account) in input text.

    Never returns raw matched substrings so callers cannot leak PII into logs or traces.
    Inputs: raw user question text.
    Outputs: sorted/ordered list of detected category strings, or [] if none.
    Example: detect_personal_data("Contact me at a@b.dz") -> ['email']
    """
    categories: list[str] = []
    if _EMAIL_RE.search(text):
        categories.append("email")
    if _PHONE_RE.search(text):
        categories.append("phone")
    if _LONG_ID_RE.search(text):
        categories.append("national_id_or_account")
    return categories
