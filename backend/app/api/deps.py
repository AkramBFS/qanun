"""FastAPI dependency providers for Jurideazor API routes (Feature F5.5)."""

from functools import lru_cache

from app.f5_reasoning.pipeline import AnswerPipeline, build_pipeline


# @feature F5.5  get_pipeline - cached AnswerPipeline dependency for FastAPI routes
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F5.5
@lru_cache(maxsize=1)
def get_pipeline() -> AnswerPipeline:
    """Return a cached AnswerPipeline wired from application Settings.

    Inputs: none.
    Outputs: shared AnswerPipeline instance (overridable via app.dependency_overrides).
    Example: pipeline = get_pipeline()
    """
    return build_pipeline()
