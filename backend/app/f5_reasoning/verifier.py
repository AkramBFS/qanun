"""Deterministic citation and numeric verification contracts (Feature F5.3)."""

import json
import re
import sqlite3
import unicodedata
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from app.common.db import connect
from app.common.models import (
    ArticleVersionView,
    CheckResult,
    Claim,
    GeneratedAnswer,
    VerificationReport,
)
from app.common.repository import fetch_article_versions, llm_cache_all
from app.common.temporal import version_reliably_in_force
from app.f5_reasoning.number_extraction import extract_numbers

# Check 6: exact sentence the answer must contain when a newer version exists. The generator
# prompt (F5.2) must use the same sentences. Existing FR/AR wording must not change.
NEWER_VERSION_NOTICES = {
    "fr": "Une version plus récente d'un article cité existe.",
    "ar": "توجد نسخة أحدث من مادة مذكورة.",
    "en": "A newer version of a cited article exists.",
}

# TODO(Lead): confirm. A quote of one or two words is found in almost any article.
MIN_QUOTE_WORDS = 3

# U+2019 and U+2018 curly quotes, U+02BC modifier apostrophe, U+0060 grave, U+00B4 acute.
_APOSTROPHES_RE = re.compile("[\u2019\u2018\u02bc\u0060\u00b4]")
# U+0640 tatweel and U+064B to U+0652 Arabic diacritics.
_ARABIC_MARKS_RE = re.compile("[\u0640\u064b-\u0652]")
# In a str pattern, \s also matches NBSP (U+00A0) and narrow NBSP (U+202F).
_WHITESPACE_RE = re.compile(r"\s+")
_SENTENCE_END_RE = re.compile(r"(?<=[.!?\u061f\u2026\u0964])\s+|(?<=[\u3002\uff01\uff1f])\s*|\n+")
_HYPHENS_RE = re.compile("[\u2010-\u2015\u2212]")
_ARTICLE_NUMBER = (
    r"(?:premier|first|primero|primera|erste|ersten|primo|prima|الأولى|الاولى"
    r"|\d+(?:-\d+)*(?:er|st|nd|rd|th)?)"
    r"(?: (?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?(?!\w)"
)
# "article 5", "articles 5 and 6", "artículos 5 y 6" and Arabic/EU equivalents.
_ARTICLE_LIST_RE = re.compile(
    r"(?<!\w)(?:articles?|art\.|art[ií]culos?|artikel|articol[oi]|artigos?"
    r"|(?:و|ب|ل|ك|ف)?(?:ال|لل)?(?:مادة|مادتان|مادتين|مواد))\s+"
    rf"{_ARTICLE_NUMBER}(?:\s*(?:,|،|et|ou|and|or|y|o|e|und|oder|و|او|أو)\s*{_ARTICLE_NUMBER})*",
    re.IGNORECASE,
)
_ARTICLE_NUMBER_RE = re.compile(_ARTICLE_NUMBER, re.IGNORECASE)


# @feature F5.3  normalize_for_match - normalizes legal prose for exact quote verification
# @tests   backend/tests/f5_reasoning/test_verifier.py
# @demo    make demo F=F5.3
def normalize_for_match(text: str) -> str:
    """Normalize legal text consistently for quote substring verification.

    Owner: Anas. Feature F5.3. Canonical normalization: Unicode NFC, lowercase, apostrophes
    unified, whitespace collapsed, Arabic diacritics and tatweel removed.
    Inputs: raw text string. Outputs: normalized string.
    Example: normalize_for_match("L’art.  33")
    """
    text = unicodedata.normalize("NFC", text).lower()
    text = _APOSTROPHES_RE.sub("'", text)
    text = _ARABIC_MARKS_RE.sub("", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    # Removing a tatweel can leave a letter next to a combining mark: compose them now,
    # otherwise a second call would change the text again.
    return unicodedata.normalize("NFC", text)


def _check_ref_exists(index: int, ref: str, view: ArticleVersionView | None) -> CheckResult:
    """Check 1: the cited ref is one of the articles given to the generator.

    Inputs: claim index, cited ref, matching view or None. Output: CheckResult.
    Example: _check_ref_exists(0, "fake-law#9", None).passed -> False
    """
    detail = "" if view is not None else f"{ref} is not in the provided context"
    return CheckResult(name="ref_exists", passed=view is not None, detail=detail, claim_index=index)


def _check_in_force(index: int, view: ArticleVersionView, as_of: str) -> CheckResult:
    """Check 2: the cited version is reliably in force on as_of.

    Inputs: claim index, cited view, ISO date. Output: CheckResult with the reason.
    Example: _check_in_force(0, view, "2025-01-01")
    """
    passed, reason = version_reliably_in_force(
        valid_from=view.valid_from,
        valid_to=view.valid_to,
        version_kind=view.version_kind,
        snapshot_not_before=view.snapshot_not_before,
        abrogated_on=view.abrogated_on,
        on=as_of,
    )
    return CheckResult(
        name="in_force", passed=passed, detail=f"{view.ref}: {reason}", claim_index=index
    )


def _check_quote(index: int, quote: str, view: ArticleVersionView) -> CheckResult:
    """Check 3: the normalized quote is a meaningful passage of the cited version.

    Inputs: claim index, quote, cited view. Output: CheckResult.
    Example: _check_quote(0, "", view).passed -> False
    """
    wanted = normalize_for_match(quote)
    content = normalize_for_match(view.content)
    words = re.findall(r"\w+", wanted)
    if not words:
        detail = f"empty quote for {view.ref}"
    elif not _contains_whole_words(content, wanted):
        detail = f"quote not found in {view.ref}"
    elif len(words) < MIN_QUOTE_WORDS and words != re.findall(r"\w+", content):
        detail = f"quote shorter than {MIN_QUOTE_WORDS} words for {view.ref}"
    else:
        detail = ""
    passed = detail == ""
    return CheckResult(name="quote_substring", passed=passed, detail=detail, claim_index=index)


def _contains_whole_words(content: str, quote: str) -> bool:
    """Tell whether quote is in content without cutting a word at either end.

    Inputs: two normalized texts. Outputs: bool.
    Example: _contains_whole_words("trois jetons", "ois jetons") -> False
    """
    start = r"(?<!\w)" if re.match(r"\w", quote) else ""
    end = r"(?!\w)" if re.search(r"\w$", quote) else ""
    return re.search(start + re.escape(quote) + end, content) is not None


def _split_sentences(text: str) -> list[str]:
    """Split prose into normalized sentences, without list marks or final punctuation.

    Inputs: prose. Outputs: non-empty normalized sentences.
    Example: _split_sentences("Un. Deux !") -> ["un", "deux"]
    """
    parts = [normalize_for_match(part) for part in _SENTENCE_END_RE.split(text)]
    cleaned = [
        part.lstrip("-•* ").rstrip(" .!?\u061f\u2026\u3002\uff01\uff1f\u0964") for part in parts
    ]
    return [part for part in cleaned if part]


def _without_citations(text: str, cited: Sequence[ArticleVersionView]) -> str:
    """Remove "article 5" style citations and law numbers of the cited versions.

    Only the citation is removed, so citing article 5 does not allow the sentence "5 months".
    Inputs: prose and cited versions. Outputs: text left for check 4.
    Example: _without_citations("Selon l'article 5, 3 jours", [view_5]) -> "selon l'|, 3 jours"
    """
    # Case is kept here: extract_numbers needs it to recognise Roman numerals.
    text = _ARABIC_MARKS_RE.sub("", unicodedata.normalize("NFC", text))
    text = _HYPHENS_RE.sub("-", _WHITESPACE_RE.sub(" ", text))
    numbers = {view.number for view in cited}
    for view in cited:
        text = text.replace(view.ref, "|")
        law_number = re.search(r"\d+-\d+(?:-\d+)*$", view.ref_key)
        if law_number:
            text = re.sub(rf"(?<![\w-]){law_number.group()}(?![\w-])", "|", text)

    def drop_if_cited(match: re.Match[str]) -> str:
        number = _plain_number(match.group())
        return "|" if number in numbers else number

    return _ARTICLE_LIST_RE.sub(
        lambda citation: _ARTICLE_NUMBER_RE.sub(drop_if_cited, citation.group()), text
    )


def _plain_number(number: str) -> str:
    """Write the first article as "1". Example: _plain_number("premier") -> "1"."""
    number = number.lower()
    if number in (
        "premier",
        "first",
        "primero",
        "primera",
        "erste",
        "ersten",
        "primo",
        "prima",
        "الأولى",
        "الاولى",
    ):
        return "1"
    match = re.fullmatch(r"(\d+)(?:er|st|nd|rd|th)", number)
    return match.group(1) if match else number


def _allowed_tokens(
    sources: Sequence[ArticleVersionView], calc_outputs: Sequence[str], as_of: str
) -> set[str]:
    """Collect the numbers and dates an answer may contain.

    They come from article texts, calculator outputs, and the dates that the code itself
    knows: the asked date and the stored dates of the versions.
    Inputs: versions, calculator outputs, ISO date. Outputs: set of tokens.
    Example: _allowed_tokens([view], ["12 mois"], "2025-01-01")
    """
    allowed: set[str] = {f"date:{as_of}"}
    for text in [*(view.content for view in sources), *calc_outputs]:
        allowed.update(extract_numbers(text))
    for view in sources:
        for date in (view.valid_from, view.valid_to, view.snapshot_not_before, view.abrogated_on):
            if date is not None:
                allowed.add(f"date:{date}")
    return allowed


def _check_numbers(
    text: str,
    sources: Sequence[ArticleVersionView],
    cited: Sequence[ArticleVersionView],
    *,
    calc_outputs: Sequence[str],
    as_of: str,
    index: int | None,
) -> CheckResult:
    """Check 4: every number and date of text is in the sources or a calculator output.

    Inputs: prose, versions that may prove a number, all cited versions, calculator outputs,
    ISO date, claim index (None for the answer text). Output: CheckResult.
    Example: _check_numbers("9 mois", [view], [view], calc_outputs=(), as_of=on, index=0)
    """
    allowed = _allowed_tokens(sources, calc_outputs, as_of)
    found = extract_numbers(_without_citations(text, cited))
    unknown = sorted({token for token in found if token not in allowed})
    where = ", ".join(view.ref for view in sources) or "no cited article"
    detail = f"number or date not found in {where}: {', '.join(unknown)}" if unknown else ""
    return CheckResult(
        name="numbers_grounded", passed=not unknown, detail=detail, claim_index=index
    )


def _cached_newer_notices(db_path: Path) -> list[str]:
    """Read any cached localized newer-version notices stored in llm_cache without creating DB."""
    if not Path(db_path).is_file():
        return []
    notices: list[str] = []
    try:
        with closing(connect(db_path)) as conn:
            rows = llm_cache_all(conn)
    except sqlite3.OperationalError:
        return []
    for row in rows:
        raw = str(row.get("response") or "")
        if "newer_version_notice" not in raw:
            continue
        try:
            payload = json.loads(raw)
        except ValueError:
            continue
        val = payload.get("newer_version_notice") if isinstance(payload, dict) else None
        if isinstance(val, str) and val.strip():
            notices.append(val.strip())
    return notices


def _check_sentences(
    generated: GeneratedAnswer, *, extra_notices: Sequence[str] = ()
) -> CheckResult:
    """Check 5: every sentence of the answer text is the sentence of a claim.

    Equality is required after normalization. A looser rule, such as word overlap, would
    accept a sentence with an added negation.
    Inputs: generated answer, optional cached localized notices. Output: CheckResult.
    Example: _check_sentences(answer).passed
    """
    known = {part for claim in generated.claims for part in _split_sentences(claim.sentence)}
    for notice in (*NEWER_VERSION_NOTICES.values(), *extra_notices):
        known.update(_split_sentences(notice))
    answer = _split_sentences(generated.short_answer) + _split_sentences(generated.explanation)
    missing = [sentence for sentence in answer if sentence not in known]
    required = [generated.short_answer, *(claim.sentence for claim in generated.claims)]
    if any(re.search(r"\w", text) is None for text in required):
        detail = "empty short answer or empty claim sentence"
    elif missing:
        detail = "sentence without claim: " + " | ".join(missing)
    else:
        detail = ""
    return CheckResult(name="sentences_mapped", passed=detail == "", detail=detail)


def _is_newer(row: dict[str, object], cited: ArticleVersionView, as_of: str) -> bool:
    """Tell whether a stored version is newer than the one cited for as_of.

    Inputs: article_version row, cited version, ISO date. Outputs: True when newer.
    Example: _is_newer({"id": 2, "valid_from": "2030-01-01"}, view, "2025-01-01") -> True
    """
    if row["id"] == cited.version_id:
        return False
    if row["valid_from"] is not None:
        return str(row["valid_from"]) > as_of
    # An undated snapshot describes the wording known from snapshot_not_before.
    snapshot = cited.snapshot_not_before
    is_snapshot = row["version_kind"] == "consolidated_snapshot"
    return is_snapshot and snapshot is not None and snapshot > as_of


def _check_claim(
    index: int, claim: Claim, by_ref: dict[str, ArticleVersionView], as_of: str
) -> list[CheckResult]:
    """Run checks 1 to 3 on one claim; an unknown ref fails all three.

    Inputs: claim index, claim, context views by ref, ISO date. Output: three CheckResults.
    Example: _check_claim(0, claim, {"fake-law#1": view}, "2025-01-01")
    """
    view = by_ref.get(claim.ref)
    results = [_check_ref_exists(index, claim.ref, view)]
    if view is None:
        # Nothing to compare with. The empty detail keeps failures to one message.
        for name in ("in_force", "quote_substring"):
            results.append(CheckResult(name=name, passed=False, claim_index=index))
        return results
    results.append(_check_in_force(index, view, as_of))
    results.append(_check_quote(index, claim.quote, view))
    return results


def _check_all_numbers(
    generated: GeneratedAnswer,
    by_ref: dict[str, ArticleVersionView],
    calc_outputs: Sequence[str],
    as_of: str,
) -> list[CheckResult]:
    """Run check 4 on each claim sentence, then on the answer text.

    A claim is compared with its own article only; the answer text with all cited articles.
    Inputs: answer, context views by ref, calculator outputs, ISO date. Output: CheckResults.
    Example: _check_all_numbers(answer, by_ref, (), "2025-01-01")
    """
    cited_refs = dict.fromkeys(claim.ref for claim in generated.claims if claim.ref in by_ref)
    cited = [by_ref[ref] for ref in cited_refs]
    texts: list[tuple[int | None, str, list[ArticleVersionView]]] = [
        (index, claim.sentence, [by_ref[claim.ref]] if claim.ref in by_ref else [])
        for index, claim in enumerate(generated.claims)
    ]
    texts.append((None, f"{generated.short_answer}\n{generated.explanation}", cited))
    return [
        _check_numbers(text, sources, cited, calc_outputs=calc_outputs, as_of=as_of, index=index)
        for index, text, sources in texts
    ]


def _failure_message(check: CheckResult) -> str:
    """Write the message sent back to the generator for one failed check.

    Inputs: failed check. Outputs: text. Example: "claim 2: quote not found in fake-law#33"
    """
    return (
        check.detail if check.claim_index is None else f"claim {check.claim_index}: {check.detail}"
    )


# @feature F5.3  CitationVerifier - deterministically checks claims, quotes, numbers, dates
# @tests   backend/tests/f5_reasoning/test_verifier.py
# @demo    make demo F=F5.3
class CitationVerifier:
    """Deterministic verifier ensuring generated claims match grounded corpus context.

    Owner: Anas. Feature F5.3.
    Inputs: db_path pointing to the corpus SQLite database.
    Outputs: CitationVerifier instance.
    Example: CitationVerifier(Path("data/db/jurideazor.sqlite"))
    """

    def __init__(self, db_path: Path) -> None:
        """Store database path without opening connections."""
        self.db_path = db_path

    # @feature F5.3  CitationVerifier.verify - enforces six grounding checks on GeneratedAnswer
    # @tests   backend/tests/f5_reasoning/test_verifier.py
    # @demo    make demo F=F5.3
    def verify(
        self,
        generated: GeneratedAnswer,
        *,
        context: Sequence[ArticleVersionView],
        as_of: str,
        calc_outputs: Sequence[str] = (),
        attempt: int = 1,
    ) -> VerificationReport:
        """Verify generated claims and numbers against context and calc_outputs on as_of.

        Owner: Anas. Feature F5.3. For every claim: (1) ref_exists: cited ref in context;
        (2) in_force: version in force on as_of with reliable lookup; (3) quote_substring:
        normalized quote found in the article; (4) numbers_grounded: every number and date in
        the cited article or calc_outputs, also run on the answer text. For the answer:
        (5) sentences_mapped: every sentence is the sentence of a claim;
        (6) newer_version_stated: a newer version is mentioned when one exists.
        Raises ValueError on a malformed as_of, FileNotFoundError without database.
        Example: verifier.verify(generated, context=[view], as_of="2025-01-01")
        """
        if generated.cannot_answer:
            return VerificationReport(passed=True, attempt=attempt)
        if not generated.claims:
            return VerificationReport(
                passed=False, failures=["answer contains no claim"], attempt=attempt
            )
        # Same mapping as AnswerComposer: the version verified is the version displayed.
        by_ref = {view.ref: view for view in context}
        checks: list[CheckResult] = []
        for index, claim in enumerate(generated.claims):
            checks.extend(_check_claim(index, claim, by_ref, as_of))
        checks.extend(_check_all_numbers(generated, by_ref, calc_outputs, as_of))
        extra_notices = _cached_newer_notices(self.db_path)
        checks.append(_check_sentences(generated, extra_notices=extra_notices))
        checks.append(
            self._check_newer_version(generated, by_ref, as_of, extra_notices=extra_notices)
        )
        return VerificationReport(
            passed=all(check.passed for check in checks),
            checks=checks,
            failures=[
                _failure_message(check) for check in checks if check.detail and not check.passed
            ],
            attempt=attempt,
        )

    def _check_newer_version(
        self,
        generated: GeneratedAnswer,
        by_ref: dict[str, ArticleVersionView],
        as_of: str,
        *,
        extra_notices: Sequence[str] = (),
    ) -> CheckResult:
        """Check 6: the answer says a newer version exists when, and only when, it does.

        Inputs: answer, context views by ref, ISO date, cached notices. Output: CheckResult.
        Example: verifier._check_newer_version(answer, by_ref, "1995-01-01")
        """
        name = "newer_version_stated"
        refs = dict.fromkeys(claim.ref for claim in generated.claims if claim.ref in by_ref)
        newer: list[str] = []
        if not Path(self.db_path).is_file():
            raise FileNotFoundError(f"database not found: {self.db_path}")
        with closing(connect(self.db_path)) as conn:
            for view in (by_ref[ref] for ref in refs):
                rows = fetch_article_versions(conn, view.article_id)
                if all(row["id"] != view.version_id for row in rows):
                    detail = f"{view.ref}: cited version is not in the database"
                    return CheckResult(name=name, passed=False, detail=detail)
                if any(_is_newer(row, view, as_of) for row in rows):
                    newer.append(view.ref)
        sentences = set(_split_sentences(f"{generated.short_answer}\n{generated.explanation}"))
        all_notices = (*NEWER_VERSION_NOTICES.values(), *extra_notices)
        notices = {_split_sentences(text)[0] for text in all_notices if _split_sentences(text)}
        stated = not sentences.isdisjoint(notices)
        if newer and not stated:
            wanted = " / ".join(NEWER_VERSION_NOTICES.values())
            detail = f"newer version of {', '.join(newer)} not stated; add: {wanted}"
        elif stated and not newer:
            detail = "the answer states a newer version but none exists"
        else:
            detail = ""
        return CheckResult(name=name, passed=detail == "", detail=detail)
