"""Main application entry point for the Jurideazor FastAPI service."""

from fastapi import FastAPI

from app.api.routes import router as api_router


# @feature X3  create_app - creates and configures the FastAPI application instance
# @tests   backend/tests/test_health.py
# @demo    make demo F=X3
def create_app() -> FastAPI:
    """Instantiate and configure the FastAPI application.

    Inputs:
        None.

    Outputs:
        Configured FastAPI instance with attached API routes.

    Example:
        >>> application = create_app()
        >>> application.title
        'Jurideazor API'
    """
    app = FastAPI(
        title="Jurideazor API",
        description="Answer engine for Algerian labour law",
        version="0.1.0",
    )
    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
