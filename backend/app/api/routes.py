"""API route definitions for Jurideazor backend."""

from pathlib import Path
from typing import Any

from fastapi import APIRouter

from app.common.config import get_settings

router = APIRouter()


# @feature X3  health_check - returns service health status and database existence
# @tests   backend/tests/test_health.py
# @demo    make demo F=X3
@router.get("/health")
def health_check() -> dict[str, Any]:
    """Return application health status, version, and database file availability.

    Inputs:
        None.

    Outputs:
        Dictionary with status string, version string, and db_exists boolean.

    Example:
        >>> response = health_check()
        >>> response["status"]
        'ok'
    """
    settings = get_settings()
    db_exists = Path(settings.db_path).is_file()
    return {
        "status": "ok",
        "version": "0.1.0",
        "db_exists": db_exists,
    }
