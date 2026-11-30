"""Unit tests for shared F4 retrieval filtering and result builders."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.common.models import ArticleVersionView, Language
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.common import (
    build_results,
    format_result_line,
    make_snippet,
    validate_search_args,
)


def _make_view(
    version_id: int,
    *,
    language: Language = "fr",
    valid_from: str | None = None,
    valid_to: str | None = None,
    version_kind: str = "consolidated_snapshot",
    snapshot_not_before: str | None = "1997-01-11",
    abrogated_on: str | None = None,
    content: str = "Contenu fictif",
    heading_path: list[str] | None = None,
) -> ArticleVersionView:
    """Construct an ArticleVersionView using strictly FAKE attributes."""
    return ArticleVersionView(
        version_id=version_id,
        article_id=version_id,
        ref=f"fake-law#{version_id}",
        ref_key="fake-law",
        number=str(version_id),
        language=language,
        content=content,
        paragraphs=[content],
        heading_path=heading_path or ["Titre", "Chapitre"],
        valid_from=valid_from,
        valid_to=valid_to,
        version_kind=version_kind,
        page_start=1,
        page_end=1,
        is_abrogated_marker=False,
        norm_rank=2,
        is_interpretation=False,
        text_kind="loi",
        is_consolidated=True,
        snapshot_not_before=snapshot_not_before,
        abrogated_on=abrogated_on,
        source_document_id=1,
    )


class _StubVM(VersionManager):
    """FAKE VersionManager returning a fixed set of allowed version ids."""

    def __init__(self, allowed: set[int]) -> None:
        super().__init__(Path("unused.sqlite"))
        self.allowed = allowed
        self.calls: list[tuple[str, tuple[Language, ...] | None]] = []

    def versions_in_force(
        self,
        on: str,
        *,
        languages: tuple[Language, ...] | None = None,
    ) -> set[int]:
        """Record call parameters and return configured in-force version ids."""
        self.calls.append((on, languages))
        return set(self.allowed)


def test_build_results_filters_and_ranks_after_filtering() -> None:
    """Filtered-out items are skipped before contiguous rank 1..k assignment."""
    views = {
        1: _make_view(1, abrogated_on="2000-01-01"),
        2: _make_view(2, language="ar"),
        3: _make_view(3, language="fr"),
        4: _make_view(4, language="fr", valid_from="2030-01-01"),
        5: _make_view(5, language="fr"),
        6: _make_view(6, language="fr"),
    }
    ranked = [(999, 0.99), (1, 0.95), (2, 0.90), (3, 0.85), (4, 0.80), (5, 0.75), (6, 0.70)]
    results = build_results(
        "dense",
        ranked,
        views,
        as_of="2020-01-01",
        languages=("fr",),
        version_manager=None,
        k=2,
    )
    assert [r.version_id for r in results] == [3, 5]
    assert [r.rank for r in results] == [1, 2]
    assert [r.score for r in results] == [0.85, 0.75]
    assert all(r.found_by == ["dense"] for r in results)
    assert results[0].method_scores == {"dense": 0.85}
    assert results[1].method_ranks == {"dense": 2}


def test_build_results_languages_and_version_manager() -> None:
    """Verify language filtering (fr, ar, None) and injected VersionManager delegation."""
    views = {1: _make_view(1, language="fr"), 2: _make_view(2, language="ar")}
    ranked = [(2, 0.9), (1, 0.8)]
    both = build_results(
        "dense",
        ranked,
        views,
        as_of="2020-01-01",
        languages=None,
        version_manager=None,
        k=10,
    )
    assert [r.version_id for r in both] == [2, 1]
    ar_only = build_results(
        "dense",
        ranked,
        views,
        as_of="2020-01-01",
        languages=("ar",),
        version_manager=None,
        k=10,
    )
    assert [r.version_id for r in ar_only] == [2]

    vm = _StubVM({1})
    vm_hits = build_results(
        "bm25",
        ranked,
        views,
        as_of="2021-05-01",
        languages=("fr",),
        version_manager=vm,
        k=10,
    )
    assert [r.version_id for r in vm_hits] == [1]
    assert vm.calls == [("2021-05-01", ("fr",))]


def test_validate_search_args_snippet_and_format() -> None:
    """Verify validation errors, snippet truncation, and CLI line formatting."""
    assert validate_search_args("2022-03-04", 5, ("fr",)) == "2022-03-04"
    for bad_k in (0, 101, True, "3"):
        with pytest.raises(ValueError, match="k must be an int"):
            validate_search_args("2022-01-01", bad_k, None)  # type: ignore[arg-type]
    for bad_langs in ((), ("es",)):
        with pytest.raises(ValueError, match="languages"):
            validate_search_args("2022-01-01", 5, bad_langs)  # type: ignore[arg-type]

    snip = make_snippet(" ".join(["mot"] * 80), max_chars=25)
    assert len(snip) <= 26 and snip.endswith("…")

    hits = build_results(
        "dense",
        [(1, 0.5)],
        {1: _make_view(1, heading_path=["Chapitre Un"])},
        as_of="2020-01-01",
        languages=None,
        version_manager=None,
        k=1,
    )
    assert format_result_line(hits[0]) == "1 | 0.500 | fake-law#1 | Chapitre Un | Contenu fictif"
    assert (
        format_result_line(hits[0], show_found_by=True)
        == "1 | 0.500 | fake-law#1 | Chapitre Un | Contenu fictif | dense"
    )


class _StubVersionManager(VersionManager):
    """Fake VersionManager whose in-force lookup is not implemented."""

    def versions_in_force(
        self, on: str, *, languages: tuple[Language, ...] | None = None
    ) -> set[int]:
        """Raise NotImplementedError, as an unfinished F3.3 does.

        Inputs: ISO date and optional languages. Outputs: none, always raises.
        Example: _StubVersionManager(path).versions_in_force("2020-01-01") raises.
        """
        raise NotImplementedError("fake stub")


def test_filter_candidates_stub_vm_fallback_and_parallel_ref(tmp_path: Path) -> None:
    """Verify stub VersionManager falls back to version_reliably_in_force and keeps parallel_ref."""
    stub_vm = _StubVersionManager(tmp_path / "stub.sqlite")
    v1 = _make_view(1, language="fr").model_copy(update={"parallel_ref": "fake-law-ar#1"})
    v2 = _make_view(2, language="fr", abrogated_on="2010-01-01")
    hits = build_results(
        "bm25",
        [(1, 1.5), (2, 1.0)],
        {1: v1, 2: v2},
        as_of="2020-01-01",
        languages=None,
        version_manager=stub_vm,
        k=5,
    )
    assert [h.version_id for h in hits] == [1]
    assert hits[0].parallel_ref == "fake-law-ar#1"
