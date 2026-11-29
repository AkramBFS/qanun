"""Deterministic language and personal-data detection utilities (Feature X2)."""

import re
from typing import Literal

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+213|00213|0[234567]\d)(?:[\s.-]?\d){6,9}(?!\d)")
_LONG_ID_RE = re.compile(r"(?<!\d)\d{12,20}(?!\d)")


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
