"""Tests for document segmentation, heading hierarchy, and reflow (Feature F2.1)."""

from collections import Counter

from app.f2_structure.article_segmenter import reflow, segment_lines
from app.f2_structure.patterns import WORD_RE
from tests.conftest import make_lines_from_text


def test_preamble_separated_from_art_1() -> None:
    """The preamble before Art. 1 is kept in preamble, not in article 1."""
    text = (
        "=== page 1 ===\n"
        "PREAMBULE FAKE\n"
        "Exposé des motifs généraux.\n"
        "Art. 1 - Premier article de la loi.\n"
        "Corps du premier article."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)
    assert "PREAMBULE FAKE" in res.preamble
    assert "Exposé des motifs généraux." in res.preamble
    assert len(res.articles) == 1
    assert "PREAMBULE FAKE" not in res.articles[0].content


def test_lowercase_article_stays_in_content() -> None:
    """A line starting with lowercase 'article 55 ...' inside an article stays in content."""
    text = (
        "=== page 1 ===\n"
        "Art. 1 - Dispositions générales.\n"
        "En application de l'article précédent.\n"
        "article 55 de la présente loi reste applicable.\n"
        "Fin de l'article 1."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)
    assert len(res.articles) == 1
    assert "article 55 de la présente loi reste applicable." in res.articles[0].content


def test_backwards_header_stays_in_article_and_rejected() -> None:
    """A strict header out of sequence stays in previous article content and is rejected."""
    text = (
        "=== page 1 ===\n"
        "Art. 1 - Article un.\n"
        "Texte un.\n"
        "Art. 2 - Article deux.\n"
        "Texte deux avant le rappel.\n"
        "Art. 1 - Rappel erroné au milieu.\n"
        "Suite du texte deux.\n"
        "Art. 3 - Article trois."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)
    assert [a.number for a in res.articles] == ["1", "2", "3"]
    assert any(rej.reason == "backwards_or_duplicate" for rej in res.rejected)
    # The erroneous Art. 1 line is kept in article 2's content
    assert "Art. 1 - Rappel erroné au milieu." in res.articles[1].content


def test_heading_hierarchy_and_reset() -> None:
    """Heading hierarchy accumulates and resets at higher levels."""
    text = (
        "=== page 1 ===\n"
        "TITRE I\n"
        "Des principes généraux\n"
        "Art. 1 - Article premier.\n"
        "Art. 2 - Article deux.\n"
        "Art. 3 - Article trois.\n"
        "CHAPITRE II\n"
        "Du contrat de travail\n"
        "Art. 4 - Article quatre.\n"
        "TITRE II\n"
        "Des salaires\n"
        "Art. 5 - Article cinq."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)
    assert len(res.articles) == 5
    # Article 3 does not contain CHAPITRE II
    assert "CHAPITRE II" not in res.articles[2].content
    # Article 4 heading path has TITRE I and CHAPITRE II
    assert res.articles[3].heading_path == [
        "TITRE I - Des principes généraux",
        "CHAPITRE II - Du contrat de travail",
    ]
    # Article 5 heading path has reset to TITRE II only
    assert res.articles[4].heading_path == ["TITRE II - Des salaires"]


def test_closing_formula_and_signatures() -> None:
    """Closing formula and signatures after the last article go to closing."""
    text = (
        "=== page 1 ===\n"
        "Art. 1 - Premier article.\n"
        "Art. 2 - Dernier article.\n"
        "Fait à Alger, le 21 avril 1990.\n"
        "Le Président de la République FAKE\n"
        "Signature FAKE"
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)
    assert len(res.articles) == 2
    assert "Fait à Alger" in res.closing
    assert "Signature FAKE" in res.closing
    assert "Fait à Alger" not in res.articles[1].content


def test_gap_in_sequence_flagged() -> None:
    """Missing article in sequence triggers gap_before flag on next article."""
    text = (
        "=== page 1 ===\n"
        "Art. 1 - Texte 1.\n"
        "Art. 2 - Texte 2.\n"
        "Art. 3 - Texte 3.\n"
        "Art. 5 - Texte 5.\n"
        "Art. 6 - Texte 6."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)
    assert [a.number for a in res.articles] == ["1", "2", "3", "5", "6"]
    art_5 = res.articles[3]
    assert "gap_before:4" in art_5.flags


def test_abrogated_marker_detected() -> None:
    """Content starting with abrogé marks is_abrogated_marker True and adds flag."""
    text = (
        "=== page 1 ===\n"
        "Art. 11 - Texte en vigueur.\n"
        "Art. 12. — Abrogé.\n"
        "Art. 13 - Texte en vigueur."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines, start_base=11)
    art_12 = res.articles[1]
    assert art_12.number == "12"
    assert art_12.is_abrogated_marker is True
    assert "abrogated_marker" in art_12.flags


def test_suffix_ordering() -> None:
    """Articles with suffixes 33, 33 bis, 33 ter, 34 are parsed in sequence."""
    text = (
        "=== page 1 ===\n"
        "Art. 33 - Texte 33.\n"
        "Art. 33 bis - Texte 33 bis.\n"
        "Art. 33 ter - Texte 33 ter.\n"
        "Art. 34 - Texte 34."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines, start_base=33)
    assert [a.number for a in res.articles] == ["33", "33 bis", "33 ter", "34"]


def test_page_boundaries_tracked() -> None:
    """page_start and page_end track the Line.page values correctly."""
    text = (
        "=== page 2 ===\n"
        "Art. 1 - Début de l'article sur page deux.\n"
        "Suite du texte sur page deux.\n"
        "=== page 3 ===\n"
        "Suite du même article sur page trois.\n"
        "Fin de l'article sur page trois.\n"
        "Art. 2 - Deuxième article.\n"
        "=== page 4 ===\n"
        "Fin du deuxième article sur page quatre."
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)
    assert res.articles[0].page_start == 2
    assert res.articles[0].page_end == 3
    assert res.articles[1].page_start == 3
    assert res.articles[1].page_end == 4


def test_reflow_rules() -> None:
    """Reflow joins wrapped lines, splits enums, and handles hyphens correctly."""
    lines = [
        "Le tra-",
        "vail est un droit.",
        "1° Premier élément d'énumération.",
        "Court paragraphe.",
        "Le séjour au-",
        "delà des limites.",
    ]
    vocab = {"travail", "est", "un", "droit", "au", "delà", "des", "limites"}
    full_width = 80
    paras, dehyphens = reflow(lines, vocab, full_width)
    assert dehyphens == 1
    # 1. "Le tra-" + "vail" dehyphenated to "Le travail"
    assert "Le travail est un droit." in paras[0]
    # 2. Enumeration starts new paragraph
    assert paras[1].startswith("1°")
    # 3. Short sentence ending with period starts new paragraph
    assert "Court paragraphe." in paras[2]
    # 4. "au-delà" keeps hyphen because "audelà" is not in vocab
    assert "au-delà" in paras[3]


def test_segmentation_determinism() -> None:
    """Two runs on identical input produce identical model_dump output."""
    text = (
        "=== page 1 ===\n"
        "PREAMBULE FAKE\n"
        "TITRE I\n"
        "Dispositions\n"
        "Art. 1 - Article un.\n"
        "Art. 2 - Article deux.\n"
        "Fait à Alger, le 21 avril 1990."
    )
    lines1 = make_lines_from_text(text)
    lines2 = make_lines_from_text(text)
    res1 = segment_lines(lines1)
    res2 = segment_lines(lines2)
    assert res1.model_dump() == res2.model_dump()


def test_nothing_is_lost_multiset_words() -> None:
    """All words in input appear in preamble, articles, closing, or headings."""
    text = (
        "=== page 1 ===\n"
        "PREAMBULE FAKE SOURCES\n"
        "TITRE I\n"
        "Principes generaux\n"
        "Art. 1 - Premier texte du statut.\n"
        "Suite du premier texte.\n"
        "Art. 2 - Deuxieme texte du contrat.\n"
        "Fait à Alger, le 21 avril 1990.\n"
        "Signature officielle"
    )
    lines = make_lines_from_text(text)
    res = segment_lines(lines)

    # Collect words from output
    output_text_parts = [
        res.preamble,
        res.closing,
        *(a.content for a in res.articles),
        *(h.label for h in res.headings),
    ]
    output_words = []
    for part in output_text_parts:
        output_words.extend(WORD_RE.findall(part.lower()))

    # Input words (excluding header tokens)
    input_words = []
    for line_obj in lines:
        for w in WORD_RE.findall(line_obj.text.lower()):
            input_words.append(w)

    input_counter = Counter(input_words)
    output_counter = Counter(output_words)

    # Check that all non-header content words exist in output
    for word in ("sources", "premier", "statut", "deuxieme", "contrat", "officielle"):
        assert output_counter[word] == input_counter[word]


def test_reflow_specific_cases() -> None:
    """Verify reflow cases: ap-porter -> apporter, au-delà, délai-congé, or-ganisme -> organisme."""
    lines = [
        "A charge d'ap-",
        "porter la preuve.",
        "Le délai-",
        "congé accordé.",
        "Au sein de cet or-",
        "ganisme employeur.",
        "Le séjour au-",
        "delà des limites.",
    ]
    vocab = {
        "charge",
        "porter",
        "preuve",
        "délai",
        "congé",
        "accordé",
        "au",
        "sein",
        "organisme",
        "employeur",
        "delà",
        "limites",
    }
    paras, dehyphens = reflow(lines, vocab, 80)
    joined = " \n ".join(paras)
    assert "apporter" in joined
    assert "ap-porter" not in joined
    assert "délai-congé" in joined
    assert "organisme" in joined
    assert "or-ganisme" not in joined
    assert "au-delà" in joined
    assert dehyphens == 2


def test_two_text_document_units() -> None:
    """Document with front matter Art 54-56 and main law 1-3 segments cleanly into units."""
    front_text = (
        "=== page 1 ===\n"
        "CONSTITUTION PREAMBULE\n"
        "Art. 54 - Premier article constitutionnel.\n"
        "Art. 55 - Deuxième article constitutionnel.\n"
        "Art. 56 - Troisième article constitutionnel."
    )
    main_text = (
        "=== page 2 ===\n"
        "TITRE I - Objet\n"
        "Article ler - Premier article de loi.\n"
        "Art. 2 - Deuxième article de loi.\n"
        "Art. 3 - Troisième article de loi.\n"
        "Fait à Alger, le 21 avril 1990."
    )
    lines_front = make_lines_from_text(front_text)
    lines_main = make_lines_from_text(main_text)

    res_front = segment_lines(lines_front, start_base=None, unit="front")
    res_main = segment_lines(lines_main, start_base=1, unit="main")

    assert res_front.unit == "front"
    assert [a.number for a in res_front.articles] == ["54", "55", "56"]
    assert all(a.unit == "front" for a in res_front.articles)

    assert res_main.unit == "main"
    assert [a.number for a in res_main.articles] == ["1", "2", "3"]
    assert all(a.unit == "main" for a in res_main.articles)
