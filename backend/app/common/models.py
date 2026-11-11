"""Core domain models for Jurideazor."""

from pydantic import BaseModel, Field


# @feature F2.1 ArticleDraft - draft representation of an article extracted from text
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
class ArticleDraft(BaseModel):
    """Draft representation of an article extracted from legal text.

    Inputs:
        number: Normalized label, e.g. '33', '33 bis', or '73-1'.
        base_number: Integer base number of the article.
        sub_number: Integer sub-article number (e.g. 1 in 73-1), or None.
        suffix: Suffix string like 'bis', 'ter' in lowercase, or None.
        unit: Document partition unit ('main' or 'front').
        content: Paragraphs joined by a newline.
        paragraphs: List of best-effort alineas.
        heading_path: Structural headings hierarchy leading to this article.
        page_start: 1-based starting page in the document.
        page_end: 1-based ending page in the document.
        is_abrogated_marker: True if content marks the article as abrogated.
        flags: List of structural or anomaly flags.

    Outputs:
        Configured ArticleDraft instance.

    Example:
        >>> a = ArticleDraft(
        ...     number="1",
        ...     base_number=1,
        ...     suffix=None,
        ...     content="Text",
        ...     paragraphs=["Text"],
        ...     heading_path=["TITRE I"],
        ...     page_start=1,
        ...     page_end=1,
        ... )
        >>> a.number
        '1'
    """

    number: str
    base_number: int
    sub_number: int | None = None
    suffix: str | None = None
    unit: str = "main"
    content: str
    paragraphs: list[str]
    heading_path: list[str]
    page_start: int
    page_end: int
    is_abrogated_marker: bool = False
    flags: list[str] = Field(default_factory=list)
