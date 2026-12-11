"""Tests for F5.3 verifier normalisation and checks 1-6. All data is FAKE, never real law."""

import sys
from pathlib import Path

import pytest

from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import ArticleVersionView, Claim, GeneratedAnswer, VerificationReport
from app.common.repository import (
    insert_article,
    insert_article_version,
    insert_legal_text,
    llm_cache_put,
)
from app.f5_reasoning.verifier import (
    NEWER_VERSION_NOTICES,
    CitationVerifier,
    normalize_for_match,
)

ON = "2025-01-01"
TEXT = "L’employé fictif reçoit trois jetons bleus."
QUOTE = "reçoit trois jetons bleus"
DB: dict[str, Path] = {}


@pytest.fixture(autouse=True)
def fake_db(tmp_path: Path) -> Path:
    """Create a FAKE database where article 1 has versions 1 and 2, and article 2 version 3."""
    path = tmp_path / "fake.sqlite"
    db_init(path)
    conn = connect(path)
    law = insert_legal_text(conn, ref_key="fake-law", kind="loi", norm_rank=2)
    for number, count in ((1, 2), (2, 1)):
        article = insert_article(
            conn,
            legal_text_id=law,
            unit_id=None,
            number=str(number),
            base_number=number,
            sub_number=None,
            suffix=None,
            order_idx=number,
        )
        for _ in range(count):
            insert_article_version(
                conn,
                article_id=article,
                content=TEXT,
                paragraphs=[TEXT],
                valid_from="1990-01-01",
                version_kind="original",
            )
    conn.commit()
    conn.close()
    DB["path"] = path
    return path


def _set_dates(path: Path, version_id: int, start: str | None, kind: str = "amendment") -> None:
    """Change the start date and kind of one FAKE version."""
    conn = connect(path)
    conn.execute(
        "UPDATE article_version SET valid_from = ?, version_kind = ? WHERE id = ?",
        (start, kind, version_id),
    )
    conn.commit()
    conn.close()


def _view(ref: str = "fake-law#1", content: str = TEXT, **changes: object) -> ArticleVersionView:
    """Build a FAKE snapshot version in force on ON unless changes say otherwise."""
    ref_key, number = ref.split("#")
    fields: dict[str, object] = {
        "version_id": 1,
        "article_id": 1,
        "ref": ref,
        "ref_key": ref_key,
        "number": number,
        "language": "fr",
        "content": content,
        "paragraphs": [content],
        "heading_path": [],
        "valid_from": None,
        "valid_to": None,
        "version_kind": "consolidated_snapshot",
        "page_start": None,
        "page_end": None,
        "is_abrogated_marker": False,
        "norm_rank": 2,
        "is_interpretation": False,
        "text_kind": "loi",
        "is_consolidated": True,
        "snapshot_not_before": "2001-01-01",
        "source_document_id": None,
    }
    return ArticleVersionView(**(fields | changes))


def _claim(quote: str = QUOTE, ref: str = "fake-law#1") -> Claim:
    """Build a FAKE claim."""
    return Claim(sentence="Phrase fictive.", ref=ref, quote=quote)


def _verify(
    claims: list[Claim], context: list[ArticleVersionView], as_of: str = ON, **answer: object
) -> VerificationReport:
    """Run the verifier on an answer made of the claim sentences."""
    calc = answer.pop("calc_outputs", ())
    fields = {"short_answer": claims[0].sentence if claims else "", "explanation": ""} | answer
    generated = GeneratedAnswer(claims=claims, **fields)
    verifier = CitationVerifier(DB["path"])
    return verifier.verify(generated, context=context, as_of=as_of, calc_outputs=calc)


def _outcomes(report: VerificationReport) -> dict[str, bool]:
    """Map check name to outcome for checks 1 to 3 of a report holding a single claim."""
    names = ("ref_exists", "in_force", "quote_substring")
    return {check.name: check.passed for check in report.checks if check.name in names}


def _check(report: VerificationReport, name: str) -> bool:
    """Tell whether every result of one named check passed."""
    found = [check.passed for check in report.checks if check.name == name]
    assert found, name
    return all(found)


@pytest.mark.parametrize("mark", ["’", "‘", "ʼ", "`", "´"])
def test_normalize_unifies_apostrophes(mark: str) -> None:
    assert normalize_for_match(f"l{mark}objet") == "l'objet"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("a b c", "a b c"),
        ("  a \t\n  b  ", "a b"),
        ("ARTICLE Étoile", "article étoile"),
        ("été", "été"),
        ("كَتَّبْ", "كتب"),
        ("كــتب", "كتب"),
        ("trois 3, (5) !", "trois 3, (5) !"),
        ("ًـ  ", ""),
        ("", ""),
    ],
)
def test_normalize_cases(raw: str, expected: str) -> None:
    assert normalize_for_match(raw) == expected


def test_normalize_is_idempotent_on_every_unicode_character() -> None:
    for code in range(sys.maxunicode + 1):
        once = normalize_for_match(f"a{chr(code)}b")
        assert normalize_for_match(once) == once, hex(code)


@pytest.mark.parametrize(
    "raw",
    [
        "اـٔ",  # removing the tatweel lets alef and hamza compose
        "أَ",
        "eـ́",
        "`´",
    ],
)
def test_normalize_is_idempotent_when_removal_enables_composition(raw: str) -> None:
    once = normalize_for_match(raw)
    assert normalize_for_match(once) == once


def test_valid_claim_passes_all_checks() -> None:
    report = _verify([_claim()], [_view()])
    assert report.passed
    assert report.failures == []
    assert [(c.name, c.passed, c.claim_index) for c in report.checks] == [
        ("ref_exists", True, 0),
        ("in_force", True, 0),
        ("quote_substring", True, 0),
        ("numbers_grounded", True, 0),
        ("numbers_grounded", True, None),
        ("sentences_mapped", True, None),
        ("newer_version_stated", True, None),
    ]


def test_unknown_ref_fails_every_check() -> None:
    report = _verify([_claim(ref="fake-law#99")], [_view()])
    assert not report.passed
    assert _outcomes(report) == {"ref_exists": False, "in_force": False, "quote_substring": False}
    assert report.failures == ["claim 0: fake-law#99 is not in the provided context"]


def test_ref_must_match_exactly() -> None:
    assert not _verify([_claim(ref="FAKE-LAW#1")], [_view()]).passed


@pytest.mark.parametrize("quote", ["trois bleus", "bleus jetons", "trois ... bleus"])
def test_quote_must_be_one_contiguous_passage(quote: str) -> None:
    assert _outcomes(_verify([_claim(quote=quote)], [_view()]))["quote_substring"] is False


def test_quote_altered_by_one_word_fails_with_message() -> None:
    report = _verify([_claim(quote="reçoit quatre jetons bleus")], [_view()])
    assert _outcomes(report) == {"ref_exists": True, "in_force": True, "quote_substring": False}
    assert report.failures == ["claim 0: quote not found in fake-law#1"]


def test_quote_from_another_article_fails() -> None:
    other = _view("fake-law#2", "Autre texte inventé.", version_id=3, article_id=2)
    context = [_view(), other]
    assert not _verify([_claim(ref="fake-law#2")], context).passed


@pytest.mark.parametrize("quote", ["", "   ", " \n", "َـ"])
def test_empty_quote_fails(quote: str) -> None:
    report = _verify([_claim(quote=quote)], [_view()])
    assert _outcomes(report)["quote_substring"] is False


def test_quote_matches_after_normalization() -> None:
    assert _verify([_claim(quote="l'EMPLOYÉ  fictif reçoit\ntrois jetons")], [_view()]).passed


def test_before_snapshot_is_not_reliably_in_force() -> None:
    report = _verify([_claim()], [_view()], as_of="2000-12-31")
    assert _outcomes(report) == {"ref_exists": True, "in_force": False, "quote_substring": True}
    assert "before snapshot" in report.failures[0]
    assert not report.passed


@pytest.mark.parametrize(
    ("bounds", "expected"),
    [
        ({"valid_from": "2025-01-01"}, True),
        ({"valid_from": "2025-01-02"}, False),
        ({"valid_to": "2025-01-01"}, True),
        ({"valid_to": "2024-12-31"}, False),
        ({"abrogated_on": "2025-01-01"}, False),
        ({"abrogated_on": "2025-01-02"}, True),
    ],
)
def test_in_force_boundaries(bounds: dict[str, str], expected: bool) -> None:
    report = _verify([_claim()], [_view(**bounds)])
    assert _outcomes(report)["in_force"] is expected


def test_one_bad_claim_among_several_fails_the_report() -> None:
    report = _verify([_claim(), _claim(quote="absent"), _claim()], [_view()])
    assert not report.passed
    assert len(report.checks) == 15
    assert [c.claim_index for c in report.checks if not c.passed] == [1]
    assert report.failures == ["claim 1: quote not found in fake-law#1"]


def test_duplicate_ref_checks_the_version_the_composer_displays() -> None:
    """The composer maps a ref to its last view, so the verifier must check that one too."""
    old = _view(content="Texte ancien.")
    assert _verify([_claim()], [old, _view(version_id=2)]).passed
    assert not _verify([_claim()], [_view(version_id=2), old]).passed


def test_no_claims_fails_with_a_message() -> None:
    report = _verify([], [_view()])
    assert not report.passed
    assert report.failures == ["answer contains no claim"]


def test_cannot_answer_passes_without_checks() -> None:
    report = _verify([_claim(quote="absent")], [], cannot_answer=True)
    assert report.passed
    assert report.checks == []
    assert report.failures == []


def test_attempt_is_reported() -> None:
    generated = GeneratedAnswer(short_answer="s", explanation="e", claims=[_claim()])
    verifier = CitationVerifier(DB["path"])
    report = verifier.verify(generated, context=[_view()], as_of=ON, attempt=2)
    assert report.attempt == 2


def test_malformed_as_of_raises() -> None:
    with pytest.raises(ValueError, match="Invalid ISO date"):
        _verify([_claim()], [_view()], as_of="01/01/2025")


def _say(
    sentence: str, content: str = TEXT, as_of: str = ON, **answer: object
) -> VerificationReport:
    """Verify one claim whose sentence is also the short answer."""
    claim = Claim(sentence=sentence, ref="fake-law#1", quote=content)
    return _verify([claim], [_view(content=content)], as_of, **answer)


@pytest.mark.parametrize(
    ("sentence", "content"),
    [
        ("Il reçoit 3 jetons.", TEXT),
        ("Il reçoit trois jetons.", "Il reçoit 3 jetons."),
        ("Le délai est de 15 jours.", "Le délai est de quinze (15) jours."),
        ("يحصل على ثلاثة أشياء.", TEXT),
        ("Il dispose de 2,5 jours.", "Il dispose de deux jours et demi."),
        ("Depuis le 11/01/1997.", "Applicable le 11 janvier 1997."),
        ("Sans nombre.", TEXT),
    ],
)
def test_numbers_present_in_the_article_pass(sentence: str, content: str) -> None:
    report = _say(sentence, content)
    assert report.passed, report.failures


@pytest.mark.parametrize(
    ("sentence", "content"),
    [
        ("Il reçoit quatre jetons.", TEXT),
        ("Il reçoit 4 jetons.", TEXT),
        ("يحصل على أربعة أشياء.", TEXT),
        ("Le délai est d'un mois.", "Le délai est de six (6) mois."),
        ("Il dispose de 2 jours.", "Il dispose de deux jours et demi."),
        ("Depuis le 12/01/1997.", "Applicable le 11 janvier 1997."),
        ("Le délai est de 73 jours.", "Selon l'article 73-1, il existe un délai."),
        ("Il reçoit 30 jetons.", TEXT),
    ],
)
def test_invented_numbers_fail(sentence: str, content: str) -> None:
    report = _say(sentence, content)
    assert not _check(report, "numbers_grounded")
    assert not report.passed


def test_number_failure_message_names_the_number() -> None:
    report = _say("Il reçoit 4 jetons.")
    assert report.failures[0] == "claim 0: number or date not found in fake-law#1: 4"


@pytest.mark.parametrize(
    "sentence",
    [
        "Selon l'article 1 de la loi 90-11, oui.",
        "Selon les articles 1 et 2, oui.",
        "Selon l'article 1er, oui.",
        "Selon fake-law-90-11#1, oui.",
        "طبقا للمادة 1 من القانون 90-11.",
        "Loi 90\u201111, article 1.",
    ],
)
def test_citing_the_cited_articles_is_allowed(sentence: str) -> None:
    views = [
        _view("fake-law-90-11#1", "Texte alpha."),
        _view("fake-law-90-11#2", "Texte beta.", version_id=3, article_id=2),
    ]
    claims = [Claim(sentence=sentence, ref=view.ref, quote=view.content) for view in views]
    report = _verify(claims, views)
    assert report.passed, report.failures


@pytest.mark.parametrize(
    "sentence",
    ["Selon l'article 9, oui.", "Selon les articles 1 et 9, oui.", "Selon la loi 97-03, oui."],
)
def test_citing_another_article_fails(sentence: str) -> None:
    assert not _check(_say(sentence, "Texte alpha."), "numbers_grounded")


@pytest.mark.parametrize("sentence", ["Il attend 1 mois.", "L'article 1 donne 1 mois."])
def test_article_number_does_not_allow_a_quantity(sentence: str) -> None:
    assert not _check(_say(sentence, "Texte alpha."), "numbers_grounded")


def test_suffixed_article_number_is_not_the_plain_one() -> None:
    claim = Claim(sentence="Selon l'article 1 bis.", ref="fake-law#1 bis", quote="Texte alpha.")
    view = _view("fake-law#1 bis", "Texte alpha.")
    assert _verify([claim], [view]).passed
    plain = claim.model_copy(update={"sentence": "Selon l'article 1."})
    assert not _verify([plain], [view]).passed


def test_calculator_output_allows_its_number() -> None:
    assert not _say("Soit 48 jours.").passed
    assert _say("Soit 48 jours.", calc_outputs=("48 jours",)).passed


def test_claim_number_must_be_in_its_own_article() -> None:
    other = _view("fake-law#2", "Il faut sept jours.", version_id=3, article_id=2)
    claims = [
        Claim(sentence="Il reçoit sept jetons.", ref="fake-law#1", quote=QUOTE),
        Claim(sentence="Il faut sept jours.", ref="fake-law#2", quote="Il faut sept jours"),
    ]
    report = _verify(claims, [_view(), other])
    bad = [c.claim_index for c in report.checks if c.name == "numbers_grounded" and not c.passed]
    assert bad == [0]


@pytest.mark.parametrize("field", ["short_answer", "explanation"])
def test_number_in_answer_text_is_checked(field: str) -> None:
    report = _verify([_claim()], [_view()], **{field: "Il reçoit 9 jetons."})
    bad = [c.claim_index for c in report.checks if c.name == "numbers_grounded" and not c.passed]
    assert bad == [None]


def test_asked_date_and_stored_dates_are_allowed() -> None:
    claim = Claim(sentence="Au 01/01/2025, depuis le 2 mars 2003.", ref="fake-law#1", quote=QUOTE)
    assert _check(_verify([claim], [_view(valid_from="2003-03-02")]), "numbers_grounded")
    assert not _check(_verify([claim], [_view()]), "numbers_grounded")


@pytest.mark.parametrize(
    "text",
    [
        "Phrase fictive.",
        "PHRASE  fictive",
        "- Phrase fictive.\n- Phrase fictive !",
        "",
    ],
)
def test_answer_made_of_claim_sentences_passes(text: str) -> None:
    assert _verify([_claim()], [_view()], explanation=text).passed


@pytest.mark.parametrize(
    "text",
    [
        "Phrase inventée.",
        "Phrase fictive. Phrase inventée.",
        "Phrase fictive\nPhrase inventée",
        "Il est faux que phrase fictive.",
        "Phrase non fictive.",
        "Phrase",
    ],
)
def test_sentence_without_claim_fails(text: str) -> None:
    for field in ("short_answer", "explanation"):
        report = _verify([_claim()], [_view()], **{field: text})
        assert not _check(report, "sentences_mapped"), (field, text)
        assert not report.passed


def test_multi_sentence_claim_and_arabic_question_mark() -> None:
    claim = Claim(sentence="Phrase une. Phrase deux.", ref="fake-law#1", quote=QUOTE)
    ok = _verify([claim], [_view()], short_answer="Phrase deux.", explanation="Phrase une.")
    assert _check(ok, "sentences_mapped")
    arabic = Claim(sentence="هل هذا صحيح؟ نعم.", ref="fake-law#1", quote=QUOTE)
    assert _verify([arabic], [_view()], short_answer="نعم.").passed


@pytest.mark.parametrize("notice", list(NEWER_VERSION_NOTICES.values()))
def test_newer_version_must_be_stated(fake_db: Path, notice: str) -> None:
    _set_dates(fake_db, 2, "2025-01-02")
    silent = _verify([_claim()], [_view()])
    assert not _check(silent, "newer_version_stated")
    assert "fake-law#1" in silent.failures[-1]
    assert NEWER_VERSION_NOTICES["fr"] in silent.failures[-1]
    stated = _verify([_claim()], [_view()], explanation=notice)
    assert stated.passed, stated.failures


@pytest.mark.parametrize("start", ["1980-01-01", ON, "1990-01-01"])
def test_version_not_after_the_asked_date_is_not_newer(fake_db: Path, start: str) -> None:
    _set_dates(fake_db, 2, start)
    assert _verify([_claim()], [_view()]).passed


def test_snapshot_taken_after_the_asked_date_is_newer(fake_db: Path) -> None:
    _set_dates(fake_db, 2, None, "consolidated_snapshot")
    old = _view(valid_from="1990-01-01", version_kind="original")
    assert not _check(_verify([_claim()], [old], "2000-12-31"), "newer_version_stated")
    assert _check(_verify([_claim()], [old], "2001-01-01"), "newer_version_stated")
    unknown = old.model_copy(update={"snapshot_not_before": None})
    assert _check(_verify([_claim()], [unknown], "2000-12-31"), "newer_version_stated")


def test_undated_original_is_not_newer(fake_db: Path) -> None:
    _set_dates(fake_db, 2, None, "original")
    old = _view(valid_from="1990-01-01", version_kind="original")
    assert _check(_verify([_claim()], [old], "2000-12-31"), "newer_version_stated")


def test_false_newer_version_notice_fails() -> None:
    report = _verify([_claim()], [_view()], explanation=NEWER_VERSION_NOTICES["fr"])
    assert report.failures == ["the answer states a newer version but none exists"]


def test_newer_version_of_an_uncited_article_is_ignored(fake_db: Path) -> None:
    _set_dates(fake_db, 3, "2030-01-01")
    other = _view("fake-law#2", version_id=3, article_id=2)
    assert _verify([_claim()], [_view(), other]).passed


@pytest.mark.parametrize("changes", [{"version_id": 99}, {"article_id": 99}, {"version_id": 3}])
def test_version_missing_from_the_database_fails(changes: dict[str, int]) -> None:
    report = _verify([_claim()], [_view(**changes)])
    assert report.failures == ["fake-law#1: cited version is not in the database"]


def test_missing_database_raises_and_is_not_created(tmp_path: Path) -> None:
    DB["path"] = tmp_path / "missing.sqlite"
    with pytest.raises(FileNotFoundError, match="missing.sqlite"):
        _verify([_claim()], [_view()])
    assert not DB["path"].exists()


def test_cited_snapshot_is_not_newer_than_itself(fake_db: Path) -> None:
    _set_dates(fake_db, 1, None, "consolidated_snapshot")
    report = _verify([_claim()], [_view()], "2000-12-31")
    assert _check(report, "newer_version_stated")


@pytest.mark.parametrize(
    "quote", [".", "r", "...", "trois", "trois jetons", "ois jetons ble", "çoit trois jetons"]
)
def test_meaningless_or_cut_quote_fails(quote: str) -> None:
    assert not _check(_verify([_claim(quote=quote)], [_view()]), "quote_substring")


def test_short_quote_is_accepted_when_it_is_the_whole_article() -> None:
    assert _verify([_claim(quote="Texte fictif")], [_view(content="Texte fictif.")]).passed


def test_quote_can_start_and_end_with_punctuation() -> None:
    view = _view(content="Avant : (trois jetons bleus) ; après.")
    assert _verify([_claim(quote="(trois jetons bleus) ;")], [view]).passed


def test_too_short_quote_has_its_own_message() -> None:
    report = _verify([_claim(quote="trois jetons")], [_view()])
    assert report.failures == ["claim 0: quote shorter than 3 words for fake-law#1"]


@pytest.mark.parametrize("blank", ["", "   ", ".", "-"])
def test_blank_claim_sentence_or_short_answer_fails(blank: str) -> None:
    empty_claim = Claim(sentence=blank, ref="fake-law#1", quote=QUOTE)
    for report in (
        _verify([_claim(), empty_claim], [_view()]),
        _verify([_claim()], [_view()], short_answer=blank),
    ):
        assert not _check(report, "sentences_mapped")
        assert "empty" in report.failures[-1]


@pytest.mark.parametrize(
    "wording", ["l'article premier", "L'ARTICLE PREMIER", "l'article 1er", "المادة الأولى"]
)
@pytest.mark.parametrize(("ref", "accepted"), [("fake-law#1", True), ("fake-law#2", False)])
def test_first_article_must_be_the_cited_one(wording: str, ref: str, accepted: bool) -> None:
    ids = {"version_id": 1, "article_id": 1} if accepted else {"version_id": 3, "article_id": 2}
    claim = Claim(sentence=f"Selon {wording}, oui.", ref=ref, quote="Texte alpha fictif.")
    report = _verify([claim], [_view(ref, "Texte alpha fictif.", **ids)])
    assert report.passed is accepted, report.failures


@pytest.mark.parametrize(
    "quantity",
    ["un million", "un tiers", "le double", "le deuxième", "XV", "½", "une quinzaine", "الرابع"],
)
def test_invented_quantity_in_any_form_fails(quantity: str) -> None:
    assert not _check(_say(f"Il reçoit {quantity}."), "numbers_grounded")


def test_empty_quote_fails_even_against_an_article_without_words() -> None:
    report = _verify([_claim(quote=".")], [_view(content=".")])
    assert "claim 0: empty quote for fake-law#1" in report.failures


@pytest.mark.parametrize(
    "sentence",
    [
        "The employee receives 4 blue tokens.",
        "The employee receives four blue tokens.",
        "The probation period lasts thirty days.",
        "Since June 1995, the rule applies.",
        "The worker receives half of the bonus.",
        "El trabajador recibe 4 fichas azules.",
        "El trabajador recibe cuatro fichas azules.",
        "El período de prueba dura treinta días.",
        "Desde junio de 1995, la norma se aplica.",
        "El trabajador recibe la mitad del bono.",
    ],
)
def test_invented_numbers_in_english_and_spanish_are_caught(sentence: str) -> None:
    report = _say(sentence, TEXT)
    assert not _check(report, "numbers_grounded")
    assert not report.passed


@pytest.mark.parametrize(
    "sentence",
    [
        "Under articles 1 and 2 of law 90-11, the rule applies.",
        "Under article first, the rule applies.",
        "Según los artículos 1 y 2 de la ley 90-11, la norma se aplica.",
        "Según el artículo primero, la norma se aplica.",
    ],
)
def test_multilingual_article_citations_are_allowed(sentence: str) -> None:
    views = [
        _view("fake-law-90-11#1", "Le salarié reçoit trois jetons bleus."),
        _view("fake-law-90-11#2", "Texte beta fictif complet.", version_id=3, article_id=2),
    ]
    claims = [Claim(sentence=sentence, ref=view.ref, quote=view.content) for view in views]
    assert _verify(claims, views, short_answer=sentence).passed


def test_cjk_sentence_splitting() -> None:
    claim = Claim(sentence="规则适用。条款有效。", ref="fake-law#1", quote=QUOTE)
    assert _verify([claim], [_view()], short_answer="规则适用。", explanation="条款有效。").passed
    bad = _verify([claim], [_view()], short_answer="规则适用。", explanation="未映射句子。")
    assert not _check(bad, "sentences_mapped")


@pytest.mark.parametrize(
    "text",
    [
        "Le salarié fictif perd tous ses droits.",
        "Existe una versión más reciente de un artículo citado.",
    ],
)
@pytest.mark.parametrize("newer_exists", [True, False])
def test_model_text_in_the_cache_is_never_a_trusted_notice(
    fake_db: Path, text: str, newer_exists: bool
) -> None:
    """A sentence written by the model needs a claim, even when the cache calls it a notice."""
    conn = connect(fake_db)
    llm_cache_put(
        conn,
        cache_key="fake-key",
        model="fake-model",
        prompt_hash="h",
        response=f'{{"newer_version_notice": "{text}"}}',
        tokens_in=1,
        tokens_out=1,
    )
    conn.commit()
    conn.close()
    if newer_exists:
        _set_dates(fake_db, 2, "2025-01-02")
    report = _verify([_claim()], [_view()], explanation=text)
    assert not _check(report, "sentences_mapped")
    assert _check(report, "newer_version_stated") is not newer_exists


@pytest.mark.parametrize("notice", NEWER_VERSION_NOTICES.values())
def test_every_handwritten_notice_is_accepted(fake_db: Path, notice: str) -> None:
    _set_dates(fake_db, 2, "2025-01-02")
    assert _verify([_claim()], [_view()], explanation=notice).passed


def test_english_modal_may_is_not_a_date() -> None:
    assert _say("Workers aged 16 may work.", "L'âge fictif est de 16 ans.").passed
    wrong = _say("Workers aged 17 may work.", "L'âge fictif est de 16 ans.")
    assert not _check(wrong, "numbers_grounded")


def test_invented_date_in_may_is_still_caught() -> None:
    report = _say("The rule ends on 15 May each year.", "Le délai fictif est de 15 jours.")
    assert not _check(report, "numbers_grounded")


def test_cross_lingual_fraction_words_and_unicode_hyphens() -> None:
    """FR 'au douzième' <-> EN 'one twelfth' <-> '1/12', and half/moitié <-> 1/2 stay strict."""
    src_twelfth = "La prime fictive est égale au douzième de la rémunération totale."
    assert _say("The allowance equals one twelfth of total pay.", src_twelfth).passed
    assert _say("The allowance equals 1/12 of total pay.", src_twelfth).passed
    # Strictly rejects ungrounded standalone '1' or '12'
    assert not _check(_say("The allowance equals 1 month of pay.", src_twelfth), "numbers_grounded")
    assert not _check(
        _say("The allowance equals 12 months of pay.", src_twelfth), "numbers_grounded"
    )

    src_half = "La pause fictive est dont la moitié compte comme travail."
    assert _say("One half of the break counts as work.", src_half).passed
    assert _say("1/2 of the break counts as work.", src_half).passed
    assert _say("Half of the break counts as work.", src_half).passed

    # Non-breaking hyphen U+2011 normalizes to ASCII hyphen for exact quote matching.
    assert normalize_for_match("vingt\u2011quatre jours") == "vingt-quatre jours"
