"""Data models for text structuring and article segmentation (Feature F2.1)."""

from pydantic import BaseModel, Field

from app.common.models import ArticleDraft


# @feature F2.1 RemovedLine - metadata for a line removed during normalization
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
class RemovedLine(BaseModel):
    """Line discarded during text normalization or header/footer removal.

    Inputs:
        page: 1-based page number where the line occurred.
        text: Text content of the discarded line.
        reason: Justification code for removal ('repeated_header_footer', 'page_number').

    Outputs:
        RemovedLine instance.

    Example:
        >>> r = RemovedLine(page=1, text="12", reason="page_number")
        >>> r.reason
        'page_number'
    """

    page: int
    text: str
    reason: str


# @feature F2.1 Heading - structural heading detected in text
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
class Heading(BaseModel):
    """Structural heading item (Titre, Chapitre, Section, etc.).

    Inputs:
        level: Hierarchy level integer (1 for TITRE, 2 for CHAPITRE, etc.).
        label: Full heading label including number and optional title.
        page: 1-based page number where the heading begins.
        title_line_count: Number of lines spanned by the heading title.

    Outputs:
        Heading instance.

    Example:
        >>> h = Heading(level=1, label="TITRE I", page=2, title_line_count=1)
        >>> h.level
        1
    """

    level: int
    label: str
    page: int
    title_line_count: int


# @feature F2.1 RejectedCandidate - candidate header discarded by sequence selection
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
class RejectedCandidate(BaseModel):
    """Article header candidate rejected by numbering sequence selection.

    Inputs:
        page: 1-based page number where the candidate appeared.
        line_text: Full raw text of the candidate line.
        reason: Rejection reason code.
        context: Surrounding lines before and after for inspection.

    Outputs:
        RejectedCandidate instance.

    Example:
        >>> rej = RejectedCandidate(page=1, line_text="Art. 5", reason="backwards", context="...")
        >>> rej.reason
        'backwards'
    """

    page: int
    line_text: str
    reason: str
    context: str


# @feature F2.1 SegmentationResult - complete result of document segmentation
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
class SegmentationResult(BaseModel):
    """Output container for complete document segmentation.

    Inputs:
        articles: List of segmented ArticleDraft instances.
        preamble: Extracted preamble text preceding articles.
        closing: Extracted closing text and signatures.
        headings: List of structural Heading objects collected.
        rejected: Discarded candidate headers with reasons.
        removed_lines: Discarded header/footer lines.
        n_pages: Total number of pages processed.
        dehyphenated_count: Number of hyphenated line wraps rejoined.
        unit: Document unit identifier ('main' or 'front').

    Outputs:
        SegmentationResult instance.

    Example:
        >>> res = SegmentationResult(
        ...     articles=[], preamble="", closing="", headings=[],
        ...     rejected=[], removed_lines=[], n_pages=1, dehyphenated_count=0
        ... )
        >>> res.n_pages
        1
    """

    articles: list[ArticleDraft] = Field(default_factory=list)
    preamble: str = ""
    closing: str = ""
    headings: list[Heading] = Field(default_factory=list)
    rejected: list[RejectedCandidate] = Field(default_factory=list)
    removed_lines: list[RemovedLine] = Field(default_factory=list)
    n_pages: int = 0
    dehyphenated_count: int = 0
    unit: str = "main"


# @feature F2.1 DocumentSegmentation - segmentation container for front and main units
# @tests   backend/tests/f2_structure/test_normalize.py
# @demo    make demo F=F2.1
class DocumentSegmentation(BaseModel):
    """Container for complete document segmentation split into front matter and main law.

    Inputs:
        front: SegmentationResult for front matter, or None if absent.
        main: SegmentationResult for the main law body.

    Outputs:
        DocumentSegmentation instance.

    Example:
        >>> doc = DocumentSegmentation(front=None, main=SegmentationResult())
        >>> doc.main.n_pages
        0
    """

    front: SegmentationResult | None = None
    main: SegmentationResult
