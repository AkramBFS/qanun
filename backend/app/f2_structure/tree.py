"""Hierarchical document tree construction for legal texts (Feature F2.2)."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from app.common.models import ArticleDraft
from app.f2_structure.models import Heading


# @feature F2.2  StructuralNode - hierarchical node representing a Title, Chapter, Section, or Article
# @tests   backend/tests/f2_structure/test_headings.py
# @demo    make demo F=F2.1
@dataclass
class StructuralNode:
    """Node in legal document hierarchy (Livre, Titre, Chapitre, Section, Article).

    Inputs:
        node_type: Node classification ('root', 'titre', 'chapitre', 'section', 'article').
        label: Official display title or numbering.
        level: Integer hierarchy depth (0 for root, 1 for Titre, 2 for Chapitre, etc.).
        article: Optional ArticleDraft attached if node is an article leaf.
        children: Subordinate child nodes.

    Outputs:
        StructuralNode instance.

    Example:
        >>> node = StructuralNode("titre", "TITRE I", 1)
        >>> node.level
        1
    """

    node_type: str
    label: str
    level: int
    article: ArticleDraft | None = None
    children: list[StructuralNode] = field(default_factory=list)

    # @feature F2.2  StructuralNode.to_dict - serializes structural node to plain nested dictionary
    # @tests   backend/tests/f2_structure/test_headings.py
    # @demo    make demo F=F2.1
    def to_dict(self) -> dict[str, Any]:
        """Convert hierarchical node and its descendants into a serializable dict."""
        data: dict[str, Any] = {
            "type": self.node_type,
            "label": self.label,
            "level": self.level,
        }
        if self.article is not None:
            data["article_number"] = self.article.article_number
            data["text"] = self.article.text
        if self.children:
            data["children"] = [child.to_dict() for child in self.children]
        return data


# @feature F2.2  build_document_tree - nests structured articles under headings hierarchy
# @tests   backend/tests/f2_structure/test_headings.py
# @demo    make demo F=F2.1
def build_document_tree(
    articles: Sequence[ArticleDraft],
    headings: Sequence[Heading],
) -> StructuralNode:
    """Construct nested hierarchical tree from linear article drafts and structural headings.

    Inputs:
        articles: Ordered sequence of ArticleDraft instances.
        headings: Ordered sequence of Heading instances with levels.

    Outputs:
        Root StructuralNode containing complete nested tree.

    Example:
        >>> root = build_document_tree([], [])
        >>> root.node_type
        'root'
    """
    root = StructuralNode(node_type="root", label="Document", level=0)
    stack: list[StructuralNode] = [root]

    # Merge headings and articles into ordered sequence by page
    items: list[tuple[int, int, Any]] = []
    for h in headings:
        items.append((h.page, 0, h))
    for a in articles:
        items.append((a.page_start, 1, a))
    items.sort(key=lambda x: (x[0], x[1]))

    for _p, item_type, val in items:
        if item_type == 0:
            h: Heading = val
            node_type = "heading"
            if h.level == 1:
                node_type = "titre"
            elif h.level == 2:
                node_type = "chapitre"
            elif h.level == 3:
                node_type = "section"

            new_node = StructuralNode(node_type=node_type, label=h.label, level=h.level)
            while len(stack) > 1 and stack[-1].level >= h.level:
                stack.pop()
            stack[-1].children.append(new_node)
            stack.append(new_node)
        else:
            art: ArticleDraft = val
            art_node = StructuralNode(
                node_type="article",
                label=f"Article {art.article_number}",
                level=stack[-1].level + 1,
                article=art,
            )
            stack[-1].children.append(art_node)

    return root


# @feature F2.2  flatten_tree - traverses document tree to extract all articles in reading order
# @tests   backend/tests/f2_structure/test_headings.py
# @demo    make demo F=F2.1
def flatten_tree(root: StructuralNode) -> list[ArticleDraft]:
    """Walk hierarchical tree and return all attached ArticleDraft objects in pre-order.

    Inputs:
        root: Root StructuralNode.

    Outputs:
        List of ArticleDraft instances.

    Example:
        >>> arts = flatten_tree(StructuralNode("root", "Root", 0))
        >>> len(arts)
        0
    """
    results: list[ArticleDraft] = []

    def _walk(node: StructuralNode) -> None:
        if node.article is not None:
            results.append(node.article)
        for child in node.children:
            _walk(child)

    _walk(root)
    return results


def _build_parser() -> argparse.ArgumentParser:
    """Create CLI parser for tree verification."""
    parser = argparse.ArgumentParser(description="Build and view document structural tree.")
    parser.add_argument("--file", type=Path, help="Path to structured document JSON")
    return parser


# @feature F2.2  main - CLI entrypoint for hierarchical document tree inspection
# @tests   backend/tests/f2_structure/test_headings.py
# @demo    make demo F=F2.1
def main(argv: list[str] | None = None) -> int:
    """Inspect or display hierarchical legal document tree.

    Inputs:
        argv: Optional argument vector.

    Outputs:
        0 on success, non-zero on failure.

    Example:
        >>> main([])
        0
    """
    args = _build_parser().parse_args(argv if argv is not None else sys.argv[1:])
    if args.file and args.file.is_file():
        data = json.loads(args.file.read_text(encoding="utf-8"))
        print(f"Loaded {args.file.name}: tree inspection ready.")
        return 0
    print("Document tree builder ready. Provide --file to inspect structured JSON.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
