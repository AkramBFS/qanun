"""Main application entry point for the Jurideazor FastAPI service."""

import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from app.api.routes import router as api_router
from app.common.app_logging import configure_logging, get_logger

_api_logger = get_logger("api")


# @feature X3  create_app - creates and configures the FastAPI application instance
# @tests   backend/tests/test_health.py
# @demo    make demo F=X3
def create_app() -> FastAPI:
    """Instantiate and configure the FastAPI application.

    Inputs:
        None.

    Outputs:
        Configured FastAPI instance with attached API routes and X4 request logging.

    Example:
        >>> application = create_app()
        >>> application.title
        'Jurideazor API'
    """
    configure_logging()
    app = FastAPI(
        title="Jurideazor API",
        description="Answer engine for Algerian labour law",
        version="0.1.0",
    )

    @app.middleware("http")
    async def _log_requests(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Log HTTP method, path, status and duration without query values or bodies."""
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = max(0, int(round((time.perf_counter() - started) * 1000)))
        _api_logger.info(
            "http method=%s path=%s status=%d duration_ms=%d",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
