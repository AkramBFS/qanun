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


_LLM_ENV_VARS = ("LLM_MIN_INTERVAL_S", "LLM_MAX_RETRIES", "LLM_NATIVE_SCHEMA", "LLM_TIMEOUT_S")


@pytest.fixture
def clean_llm_env(monkeypatch: pytest.MonkeyPatch):
    """Remove the four LLM tuning variables and reset the get_settings cache around a test."""
    for name in _LLM_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def test_llm_tuning_defaults(clean_llm_env: pytest.MonkeyPatch) -> None:
    """Defaults of the four LLM tuning fields, from the dataclass and from the loader."""
    for settings in (Settings(), get_settings()):
        assert settings.llm_min_interval_s == 4.0
        assert settings.llm_max_retries == 3
        assert settings.llm_native_schema is True
        assert settings.llm_timeout_s == 60.0


def test_llm_tuning_overrides(clean_llm_env: pytest.MonkeyPatch) -> None:
    """Environment overrides are parsed with the right types."""
    clean_llm_env.setenv("LLM_MIN_INTERVAL_S", "0")
    clean_llm_env.setenv("LLM_MAX_RETRIES", "10")
    clean_llm_env.setenv("LLM_NATIVE_SCHEMA", "No")
    clean_llm_env.setenv("LLM_TIMEOUT_S", "12.5")
    settings = get_settings()
    assert settings.llm_min_interval_s == 0.0
    assert settings.llm_max_retries == 10
    assert settings.llm_native_schema is False
    assert settings.llm_timeout_s == 12.5


@pytest.mark.parametrize("raw", ["1", "true", "TRUE", "yes", "Yes"])
def test_llm_native_schema_true_spellings(clean_llm_env: pytest.MonkeyPatch, raw: str) -> None:
    """All accepted true spellings give True."""
    clean_llm_env.setenv("LLM_NATIVE_SCHEMA", raw)
    assert get_settings().llm_native_schema is True


@pytest.mark.parametrize("raw", ["0", "false", "False", "no", "NO"])
def test_llm_native_schema_false_spellings(clean_llm_env: pytest.MonkeyPatch, raw: str) -> None:
    """All accepted false spellings give False."""
    clean_llm_env.setenv("LLM_NATIVE_SCHEMA", raw)
    assert get_settings().llm_native_schema is False


@pytest.mark.parametrize(
    ("name", "raw"),
    [
        ("LLM_MIN_INTERVAL_S", "-0.1"),
        ("LLM_MIN_INTERVAL_S", "abc"),
        ("LLM_MAX_RETRIES", "-1"),
        ("LLM_MAX_RETRIES", "11"),
        ("LLM_MAX_RETRIES", "2.5"),
        ("LLM_NATIVE_SCHEMA", "maybe"),
        ("LLM_TIMEOUT_S", "0"),
        ("LLM_TIMEOUT_S", "-5"),
        ("LLM_TIMEOUT_S", "soon"),
    ],
)
def test_llm_tuning_invalid_values(clean_llm_env: pytest.MonkeyPatch, name: str, raw: str) -> None:
    """Each invalid value raises ValueError naming the variable."""
    clean_llm_env.setenv(name, raw)
    with pytest.raises(ValueError, match=name):
        get_settings()
