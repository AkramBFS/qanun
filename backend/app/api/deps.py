"""FastAPI dependency providers for Jurideazor API routes (Feature F5.5)."""

from functools import lru_cache

from app.common.config import get_settings, resolve_db_path
from app.f1_collect.collection_pipeline import CollectionPipeline
from app.f1_collect.relevance import RelevanceFilter
from app.f2_structure.review_queue import ReviewQueue
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.graph import GraphService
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


# @feature F3.3  get_version_manager - VersionManager dependency for article lookup and diff
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F3.3
def get_version_manager() -> VersionManager:
    """Return a VersionManager bound to the configured SQLite database path.

    Inputs: none.
    Outputs: VersionManager instance (overridable via app.dependency_overrides).
    Example: vm = get_version_manager()
    """
    return VersionManager(resolve_db_path(get_settings()))


# @feature F4.5  get_graph_service - GraphService dependency for legal text graph export
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F4.5
def get_graph_service() -> GraphService:
    """Return a GraphService bound to the configured SQLite database path.

    Inputs: none.
    Outputs: GraphService instance (overridable via app.dependency_overrides).
    Example: graph = get_graph_service()
    """
    return GraphService(resolve_db_path(get_settings()))


# @feature F2.6  get_review_queue - ReviewQueue dependency for workshop review endpoints
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F2.6
def get_review_queue() -> ReviewQueue:
    """Return a ReviewQueue bound to the configured SQLite database path.

    Inputs: none.
    Outputs: ReviewQueue instance (overridable via app.dependency_overrides).
    Example: queue = get_review_queue()
    """
    return ReviewQueue(resolve_db_path(get_settings()))


# @feature F1.5  get_collection_pipeline - CollectionPipeline dependency for /api/collect/run
# @tests   backend/tests/api/test_endpoints.py
# @demo    make demo F=F1.5
def get_collection_pipeline() -> CollectionPipeline:
    """Return a CollectionPipeline configured from application Settings.

    Inputs: none.
    Outputs: CollectionPipeline instance (overridable via app.dependency_overrides).
    Example: pipeline = get_collection_pipeline()
    """
    settings = get_settings()
    return CollectionPipeline.from_settings(
        relevance_filter=RelevanceFilter(),
        settings=settings,
    )
