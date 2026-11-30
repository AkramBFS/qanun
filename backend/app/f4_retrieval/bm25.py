"""BM25 full-text retrieval over SQLite FTS5 (Feature F4.1)."""

import argparse
import re
import sys
import unicodedata
from pathlib import Path

from app.common.app_logging import configure_logging
from app.common.config import get_settings, resolve_db_path
from app.common.db import connect
from app.common.models import ArticleVersionView, CorpusLanguage, RetrievedArticle
from app.common.repository import fetch_version_views
from app.f3_versions.version_manager import VersionManager
from app.f4_retrieval.common import build_results, format_result_line, validate_search_args

DEFAULT_COLUMN_WEIGHTS = (1.0, 0.5)  # weights of the fts_article columns: body, headings
MAX_TOKENS = 32
MAX_CANDIDATES = 1000
FRENCH_STOPWORDS = frozenset(
    "le la les l un une des de du d et ou en au aux ce ces cette est sont etre a ont "
    "que qui quoi qu quel quelle quels quelles dans par pour sur sous avec sans il elle ils "
    "elles on ne pas se sa son ses leur leurs mon ma mes ton ta tes comment combien peut "
    "peuvent doit dois me te moi toi je tu nous vous lui eux si mais donc car ni".split()
)
ARABIC_STOPWORDS = frozenset(
    "في من على إلى الى عن أن ان إن هذا هذه ذلك التي الذي ما هل كم كيف لا لم لن هو هي "
    "هم أو او و ثم قد كل ماذا متى".split()
)
# Documented exception to repository-only SQL: read-only FTS5 virtual table query.
_FTS_SQL = (
    "SELECT rowid, bm25(fts_article, ?, ?) AS score "
    "FROM fts_article WHERE fts_article MATCH ? ORDER BY score, rowid LIMIT ?"
)
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_ARABIC_MARKS_RE = re.compile(r"[\u0640\u064b-\u0652]")
_ARABIC_TEXT_STRIP_RE = re.compile(r"[\u0640\u064b-\u0652\u0670]")


def _is_stopword(token: str) -> bool:
    """Return True if lowercased NFC token matches French or Arabic stopwords."""
    latin_folded = "".join(
        ch for ch in unicodedata.normalize("NFD", token) if unicodedata.category(ch) != "Mn"
    )
    if latin_folded in FRENCH_STOPWORDS:
        return True
    arabic_clean = _ARABIC_MARKS_RE.sub("", token)
    return arabic_clean in ARABIC_STOPWORDS


# @feature F4.1  tokenize_query - splits and filters query text into unique FTS tokens
# @tests   backend/tests/f4_retrieval/test_bm25.py
# @demo    make demo F=F4.1
def tokenize_query(text: str) -> list[str]:
    """Normalise, tokenize, filter stopwords and cap query tokens at MAX_TOKENS.

    Owner: Lead. Feature F4.1.
    Inputs: Free user query text. Outputs: deduplicated lowercased NFC tokens.
    Example: tokenize_query("La période d’essai")
    """
    nfc = unicodedata.normalize("NFC", text)
    normalized = _ARABIC_TEXT_STRIP_RE.sub("", nfc).lower()
    seen: set[str] = set()
    tokens: list[str] = []
    for token in _TOKEN_RE.findall(normalized):
        if len(token) == 1 and not token.isdigit():
            continue
        if _is_stopword(token) or token in seen:
            continue
        seen.add(token)
        tokens.append(token)
        if len(tokens) == MAX_TOKENS:
            break
    return tokens


def _validate_prefix_len(prefix_len: int | None) -> None:
    """Validate optional stem prefix length (>= 1 or None)."""
    if prefix_len is None:
        return
    if isinstance(prefix_len, bool) or not isinstance(prefix_len, int) or prefix_len < 1:
        raise ValueError(f"prefix_len must be None or a positive int, got {prefix_len!r}")


def _format_fts_term(token: str, prefix_len: int | None) -> str:
    """Format one token as exact quoted FTS5 term or quoted prefix stem."""
    if prefix_len is not None and len(token) > prefix_len:
        escaped = token[:prefix_len].replace('"', '""')
        return f'"{escaped}"*'
    escaped = token.replace('"', '""')
    return f'"{escaped}"'


# @feature F4.1  build_fts_query - converts user text into a safe FTS5 MATCH expression
# @tests   backend/tests/f4_retrieval/test_bm25.py
# @demo    make demo F=F4.1
def build_fts_query(text: str, *, prefix_len: int | None = None) -> str:
    """Turn free user text into a safe SQLite FTS5 MATCH expression.

    Owner: Lead. Feature F4.1.
    Inputs: Free user query text and optional stem prefix length (default None).
    Outputs: double-quoted OR query (with optional FTS5 prefix *) or ''.
    Example: build_fts_query("conge annuel")
    """
    _validate_prefix_len(prefix_len)
    tokens = tokenize_query(text)
    if not tokens:
        return ""
    terms = list(dict.fromkeys(_format_fts_term(tok, prefix_len) for tok in tokens))
    return " OR ".join(terms)


def _query_fts(
    db_path: Path,
    match_expr: str,
    column_weights: tuple[float, float],
) -> tuple[list[tuple[int, float]], dict[int, ArticleVersionView]]:
    """Run _FTS_SQL and batch-load candidate ArticleVersionView objects."""
    conn = connect(db_path)
    try:
        rows = conn.execute(
            _FTS_SQL,
            (column_weights[0], column_weights[1], match_expr, MAX_CANDIDATES),
        ).fetchall()
        candidates = [
            (int(row["rowid"]), 0.0 if row["score"] == 0.0 else -float(row["score"]))
            for row in rows
        ]
        if not candidates:
            return [], {}
        views = fetch_version_views(conn, [vid for vid, _ in candidates])
        return candidates, {view.version_id: view for view in views}
    finally:
        conn.close()


_format_result_line = format_result_line


# @feature F4.1  Bm25Retriever - SQLite FTS5 BM25 retriever contract
# @tests   backend/tests/f4_retrieval/test_bm25.py
# @demo    make demo F=F4.1
class Bm25Retriever:
    """SQLite FTS5 BM25 retriever conforming to the Retriever protocol.

    Owner: Lead. Feature F4.1.
    Inputs: db_path to SQLite DB and optional VersionManager. Outputs: Bm25Retriever.
    Example: Bm25Retriever(Path("data/db/jurideazor.sqlite"))
    """

    name: str = "bm25"

    def __init__(
        self,
        db_path: Path,
        version_manager: VersionManager | None = None,
        *,
        prefix_len: int | None = None,
    ) -> None:
        """Store database path, version manager, optional prefix_len, and column weights."""
        _validate_prefix_len(prefix_len)
        self.db_path = db_path
        self.version_manager = version_manager
        self.prefix_len = prefix_len
        self.column_weights = DEFAULT_COLUMN_WEIGHTS

    # @feature F4.1  Bm25Retriever.search - searches FTS5 index filtered by date and language
    # @tests   backend/tests/f4_retrieval/test_bm25.py
    # @demo    make demo F=F4.1
    def search(
        self,
        query: str,
        *,
        as_of: str | None = None,
        k: int = 10,
        languages: tuple[CorpusLanguage, ...] | None = None,
    ) -> list[RetrievedArticle]:
        """Search fts_article returning versions reliably in force on as_of.

        Owner: Lead. Guarantees: only versions reliably in force on as_of; both languages
        unless filtered; deterministic; rank 1..n after filtering, at most k results.
        Known limits: a query that contains an article number matches the number inside
        article texts, not article labels; Arabic text is not normalised yet (alef variants,
        diacritics): revisit when the Arabic edition is ingested.
        Example: retriever.search("conge", k=10)
        """
        as_of_date = validate_search_args(as_of, k, languages)
        match_expr = build_fts_query(query, prefix_len=self.prefix_len)
        if not match_expr:
            return []
        candidates, views_by_id = _query_fts(self.db_path, match_expr, self.column_weights)
        if not candidates:
            return []
        return build_results(
            "bm25",
            candidates,
            views_by_id,
            as_of=as_of_date,
            languages=languages,
            version_manager=self.version_manager,
            k=k,
        )


def _parse_cli_args(
    argv: list[str] | None,
) -> tuple[str, int, str | None, tuple[CorpusLanguage, ...] | None]:
    """Parse CLI arguments for F4.1 BM25 search."""
    parser = argparse.ArgumentParser(prog="python -m app.f4_retrieval.bm25")
    parser.add_argument("query", help="Search query string")
    parser.add_argument("--k", type=int, default=10, help="Maximum results (1..100)")
    parser.add_argument("--as-of", dest="as_of", default=None, help="ISO date YYYY-MM-DD")
    parser.add_argument("--lang", choices=("fr", "ar", "both"), default="both")
    ns = parser.parse_args(argv)
    langs: tuple[CorpusLanguage, ...] | None = None if ns.lang == "both" else (ns.lang,)
    return ns.query, ns.k, ns.as_of, langs


# @feature F4.1  main - CLI entry point for BM25 keyword search
# @tests   backend/tests/f4_retrieval/test_bm25.py
# @demo    make demo F=F4.1
def main(argv: list[str] | None = None) -> int:
    """Run CLI BM25 search against the configured SQLite database.

    Owner: Lead. Feature F4.1.
    Inputs: Optional CLI argument list (defaults to sys.argv[1:]). Outputs: exit code 0 or 2.
    Example: main(["periode d'essai", "--k", "5"])
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    configure_logging()
    query, k, as_of, languages = _parse_cli_args(argv)
    try:
        validate_search_args(as_of, k, languages)
    except ValueError as exc:
        print(str(exc))
        return 2
    db_path = resolve_db_path(get_settings())
    if not db_path.is_file():
        print("database not found: run python tools/run.py db-init and db-load")
        return 2
    results = Bm25Retriever(db_path, version_manager=VersionManager(db_path)).search(
        query, as_of=as_of, k=k, languages=languages
    )
    if not results:
        print("no result")
        return 0
    for res in results:
        print(_format_result_line(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
