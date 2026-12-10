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


# @feature F2.2  StructuralNode - hierarchy node representing a Title, Chapter, or Article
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
            data["article_number"] = self.article.number
            data["text"] = self.article.content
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
    heading_by_path: dict[tuple[str, ...], StructuralNode] = {}

    for h in sorted(headings, key=lambda x: (x.page, x.level)):
        node_type = _heading_node_type(h.level)
        new_node = StructuralNode(node_type=node_type, label=h.label, level=h.level)
        while len(stack) > 1 and stack[-1].level >= h.level:
            stack.pop()
        stack[-1].children.append(new_node)
        stack.append(new_node)
        path_key = tuple(n.label for n in stack[1:])
        heading_by_path[path_key] = new_node

    for art in articles:
        parent = _resolve_article_parent(root, art, headings, heading_by_path)
        art_node = StructuralNode(
            node_type="article",
            label=f"Article {art.number}",
            level=parent.level + 1,
            article=art,
        )
        parent.children.append(art_node)

    return root


def _heading_node_type(level: int) -> str:
    """Map structural heading level (1..4) to node_type string."""
    return {1: "titre", 2: "chapitre", 3: "section", 4: "sous-section"}.get(level, "heading")


def _resolve_article_parent(
    root: StructuralNode,
    art: ArticleDraft,
    headings: Sequence[Heading],
    heading_by_path: dict[tuple[str, ...], StructuralNode],
) -> StructuralNode:
    """Locate parent StructuralNode using heading_path, falling back to page order."""
    if art.heading_path:
        node = heading_by_path.get(tuple(art.heading_path))
        if node is not None:
            return node
        # Suffix match in case heading_path omits outer wrappers or differs by prefix.
        for path_key, candidate in heading_by_path.items():
            if path_key[-len(art.heading_path) :] == tuple(art.heading_path):
                return candidate
    prior_headings = [h for h in headings if h.page <= art.page_start]
    if prior_headings:
        last_h = prior_headings[-1]
        for candidate in reversed(list(heading_by_path.values())):
            if candidate.label == last_h.label and candidate.level == last_h.level:
                return candidate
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
        json.loads(args.file.read_text(encoding="utf-8"))
        print(f"Loaded {args.file.name}: tree inspection ready.")
        return 0
    print("Document tree builder ready. Provide --file to inspect structured JSON.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
