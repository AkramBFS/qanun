"""Shared search validation, temporal/language filtering and result builders (Feature F4.1)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.common.models import ArticleVersionView, CorpusLanguage, RetrievedArticle
from app.common.temporal import parse_iso_date, today_iso, version_reliably_in_force
from app.f3_versions.version_manager import VersionManager


# @feature F4.1  validate_search_args - validates k, languages and as_of date for retrievers
# @tests   backend/tests/f4_retrieval/test_common.py
# @demo    make demo F=F4.1
def validate_search_args(
    as_of: str | None,
    k: int,
    languages: tuple[CorpusLanguage, ...] | None,
) -> str:
    """Validate search parameters and return the resolved ISO as-of date.

    Owner: Lead. Feature F4.1.
    Inputs: optional ISO as_of string, result limit k (1..100), optional fr/ar tuple.
    Outputs: resolved YYYY-MM-DD date string. Raises ValueError on invalid inputs.
    Example: validate_search_args("2025-01-01", 10, ("fr",)) -> "2025-01-01"
    """
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 100:
        raise ValueError(f"k must be an int from 1 to 100, got {k!r}")
    if languages is not None:
        if (
            not isinstance(languages, tuple)
            or not languages
            or any(lang not in ("fr", "ar") for lang in languages)
        ):
            raise ValueError(f"languages must be None or non-empty fr/ar tuple, got {languages!r}")
    if as_of is None:
        return today_iso()
    return parse_iso_date(as_of).isoformat()


def _view_in_force(view: ArticleVersionView, on: str) -> bool:
    """Return True when view passes the shared temporal in-force rule."""
    ok, _ = version_reliably_in_force(
        valid_from=view.valid_from,
        valid_to=view.valid_to,
        version_kind=view.version_kind,
        snapshot_not_before=view.snapshot_not_before,
        abrogated_on=view.abrogated_on,
        on=on,
    )
    return ok


def _versions_in_force(
    version_manager: VersionManager | None,
    as_of: str,
    languages: tuple[CorpusLanguage, ...] | None,
) -> set[int] | None:
    """Delegate in-force lookup to VersionManager, falling back if F3.3 is still a stub."""
    if version_manager is None:
        return None
    try:
        return version_manager.versions_in_force(as_of, languages=languages)
    except NotImplementedError:
        return None


# @feature F4.1  filter_candidates - filters ranked version ids by language and in-force date
# @tests   backend/tests/f4_retrieval/test_common.py
# @demo    make demo F=F4.1
def filter_candidates(
    candidates: Sequence[tuple[int, float]],
    views_by_id: Mapping[int, ArticleVersionView],
    *,
    as_of: str,
    languages: tuple[CorpusLanguage, ...] | None,
    version_manager: VersionManager | None,
) -> list[tuple[ArticleVersionView, float]]:
    """Filter candidate (version_id, score) rows by language and in-force status on as_of.

    Owner: Lead. Feature F4.1.
    Inputs: ranked (version_id, score) pairs, views map, ISO date, languages, optional VM.
    Outputs: filtered list of (ArticleVersionView, score) preserving input order.
    Example: filter_candidates([(1, 0.9)], views, as_of="2025-01-01", languages=None,
        version_manager=None)
    """
    in_force_ids = _versions_in_force(version_manager, as_of, languages)
    kept: list[tuple[ArticleVersionView, float]] = []
    for version_id, score in candidates:
        view = views_by_id.get(version_id)
        if view is None:
            continue
        if languages is not None and view.language not in languages:
            continue
        if in_force_ids is not None:
            if version_id not in in_force_ids:
                continue
        elif not _view_in_force(view, as_of):
            continue
        kept.append((view, score))
    return kept


# @feature F4.1  make_snippet - builds whitespace-normalised article snippet under max_chars
# @tests   backend/tests/f4_retrieval/test_common.py
# @demo    make demo F=F4.1
def make_snippet(content: str, max_chars: int = 240) -> str:
    """Build a whitespace-normalised snippet truncated cleanly before max_chars.

    Owner: Lead. Feature F4.1.
    Inputs: raw article content and character cap (default 240).
    Outputs: normalised excerpt ending with ellipsis if truncated.
    Example: make_snippet("Un  texte   long", max_chars=240) -> "Un texte long"
    """
    normalized = " ".join(content.split())
    if len(normalized) <= max_chars:
        return normalized
    head = normalized[:max_chars]
    cut = head.rfind(" ")
    prefix = head[:cut] if cut > 0 else head
    return f"{prefix}…"


# @feature F4.1  to_retrieved_article - constructs a RetrievedArticle for one retrieval method
# @tests   backend/tests/f4_retrieval/test_common.py
# @demo    make demo F=F4.1
def to_retrieved_article(
    view: ArticleVersionView,
    score: float,
    rank: int,
    *,
    method: str,
) -> RetrievedArticle:
    """Convert a filtered view and method score/rank into a RetrievedArticle.

    Owner: Lead. Feature F4.1.
    Inputs: ArticleVersionView, score, 1-based rank, retrieval method name.
    Outputs: RetrievedArticle with found_by, method_scores and method_ranks populated.
    Example: to_retrieved_article(view, 0.8, 1, method="dense")
    """
    return RetrievedArticle(
        version_id=view.version_id,
        ref=view.ref,
        language=view.language,
        rank=rank,
        score=score,
        found_by=[method],
        method_scores={method: score},
        method_ranks={method: rank},
        heading_path=list(view.heading_path),
        snippet=make_snippet(view.content),
        norm_rank=view.norm_rank,
        is_interpretation=view.is_interpretation,
        superseded_note=None,
        parallel_ref=view.parallel_ref,
    )


# @feature F4.1  build_results - filters, truncates to k and assigns ranks for a retriever
# @tests   backend/tests/f4_retrieval/test_common.py
# @demo    make demo F=F4.1
def build_results(
    method: str,
    ranked: Sequence[tuple[int, float]],
    views: Mapping[int, ArticleVersionView],
    *,
    as_of: str,
    languages: tuple[CorpusLanguage, ...] | None,
    version_manager: VersionManager | None,
    k: int,
) -> list[RetrievedArticle]:
    """Filter ranked candidates, truncate to k, and assign 1-based ranks after filtering.

    Owner: Lead. Feature F4.1.
    Inputs: method name, ranked (version_id, score) pairs, views map, as_of, languages, VM, k.
    Outputs: list of up to k RetrievedArticle items with contiguous rank starting at 1.
    Example: build_results("bm25", [(1, 2.0)], views, as_of="2025-01-01", languages=None,
        version_manager=None, k=10)
    """
    filtered = filter_candidates(
        ranked,
        views,
        as_of=as_of,
        languages=languages,
        version_manager=version_manager,
    )
    return [
        to_retrieved_article(view, score, rank, method=method)
        for rank, (view, score) in enumerate(filtered[:k], start=1)
    ]


# @feature F4.1  format_result_line - formats one RetrievedArticle line for CLI output
# @tests   backend/tests/f4_retrieval/test_common.py
# @demo    make demo F=F4.1
def format_result_line(res: RetrievedArticle, *, show_found_by: bool = False) -> str:
    """Format one RetrievedArticle as pipe-delimited CLI text.

    Owner: Lead. Feature F4.1.
    Inputs: RetrievedArticle and optional flag appending the found_by column.
    Outputs: single formatted summary line.
    Example: format_result_line(hit, show_found_by=True)
    """
    heading = (res.heading_path[-1] if res.heading_path else "-")[:40]
    snippet = res.snippet[:100]
    base = f"{res.rank} | {res.score:.3f} | {res.ref} | {heading} | {snippet}"
    if show_found_by:
        return f"{base} | {','.join(res.found_by)}"
    return base
