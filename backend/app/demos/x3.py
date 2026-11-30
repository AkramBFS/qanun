"""Demo for Feature X3: config and secrets."""

import sys

from app.common.config import get_settings


def main() -> int:
    """Print current application configuration with API key masked."""
    settings = get_settings()
    print("=== Jurideazor Configuration (Feature X3) ===")
    print(f"ENV: {settings.env}")
    print(f"DB_PATH: {settings.db_path}")
    print(f"LOG_LEVEL: {settings.log_level}")
    print(f"PIPELINE_RETRIEVER: {settings.pipeline_retriever}")
    print(f"LLM_MODE: {settings.llm_mode}")
    print(f"LLM_MODEL: {settings.llm_model or '(unset)'}")
    print(f"GROQ_API_KEY (masked): {settings.masked_groq_api_key or '(unset)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
