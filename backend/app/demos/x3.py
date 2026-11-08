"""Demo for Feature X3: config and secrets."""

from app.common.config import get_settings


def main() -> None:
    """Print current application configuration with API key masked."""
    settings = get_settings()
    print("=== Jurideazor Configuration (Feature X3) ===")
    print(f"ENV: {settings.env}")
    print(f"DB_PATH: {settings.db_path}")
    print(f"LLM_MODE: {settings.llm_mode}")
    print(f"LLM_MODEL: {settings.llm_model or '(unset)'}")
    print(f"GEMINI_API_KEY (masked): {settings.masked_gemini_api_key or '(unset)'}")


if __name__ == "__main__":
    main()
