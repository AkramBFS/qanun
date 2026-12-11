"""Offline console demo for Feature F2.2: Structural hierarchy tree builder."""

import sys

from app.common.models import ArticleDraft
from app.f2_structure.models import Heading
from app.f2_structure.tree import build_document_tree, flatten_tree


def main(argv: list[str] | None = None) -> int:
    """Build a nested legal document tree from synthetic headings and articles.

    Inputs: optional argv list (unused). Outputs: exit code 0.
    Example: main()
    """
    _ = argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    headings = [
        Heading(level=1, label="TITRE I - Dispositions fictives", page=1, title_line_count=1),
        Heading(level=2, label="CHAPITRE I - Principes", page=1, title_line_count=1),
    ]
    articles = [
        ArticleDraft(
            number="1",
            base_number=1,
            content="Article fictif un.",
            paragraphs=["Article fictif un."],
            heading_path=["TITRE I - Dispositions fictives", "CHAPITRE I - Principes"],
            page_start=1,
            page_end=1,
        )
    ]
    root = build_document_tree(articles, headings)
    flat = flatten_tree(root)
    print(f"F2.2 tree children={len(root.children)}, flattened articles={len(flat)}")
    print("F2.2 demo finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
