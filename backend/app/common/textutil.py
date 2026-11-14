"""Deterministic language detection utilities for French and Arabic text (Feature X2)."""

from typing import Literal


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
