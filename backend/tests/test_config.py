"""Tests for Settings dataclass and configuration loader (Feature X3)."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from app.common.config import Settings, get_settings, resolve_db_path


def test_settings_defaults() -> None:
    """Verify default values of the Settings dataclass."""
    settings = Settings()
    assert settings.llm_mode == "fake"
    assert settings.env == "dev"
    assert settings.db_path == "data/db/jurideazor.sqlite"
    assert settings.gemini_api_key == ""
    assert settings.llm_model == ""


def test_settings_is_immutable() -> None:
    """Verify that Settings instances cannot be mutated after creation."""
    settings = Settings()
    with pytest.raises(FrozenInstanceError):
        settings.env = "prod"  # type: ignore[misc]


def test_masked_gemini_api_key_empty() -> None:
    """Verify masking when API key is empty."""
    settings = Settings(gemini_api_key="")
    assert settings.masked_gemini_api_key == ""


def test_masked_gemini_api_key_short() -> None:
    """Verify masking when API key is short (<= 8 characters)."""
    settings = Settings(gemini_api_key="secret")
    assert settings.masked_gemini_api_key == "***"


def test_masked_gemini_api_key_long() -> None:
    """Verify masking when API key is standard length (> 8 characters)."""
    raw_key = "AIzaSySecretLongKey12345"
    settings = Settings(gemini_api_key=raw_key)
    masked = settings.masked_gemini_api_key
    assert masked == "AIza...2345"
    assert raw_key not in repr(settings)
    assert masked in repr(settings)


def test_get_settings_loader() -> None:
    """Verify that get_settings loads a valid Settings instance."""
    settings = get_settings()
    assert isinstance(settings, Settings)
    assert settings.llm_mode in {"fake", "real"}


def test_resolve_db_path() -> None:
    """Verify relative and absolute DB path resolution."""
    # Relative path
    rel_settings = Settings(db_path="data/db/jurideazor.sqlite")
    resolved_rel = resolve_db_path(rel_settings)
    assert resolved_rel.is_absolute()
    assert resolved_rel.name == "jurideazor.sqlite"

    # Absolute path
    abs_path = Path("/tmp/test.sqlite").resolve()
    abs_settings = Settings(db_path=str(abs_path))
    resolved_abs = resolve_db_path(abs_settings)
    assert resolved_abs == abs_path
