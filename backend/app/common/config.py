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
