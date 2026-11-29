"""FastAPI dependency providers for Jurideazor API routes (Feature F5.5)."""

from functools import lru_cache

from app.common.config import get_settings, resolve_db_path
from app.f5_reasoning.pipeline import AnswerPipeline, build_pipeline
from app.f7_eval.runner import EvalRunner, build_runner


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


# @feature F7.2  get_eval_runner - EvalRunner dependency for POST /api/eval/run
# @tests   backend/tests/test_api_contract.py
# @demo    make demo F=F7.2
def get_eval_runner() -> EvalRunner:
    """Return an EvalRunner wired from current application Settings.

    Inputs: none.
    Outputs: configured EvalRunner instance (overridable via app.dependency_overrides).
    Example: runner = get_eval_runner()
    """
    settings = get_settings()
    return build_runner(resolve_db_path(settings), settings=settings)
