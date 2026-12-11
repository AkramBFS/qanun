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


# --- real JORADP patterns


def test_unnamed_code_does_not_leak_articles_to_next_numbered_law() -> None:
    text = (
        "Sont abrogées toutes dispositions contraires à la présente ordonnance, notamment "
        "les articles 10, 11 et 11 bis du code pénal et l'article 20 de la loi n° 00-99."
    )
    assert _text(text) == [
        (None, "10", "abrogates"),
        (None, "11", "abrogates"),
        (None, "11 bis", "abrogates"),
        (A, "20", "abrogates"),
    ]


def test_multi_law_notamment_abrogation_keeps_whole_and_partial_targets() -> None:
    text = (
        "Toutes dispositions contraires à celles de la présente loi sont abrogées, "
        "notamment l'ordonnance n° 00-97 relative aux jetons, les articles 1 à 3 de la "
        "loi n° 00-98 relative aux jetons et la loi n° 00-99 relative aux jetons."
    )
    known = ("ordonnance-00-97", B, A)
    assert sorted(_text(text, known), key=str) == sorted(
        [
            ("ordonnance-00-97", None, "abrogates"),
            (B, "1", "abrogates"),
            (B, "2", "abrogates"),
            (B, "3", "abrogates"),
            (A, None, "abrogates"),
        ],
        key=str,
    )


def test_notamment_celles_du_decret_is_abrogation() -> None:
    text = (
        "Toutes dispositions contraires au présent décret sont abrogées, "
        "notamment celles du décret exécutif n° 00-95 du 14 mars 2000 susvisé."
    )
    assert _text(text, ("decret-executif-00-95",)) == [("decret-executif-00-95", None, "abrogates")]


def test_visa_expands_article_range() -> None:
    text = "Vu la loi n° 00-99, modifiée, notamment ses articles 22 à 24 et 50, alinéa 2 ;"
    assert _preamble(text) == [
        (A, "22", "cites"),
        (A, "23", "cites"),
        (A, "24", "cites"),
        (A, "50", "cites"),
    ]


def test_object_clause_proposes_modify_and_complete() -> None:
    text = (
        "La présente loi a pour objet de modifier et de compléter "
        "les dispositions de la loi n° 00-99 relative aux jetons."
    )
    assert _text(text) == [(A, None, "modifies"), (A, None, "completes")]


def test_coordinated_application_marks_both_laws_as_applies() -> None:
    text = (
        "La liste est fixée, en application des dispositions de l'article 5 de la loi n° 00-99 "
        "relative aux jetons et des dispositions des articles 7 et 8 de la loi n° 00-98."
    )
    assert _text(text) == [(A, "5", "applies"), (B, "7", "applies"), (B, "8", "applies")]


@pytest.mark.parametrize(
    ("preamble", "expected"),
    [
        (
            "Arrêté du 1er juin 2000 portant application à l'institut "
            "des dispositions du décret exécutif n° 00-95 ;",
            [("decret-executif-00-95", None, "applies")],
        ),
        (
            "Arrêté du 2 juin 2000 relatif à l'application des dispositions "
            "de l'article 10 du décret législatif n° 00-94.",
            [("decret-legislatif-00-94", "10", "applies")],
        ),
    ],
)
def test_preamble_application_variants(
    preamble: str, expected: list[tuple[str | None, str | None, str]]
) -> None:
    assert _preamble(preamble) == expected


def test_law_without_numero_sign_is_still_recognized() -> None:
    text = "L'article 16 de la loi 00-99 du 2 juin 2000 susvisée est modifié comme suit : « A. »"
    assert _text(text) == [(A, "16", "modifies")]


@pytest.mark.parametrize(
    ("text", "expected_kind"),
    [
        (
            "Les dispositions de l'arrêté du 28 mars 2000 portant constitution, sont abrogées.",
            "abrogates",
        ),
        (
            "L'arrêté du 1er juin 2000 portant nomination des membres, est modifié comme suit :",
            "modifies",
        ),
        (
            "La liste annexée à l'arrêté interministériel du 1er juin 2000 susvisé, "
            "est complétée par le site X.",
            "completes",
        ),
    ],
)
def test_date_only_arrete_changes_are_unresolved(text: str, expected_kind: str) -> None:
    found = _all(text)
    assert [(r.to_ref_key, r.to_article_number, r.relation_type, r.confidence) for r in found] == [
        (None, None, expected_kind, 0.3)
    ]


def test_term_insertion_into_existing_articles_is_completes() -> None:
    text = "Il est ajouté une mention aux articles 5 et 6 de la loi n° 00-99."
    assert _text(text) == [(A, "5", "completes"), (A, "6", "completes")]


def test_llm_fallback_extracts_relations_when_regex_finds_none(tmp_path) -> None:  # noqa: ANN001
    """Cached LLM fallback triggers only when deterministic rules find no relation."""
    from app.common.migrate import db_init

    db_path = tmp_path / "rel_llm.sqlite"
    db_init(db_path)
    payload = (
        '{"relations": ['
        '{"to_ref_key": "loi-00-99", "to_article_number": "5", "relation_type": "cites", '
        '"evidence": "le regime antérieur"},'
        '{"to_ref_key": "loi-inconnue", "to_article_number": null, "relation_type": "abrogates", '
        '"evidence": "texte antérieur"}'
        "]}"
    )
    gateway = LLMGateway(
        backend=FakeBackend(scripted={"relation_extract": [payload]}),
        db_path=db_path,
    )
    extractor = RelationExtractor(gateway)
    found = extractor.extract_from_text(
        "Le présent texte renvoie au régime antérieur sur le repos.",
        source_ref_key=SOURCE,
        known_ref_keys=[A],
    )
    assert gateway.stats()["requests"] == 1
    assert [(r.to_ref_key, r.to_article_number, r.relation_type, r.confidence) for r in found] == [
        (A, "5", "cites", 0.6),
        (None, None, "abrogates", 0.3),
    ]


def test_persist_proposed_relations_saves_resolved_and_unresolved(tmp_path) -> None:  # noqa: ANN001
    """persist_proposed_relations stores both resolved ('proposed') and E07 ('unresolved') rows."""
    import sqlite3

    from app.common.migrate import db_init
    from app.common.repository import insert_article, insert_legal_text
    from app.f2_structure.relation_extractor import persist_proposed_relations
    from app.f2_structure.review_queue import ReviewQueue

    db_path = tmp_path / "rel_persist.sqlite"
    db_init(db_path)
    conn = sqlite3.connect(db_path)
    try:
        insert_legal_text(conn, ref_key=SOURCE, kind="loi", norm_rank=2)
        target_id = insert_legal_text(conn, ref_key=A, kind="loi", norm_rank=2)
        insert_article(
            conn,
            legal_text_id=target_id,
            unit_id=None,
            number="5",
            base_number=5,
            sub_number=None,
            suffix=None,
            order_idx=1,
        )
        conn.commit()
    finally:
        conn.close()

    proposals = _all(
        "L'article 5 de la loi n° 00-99 est abrogé. La loi n° 00-77 est abrogée.",
        known=(A,),
    )
    assert persist_proposed_relations(db_path, proposals) == 2

    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(
            "SELECT to_text_id, to_article_id, relation_type, status FROM text_relation ORDER BY id"
        ).fetchall()
        assert rows == [
            (target_id, 1, "abrogates", "proposed"),
            (None, None, "abrogates", "unresolved"),
        ]
    finally:
        conn.close()

    items = ReviewQueue(db_path).list_items(kind="relation", status="open")
    assert len(items) == 2
    assert all(item.status == "open" for item in items)
