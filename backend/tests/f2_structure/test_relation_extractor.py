"""Tests for F2.4 relation extraction (laws 00-xx are invented)."""

import pytest

from app.common.llm_backends import FakeBackend
from app.common.llm_gateway import LLMGateway
from app.f2_structure.relation_extractor import RelationExtractor

A, B, SOURCE = "loi-00-99", "loi-00-98", "loi-00-01"


def _preamble(text: str) -> list[tuple[str | None, str | None, str]]:
    found = RelationExtractor().extract_from_preamble(text, main_ref_key=SOURCE)
    return [(r.to_ref_key, r.to_article_number, r.relation_type) for r in found]


def _all(text: str, known: tuple[str, ...] = (A, B)) -> list:
    extractor = RelationExtractor()
    return extractor.extract_from_text(text, source_ref_key=SOURCE, known_ref_keys=known)


def _text(text: str, known: tuple[str, ...] = (A, B)) -> list[tuple[str | None, str | None, str]]:
    return [(r.to_ref_key, r.to_article_number, r.relation_type) for r in _all(text, known)]


# --- preamble


@pytest.mark.parametrize(
    ("visa", "key"),
    [
        ("Vu la loi n° 00-99 du 3 mars 2000, modifiée et complétée, relative aux jetons ;", A),
        ("Vu l'ordonnance n° 00-21 du 9 juillet 2000 ;", "ordonnance-00-21"),
        ("Vu le décret présidentiel  n° 00-389 du 10 Joumada ;", "decret-presidentiel-00-389"),
        ("Vu le décret exécutif n° 15- 247 du 2 Dhou El Hidja ;", "decret-executif-15-247"),
        ("Vu la loi organique n° 00-15 du 22 Dhou ;", "loi-organique-00-15"),
        ("Vu le décret législatif n°00-03 ;", "decret-legislatif-00-03"),
        ("VU LA LOI N° 00-99 ;", A),
    ],
)
def test_visa(visa: str, key: str) -> None:
    assert _preamble(visa) == [(key, None, "cites")]


def test_several_visas_over_wrapped_lines() -> None:
    text = "Le Président,\nVu la loi n° 00-99 du\n3 mars 2000 ;\nVu la loi n° 00-98 ;\nDécrète :"
    assert _preamble(text) == [(A, None, "cites"), (B, None, "cites")]


def test_visa_with_articles_and_law_that_modified_it() -> None:
    text = "Vu la loi n° 00-99, modifiée par la loi n° 00-98, notamment ses articles 5 et 7 bis ;"
    assert _preamble(text) == [(A, "5", "cites"), (A, "7 bis", "cites")]


def test_constitution_is_unresolved() -> None:
    found = RelationExtractor().extract_from_preamble(
        "Vu la Constitution, notamment ses articles 91-7° et 141 ;", main_ref_key=SOURCE
    )
    assert [(r.to_ref_key, r.to_article_number, r.confidence) for r in found] == [(None, None, 0.3)]


def test_application_clause_in_the_preamble() -> None:
    text = "Vu la loi n° 00-98 ;\nPris en application de l'article 5 de la loi n° 00-99 ;"
    assert _preamble(text) == [(B, None, "cites"), (A, "5", "applies")]


@pytest.mark.parametrize(
    "text", ["", "Le ministre du travail,", "Vu la loi n° 00-01 ;", "Vue aérienne"]
)
def test_preamble_without_relation(text: str) -> None:
    assert _preamble(text) == []


def test_duplicate_visas_are_merged() -> None:
    assert _preamble("Vu la loi n° 00-99 ;\nVu la loi n° 00-99 ;") == [(A, None, "cites")]


# --- amendments


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("L'article 5 de la loi n° 00-99 est abrogé.", [(A, "5", "abrogates")]),
        (
            "L'article 5 de la loi n° 00-99 est modifié comme suit : « Art. 5. — A. »",
            [(A, "5", "modifies")],
        ),
        (
            "La loi n° 00-99 est complétée par un article 5 bis : « Art. 5 bis. — A. »",
            [(A, "5 bis", "completes")],
        ),
        (
            "L'article 5 de la loi n° 00-99 est complété par un alinéa : « A. »",
            [(A, "5", "completes")],
        ),
        ("L'alinéa 2 de l'article 5 de la loi n° 00-99 est abrogé.", [(A, "5", "modifies")]),
    ],
)
def test_amendment_relations(text: str, expected: list[tuple[str, str, str]]) -> None:
    assert _text(text) == expected


def test_each_law_gets_its_own_relations() -> None:
    text = (
        "Art. 1. — L'article 5 de la loi n° 00-99 est abrogé.\n"
        "Art. 2. — L'article 6 de la loi n° 00-98 est abrogé."
    )
    assert sorted(_text(text)) == sorted([(A, "5", "abrogates"), (B, "6", "abrogates")])


def test_date_evidence_and_confidence_are_kept() -> None:
    text = "L'article 5 de la loi n° 00-99 est abrogé à compter du 1er mai 2001."
    found = _all(text)[0]
    assert (found.effective_date, found.evidence_snippet) == ("2001-05-01", text)
    assert (found.from_ref_key, found.confidence) == (SOURCE, 1.0)


def test_amended_law_that_is_not_known_is_unresolved() -> None:
    found = _all("L'article 5 de la loi n° 00-77 est abrogé.")
    assert [(r.to_ref_key, r.to_article_number, r.confidence) for r in found] == [(None, "5", 0.3)]


@pytest.mark.parametrize("known", [(), (A,), (A, B)])
def test_amendment_without_a_named_law_belongs_to_no_known_law(known: tuple[str, ...]) -> None:
    """Giving it to every known law, or to the only one, would be a guess."""
    found = _all("L'article 5 est abrogé.", known)
    assert [(r.to_ref_key, r.to_article_number, r.relation_type) for r in found] == [
        (None, "5", "abrogates")
    ]


def test_law_remembered_from_the_previous_sentence() -> None:
    text = "L'article 5 de la loi n° 00-99 est abrogé. L'article 6 de la même loi est abrogé."
    assert _text(text) == [(A, "5", "abrogates"), (A, "6", "abrogates")]


# --- whole text


@pytest.mark.parametrize(
    "text",
    [
        "La loi n° 00-99 du 3 mars 2000 est abrogée.",
        "Est abrogée la loi n° 00-99.",
        "La loi n° 00-99 est et demeure abrogée.",
    ],
)
def test_whole_text_abrogation(text: str) -> None:
    assert (A, None, "abrogates") in _text(text)


@pytest.mark.parametrize(
    "text",
    [
        "Les dispositions contraires à la loi n° 00-99 sont abrogées.",
        "Le chapitre II de la loi n° 00-99 est abrogé.",
        "La loi n° 00-99 n'est pas abrogée.",
        "La loi n° 00-99 est abrogée et remplacée par la présente loi.",
    ],
)
def test_partial_abrogation_is_not_a_whole_abrogation(text: str) -> None:
    assert (A, None, "abrogates") not in _text(text)


# --- citations


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Conformément à la loi n° 00-99, il paie.", [(A, None, "cites")]),
        ("Selon l'article 5 de la loi n° 00-99, il paie.", [(A, "5", "cites")]),
        (
            "Selon les articles 5 et 7-1 de la loi n° 00-99.",
            [(A, "5", "cites"), (A, "7-1", "cites")],
        ),
        ("En application de l'article 5 de la loi n° 00-99, il paie.", [(A, "5", "applies")]),
        (
            "Le décret fixe les modalités d'application de l'article 5 de la loi n° 00-99.",
            [(A, "5", "applies")],
        ),
        ("En application de la loi n° 00-99, il paie.", [(A, None, "applies")]),
        ("Selon la loi n° 00-77, il paie.", [(None, None, "cites")]),
        ("Selon l'article 5 de la présente loi, il paie.", []),
        ("Selon la loi n° 00-01, il paie.", []),
        ("Il paie trois jetons.", []),
        ("", []),
    ],
)
def test_citations(text: str, expected: list[tuple[str | None, str | None, str]]) -> None:
    assert _text(text) == expected


def test_citation_inside_a_new_wording_is_ignored() -> None:
    text = (
        "L'article 5 de la loi n° 00-99 est modifié comme suit : "
        "« Art. 5. — Selon la loi n° 00-98, il paie. »"
    )
    assert _text(text) == [(A, "5", "modifies")]


def test_two_unknown_laws_stay_separate() -> None:
    text = "Selon la loi n° 00-71, il paie. Selon la loi n° 00-72, il paie."
    assert len(_text(text)) == 2


def test_known_law_cited_twice_is_merged() -> None:
    assert _text("Selon la loi n° 00-99, oui. Selon la loi n° 00-99, non.") == [(A, None, "cites")]


# --- limits


def test_arabic_is_refused() -> None:
    extractor = RelationExtractor()
    with pytest.raises(ValueError, match="Arabic"):
        extractor.extract_from_preamble("بمقتضى القانون", main_ref_key=SOURCE)
    with pytest.raises(ValueError, match="Arabic"):
        _all("القانون")


def test_unbalanced_quote_is_refused() -> None:
    with pytest.raises(ValueError, match="unbalanced"):
        _all("L'article 5 de la loi n° 00-99 est modifié comme suit : « Art. 5.")


def test_no_model_call(tmp_path) -> None:  # noqa: ANN001
    gateway = LLMGateway(backend=FakeBackend(), db_path=tmp_path / "fake.sqlite")
    extractor = RelationExtractor(gateway)
    extractor.extract_from_text(
        "L'article 5 est abrogé.", source_ref_key=SOURCE, known_ref_keys=[A]
    )
    assert gateway.stats()["requests"] == 0


def test_visa_without_number_is_not_resolved_by_a_number_quoted_later() -> None:
    text = "Vu l'arrêté du 4 juin 2000 pris en application de la loi n° 00-99 ;"
    assert _preamble(text)[0] == (None, None, "cites")


def test_source_is_never_its_own_target() -> None:
    text = "L'article 5 de la loi n° 00-01 est abrogé. La loi n° 00-01 est abrogée."
    assert _text(text, (A, SOURCE)) == []


def test_unknown_law_abrogated_as_a_whole_is_unresolved() -> None:
    found = _all("La loi n° 00-77 est abrogée.")
    assert [(r.to_ref_key, r.relation_type, r.confidence) for r in found] == [
        (None, "abrogates", 0.3)
    ]


def test_law_after_the_verb_is_not_abrogated() -> None:
    text = "La loi n° 00-99 est abrogée par la loi n° 00-98."
    assert _text(text) == [(A, None, "abrogates")]


def test_citation_in_a_sentence_next_to_an_amendment_is_kept() -> None:
    text = "L'article 5 de la loi n° 00-99 est abrogé. Selon la loi n° 00-98, il paie."
    assert sorted(_text(text), key=str) == sorted(
        [(A, "5", "abrogates"), (B, None, "cites")], key=str
    )
