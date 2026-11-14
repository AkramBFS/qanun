"""Tests for script-based language detection helper (Feature X2)."""

from app.common.textutil import detect_language


def test_detect_language_french_and_arabic_questions() -> None:
    """Pure French and Arabic questions return their respective codes."""
    assert detect_language("Quelle est la règle applicable au texte fictif ?") == "fr"
    assert detect_language("ما هي القاعدة المطبقة على النص الافتراضي؟") == "ar"


def test_detect_language_quoted_terms() -> None:
    """Short foreign inclusions do not flip the dominant language."""
    assert detect_language("Que signifie le terme عمل dans ce contexte fictif ?") == "fr"
    assert detect_language("ما حكم العقد وفق نظام JORADP المعمول به؟") == "ar"


def test_detect_language_no_letters_returns_fr() -> None:
    """Digits only and empty strings fall back to 'fr'."""
    assert detect_language("") == "fr"
    assert detect_language("123456 - 90/11") == "fr"


def test_detect_language_threshold_boundaries() -> None:
    """Ratio >= 0.4 yields 'ar', while strictly below 0.4 yields 'fr'."""
    # Exact threshold: 4 Arabic / (4 Arabic + 6 Latin) = 0.4 -> 'ar'
    exact = ("ب" * 4) + ("a" * 6)
    assert detect_language(exact) == "ar"

    # Just above threshold: 41 Arabic / (41 Arabic + 59 Latin) = 0.41 -> 'ar'
    just_above = ("ب" * 41) + ("a" * 59)
    assert detect_language(just_above) == "ar"

    # Just below threshold: 39 Arabic / (39 Arabic + 61 Latin) = 0.39 -> 'fr'
    just_below = ("ب" * 39) + ("a" * 61)
    assert detect_language(just_below) == "fr"

    # Accented Latin letters count as Latin: 4 Arabic / (4 + 7 accented) < 0.4 -> 'fr'
    accented = ("ب" * 4) + ("é" * 7)
    assert detect_language(accented) == "fr"
