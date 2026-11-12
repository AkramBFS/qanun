"""Application configuration and secrets management for Jurideazor."""

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# Load .env file if present at repository root
load_dotenv(Path(__file__).resolve().parents[3] / ".env")


# @feature X3  Settings - immutable application settings loaded from environment
# @tests   backend/tests/test_config.py
# @demo    make demo F=X3
@dataclass(frozen=True)
class Settings:
    """Immutable application settings container.

    Inputs:
        gemini_api_key: Secret API key for Gemini LLM calls.
        llm_model: Model name identifier for generative calls.
        llm_mode: Mode of operation ('fake' for testing/CI, 'real' for production).
        db_path: Path to the SQLite database file.
        env: Current runtime environment name ('dev', 'test', 'prod').
        llm_min_interval_s: Minimum seconds between two real model calls (>= 0).
        llm_max_retries: Retries after a retryable backend error (0 to 10).
        llm_native_schema: Send the response schema to the API natively.
        llm_timeout_s: Timeout of one real model call in seconds (> 0).

    Outputs:
        Configured Settings instance.

    Example:
        >>> settings = Settings()
        >>> settings.llm_mode
        'fake'
    """

    gemini_api_key: str = ""
    llm_model: str = ""
    llm_mode: str = "fake"
    db_path: str = "data/db/jurideazor.sqlite"
    env: str = "dev"
    llm_min_interval_s: float = 4.0
    llm_max_retries: int = 3
    llm_native_schema: bool = True
    llm_timeout_s: float = 60.0

    # @feature X3  masked_gemini_api_key - returns a masked representation of the API key
    # @tests   backend/tests/test_config.py
    # @demo    make demo F=X3
    @property
    def masked_gemini_api_key(self) -> str:
        """Return a masked representation of the Gemini API key.

        Outputs:
            Masked string representation or empty string if unset.

        Example:
            >>> s = Settings(gemini_api_key="secret123456")
            >>> s.masked_gemini_api_key
            'secr...3456'
        """
        if not self.gemini_api_key:
            return ""
        if len(self.gemini_api_key) <= 8:
            return "***"
        return f"{self.gemini_api_key[:4]}...{self.gemini_api_key[-4:]}"

    def __repr__(self) -> str:
        """Return safe string representation never revealing secret keys."""
        return (
            f"Settings(env={self.env!r}, "
            f"db_path={self.db_path!r}, "
            f"llm_mode={self.llm_mode!r}, "
            f"llm_model={self.llm_model!r}, "
            f"gemini_api_key={self.masked_gemini_api_key!r})"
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
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "").strip(),
        llm_mode=llm_mode,
        db_path=os.getenv("DB_PATH", "data/db/jurideazor.sqlite").strip(),
        env=os.getenv("ENV", "dev").strip(),
        llm_min_interval_s=_env_float("LLM_MIN_INTERVAL_S", 4.0, minimum=0.0, strict=False),
        llm_max_retries=_env_int("LLM_MAX_RETRIES", 3, low=0, high=10),
        llm_native_schema=_env_bool("LLM_NATIVE_SCHEMA", True),
        llm_timeout_s=_env_float("LLM_TIMEOUT_S", 60.0, minimum=0.0, strict=True),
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
