"""Application configuration and secrets management for Jurideazor."""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load .env file if present at repository root
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

# The course model (single source of this default).
DEFAULT_LLM_MODEL = "openai/gpt-oss-120b"


# @feature X3  Settings - immutable application settings loaded from environment
# @tests   backend/tests/test_config.py
# @demo    make demo F=X3
@dataclass(frozen=True)
class Settings:
    """Immutable application settings container.

    Inputs:
        groq_api_key: Secret Groq API key (personal, starts with gsk_).
        llm_model: Model identifier for generative calls (course model by default).
        llm_mode: 'fake' for testing/CI, 'real' for production.
        db_path: Path to the SQLite database file.
        env: Current runtime environment name ('dev', 'test', 'prod').
        llm_min_interval_s: Minimum seconds between two real calls (>= 0).
        llm_max_retries: Retries after a retryable backend error (0 to 3).
        llm_native_schema: Ask the API for a json_schema response format.
        llm_timeout_s: Timeout of one real call in seconds (> 0).
        llm_reasoning_effort: 'low', 'medium' or 'high' (reasoning tokens count).
        llm_max_completion_tokens: Default cap on generated tokens per call.
        llm_max_prompt_tokens: Largest estimated prompt accepted (course: about 4000).
        llm_tpm_limit: Local tokens-per-minute budget (course: about 8000).
        llm_daily_requests: Local requests-per-day budget (course: 1000).
        llm_daily_tokens: Local tokens-per-day budget (course: 200000).
        collect_contact: E-mail or URL placed in User-Agent for polite JORADP collection.
        collect_min_interval_s: Minimum seconds between collection requests (>= 1.0).
        collect_max_retries: Maximum retries after retryable HTTP/network errors (0 to 5).
        collect_timeout_s: HTTP request timeout for collection in seconds (> 0).
        tesseract_cmd: Optional path to the Tesseract executable (empty uses PATH).
        pipeline_min_top_score: Minimum top retrieval score (>= 0; 0 disables threshold).
        pipeline_context_articles: Maximum retrieved articles passed into generation (1 to 10).
        pipeline_retriever: Default pipeline retriever ('bm25', 'dense', or 'hybrid').
        embed_device: Device for local dense embedder ('cpu' or 'cuda').
        embed_max_length: Maximum token cap for dense embedder (128 to 8192).
        embed_batch_size: Batch size for local dense embedder (1 to 64).
        log_level: Application logging verbosity ('DEBUG', 'INFO', 'WARNING', 'ERROR').

    Outputs:
        Configured Settings instance.

    Example:
        >>> settings = Settings()
        >>> settings.llm_model
        'openai/gpt-oss-120b'
    """

    groq_api_key: str = ""
    llm_model: str = DEFAULT_LLM_MODEL
    llm_mode: str = "fake"
    db_path: str = "data/db/jurideazor.sqlite"
    env: str = "dev"
    llm_min_interval_s: float = 2.5
    llm_max_retries: int = 2
    llm_native_schema: bool = True
    llm_timeout_s: float = 60.0
    llm_reasoning_effort: str = "low"
    llm_max_completion_tokens: int = 1500
    llm_max_prompt_tokens: int = 4000
    llm_tpm_limit: int = 7000
    llm_daily_requests: int = 900
    llm_daily_tokens: int = 180000
    collect_contact: str = ""
    collect_min_interval_s: float = 5.0
    collect_max_retries: int = 2
    collect_timeout_s: float = 60.0
    tesseract_cmd: str = ""
    pipeline_min_top_score: float = 0.0
    pipeline_context_articles: int = 5
    pipeline_retriever: str = "hybrid"
    embed_device: str = "cpu"
    embed_max_length: int = 1024
    embed_batch_size: int = 8
    log_level: str = "INFO"

    # @feature X3  masked_groq_api_key - returns a masked representation of the API key
    # @tests   backend/tests/test_config.py
    # @demo    make demo F=X3
    @property
    def masked_groq_api_key(self) -> str:
        """Return a masked representation of the Groq API key.

        Outputs:
            Masked string representation or empty string if unset.

        Example:
            >>> s = Settings(groq_api_key="secret123456")
            >>> s.masked_groq_api_key
            'secr...3456'
        """
        if not self.groq_api_key:
            return ""
        if len(self.groq_api_key) <= 8:
            return "***"
        return f"{self.groq_api_key[:4]}...{self.groq_api_key[-4:]}"

    def __repr__(self) -> str:
        """Return safe string representation never revealing secret keys."""
        return (
            f"Settings(env={self.env!r}, "
            f"db_path={self.db_path!r}, "
            f"llm_mode={self.llm_mode!r}, "
            f"llm_model={self.llm_model!r}, "
            f"groq_api_key={self.masked_groq_api_key!r})"
        )


def _env_float(name: str, default: float, *, minimum: float, strict: bool) -> float:
    """Read a float environment variable and check its lower bound.

    Inputs: variable name, default, minimum, strict (True means value must be > minimum).
    Outputs: the float value. Raises ValueError when not a number or out of range.
    Example: _env_float("LLM_TIMEOUT_S", 60.0, minimum=0.0, strict=True) -> 60.0
    """
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f"{name} must be a number, got {raw!r}") from None
    if value != value or (value <= minimum if strict else value < minimum):
        bound = f"> {minimum}" if strict else f">= {minimum}"
        raise ValueError(f"{name} must be {bound}, got {raw!r}")
    return value


def _env_int(name: str, default: int, *, low: int, high: int) -> int:
    """Read an integer environment variable and check low <= value <= high.

    Inputs: variable name, default, inclusive bounds.
    Outputs: the int value. Raises ValueError when not an integer or out of range.
    Example: _env_int("LLM_MAX_RETRIES", 3, low=0, high=10) -> 3
    """
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from None
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}, got {raw!r}")
    return value


def _env_bool(name: str, default: bool) -> bool:
    """Read a boolean environment variable (1/0/true/false/yes/no, any case).

    Inputs: variable name and default.
    Outputs: the bool value. Raises ValueError for any other text.
    Example: _env_bool("LLM_NATIVE_SCHEMA", True) -> True
    """
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    if raw in {"1", "true", "yes"}:
        return True
    if raw in {"0", "false", "no"}:
        return False
    raise ValueError(f"{name} must be one of 1/0/true/false/yes/no, got {raw!r}")


def _env_choice(name: str, default: str, *, choices: tuple[str, ...]) -> str:
    """Read a text environment variable that must be one of choices (any case).

    Inputs: variable name, default, allowed values.
    Outputs: the lowercase value. Raises ValueError for any other text.
    Example: _env_choice("LLM_REASONING_EFFORT", "low", choices=("low", "high")) -> "low"
    """
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    if raw not in choices:
        raise ValueError(f"{name} must be one of {'/'.join(choices)}, got {raw!r}")
    return raw


def _load_llm_limits() -> dict[str, object]:
    """Read and validate every LLM tuning variable; return Settings keyword arguments.

    Inputs: none (reads os.environ). Outputs: dict of Settings fields.
    Example: _load_llm_limits()["llm_max_retries"] -> 2
    """
    return {
        "llm_min_interval_s": _env_float("LLM_MIN_INTERVAL_S", 2.5, minimum=0.0, strict=False),
        "llm_max_retries": _env_int("LLM_MAX_RETRIES", 2, low=0, high=3),
        "llm_native_schema": _env_bool("LLM_NATIVE_SCHEMA", True),
        "llm_timeout_s": _env_float("LLM_TIMEOUT_S", 60.0, minimum=0.0, strict=True),
        "llm_reasoning_effort": _env_choice(
            "LLM_REASONING_EFFORT", "low", choices=("low", "medium", "high")
        ),
        "llm_max_completion_tokens": _env_int("LLM_MAX_COMPLETION_TOKENS", 1500, low=1, high=8000),
        "llm_max_prompt_tokens": _env_int("LLM_MAX_PROMPT_TOKENS", 4000, low=100, high=8000),
        "llm_tpm_limit": _env_int("LLM_TPM_LIMIT", 7000, low=1000, high=100000),
        "llm_daily_requests": _env_int("LLM_DAILY_REQUESTS", 900, low=1, high=100000),
        "llm_daily_tokens": _env_int("LLM_DAILY_TOKENS", 180000, low=1000, high=10000000),
    }


def _load_collect_settings() -> dict[str, object]:
    """Read and validate collection and OCR settings from environment variables.

    Inputs: none (reads os.environ). Outputs: dict of Settings fields.
    Example: _load_collect_settings()["collect_min_interval_s"] -> 5.0
    """
    return {
        "collect_contact": os.getenv("COLLECT_CONTACT", "").strip(),
        "collect_min_interval_s": _env_float(
            "COLLECT_MIN_INTERVAL_S", 5.0, minimum=1.0, strict=False
        ),
        "collect_max_retries": _env_int("COLLECT_MAX_RETRIES", 2, low=0, high=5),
        "collect_timeout_s": _env_float("COLLECT_TIMEOUT_S", 60.0, minimum=0.0, strict=True),
        "tesseract_cmd": os.getenv("TESSERACT_CMD", "").strip(),
    }


def _load_pipeline_settings() -> dict[str, object]:
    """Read and validate answer pipeline settings from environment variables.

    Inputs: none (reads os.environ). Outputs: dict of Settings fields.
    Example: _load_pipeline_settings()["pipeline_context_articles"] -> 5
    """
    return {
        "pipeline_min_top_score": _env_float(
            "PIPELINE_MIN_TOP_SCORE", 0.0, minimum=0.0, strict=False
        ),
        "pipeline_context_articles": _env_int("PIPELINE_CONTEXT_ARTICLES", 5, low=1, high=10),
        "pipeline_retriever": _env_choice(
            "PIPELINE_RETRIEVER", "hybrid", choices=("bm25", "dense", "hybrid")
        ),
    }


def _load_embed_settings() -> dict[str, object]:
    """Read and validate dense embedding settings from environment variables.

    Inputs: none (reads os.environ). Outputs: dict of Settings fields.
    Example: _load_embed_settings()["embed_device"] -> 'cpu'
    """
    return {
        "embed_device": _env_choice("EMBED_DEVICE", "cpu", choices=("cpu", "cuda")),
        "embed_max_length": _env_int("EMBED_MAX_LENGTH", 1024, low=128, high=8192),
        "embed_batch_size": _env_int("EMBED_BATCH_SIZE", 8, low=1, high=64),
    }


# @feature X3  get_settings - loads and caches application settings
# @tests   backend/tests/test_config.py
# @demo    make demo F=X3
@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load and cache application configuration from environment variables.

    Outputs:
        Cached Settings instance populated from os.environ.

    Example:
        >>> s = get_settings()
        >>> isinstance(s, Settings)
        True
    """
    raw_mode = os.getenv("LLM_MODE", "fake").strip().lower()
    llm_mode = "real" if raw_mode == "real" else "fake"
    return Settings(
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "").strip() or DEFAULT_LLM_MODEL,
        llm_mode=llm_mode,
        db_path=os.getenv("DB_PATH", "data/db/jurideazor.sqlite").strip(),
        env=os.getenv("ENV", "dev").strip(),
        log_level=_env_choice(
            "LOG_LEVEL", "info", choices=("debug", "info", "warning", "error")
        ).upper(),
        **_load_llm_limits(),  # type: ignore[arg-type]
        **_load_collect_settings(),  # type: ignore[arg-type]
        **_load_pipeline_settings(),  # type: ignore[arg-type]
        **_load_embed_settings(),  # type: ignore[arg-type]
    )


# @feature X3  resolve_db_path - resolves database path against repository root
# @tests   backend/tests/test_config.py
# @demo    make demo F=X3
def resolve_db_path(settings: Settings) -> Path:
    """Resolve database path against repository root for relative paths.

    Inputs:
        settings: Application Settings containing db_path.

    Outputs:
        Absolute Path resolved against repository root if relative.

    Example:
        >>> s = Settings(db_path="data/db/jurideazor.sqlite")
        >>> p = resolve_db_path(s)
        >>> p.is_absolute()
        True
    """
    raw_path = Path(settings.db_path)
    if raw_path.is_absolute():
        return raw_path
    repo_root = Path(__file__).resolve().parents[3]
    return (repo_root / raw_path).resolve()
