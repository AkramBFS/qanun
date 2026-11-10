"""Article sequence selection, document segmentation, and reflow (Feature F2.1)."""

from dataclasses import dataclass
from pathlib import Path

from app.common.models import ArticleDraft
from app.f1_collect.pdf_text import extract_pages
from app.f2_structure.models import (
    DocumentSegmentation,
    Heading,
    RejectedCandidate,
    SegmentationResult,
)
from app.f2_structure.normalize import Line, normalize_pages
from app.f2_structure.patterns import (
    ARTICLE_HEADER_RE,
    CLOSING_RE,
    ENUM_MARKER_RE,
    WORD_RE,
    HeaderMatch,
    match_article_header,
    match_heading,
)

_SUFFIX_RANKS = {
    None: 0,
    "bis": 1,
    "ter": 2,
    "quater": 3,
    "quinquies": 4,
    "sexies": 5,
    "septies": 6,
    "octies": 7,
    "nonies": 8,
    "decies": 9,
}


# @feature F2.1 Candidate - candidate article header line before sequence selection
# @tests   backend/tests/f2_structure/test_select_headers.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class Candidate:
    """Candidate article header line identified by regex match.

    Inputs:
        line_index: 0-based line index in the normalized document.
        page: 1-based source PDF page number.
        match: Parsed HeaderMatch object.
        line_text: Raw line text string.

    Outputs:
        Candidate instance.

    Example:
        >>> m = HeaderMatch(1, None, "", False, False)
        >>> c = Candidate(line_index=0, page=1, match=m, line_text="Art. 1")
        >>> c.page
        1
    """

    line_index: int
    page: int
    match: HeaderMatch
    line_text: str


# @feature F2.1 Accepted - accepted article header line after sequence validation
# @tests   backend/tests/f2_structure/test_select_headers.py
# @demo    make demo F=F2.1
@dataclass(frozen=True)
class Accepted:
    """Accepted article header line that satisfies sequence constraints.

    Inputs:
        line_index: 0-based line index in the normalized document.
        page: 1-based source PDF page number.
        match: Parsed HeaderMatch object.
        flags: List of sequence and format flags.

    Outputs:
        Accepted instance.

    Example:
        >>> m = HeaderMatch(1, None, "", False, False)
        >>> a = Accepted(line_index=0, page=1, match=m, flags=[])
        >>> a.flags
        []
    """

    line_index: int
    page: int
    match: HeaderMatch
    flags: list[str]


@dataclass
class _PendingHeading:
    level: int
    label_head: str
    title: str
    page: int
    title_line_count: int


@dataclass
class _OpenArticle:
    accepted: Accepted
    page_start: int
    heading_path: list[str]
    lines: list[tuple[str, int]]


def _build_context(line_index: int, lines: list[Line], fallback_text: str) -> str:
    """Extract context around a rejected candidate (up to 3 lines before and after)."""
    if not lines or line_index < 0 or line_index >= len(lines):
        return fallback_text
    start = max(0, line_index - 3)
    end = min(len(lines), line_index + 4)
    return " / ".join(lines[j].text for j in range(start, end))


# @feature F2.1 select_headers - filter and validate sequence of candidate headers
# @tests   backend/tests/f2_structure/test_select_headers.py
# @demo    make demo F=F2.1
def select_headers(
    candidates: list[Candidate],
    lines: list[Line],
    start_base: int | None = 1,
    accept_bare: bool = False,
) -> tuple[list[Accepted], list[RejectedCandidate]]:
    """Filter and order candidate headers enforcing monotonic numbering rules.

    Inputs:
        candidates: List of Candidate objects in document order.
        lines: Normalized document Line objects used for context windows.
        start_base: Required base number for starting header (1 for main, None for front).
        accept_bare: Whether bare article headers are permitted (default False).

    Outputs:
        Tuple of (accepted headers list, rejected candidates list).

    Example:
        >>> m = HeaderMatch(1, None, "Texte", False, False)
        >>> cand = [Candidate(0, 1, m, "Art. 1 - Texte")]
        >>> acc, rej = select_headers(cand, [Line("Art. 1 - Texte", 1)])
        >>> len(acc)
        1
    """
    last_base = 0
    last_sub = 0
    last_rank = 0
    has_started = False
    accepted: list[Accepted] = []
    rejected: list[RejectedCandidate] = []

    for idx, cand in enumerate(candidates):
        if cand.match.bare and not accept_bare:
            ctx = _build_context(cand.line_index, lines, cand.line_text)
            rejected.append(
                RejectedCandidate(
                    page=cand.page,
                    line_text=cand.line_text,
                    reason="bare_header_disabled",
                    context=ctx,
                )
            )
            continue

        base = cand.match.base
        sub = cand.match.sub
        suffix = cand.match.suffix
        rank = _SUFFIX_RANKS.get(suffix, 0)

        if not has_started:
            can_start = False
            if isinstance(start_base, int):
                if base == start_base and suffix is None and sub is None:
                    can_start = True
            else:
                if suffix is None and sub is None and idx + 1 < len(candidates):
                    nxt = candidates[idx + 1].match
                    if nxt.base == base + 1 and nxt.suffix is None and nxt.sub is None:
                        can_start = True

            if not can_start:
                ctx = _build_context(cand.line_index, lines, cand.line_text)
                rejected.append(
                    RejectedCandidate(
                        page=cand.page,
                        line_text=cand.line_text,
                        reason="before_start",
                        context=ctx,
                    )
                )
                continue

            has_started = True
            last_base = base
            last_sub = 0
            last_rank = 0
            flags: list[str] = []
            if cand.match.weak:
                flags.append("weak_header")
            if cand.match.bare:
                flags.append("bare_header")
            accepted.append(
                Accepted(
                    line_index=cand.line_index,
                    page=cand.page,
                    match=cand.match,
                    flags=flags,
                )
            )
            continue

        expected = last_base + 1
        classification: str

        if base == last_base and suffix is None and sub is not None:
            if sub == last_sub + 1:
                classification = "sub_next"
            elif sub > last_sub + 1:
                classification = "sub_jump"
            else:
                classification = "backwards"
        elif base == last_base and suffix is not None and sub is None and rank > last_rank:
            classification = "suffix_next"
        elif base == expected and suffix is None and sub is None:
            classification = "next"
        elif base == expected and sub is not None:
            classification = "sub_without_base"
        elif base == expected and suffix is not None:
            classification = "suffix_without_base"
        elif base > expected:
            classification = "jump"
        else:
            classification = "backwards"

        if classification in ("sub_jump", "sub_without_base", "suffix_without_base"):
            ctx = _build_context(cand.line_index, lines, cand.line_text)
            rejected.append(
                RejectedCandidate(
                    page=cand.page,
                    line_text=cand.line_text,
                    reason=classification,
                    context=ctx,
                )
            )
            continue

        if classification == "backwards":
            ctx = _build_context(cand.line_index, lines, cand.line_text)
            rejected.append(
                RejectedCandidate(
                    page=cand.page,
                    line_text=cand.line_text,
                    reason="backwards_or_duplicate",
                    context=ctx,
                )
            )
            continue

        if classification == "jump":
            can_jump = False
            if sub is None and idx + 1 < len(candidates):
                nxt = candidates[idx + 1].match
                if (
                    (nxt.base == base + 1 and nxt.suffix is None and nxt.sub is None)
                    or (nxt.base == base and nxt.suffix is not None)
                    or (nxt.base == base and nxt.sub == 1)
                ):
                    can_jump = True

            if not can_jump:
                ctx = _build_context(cand.line_index, lines, cand.line_text)
                rejected.append(
                    RejectedCandidate(
                        page=cand.page,
                        line_text=cand.line_text,
                        reason="isolated_jump",
                        context=ctx,
                    )
                )
                continue

        if cand.match.weak and classification not in ("next", "suffix_next", "sub_next"):
            ctx = _build_context(cand.line_index, lines, cand.line_text)
            rejected.append(
                RejectedCandidate(
                    page=cand.page,
                    line_text=cand.line_text,
                    reason="weak_out_of_sequence",
                    context=ctx,
                )
            )
            continue

        flags = []
        if classification == "jump":
            if expected == base - 1:
                flags.append(f"gap_before:{expected}")
            else:
                flags.append(f"gap_before:{expected}-{base - 1}")
        if cand.match.weak:
            flags.append("weak_header")
        if cand.match.bare:
            flags.append("bare_header")

        accepted.append(
            Accepted(
                line_index=cand.line_index,
                page=cand.page,
                match=cand.match,
                flags=flags,
            )
        )
        if classification == "sub_next":
            last_sub = sub
        elif classification == "suffix_next":
            last_rank = rank
            last_sub = 0
        else:
            last_base = base
            last_sub = 0
            last_rank = 0

    return accepted, rejected


def _build_vocab(lines: list[Line]) -> set[str]:
    """Collect lowercase words excluding hyphen-split pieces from vocabulary."""
    vocab: set[str] = set()
    prev_ended_hyphen = False
    for line in lines:
        text = line.text
        if not text:
            prev_ended_hyphen = False
            continue
        words = WORD_RE.findall(text.lower())
        if prev_ended_hyphen and words and line.text and line.text[0].islower():
            words = words[1:]
        if text.endswith("-") and words:
            words = words[:-1]
            prev_ended_hyphen = True
        else:
            prev_ended_hyphen = False
        vocab.update(words)
    return vocab


def _calc_full_width(lines: list[Line]) -> int:
    """Compute 90th percentile of line lengths for non-empty lines > 30 characters."""
    valid_lengths = [len(item.text) for item in lines if item.text and len(item.text) > 30]
    if not valid_lengths:
        return 80
    sorted_lens = sorted(valid_lengths)
    idx = int(0.90 * (len(sorted_lens) - 1))
    return sorted_lens[idx]


# @feature F2.1 reflow - join wrapped lines and detect paragraph breaks
# @tests   backend/tests/f2_structure/test_segment_lines.py
# @demo    make demo F=F2.1
def reflow(lines: list[str], vocab: set[str], full_width: int) -> tuple[list[str], int]:
    """Assemble article lines into paragraphs and de-hyphenate wrapped words.

    Inputs:
        lines: Sequential text lines belonging to a single article.
        vocab: Lowercase words vocabulary collected across the document.
        full_width: 90th percentile width threshold for line wrap detection.

    Outputs:
        Tuple of (paragraphs list, dehyphenation count).

    Example:
        >>> paras, dehyphen = reflow(["Art. 1", "Contenu"], {"art", "contenu"}, 80)
        >>> len(paras)
        1
    """
    paragraphs: list[str] = []
    curr_para = ""
    prev_raw_line = ""
    dehyphen_count = 0

    for line in lines:
        if not curr_para:
            if line:
                curr_para = line
                prev_raw_line = line
            continue

        if not line:
            paragraphs.append(curr_para)
            curr_para = ""
            prev_raw_line = ""
            continue

        is_enum = bool(ENUM_MARKER_RE.match(line))
        is_short_punct = (
            bool(prev_raw_line)
            and prev_raw_line[-1] in (".", ";", ":")
            and len(prev_raw_line) < 0.85 * full_width
        )

        if is_enum or is_short_punct:
            paragraphs.append(curr_para)
            curr_para = line
            prev_raw_line = line
            continue

        # Continue current paragraph
        if (
            curr_para.endswith("-")
            and len(curr_para) >= 2
            and curr_para[-2].isalpha()
            and line
            and line[0].islower()
        ):
            words_a = WORD_RE.findall(curr_para[:-1])
            words_b = WORD_RE.findall(line)
            prefix = words_a[-1] if words_a else ""
            suffix = words_b[0] if words_b else ""
            joined = f"{prefix}{suffix}".lower()
            keep_hyphen = (
                prefix.lower() in vocab and suffix.lower() in vocab and joined not in vocab
            )
            if keep_hyphen:
                curr_para = curr_para + line
            else:
                curr_para = curr_para[:-1] + line
                dehyphen_count += 1
        else:
            curr_para = f"{curr_para} {line}"

        prev_raw_line = line

    if curr_para:
        paragraphs.append(curr_para)

    return paragraphs, dehyphen_count


def _finalize_article(
    open_art: _OpenArticle,
    vocab: set[str],
    full_width: int,
    is_last: bool,
    has_closing: bool,
    unit: str,
) -> tuple[ArticleDraft, int]:
    """Turn open article buffer into finalized ArticleDraft instance."""
    acc = open_art.accepted
    base = acc.match.base
    sub = acc.match.sub
    suffix = acc.match.suffix

    if sub:
        number = f"{base}-{sub}"
    elif suffix:
        number = f"{base} {suffix}"
    else:
        number = str(base)

    raw_text_lines = [item[0] for item in open_art.lines]
    paragraphs, dehyphens = reflow(raw_text_lines, vocab, full_width)
    content = "\n".join(paragraphs)

    non_empty_pages = [item[1] for item in open_art.lines if item[0]]
    page_end = non_empty_pages[-1] if non_empty_pages else open_art.page_start

    flags = list(acc.flags)
    if not content:
        flags.append("empty_content")

    cleaned = content.lower().strip(" .,;:-–—'\"«»")
    is_abrogated = False
    if cleaned.startswith("abrog") and len(content) < 300:
        is_abrogated = True
        flags.append("abrogated_marker")

    if is_last and not has_closing:
        flags.append("no_closing_marker")

    draft = ArticleDraft(
        number=number,
        base_number=base,
        sub_number=sub,
        suffix=suffix,
        unit=unit,
        content=content,
        paragraphs=paragraphs,
        heading_path=list(open_art.heading_path),
        page_start=open_art.page_start,
        page_end=page_end,
        is_abrogated_marker=is_abrogated,
        flags=flags,
    )
    return draft, dehyphens


def _close_heading(
    pending: _PendingHeading,
    heading_stack: list[tuple[int, str]],
    all_headings: list[Heading],
) -> None:
    """Close pending heading and update hierarchy stack."""
    label = f"{pending.label_head} - {pending.title}" if pending.title else pending.label_head
    all_headings.append(
        Heading(
            level=pending.level,
            label=label,
            page=pending.page,
            title_line_count=pending.title_line_count,
        )
    )
    heading_stack[:] = [item for item in heading_stack if item[0] < pending.level]
    heading_stack.append((pending.level, label))


# @feature F2.1 segment_lines - segment normalized lines into structured articles
# @tests   backend/tests/f2_structure/test_segment_lines.py
# @demo    make demo F=F2.1
def segment_lines(
    lines: list[Line],
    start_base: int | None = 1,
    unit: str = "main",
) -> SegmentationResult:
    """Segment normalized document lines into preamble, articles, headings, and closing.

    Inputs:
        lines: Normalized Line instances representing full document content.
        start_base: Base article number required to start sequence (default 1).
        unit: Document partition unit ('main' or 'front').

    Outputs:
        SegmentationResult containing articles, structural elements, and flags.

    Example:
        >>> res = segment_lines([Line("Art. 1 - Dispositions", 1)])
        >>> len(res.articles)
        1
    """
    candidates: list[Candidate] = []
    for idx, line in enumerate(lines):
        m = match_article_header(line.text)
        if m:
            candidates.append(
                Candidate(line_index=idx, page=line.page, match=m, line_text=line.text)
            )

    accepted_headers, rejected_candidates = select_headers(candidates, lines, start_base=start_base)
    accepted_by_idx = {a.line_index: a for a in accepted_headers}

    closing_start_idx = len(lines)
    has_closing = False
    if accepted_headers:
        last_acc_idx = accepted_headers[-1].line_index
        for j in range(last_acc_idx + 1, len(lines)):
            if CLOSING_RE.match(lines[j].text):
                closing_start_idx = j
                has_closing = True
                break

    closing_text = (
        "\n".join(lines[j].text for j in range(closing_start_idx, len(lines)) if lines[j].text)
        if has_closing
        else ""
    )

    vocab = _build_vocab(lines)
    full_width = _calc_full_width(lines)

    all_headings: list[Heading] = []
    heading_stack: list[tuple[int, str]] = []
    pending_heading: _PendingHeading | None = None
    open_article: _OpenArticle | None = None
    articles_raw: list[_OpenArticle] = []
    preamble_lines: list[str] = []

    for idx, line in enumerate(lines):
        if idx >= closing_start_idx:
            break

        if idx in accepted_by_idx:
            if pending_heading is not None:
                _close_heading(pending_heading, heading_stack, all_headings)
                pending_heading = None

            if open_article is not None:
                articles_raw.append(open_article)
                open_article = None

            acc = accepted_by_idx[idx]
            current_path = [item[1] for item in heading_stack]
            init_lines = [(acc.match.rest, line.page)] if acc.match.rest else []
            open_article = _OpenArticle(
                accepted=acc,
                page_start=line.page,
                heading_path=current_path,
                lines=init_lines,
            )
            continue

        hm = match_heading(line.text)
        if hm is not None:
            if open_article is not None:
                articles_raw.append(open_article)
                open_article = None

            if pending_heading is not None:
                _close_heading(pending_heading, heading_stack, all_headings)
                pending_heading = None

            pending_heading = _PendingHeading(
                level=hm.level,
                label_head=hm.label_head,
                title=hm.title,
                page=line.page,
                title_line_count=1 if hm.title else 0,
            )
            continue

        if pending_heading is not None:
            if line.text:
                if pending_heading.title:
                    pending_heading.title = f"{pending_heading.title} {line.text}"
                else:
                    pending_heading.title = line.text
                pending_heading.title_line_count += 1
            continue

        if open_article is not None:
            open_article.lines.append((line.text, line.page))
        else:
            if line.text:
                preamble_lines.append(line.text)

    if pending_heading is not None:
        _close_heading(pending_heading, heading_stack, all_headings)
        pending_heading = None

    if open_article is not None:
        articles_raw.append(open_article)
        open_article = None

    total_dehyphens = 0
    final_articles: list[ArticleDraft] = []
    for i, raw_art in enumerate(articles_raw):
        is_last = i == len(articles_raw) - 1
        draft, dehyphens = _finalize_article(
            raw_art, vocab, full_width, is_last, has_closing, unit=unit
        )
        final_articles.append(draft)
        total_dehyphens += dehyphens

    preamble_text = "\n".join(preamble_lines)

    return SegmentationResult(
        articles=final_articles,
        preamble=preamble_text,
        closing=closing_text,
        headings=all_headings,
        rejected=rejected_candidates,
        removed_lines=[],
        n_pages=0,
        dehyphenated_count=total_dehyphens,
        unit=unit,
    )


# @feature F2.1 segment_pdf - end-to-end PDF document segmentation
# @tests   backend/tests/f2_structure/test_segment_lines.py
# @demo    make demo F=F2.1
def segment_pdf(pdf_path: Path) -> DocumentSegmentation:
    """Extract, normalize, and segment a legal PDF file into articles.

    Inputs:
        pdf_path: Filesystem path to the input PDF document.

    Outputs:
        DocumentSegmentation containing front and main SegmentationResult instances.

    Example:
        >>> res = segment_pdf(Path("sample.pdf"))
        >>> res.main.n_pages >= 0
        True
    """
    pages = extract_pages(pdf_path)
    lines, removed = normalize_pages(pages)

    law_start_page: int | None = None
    for line in lines:
        m = ARTICLE_HEADER_RE.match(line.text)
        if m:
            base = 1 if (m.group("premier") or m.group("ocr_one")) else int(m.group("num"))
            raw_sub = m.group("sub")
            sub = int(raw_sub) if raw_sub else None
            raw_sfx = m.group("suffix")
            suffix = raw_sfx.lower() if raw_sfx else None
            rest = m.group("rest").strip()
            if base == 1 and suffix is None and sub is None and rest:
                law_start_page = line.page
                break

    first_page_no = pages[0].number if pages else 1
    if law_start_page is not None and law_start_page > first_page_no:
        front_lines = [ln for ln in lines if ln.page < law_start_page]
        main_lines = [ln for ln in lines if ln.page >= law_start_page]
        front = segment_lines(front_lines, start_base=None, unit="front")
        front.closing = ""
        front.removed_lines = [r for r in removed if r.page < law_start_page]
        front.n_pages = law_start_page - first_page_no

        main = segment_lines(main_lines, start_base=1, unit="main")
        main.removed_lines = [r for r in removed if r.page >= law_start_page]
        main.n_pages = len(pages) - front.n_pages
    else:
        front = None
        main = segment_lines(lines, start_base=1, unit="main")
        main.removed_lines = removed
        main.n_pages = len(pages)

    return DocumentSegmentation(front=front, main=main)
