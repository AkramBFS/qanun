"""Tests for F3.1 amendment parsing. Laws 00-99 and 00-98 and all wordings are invented."""

import pytest

from app.f3_versions.amendment_parser import parse_amendment_text
from app.f3_versions.amendment_text import join_wrapped_lines, normalize_number

LAW = "loi-00-99"
OF = "de la loi n° 00-99 du 3 mars 2000"


def _parse(text: str, default: str | None = None) -> list:
    return parse_amendment_text(text, target_ref_key=LAW, default_effective_date=default)


def _short(text: str) -> list[tuple[str, str, str | None]]:
    """Return (kind, number, new content) triples."""
    return [(op.kind, op.target_number, op.new_content) for op in _parse(text)]


# --- modify


@pytest.mark.parametrize(
    "lead",
    [
        f"L'article 5 {OF} est modifié comme suit :",
        f"L’article 5 {OF} est modifié et complété comme suit :",
        f"L'article 5 {OF}, modifiée et complétée, susvisée, est modifié et rédigé ainsi :",
        f"Art. 2. — L'article 5 {OF} est modifié comme suit :",
        f"Article 1er. — Les dispositions de l'article 5 {OF} sont modifiées comme suit :",
        f"L'article 5 {OF} est abrogé et remplacé par les dispositions suivantes :",
        f"Sont modifiées les dispositions de l'article 5 {OF} comme suit :",
        "Dans la loi n° 00-99, l'article 5 est remplacé par ce qui suit :",
    ],
)
def test_modify_with_full_wording(lead: str) -> None:
    text = f"{lead}\n« Art. 5. — Il reçoit cinq jetons. »"
    operations = _parse(text)
    assert [(op.kind, op.target_number) for op in operations] == [("modify", "5")]
    assert operations[0].new_content == "Il reçoit cinq jetons."
    assert operations[0].confidence == 1.0


def test_modify_several_articles_in_one_quote_and_in_several() -> None:
    lead = f"Les articles 5, 7 bis et 12-3 {OF} sont modifiés et complétés comme suit :"
    expected = [("modify", "5", "A."), ("modify", "7 bis", "B."), ("modify", "12-3", "C.")]
    one = f"{lead} « Art. 5. — A.\nArt. 7 bis. — B.\nArt. 12-3. — C. »"
    several = f"{lead} « Art. 5. — A. » « Art. 7 bis : B. » « Article 12-3 - C. »"
    assert _short(one) == expected
    assert _short(several) == expected


def test_unnumbered_quote_belongs_to_a_single_target() -> None:
    text = f"L'article 5 {OF} est modifié comme suit : « Il reçoit cinq jetons. »"
    assert _short(text) == [("modify", "5", "Il reçoit cinq jetons.")]


def test_unnumbered_quote_is_not_given_to_several_targets() -> None:
    text = f"Les articles 5 et 6 {OF} sont modifiés comme suit : « Il reçoit cinq jetons. »"
    assert _short(text) == [("modify", "5", None), ("modify", "6", None)]


def test_article_missing_from_the_quote_has_no_wording() -> None:
    operations = _parse(f"Les articles 5 et 6 {OF} sont modifiés comme suit : « Art. 5. — A. »")
    assert [(op.new_content, op.confidence) for op in operations] == [("A.", 1.0), (None, 0.3)]


@pytest.mark.parametrize(
    "body",
    [
        "............ (sans changement) ............ Nouvel alinéa.",
        "Début … (le reste sans changement).",
        "Début ... fin.",
        ". . . . . . fin.",
        "Sans\nchangement.",
        "",
    ],
)
def test_incomplete_wording_is_never_kept(body: str) -> None:
    text = f"L'article 5 {OF} est modifié comme suit : « Art. 5. — {body} »"
    operations = _parse(text)
    assert [(op.new_content, op.confidence) for op in operations] == [(None, 0.3)]


def test_wrapped_lines_are_joined_and_paragraphs_kept() -> None:
    text = (
        f"L'article 5 {OF} est modifié\ncomme suit :\n"
        "« Art. 5. — Il reçoit\ncinq jetons :\n- bleus,\n- verts.\nFin de\nl'article. »"
    )
    expected = "Il reçoit cinq jetons :\n- bleus,\n- verts.\nFin de l'article."
    assert _short(text) == [("modify", "5", expected)]


def test_reference_inside_the_wording_is_not_a_header_or_a_target() -> None:
    body = "Selon l'article 9 ci-dessus, les articles 3 et 4 sont abrogés."
    text = f"L'article 5 {OF} est modifié comme suit : « Art. 5. — {body} »"
    assert _short(text) == [("modify", "5", body)]


def test_duplicate_or_unnumbered_extra_wording_is_doubtful() -> None:
    lead = f"L'article 5 {OF} est modifié comme suit :"
    assert _short(f"{lead} « Art. 5. — A. » « Art. 5. — B. »") == [("modify", "5", None)]
    assert _short(f"{lead} « Art. 5. — A. » « Suite. »") == [("modify", "5", None)]


# --- partial changes


@pytest.mark.parametrize(
    "lead",
    [
        f"L'alinéa 2 de l'article 5 {OF} est abrogé.",
        f"Le deuxième alinéa de l'article 5 {OF} est supprimé.",
        f"L'article 5 (alinéa 2) {OF} est abrogé.",
        f"L'article 5, alinéas 2 et 3, {OF} est abrogé.",
        f"Les mots « trois jetons » de l'article 5 {OF} sont remplacés par « cinq jetons ».",
        f"La dernière phrase de l'article 5 {OF} est modifiée comme suit : « Texte. »",
        f"Le paragraphe 3 de l'article 5 {OF} est modifié comme suit : « Art. 5. — Texte. »",
    ],
)
def test_partial_change_never_replaces_or_abrogates_the_article(lead: str) -> None:
    operations = _parse(lead)
    assert [(op.kind, op.target_number) for op in operations] == [("modify", "5")]
    assert (operations[0].new_content, operations[0].confidence) == (None, 0.3)


# --- complete


@pytest.mark.parametrize(
    "by", ["par un alinéa", "par un nouvel alinéa", "in fine par un alinéa", "par deux alinéas"]
)
def test_complete_by_a_paragraph_at_the_end(by: str) -> None:
    text = f"L'article 5 {OF} est complété {by} rédigé comme suit : « Il reçoit un livre. »"
    assert _short(text) == [("complete", "5", "Il reçoit un livre.")]


@pytest.mark.parametrize(
    "by",
    [
        "par un alinéa, après l'alinéa 2, rédigé",
        "par un alinéa 3 rédigé",
        "par un alinéa inséré entre le premier et le deuxième alinéas",
    ],
)
def test_complete_elsewhere_than_at_the_end_is_doubtful(by: str) -> None:
    text = f"L'article 5 {OF} est complété {by} comme suit : « Il reçoit un livre. »"
    assert _short(text) == [("complete", "5", None)]


@pytest.mark.parametrize("quote", ["« Art. 5. — Il reçoit un livre. »", ""])
def test_complete_with_unclear_extent_is_doubtful(quote: str) -> None:
    assert _short(f"L'article 5 {OF} est complété comme suit : {quote}") == [
        ("complete", "5", None)
    ]


# --- insert


@pytest.mark.parametrize(
    "lead",
    [
        "La loi n° 00-99 du 3 mars 2000 est complétée par un article 5 bis rédigé comme suit :",
        "La loi n° 00-99 est complétée par l'article 5 bis rédigé ainsi qu'il suit :",
        "Il est inséré dans la loi n° 00-99 un article 5 bis rédigé comme suit :",
        "Il est inséré, après l'article 5 de la loi n° 00-99, un article 5 bis ainsi rédigé :",
        "Il est ajouté, entre les articles 5 et 6 de la loi n° 00-99, un article 5 bis :",
        "Le chapitre II de la loi n° 00-99 est complété par un nouvel article 5 bis :",
        "Il est créé dans la loi n° 00-99 un article 5-bis :",
    ],
)
def test_insert_one_article(lead: str) -> None:
    assert _short(f"{lead} « Art. 5 bis. — Texte neuf. »") == [("insert", "5 bis", "Texte neuf.")]


def test_insert_several_articles() -> None:
    text = (
        "La loi n° 00-99 est complétée par les articles 5 bis, 5 ter et 9-1 rédigés comme suit : "
        "« Art. 5 bis. — A. Art. 5 ter. — B. »"
    )
    assert [op.target_number for op in _parse(text)] == ["5 bis", "5 ter", "9-1"]
    text = text.replace("A. Art.", "A.\nArt.").replace("B. »", "B.\nArt. 9-1. — C. »")
    assert [op.new_content for op in _parse(text)] == ["A.", "B.", "C."]


def test_inserted_range_keeps_each_wording_with_doubt() -> None:
    text = (
        "La loi n° 00-99 est complétée par les articles 9-1 à 9-2 rédigés comme suit : "
        "« Art. 9-1. — A.\nArt. 9-2. — B. »"
    )
    assert _short(text) == [("insert", "9-1", "A."), ("insert", "9-2", "B.")]


# --- abrogate


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        (f"L'article 5 {OF} est abrogé.", ["5"]),
        (f"Les articles 5, 6 bis et 9-1 {OF} sont abrogés.", ["5", "6 bis", "9-1"]),
        (f"Sont abrogées les dispositions des articles 5 et 7 {OF}.", ["5", "7"]),
        (f"Sont et demeurent abrogés les articles 5 et 7 {OF}.", ["5", "7"]),
        (f"Les articles 5 à 8 {OF} sont abrogés.", ["5", "6", "7", "8"]),
        (f"Les articles 9-1 à 9-3 {OF} sont abrogés.", ["9-1", "9-2", "9-3"]),
        (f"La présente loi abroge l'article 5 {OF}.", ["5"]),
        (f"L'article 1er {OF} est abrogé.", ["1"]),
        (f"L'article premier {OF} est abrogé.", ["1"]),
        (f"L'article 87 bis 1 {OF} est abrogé.", ["87 bis 1"]),
        (f"L'article 5, ainsi que l'article 8, {OF} sont abrogés.", ["5", "8"]),
        (f"Toutes dispositions contraires, notamment l'article 5 {OF}, sont abrogées.", ["5"]),
        (f"Les articles 5 et 5 {OF} sont abrogés.", ["5"]),
        (f"Les articles 8 à 5 {OF} sont abrogés.", ["8", "5"]),
    ],
)
def test_abrogate(text: str, numbers: list[str]) -> None:
    operations = _parse(text)
    assert [op.target_number for op in operations] == numbers
    assert {op.kind for op in operations} == {"abrogate"}
    assert all(op.new_content is None for op in operations)


def test_range_is_doubtful_but_a_list_is_not() -> None:
    assert {op.confidence for op in _parse(f"Les articles 5 à 7 {OF} sont abrogés.")} == {0.3}
    assert {op.confidence for op in _parse(f"Les articles 5 et 7 {OF} sont abrogés.")} == {1.0}


def test_exceptions_and_references_are_not_targets() -> None:
    for text in (
        f"Les articles 5 et 6 {OF} sont abrogés, à l'exception de l'article 7.",
        f"A l'exception de l'article 7, les articles 5 et 6 {OF} sont abrogés.",
        f"Sous réserve des dispositions de l'article 7, les articles 5 et 6 {OF} sont abrogés.",
        f"Conformément à l'article 7, les articles 5 et 6 {OF} sont abrogés.",
        f"Sont abrogés les articles 5 et 6 {OF}, sauf les dispositions de l'article 7.",
    ):
        assert [op.target_number for op in _parse(text)] == ["5", "6"], text


def test_two_predicates_in_one_sentence() -> None:
    text = f"L'article 5 {OF} est abrogé et l'article 6 {OF} est modifié comme suit : « A. »"
    assert [(op.kind, op.target_number) for op in _parse(text)] == [
        ("abrogate", "5"),
        ("modify", "6"),
    ]


# --- nothing to extract


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Vu la loi n° 00-99 du 3 mars 2000, modifiée et complétée, relative aux jetons ;",
        "La présente loi a pour objet de modifier et compléter la loi n° 00-99.",
        "L'article 5 de la loi n° 00-98 est abrogé.",
        "L'article 5 de l'ordonnance n° 00-99 est abrogé.",
        "L'article 5 de la présente loi est abrogé.",
        "L'article 5 de la loi n° 00-99 n'est pas abrogé.",
        "Les articles 5 et 6 de la loi n° 00-99 ne sont pas modifiés.",
        "La loi n° 00-99 est abrogée.",
        "Les clauses prévues à l'article 5 sont modifiées d'un commun accord.",
        "Le travailleur visé à l'article 5 est remplacé.",
        "La présente loi sera publiée au Journal officiel.",
        "« L'article 5 de la loi n° 00-99 est abrogé. »",
    ],
)
def test_no_operation(text: str) -> None:
    assert _parse(text) == []


# --- which law


def test_law_is_matched_by_kind_and_number() -> None:
    text = "L'article 5 du décret législatif n° 00-99 est abrogé."
    assert _parse(text) == []
    found = parse_amendment_text(text, target_ref_key="decret-legislatif-00-99")
    assert [op.target_number for op in found] == ["5"]


def test_law_named_just_after_the_list_wins() -> None:
    text = "L'article 5 de la loi n° 00-99, modifiée par la loi n° 00-98, est abrogé."
    assert [op.target_number for op in _parse(text)] == ["5"]
    assert parse_amendment_text(text, target_ref_key="loi-00-98") == []


def test_each_list_keeps_its_own_law() -> None:
    text = "L'article 5 de la loi n° 00-98 et l'article 6 de la loi n° 00-99 sont abrogés."
    assert [op.target_number for op in _parse(text)] == ["6"]


def test_law_named_in_an_earlier_sentence_is_remembered() -> None:
    text = "L'article 5 de la loi n° 00-99 est abrogé. L'article 6 de la même loi est abrogé."
    assert [(op.target_number, op.confidence) for op in _parse(text)] == [("5", 1.0), ("6", 0.7)]
    other = text.replace("00-99", "00-98")
    assert _parse(other) == []


def test_no_law_named_at_all_is_accepted_with_less_confidence() -> None:
    operations = _parse("L'article 5 est abrogé.")
    assert [(op.target_number, op.confidence) for op in operations] == [("5", 0.7)]


# --- dates


@pytest.mark.parametrize(
    ("wording", "date"),
    [
        ("à compter du 1er mai 2001", "2001-05-01"),
        ("à partir du 15 août 2001", "2001-08-15"),
        ("A compter du 2 Chaoual 1421 correspondant au 28 décembre 2000", "2000-12-28"),
        ("à dater du 1 er février 2001", "2001-02-01"),
    ],
)
def test_date_in_the_sentence(wording: str, date: str) -> None:
    operations = _parse(f"L'article 5 {OF} est abrogé {wording}.", "1999-01-01")
    assert [op.effective_date for op in operations] == [date]


def test_date_of_the_whole_text_then_default() -> None:
    body = f"Art. 1. — L'article 5 {OF} est abrogé.\nArt. 2. — L'article 6 {OF} est abrogé"
    later = f"{body} à compter du 1er juin 2001."
    assert [op.effective_date for op in _parse(later, "1999-01-01")] == ["1999-01-01", "2001-06-01"]
    general = f"{body}.\nArt. 3. — La présente loi prend effet à compter du 1er mai 2001."
    assert [op.effective_date for op in _parse(general, "1999-01-01")] == ["2001-05-01"] * 2
    assert [op.effective_date for op in _parse(f"{body}.")] == [None, None]


@pytest.mark.parametrize(
    "extra",
    [
        "La loi prend effet le 1er mai 2001. Elle entre en vigueur le 2 mai 2001.",
        "Les dispositions de l'article 5 prennent effet à compter du 1er mai 2001.",
    ],
)
def test_ambiguous_general_date_uses_the_default_with_doubt(extra: str) -> None:
    operations = _parse(f"L'article 5 {OF} est abrogé. {extra}", "1999-01-01")
    assert [(op.effective_date, op.confidence) for op in operations] == [("1999-01-01", 0.3)]


def test_two_dates_in_one_sentence_are_ambiguous() -> None:
    text = f"L'article 5 {OF} est abrogé à compter du 1er mai 2001 et à partir du 1er mai 2002."
    assert [(op.effective_date, op.confidence) for op in _parse(text)] == [(None, 0.3)]


def test_other_dates_are_not_effective_dates() -> None:
    assert [op.effective_date for op in _parse(f"L'article 5 {OF} est abrogé.")] == [None]
    quoted = f"L'article 5 {OF} est modifié comme suit : « Payé à compter du 1er mai 2001. »"
    assert [op.effective_date for op in _parse(quoted)] == [None]


# --- errors


@pytest.mark.parametrize("text", ["« jamais fermé", "fermé » seul", "“ jamais fermé", 'un " seul'])
def test_unbalanced_quotes_raise(text: str) -> None:
    with pytest.raises(ValueError, match="unbalanced"):
        _parse(f"L'article 5 {OF} est modifié comme suit : {text}")


def test_nested_quotes_are_one_passage() -> None:
    text = f"L'article 5 {OF} est modifié comme suit : « Art. 5. — Le « jeton » est bleu. »"
    assert _short(text) == [("modify", "5", "Le « jeton » est bleu.")]


def test_arabic_text_is_refused() -> None:
    with pytest.raises(ValueError, match="Arabic"):
        _parse("تلغى المادة 5")


@pytest.mark.parametrize("bad", ["2001-13-01", "hier", ""])
def test_invalid_default_date_raises(bad: str) -> None:
    with pytest.raises(ValueError, match="(?i)date|month"):
        _parse("", bad)


def test_impossible_date_in_the_text_raises() -> None:
    with pytest.raises(ValueError, match="(?i)day"):
        _parse(f"L'article 5 {OF} est abrogé à compter du 31 février 2001.")


# --- evidence


def test_evidence_is_verbatim_and_can_be_parsed_again() -> None:
    text = (
        f"Art. 1. — L'article 5 {OF} est modifié comme suit : « Art. 5. — A. »\n"
        f"Art. 2. — L'article 6 {OF} est abrogé."
    )
    operations = _parse(text)
    assert [op.target_number for op in operations] == ["5", "6"]
    for operation in operations:
        assert operation.evidence in text
        assert _parse(operation.evidence) == [operation]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1er", "1"), ("premier", "1"), ("12  BIS", "12 bis"), ("12-bis", "12 bis"), ("73-1", "73-1"),
     ("12bis", "12 bis"), ("87 bis 1", "87 bis 1")],
)  # fmt: skip
def test_normalize_number(raw: str, expected: str) -> None:
    assert normalize_number(raw) == expected


def test_join_wrapped_lines_skips_blank_lines() -> None:
    assert join_wrapped_lines("a\n\n b\n1) c\nd.\ne") == "a b\n1) c d.\ne"


def test_printed_dotted_style_of_the_gazette_gives_no_wording() -> None:
    """Layout copied from JO n° 78 of 2026 (French edition, page 26); the wording is invented."""
    text = (
        f"L'article 5 {OF}, \nest modifié comme suit : \n"
        "« ............................................ ( sans changement jusqu’à)  \n"
        "— un jeton ; \n"
        "......................... ( le reste sans changement ) .......................... ». \n"
    )
    assert _short(text) == [("modify", "5", None)]


# --- cases found by attacking the first version of the parser


@pytest.mark.parametrize(
    "lead",
    [
        "ART. 2. - LES DISPOSITIONS DE L'ARTICLE 5 DE LA LOI N° 00-99 SONT MODIFIEES COMME SUIT :",
        f"L'article 5 {OF} est ainsi rédigé :",
        f"L'article 5 {OF} est désormais rédigé comme suit :",
        f"L'article 5 {OF} est respectivement modifié comme suit :",
        f"L'article 5 {OF} sera modifié comme suit :",
    ],
)
def test_other_ways_to_modify(lead: str) -> None:
    assert _short(f"{lead} « Art. 5. — A. »") == [("modify", "5", "A.")]


@pytest.mark.parametrize(
    "text",
    [
        "LES ARTICLES 5 ET 6 DE LA LOI N° 00-99 SONT ABROGES.",
        f"Les articles 5, et 6, {OF} sont abrogés.",
        f"Les articles 5 et 6 {OF} demeurent abrogés.",
        f"Les articles 5 et 6 {OF} sont et demeurent abrogés.",
        f"Les articles 5 et 6 {OF} seront abrogés.",
    ],
)
def test_other_ways_to_abrogate(text: str) -> None:
    assert [(op.kind, op.target_number) for op in _parse(text)] == [
        ("abrogate", "5"),
        ("abrogate", "6"),
    ]


@pytest.mark.parametrize(
    "text",
    [
        f"L'article 5 {OF} a été abrogé par la loi n° 00-98.",
        f"L'article 5 {OF} n'est abrogé que pour partie.",
        "La loi n° 00-99 est modifiée par les dispositions des articles 2 et 3 ci-dessous.",
        "Les dispositions de la loi n° 00-99 contraires à l'article 5 sont abrogées.",
        f"L'intitulé du chapitre II {OF} est modifié comme suit : « Texte »",
    ],
)
def test_other_texts_without_operation(text: str) -> None:
    assert _parse(text) == []


def test_header_with_a_mention_is_not_kept_in_the_wording() -> None:
    lead = f"L'article 5 {OF} est modifié comme suit :"
    assert _short(f"{lead} « Art. 5. (nouveau) — A. »") == [("modify", "5", "A.")]
    assert _short(f"{lead} « Art. 5 (alinéa 2) — A. »") == [("modify", "5", None)]
    assert _short(f"{lead} « Art. 5 A. »") == [("modify", "5", None)]


def test_quoted_article_missing_from_the_list_is_reported_with_doubt() -> None:
    operations = _parse(
        f"L'article 5 {OF} est modifié comme suit : « Art. 5. — A. » « Art. 6. — B. »"
    )
    assert [(op.target_number, op.confidence) for op in operations] == [("5", 1.0), ("6", 0.3)]


def test_law_modified_as_a_whole_gives_doubtful_operations() -> None:
    text = "La loi n° 00-99 est modifiée et complétée comme suit : « Art. 5. — A.\nArt. 6. — B. »"
    assert _short(text) == [("modify", "5", "A."), ("modify", "6", "B.")]
    assert {op.confidence for op in _parse(text)} == {0.3}


def test_paragraph_added_to_an_article() -> None:
    lead = f"Il est ajouté à l'article 5 {OF} un alinéa"
    assert _short(f"{lead} rédigé comme suit : « A. »") == [("complete", "5", "A.")]
    assert _short(f"{lead} 3 rédigé comme suit : « A. »") == [("complete", "5", None)]
    inserted = f"Il est inséré à l'article 5 {OF} un alinéa rédigé comme suit : « A. »"
    assert _short(inserted) == [("complete", "5", None)]


# --- cases found by mutation testing


@pytest.mark.parametrize(
    ("month", "number"),
    [("janvier", 1), ("février", 2), ("mars", 3), ("avril", 4), ("mai", 5), ("juin", 6),
     ("juillet", 7), ("août", 8), ("septembre", 9), ("octobre", 10), ("novembre", 11),
     ("décembre", 12)],
)  # fmt: skip
def test_every_month(month: str, number: int) -> None:
    operations = _parse(f"L'article 5 {OF} est abrogé à compter du 2 {month} 2001.")
    assert [op.effective_date for op in operations] == [f"2001-{number:02d}-02"]


@pytest.mark.parametrize(
    ("listed", "numbers"),
    [("5 à 5", ["5"]), ("9-1 à 10-3", ["9-1", "10-3"]), ("5 bis à 8", ["5 bis", "8"])],
)
def test_unusual_ranges(listed: str, numbers: list[str]) -> None:
    operations = _parse(f"Les articles {listed} {OF} sont abrogés.")
    assert [op.target_number for op in operations] == numbers


def test_date_of_one_sentence_does_not_weaken_the_others() -> None:
    text = f"L'article 5 {OF} est abrogé. L'article 6 {OF} est abrogé à compter du 1er mai 2001."
    assert [op.confidence for op in _parse(text, "1999-01-01")] == [1.0, 1.0]


def test_abrogation_never_carries_a_wording() -> None:
    assert _short(f"L'article 5 {OF} est abrogé : « Art. 5. — A. »") == [("abrogate", "5", None)]


def test_partial_change_does_not_add_the_other_quoted_articles() -> None:
    text = f"L'alinéa 2 de l'article 5 {OF} est modifié comme suit : « Art. 6. — A. »"
    assert _short(text) == [("modify", "5", None)]


def test_text_before_the_first_quoted_header_is_left_out() -> None:
    text = f"L'article 5 {OF} est modifié comme suit : « Chapeau.\nArt. 5. — A. »"
    assert _short(text) == [("modify", "5", "A.")]


@pytest.mark.parametrize("verb", ["demeure", "est et demeure"])
def test_singular_demeure(verb: str) -> None:
    assert _short(f"L'article 5 {OF} {verb} abrogé.") == [("abrogate", "5", None)]
