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
    assert settings.groq_api_key == ""
    assert settings.llm_model == "openai/gpt-oss-120b"


def test_settings_is_immutable() -> None:
    """Verify that Settings instances cannot be mutated after creation."""
    settings = Settings()
    with pytest.raises(FrozenInstanceError):
        settings.env = "prod"  # type: ignore[misc]


def test_masked_groq_api_key_empty() -> None:
    """Verify masking when API key is empty."""
    settings = Settings(groq_api_key="")
    assert settings.masked_groq_api_key == ""


def test_masked_groq_api_key_short() -> None:
    """Verify masking when API key is short (<= 8 characters)."""
    settings = Settings(groq_api_key="secret")
    assert settings.masked_groq_api_key == "***"


def test_masked_groq_api_key_long() -> None:
    """Verify masking when API key is standard length (> 8 characters)."""
    raw_key = "gsk" + "_" + "FakeLongKey12345"  # built by concatenation: no key-like literal
    settings = Settings(groq_api_key=raw_key)
    masked = settings.masked_groq_api_key
    assert masked == "gsk_...2345"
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


_LLM_ENV_VARS = (
    "LLM_MODEL",
    "LLM_MIN_INTERVAL_S",
    "LLM_MAX_RETRIES",
    "LLM_NATIVE_SCHEMA",
    "LLM_TIMEOUT_S",
    "LLM_REASONING_EFFORT",
    "LLM_MAX_COMPLETION_TOKENS",
    "LLM_MAX_PROMPT_TOKENS",
    "LLM_TPM_LIMIT",
    "LLM_DAILY_REQUESTS",
    "LLM_DAILY_TOKENS",
)

_DEFAULTS = {
    "llm_model": "openai/gpt-oss-120b",
    "llm_min_interval_s": 2.5,
    "llm_max_retries": 2,
    "llm_native_schema": True,
    "llm_timeout_s": 60.0,
    "llm_reasoning_effort": "low",
    "llm_max_completion_tokens": 1500,
    "llm_max_prompt_tokens": 4000,
    "llm_tpm_limit": 7000,
    "llm_daily_requests": 900,
    "llm_daily_tokens": 180000,
}


@pytest.fixture
def clean_llm_env(monkeypatch: pytest.MonkeyPatch):
    """Remove the LLM tuning variables and reset the get_settings cache around a test."""
    for name in _LLM_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def test_llm_tuning_defaults(clean_llm_env: pytest.MonkeyPatch) -> None:
    """Defaults of every LLM tuning field, from the dataclass and from the loader."""
    for settings in (Settings(), get_settings()):
        for field, expected in _DEFAULTS.items():
            assert getattr(settings, field) == expected, field


def test_llm_tuning_overrides(clean_llm_env: pytest.MonkeyPatch) -> None:
    """Environment overrides are parsed with the right types."""
    clean_llm_env.setenv("LLM_MODEL", "other/model")
    clean_llm_env.setenv("LLM_MIN_INTERVAL_S", "0")
    clean_llm_env.setenv("LLM_MAX_RETRIES", "3")
    clean_llm_env.setenv("LLM_NATIVE_SCHEMA", "No")
    clean_llm_env.setenv("LLM_TIMEOUT_S", "12.5")
    clean_llm_env.setenv("LLM_REASONING_EFFORT", "HIGH")
    clean_llm_env.setenv("LLM_MAX_COMPLETION_TOKENS", "8000")
    clean_llm_env.setenv("LLM_MAX_PROMPT_TOKENS", "100")
    clean_llm_env.setenv("LLM_TPM_LIMIT", "1000")
    clean_llm_env.setenv("LLM_DAILY_REQUESTS", "1")
    clean_llm_env.setenv("LLM_DAILY_TOKENS", "10000000")
    settings = get_settings()
    assert settings.llm_model == "other/model"
    assert settings.llm_min_interval_s == 0.0
    assert settings.llm_max_retries == 3
    assert settings.llm_native_schema is False
    assert settings.llm_timeout_s == 12.5
    assert settings.llm_reasoning_effort == "high"
    assert settings.llm_max_completion_tokens == 8000
    assert settings.llm_max_prompt_tokens == 100
    assert settings.llm_tpm_limit == 1000
    assert settings.llm_daily_requests == 1
    assert settings.llm_daily_tokens == 10000000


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
        ("LLM_MAX_RETRIES", "4"),
        ("LLM_MAX_RETRIES", "2.5"),
        ("LLM_NATIVE_SCHEMA", "maybe"),
        ("LLM_TIMEOUT_S", "0"),
        ("LLM_TIMEOUT_S", "-5"),
        ("LLM_TIMEOUT_S", "soon"),
        ("LLM_REASONING_EFFORT", "ultra"),
        ("LLM_MAX_COMPLETION_TOKENS", "0"),
        ("LLM_MAX_COMPLETION_TOKENS", "8001"),
        ("LLM_MAX_PROMPT_TOKENS", "99"),
        ("LLM_MAX_PROMPT_TOKENS", "8001"),
        ("LLM_TPM_LIMIT", "999"),
        ("LLM_TPM_LIMIT", "100001"),
        ("LLM_DAILY_REQUESTS", "0"),
        ("LLM_DAILY_REQUESTS", "100001"),
        ("LLM_DAILY_TOKENS", "999"),
        ("LLM_DAILY_TOKENS", "10000001"),
        ("LLM_DAILY_TOKENS", "many"),
    ],
)
def test_llm_tuning_invalid_values(clean_llm_env: pytest.MonkeyPatch, name: str, raw: str) -> None:
    """Each invalid value raises ValueError naming the variable."""
    clean_llm_env.setenv(name, raw)
    with pytest.raises(ValueError, match=name):
        get_settings()


_COLLECT_ENV_VARS = (
    "COLLECT_CONTACT",
    "COLLECT_MIN_INTERVAL_S",
    "COLLECT_MAX_RETRIES",
    "COLLECT_TIMEOUT_S",
    "TESSERACT_CMD",
)

_COLLECT_DEFAULTS = {
    "collect_contact": "",
    "collect_min_interval_s": 5.0,
    "collect_max_retries": 2,
    "collect_timeout_s": 60.0,
    "tesseract_cmd": "",
}


@pytest.fixture
def clean_collect_env(monkeypatch: pytest.MonkeyPatch):
    """Remove collect/OCR variables and reset the get_settings cache around a test."""
    for name in _COLLECT_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def test_collect_ocr_defaults(clean_collect_env: pytest.MonkeyPatch) -> None:
    """Defaults of collect and OCR fields, from the dataclass and from the loader."""
    for settings in (Settings(), get_settings()):
        for field, expected in _COLLECT_DEFAULTS.items():
            assert getattr(settings, field) == expected, field


def test_collect_ocr_overrides(clean_collect_env: pytest.MonkeyPatch) -> None:
    """Collect and OCR environment overrides are parsed with the right types."""
    clean_collect_env.setenv("COLLECT_CONTACT", "team@example.invalid")
    clean_collect_env.setenv("COLLECT_MIN_INTERVAL_S", "1.0")
    clean_collect_env.setenv("COLLECT_MAX_RETRIES", "5")
    clean_collect_env.setenv("COLLECT_TIMEOUT_S", "15.5")
    clean_collect_env.setenv("TESSERACT_CMD", "/usr/bin/tesseract")
    settings = get_settings()
    assert settings.collect_contact == "team@example.invalid"
    assert settings.collect_min_interval_s == 1.0
    assert settings.collect_max_retries == 5
    assert settings.collect_timeout_s == 15.5
    assert settings.tesseract_cmd == "/usr/bin/tesseract"


@pytest.mark.parametrize(
    ("name", "raw"),
    [
        ("COLLECT_MIN_INTERVAL_S", "0.9"),
        ("COLLECT_MIN_INTERVAL_S", "0"),
        ("COLLECT_MIN_INTERVAL_S", "fast"),
        ("COLLECT_MAX_RETRIES", "-1"),
        ("COLLECT_MAX_RETRIES", "6"),
        ("COLLECT_MAX_RETRIES", "1.5"),
        ("COLLECT_TIMEOUT_S", "0"),
        ("COLLECT_TIMEOUT_S", "-2"),
        ("COLLECT_TIMEOUT_S", "later"),
    ],
)
def test_collect_ocr_invalid_values(
    clean_collect_env: pytest.MonkeyPatch, name: str, raw: str
) -> None:
    """Each invalid collect/OCR value raises ValueError naming the variable."""
    clean_collect_env.setenv(name, raw)
    with pytest.raises(ValueError, match=name):
        get_settings()


_PIPELINE_ENV_VARS = ("PIPELINE_MIN_TOP_SCORE", "PIPELINE_CONTEXT_ARTICLES", "PIPELINE_RETRIEVER")
_PIPELINE_DEFAULTS = {
    "pipeline_min_top_score": 0.0,
    "pipeline_context_articles": 5,
    "pipeline_retriever": "hybrid",
}


@pytest.fixture
def clean_pipeline_env(monkeypatch: pytest.MonkeyPatch):
    """Remove pipeline variables and reset the get_settings cache around a test."""
    for name in _PIPELINE_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def test_pipeline_settings_defaults(clean_pipeline_env: pytest.MonkeyPatch) -> None:
    """Defaults of pipeline settings fields, from Settings() and get_settings()."""
    for settings in (Settings(), get_settings()):
        for field, expected in _PIPELINE_DEFAULTS.items():
            assert getattr(settings, field) == expected, field


def test_pipeline_settings_overrides(clean_pipeline_env: pytest.MonkeyPatch) -> None:
    """Pipeline environment overrides and valid boundaries parse cleanly."""
    clean_pipeline_env.setenv("PIPELINE_MIN_TOP_SCORE", "0.75")
    clean_pipeline_env.setenv("PIPELINE_CONTEXT_ARTICLES", "10")
    clean_pipeline_env.setenv("PIPELINE_RETRIEVER", "BM25")
    settings = get_settings()
    assert settings.pipeline_min_top_score == 0.75
    assert settings.pipeline_context_articles == 10
    assert settings.pipeline_retriever == "bm25"

    get_settings.cache_clear()
    clean_pipeline_env.setenv("PIPELINE_MIN_TOP_SCORE", "0")
    clean_pipeline_env.setenv("PIPELINE_CONTEXT_ARTICLES", "1")
    clean_pipeline_env.setenv("PIPELINE_RETRIEVER", "dense")
    boundary = get_settings()
    assert boundary.pipeline_min_top_score == 0.0
    assert boundary.pipeline_context_articles == 1
    assert boundary.pipeline_retriever == "dense"


@pytest.mark.parametrize(
    ("name", "raw"),
    [
        ("PIPELINE_MIN_TOP_SCORE", "-0.1"),
        ("PIPELINE_MIN_TOP_SCORE", "abc"),
        ("PIPELINE_MIN_TOP_SCORE", "nan"),
        ("PIPELINE_CONTEXT_ARTICLES", "0"),
        ("PIPELINE_CONTEXT_ARTICLES", "11"),
        ("PIPELINE_CONTEXT_ARTICLES", "2.5"),
        ("PIPELINE_CONTEXT_ARTICLES", "five"),
        ("PIPELINE_RETRIEVER", "fts"),
    ],
)
def test_pipeline_settings_invalid_values(
    clean_pipeline_env: pytest.MonkeyPatch, name: str, raw: str
) -> None:
    """Each invalid pipeline setting raises ValueError naming the variable."""
    clean_pipeline_env.setenv(name, raw)
    with pytest.raises(ValueError, match=name):
        get_settings()


_EMBED_ENV_VARS = ("EMBED_DEVICE", "EMBED_MAX_LENGTH", "EMBED_BATCH_SIZE")
_EMBED_DEFAULTS = {"embed_device": "cpu", "embed_max_length": 1024, "embed_batch_size": 8}


@pytest.fixture
def clean_embed_env(monkeypatch: pytest.MonkeyPatch):
    """Remove dense embedding variables and reset get_settings cache around a test."""
    for name in _EMBED_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def test_embed_settings_defaults(clean_embed_env: pytest.MonkeyPatch) -> None:
    """Defaults of embedding settings fields, from Settings() and get_settings()."""
    for settings in (Settings(), get_settings()):
        for field, expected in _EMBED_DEFAULTS.items():
            assert getattr(settings, field) == expected, field


def test_embed_settings_overrides(clean_embed_env: pytest.MonkeyPatch) -> None:
    """Embedding environment overrides and valid boundary integers parse cleanly."""
    clean_embed_env.setenv("EMBED_DEVICE", "CUDA")
    clean_embed_env.setenv("EMBED_MAX_LENGTH", "8192")
    clean_embed_env.setenv("EMBED_BATCH_SIZE", "64")
    settings = get_settings()
    assert settings.embed_device == "cuda"
    assert settings.embed_max_length == 8192
    assert settings.embed_batch_size == 64

    get_settings.cache_clear()
    clean_embed_env.setenv("EMBED_DEVICE", "cpu")
    clean_embed_env.setenv("EMBED_MAX_LENGTH", "128")
    clean_embed_env.setenv("EMBED_BATCH_SIZE", "1")
    low = get_settings()
    assert low.embed_device == "cpu"
    assert low.embed_max_length == 128
    assert low.embed_batch_size == 1


@pytest.mark.parametrize(
    ("name", "raw"),
    [
        ("EMBED_DEVICE", "mps"),
        ("EMBED_DEVICE", "gpu"),
        ("EMBED_MAX_LENGTH", "127"),
        ("EMBED_MAX_LENGTH", "8193"),
        ("EMBED_MAX_LENGTH", "512.5"),
        ("EMBED_MAX_LENGTH", "big"),
        ("EMBED_BATCH_SIZE", "0"),
        ("EMBED_BATCH_SIZE", "65"),
        ("EMBED_BATCH_SIZE", "4.2"),
        ("EMBED_BATCH_SIZE", "eight"),
    ],
)
def test_embed_settings_invalid_values(
    clean_embed_env: pytest.MonkeyPatch, name: str, raw: str
) -> None:
    """Each invalid embedding setting raises ValueError naming the variable."""
    clean_embed_env.setenv(name, raw)
    with pytest.raises(ValueError, match=name):
        get_settings()


def test_log_level_setting_default_override_and_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify LOG_LEVEL defaults to INFO, accepts valid case-insensitive levels, rejects others."""
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    get_settings.cache_clear()
    try:
        assert Settings().log_level == "INFO"
        assert get_settings().log_level == "INFO"

        monkeypatch.setenv("LOG_LEVEL", "debug")
        get_settings.cache_clear()
        assert get_settings().log_level == "DEBUG"

        monkeypatch.setenv("LOG_LEVEL", "trace")
        get_settings.cache_clear()
        with pytest.raises(ValueError, match="LOG_LEVEL"):
            get_settings()
    finally:
        get_settings.cache_clear()
