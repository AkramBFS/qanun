"""Tests for F4.1 BM25 keyword retrieval over FTS5 using synthetic FAKE data."""

import sqlite3
from pathlib import Path

import pytest

from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.migrate import db_init
from app.common.models import RetrievedArticle
from app.common.repository import (
    fetch_version_views,
    get_or_create_source,
    insert_article,
    insert_article_version,
    insert_legal_text,
    insert_source_document,
    insert_structural_unit,
    rebuild_fts,
)
from app.common.temporal import today_iso, version_reliably_in_force
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.bm25 import (
    MAX_TOKENS,
    Bm25Retriever,
    build_fts_query,
    tokenize_query,
)
from app.f4_retrieval.bm25 import (
    main as bm25_main,
)
from app.f4_retrieval.retriever import Retriever

DEMO_QUESTIONS = [
    "Quel est le jour de repos hebdomadaire légal ?",
    "Un contrat de travail peut-il être conclu à l’oral ?",
    "Dans quels cas un CDD est-il autorisé ?",
    "Quelles sont les obligations de l’employeur en matière d’hygiène et de sécurité ?",
    (
        "Un salarié est licencié sans motif : quels recours "
        "et quelles garanties prévoient les textes ?"
    ),
    "Quelle est la durée du préavis en France ?",
    "Mon employeur peut-il me renvoyer du jour au lendemain ?",
]


class _RecordingVersionManager(VersionManager):
    """FAKE VersionManager returning fixed IDs and recording call arguments."""

    def __init__(self, db_path: Path, allowed_ids: set[int]) -> None:
        super().__init__(db_path)
        self.allowed_ids = allowed_ids
        self.calls: list[tuple[str, tuple[str, ...] | None]] = []

    def versions_in_force(
        self,
        on: str,
        *,
        languages: tuple[str, ...] | None = None,
    ) -> set[int]:
        """Record inputs and return configured version IDs."""
        self.calls.append((on, languages))
        return set(self.allowed_ids)


def _insert_doc(conn: sqlite3.Connection, src_id: int, language: str, tag: str) -> int:
    """Insert one synthetic source_document row in the requested language."""
    return insert_source_document(
        conn,
        source_id=src_id,
        kind="consolidated_text",
        title=f"Fake {language} Doc",
        language=language,
        url=f"https://example.invalid/{language}.pdf",
        local_path=f"data/fixtures/fake_{language}.pdf",
        sha256=tag * 64,
        extraction_method="text_layer",
        page_count=2,
    )


def _insert_one_article(
    conn: sqlite3.Connection,
    law_id: int,
    unit_id: int,
    number: str,
    base_number: int,
) -> int:
    """Insert a single article row and return its database ID."""
    return insert_article(
        conn,
        legal_text_id=law_id,
        unit_id=unit_id,
        number=number,
        base_number=base_number,
        sub_number=None,
        suffix=None,
        order_idx=base_number,
    )


def _add_snapshot_articles(
    conn: sqlite3.Connection,
    law_id: int,
    unit_heading: int,
    unit_plain: int,
) -> dict[str, int]:
    """Insert snapshot articles covering heading weights, ties and snippets."""
    long_text = "Une longue description de quelmite " + " ".join(["calme"] * 60) + " au bord."
    specs = [
        ("1", 1, unit_heading, "Le zorbax du matin observe le bassin zorbax."),
        ("2", 2, unit_plain, long_text),
        ("3", 3, unit_plain, "Durant tout l'été le jardin accueille des lanternes."),
        ("6", 6, unit_plain, "Les grelots sonnent identiquement dans deux salles."),
        ("7", 7, unit_plain, "Les grelots sonnent identiquement dans deux salles."),
        ("8", 8, unit_plain, "Le code 73-1 near and or not reste calme."),
        ("9", 9, unit_plain, "Les rivières claires traversent le verger avec zorbax."),
        ("10", 10, unit_plain, "Un autre texte fantaisie avec sable et vent."),
        ("11", 11, unit_plain, "Encore une note sur cristal et jardin tranquille."),
    ]
    vids: dict[str, int] = {}
    for num, base, unit_id, body in specs:
        art_id = _insert_one_article(conn, law_id, unit_id, num, base)
        vids[f"v{num}"] = insert_article_version(
            conn,
            article_id=art_id,
            content=body,
            paragraphs=[body],
            version_kind="consolidated_snapshot",
        )
    return vids


def _add_temporal_articles(conn: sqlite3.Connection, law_fr: int, unit_fr: int) -> dict[str, int]:
    """Insert a two-version article and an abrogated article into the FAKE DB."""
    art4 = _insert_one_article(conn, law_fr, unit_fr, "4", 4)
    v4_old = insert_article_version(
        conn,
        article_id=art4,
        content="Le beryl ancien repose sous les arbres.",
        paragraphs=["Le beryl ancien repose sous les arbres."],
        valid_from="1990-01-01",
        valid_to="1991-12-31",
        version_kind="original",
    )
    v4_new = insert_article_version(
        conn,
        article_id=art4,
        content="Le beryl nouveau brille sur la colline.",
        paragraphs=["Le beryl nouveau brille sur la colline."],
        valid_from="1992-01-01",
        valid_to=None,
        version_kind="amendment",
    )
    art5 = _insert_one_article(conn, law_fr, unit_fr, "5", 5)
    conn.execute("UPDATE article SET abrogated_on = '2000-01-01' WHERE id = ?", (art5,))
    v5 = insert_article_version(
        conn,
        article_id=art5,
        content="Le opalines disparaît au tournant.",
        paragraphs=["Le opalines disparaît au tournant."],
        valid_from="1995-01-01",
        valid_to=None,
        version_kind="original",
    )
    return {"v4_old": v4_old, "v4_new": v4_new, "v5": v5}


def _add_arabic_article(conn: sqlite3.Connection, law_ar: int, unit_ar: int) -> int:
    """Insert one synthetic Arabic article with two simple Arabic words."""
    art_ar = _insert_one_article(conn, law_ar, unit_ar, "1", 1)
    body = "تشرق شمس جميلة فوق قمر هادئ."
    return insert_article_version(
        conn,
        article_id=art_ar,
        content=body,
        paragraphs=[body],
        version_kind="consolidated_snapshot",
    )


def _insert_units(conn: sqlite3.Connection, law_fr: int, law_ar: int) -> tuple[int, int, int]:
    """Insert synthetic French and Arabic heading trees and return leaf unit IDs."""
    root = insert_structural_unit(
        conn, legal_text_id=law_fr, parent_id=None, level=1, label="Titre", order_idx=1
    )
    u_h = insert_structural_unit(
        conn,
        legal_text_id=law_fr,
        parent_id=root,
        level=2,
        label="Chapitre des Horloges",
        order_idx=2,
    )
    u_p = insert_structural_unit(
        conn,
        legal_text_id=law_fr,
        parent_id=root,
        level=2,
        label="Chapitre des Pierres",
        order_idx=3,
    )
    u_ar = insert_structural_unit(
        conn, legal_text_id=law_ar, parent_id=None, level=1, label="باب", order_idx=1
    )
    return u_h, u_p, u_ar


def _build_fake_bm25_db(tmp_path: Path) -> tuple[Path, dict[str, int]]:
    """Create and populate a temporary FAKE database with 12 articles and FTS index."""
    db_file = tmp_path / "fake_bm25.sqlite"
    db_init(db_file)
    conn = connect(db_file)
    try:
        src_id = get_or_create_source(conn, name="fake-source")
        doc_fr = _insert_doc(conn, src_id, "fr", "a")
        doc_ar = _insert_doc(conn, src_id, "ar", "b")
        law_fr = insert_legal_text(
            conn,
            ref_key="fake-law",
            kind="loi",
            norm_rank=2,
            source_document_id=doc_fr,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        law_ar = insert_legal_text(
            conn,
            ref_key="fake-law-ar",
            kind="loi",
            norm_rank=2,
            source_document_id=doc_ar,
            is_consolidated=True,
            snapshot_not_before="1997-01-11",
        )
        u_h, u_p, u_ar = _insert_units(conn, law_fr, law_ar)
        vids = _add_snapshot_articles(conn, law_fr, u_h, u_p)
        vids.update(_add_temporal_articles(conn, law_fr, u_p))
        vids["v12"] = _add_arabic_article(conn, law_ar, u_ar)
        rebuild_fts(conn)
        conn.commit()
        return db_file, vids
    finally:
        conn.close()


@pytest.fixture
def fake_corpus(tmp_path: Path) -> tuple[Path, dict[str, int]]:
    """Return populated temporary FAKE BM25 corpus database and version IDs."""
    return _build_fake_bm25_db(tmp_path)


def test_tokenize_query_rules() -> None:
    """Verify apostrophes, accents, digits, stopwords, underscores and 32-token cap."""
    assert tokenize_query("l’employeur") == ["employeur"]
    assert tokenize_query("PÉRIODE d’Essai") == ["période", "essai"]
    assert tokenize_query("qu'est-ce que la période d'essai") == ["période", "essai"]
    assert tokenize_query("73-1") == ["73", "1"]
    assert tokenize_query("à être où de la le zorbax") == ["zorbax"]
    assert tokenize_query("me te moi toi je tu nous vous lui eux si mais donc car ni zorbax") == [
        "zorbax"
    ]
    tokens_me = tokenize_query("Mon employeur peut-il me renvoyer ?")
    assert "me" not in tokens_me and tokens_me == ["employeur", "renvoyer"]
    assert tokenize_query("foo_bar_baz foo") == ["foo", "bar", "baz"]
    assert tokenize_query("في مـــن هل شمس قمر") == ["شمس", "قمر"]
    assert tokenize_query("ما هو في من") == []
    assert tokenize_query("de la et ou à") == []
    many = " ".join(f"mot{i}" for i in range(40))
    capped = tokenize_query(many)
    assert len(capped) == MAX_TOKENS
    assert capped[0] == "mot0" and capped[-1] == f"mot{MAX_TOKENS - 1}"


def test_tokenize_query_arabic_marks() -> None:
    """Verify Arabic diacritics, superscript alef and tatweel are stripped cleanly."""
    vocalized = "\u0634\u064e\u0645\u0652\u0633\u064c"
    assert tokenize_query(vocalized) == tokenize_query("شمس") == ["شمس"]
    superscript = "\u0643\u0650\u062a\u064e\u0670\u0628"
    assert tokenize_query(superscript) == tokenize_query("كتب") == ["كتب"]
    with_tatweel = "ش\u0640\u0640\u0640م\u0640\u0640\u0640س"
    assert tokenize_query(with_tatweel) == ["شمس"]
    marked_sentence = "ه\u0670ذَا الطَّالِبُ يَقْرَأُ دَرْس\u0640ًا طَوِيلًا فِي المَكْتَبَةِ"
    plain_sentence = "هذا الطالب يقرأ درسا طويلا في المكتبة"
    tokens = tokenize_query(marked_sentence)
    assert tokens == tokenize_query(plain_sentence)
    assert tokens == ["الطالب", "يقرأ", "درسا", "طويلا", "المكتبة"]


def test_build_fts_query_exact_strings() -> None:
    """Verify exact FTS5 query formatting including boolean keyword quoting."""
    assert build_fts_query("période d’essai") == '"période" OR "essai"'
    assert build_fts_query("") == ""
    assert build_fts_query("?!") == ""
    assert build_fts_query("NEAR AND OR NOT") == '"near" OR "and" OR "or" OR "not"'
    fts_me = build_fts_query("Mon employeur peut-il me renvoyer ?")
    assert '"me"' not in fts_me and fts_me == '"employeur" OR "renvoyer"'


def test_build_fts_query_and_search_prefix_len(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify optional prefix_len cuts tokens > prefix_len, keeps short exact, validates input."""
    assert build_fts_query("cas essai obligations", prefix_len=5) == '"cas" OR "essai" OR "oblig"*'
    assert build_fts_query("obligations obligation", prefix_len=5) == '"oblig"*'
    for bad in (0, -1, True):
        with pytest.raises(ValueError):
            build_fts_query("essai", prefix_len=bad)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            Bm25Retriever(fake_corpus[0], prefix_len=bad)  # type: ignore[arg-type]

    db_file, _ = fake_corpus
    assert Bm25Retriever(db_file).search("lanterne", as_of="2020-01-01") == []
    pref_hits = Bm25Retriever(db_file, prefix_len=5).search("lanterne", as_of="2020-01-01")
    assert [r.ref for r in pref_hits] == ["fake-law#3"]


def test_search_basics(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify ranking, fields, snippet cap, determinism and k cap."""
    db_file, _ = fake_corpus
    retriever = Bm25Retriever(db_file)
    res = retriever.search("zorbax", as_of="2020-01-01", k=10)
    assert len(res) == 2 and res[0].ref == "fake-law#1"
    assert [r.rank for r in res] == [1, 2]
    assert res[0].score >= res[1].score
    assert all(r.found_by == ["bm25"] for r in res)
    assert all("bm25" in r.method_scores and r.method_ranks["bm25"] == r.rank for r in res)
    assert res[0].heading_path == ["Titre", "Chapitre des Horloges"]
    assert retriever.search("zorbax", as_of="2020-01-01", k=10) == res

    long_res = retriever.search("quelmite", as_of="2020-01-01", k=1)
    assert len(long_res[0].snippet) <= 241 and long_res[0].snippet.endswith("…")
    assert len(retriever.search("jardin", as_of="2020-01-01", k=1)) == 1


def test_search_validation_errors(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify ValueError on invalid k, languages or as_of arguments."""
    db_file, _ = fake_corpus
    retriever = Bm25Retriever(db_file)
    for bad_k in (0, 101, "5", True):
        with pytest.raises(ValueError):
            retriever.search("zorbax", k=bad_k)  # type: ignore[arg-type]
    for bad_langs in ((), ("de",)):
        with pytest.raises(ValueError):
            retriever.search("zorbax", languages=bad_langs)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        retriever.search("zorbax", as_of="2020-99-99")


def test_search_diacritics(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify plain and NFD decomposed queries match accented French corpus text."""
    db_file, _ = fake_corpus
    retriever = Bm25Retriever(db_file)
    plain = retriever.search("ete", as_of="2020-01-01")
    decomposed = retriever.search("e\u0301te\u0301", as_of="2020-01-01")
    assert [r.ref for r in plain] == ["fake-law#3"]
    assert [r.ref for r in decomposed] == ["fake-law#3"]


def test_search_heading_words_and_weights(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify heading-only words match and score lower when heading weight is zero."""
    db_file, _ = fake_corpus
    retriever = Bm25Retriever(db_file)
    default_hits = retriever.search("horloges", as_of="2020-01-01")
    assert [r.ref for r in default_hits] == ["fake-law#1"]

    retriever.column_weights = (1.0, 0.0)
    zero_hits = retriever.search("horloges", as_of="2020-01-01")
    zero_idx = [r.ref for r in zero_hits].index("fake-law#1")
    assert zero_idx >= 0
    assert zero_hits[zero_idx].score < default_hits[0].score


def test_search_languages_filter(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify fr, ar and None language filters on bilingual matches."""
    db_file, _ = fake_corpus
    retriever = Bm25Retriever(db_file)
    fr_only = retriever.search("zorbax شمس", as_of="2020-01-01", languages=("fr",))
    ar_only = retriever.search("zorbax شمس", as_of="2020-01-01", languages=("ar",))
    both = retriever.search("zorbax شمس", as_of="2020-01-01", languages=None)
    assert all(r.language == "fr" for r in fr_only)
    assert [r.ref for r in ar_only] == ["fake-law-ar#1"]
    assert {"fr", "ar"} == {r.language for r in both}


def test_search_as_of_temporal_rules(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify snapshot floor, two-version timeline split and abrogated exclusion."""
    db_file, vids = fake_corpus
    retriever = Bm25Retriever(db_file)
    assert retriever.search("zorbax", as_of="1996-01-01") == []
    assert [r.ref for r in retriever.search("zorbax", as_of="1997-01-11")] == [
        "fake-law#1",
        "fake-law#9",
    ]
    assert len(retriever.search("zorbax", as_of=None)) == 2

    old_hits = retriever.search("beryl", as_of="1991-12-31")
    new_hits = retriever.search("beryl", as_of="1992-01-01")
    assert [r.version_id for r in old_hits] == [vids["v4_old"]]
    assert [r.version_id for r in new_hits] == [vids["v4_new"]]

    assert [r.version_id for r in retriever.search("opalines", as_of="1999-12-31")] == [vids["v5"]]
    assert retriever.search("opalines", as_of="2000-01-01") == []


def test_search_empty_syntax_ties_and_protocol(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify empty token queries, FTS syntax safety, ties ordering and protocol."""
    db_file, vids = fake_corpus
    retriever = Bm25Retriever(db_file)
    assert isinstance(retriever, Retriever)
    for query in ("de la", "?!", ""):
        assert retriever.search(query) == []
    for tricky in ('"unterminated', "NEAR(a b)", "body:foo", "*", "a' OR 1=1 --"):
        assert isinstance(retriever.search(tricky), list)
    tie_hits = retriever.search("grelots", as_of="2020-01-01")
    assert [r.version_id for r in tie_hits] == [vids["v6"], vids["v7"]]


def test_search_injected_version_manager(fake_corpus: tuple[Path, dict[str, int]]) -> None:
    """Verify injected VersionManager filters candidates and receives exact arguments."""
    db_file, vids = fake_corpus
    vm = _RecordingVersionManager(db_file, {vids["v9"]})
    retriever = Bm25Retriever(db_file, version_manager=vm)
    hits = retriever.search("zorbax", as_of="2020-05-01", languages=("fr",))
    assert [r.version_id for r in hits] == [vids["v9"]]
    assert vm.calls == [("2020-05-01", ("fr",))]


def _real_db_has_loi_90_11() -> bool:
    """Return True when real DB exists and contains legal text 'loi-90-11'."""
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        return False
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        row = conn.execute(
            "SELECT 1 FROM legal_text WHERE ref_key = 'loi-90-11' LIMIT 1"
        ).fetchone()
        return row is not None
    except sqlite3.Error:
        return False
    finally:
        conn.close()


def _assert_real_results_valid(
    conn: sqlite3.Connection,
    results: list[RetrievedArticle],
    today: str,
) -> None:
    """Assert structural invariants on real-database search results."""
    assert 1 <= len(results) <= 5
    assert [r.rank for r in results] == list(range(1, len(results) + 1))
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    known_ref_keys = {
        str(row["ref_key"]) for row in conn.execute("SELECT ref_key FROM legal_text").fetchall()
    }
    assert all("#" in r.ref and r.ref.split("#", 1)[0] in known_ref_keys for r in results)
    views = {v.version_id: v for v in fetch_version_views(conn, [r.version_id for r in results])}
    for res in results:
        view = views[res.version_id]
        ok, _ = version_reliably_in_force(
            valid_from=view.valid_from,
            valid_to=view.valid_to,
            version_kind=view.version_kind,
            snapshot_not_before=view.snapshot_not_before,
            abrogated_on=view.abrogated_on,
            on=today,
        )
        assert ok is True


@pytest.mark.skipif(not _real_db_has_loi_90_11(), reason="real DB without loi-90-11")
def test_real_database_integration() -> None:
    """Verify structural invariants of 7 CDC queries against real DB read-only."""
    db_path = resolve_db_path(get_settings())
    retriever = Bm25Retriever(db_path)
    today = today_iso()
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        for question in DEMO_QUESTIONS:
            first = retriever.search(question, k=5)
            second = retriever.search(question, k=5)
            assert first == second
            _assert_real_results_valid(conn, first, today)
    finally:
        conn.close()


def test_cli_search_outputs(
    fake_corpus: tuple[Path, dict[str, int]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify CLI search output formatting and 'no result' handling."""
    db_file, _ = fake_corpus
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        rc = bm25_main(["zorbax", "--k", "2", "--as-of", "2020-01-01", "--lang", "fr"])
        out = capsys.readouterr().out.strip().splitlines()
        assert rc == 0 and len(out) == 2
        assert out[0].startswith("1 | ") and "| fake-law#1 | Chapitre des Horloges |" in out[0]

        rc_empty = bm25_main(["introuvableword"])
        assert rc_empty == 0
        assert capsys.readouterr().out.strip() == "no result"
    finally:
        get_settings.cache_clear()


def test_cli_missing_db_and_bad_args(
    fake_corpus: tuple[Path, dict[str, int]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify CLI returns 2 on missing database and on invalid --as-of date."""
    db_file, _ = fake_corpus
    monkeypatch.setenv("DB_PATH", str(db_file))
    get_settings.cache_clear()
    try:
        rc_bad = bm25_main(["zorbax", "--as-of", "not-a-date"])
        assert rc_bad == 2 and "ISO" in capsys.readouterr().out
    finally:
        get_settings.cache_clear()

    missing = tmp_path / "does_not_exist.sqlite"
    monkeypatch.setenv("DB_PATH", str(missing))
    get_settings.cache_clear()
    try:
        rc_missing = bm25_main(["zorbax"])
        expected = "database not found: run python tools/run.py db-init and db-load"
        assert rc_missing == 2 and capsys.readouterr().out.strip() == expected
    finally:
        get_settings.cache_clear()
