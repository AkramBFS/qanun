"""Tests for tools/gen_contracts.py contract generator."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from tools.gen_contracts import HEADER_LINE, generate_contracts, render_models_section

REPO_ROOT = Path(__file__).resolve().parents[2]

_FAKE_MODULE_SRC = (
    "from typing import Literal\n"
    "from pydantic import BaseModel, ConfigDict, Field\n\n"
    "class Alpha(BaseModel):\n"
    "    model_config = ConfigDict(extra='forbid')\n"
    "    name: str\n"
    "    tags: list[str] = Field(default_factory=list)\n"
    "    meta: dict[str, int] = Field(default_factory=dict)\n\n"
    "class Zeta(BaseModel):\n"
    "    model_config = ConfigDict(extra='ignore')\n"
    "    mode: Literal['fr', 'ar'] = 'fr'\n"
    "    note: str | None = None\n"
)

_EXPECTED_FAKE_MD = (
    "## Models\n\n"
    "### Alpha\n\n"
    "| Field | Type | Default |\n"
    "| --- | --- | --- |\n"
    "| name | str | required |\n"
    "| tags | list[str] | [] |\n"
    "| meta | dict[str, int] | {} |\n\n"
    "extra='forbid'\n\n"
    "### Zeta\n\n"
    "| Field | Type | Default |\n"
    "| --- | --- | --- |\n"
    "| mode | Literal['fr', 'ar'] | 'fr' |\n"
    "| note | str \\| None | None |\n\n"
    "extra='ignore'\n"
)


def test_render_models_section_exact_fake_two_models(tmp_path: Path) -> None:
    """Verify exact Markdown table output for a two-model FAKE module in tmp_path."""
    mod_file = tmp_path / "fake_models_mod.py"
    mod_file.write_text(_FAKE_MODULE_SRC, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("fake_models_mod", mod_file)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fake_models_mod"] = mod
    spec.loader.exec_module(mod)
    try:
        actual = "\n".join(render_models_section([mod]))
    finally:
        sys.modules.pop("fake_models_mod", None)
    assert actual == _EXPECTED_FAKE_MD


def test_committed_contracts_doc_up_to_date_and_status_accuracy() -> None:
    """Verify committed docs/CONTRACTS.md matches generate_contracts() and key rows."""
    generated = generate_contracts()
    assert generated.startswith(HEADER_LINE)
    contracts_path = REPO_ROOT / "docs" / "CONTRACTS.md"
    assert contracts_path.read_text(encoding="utf-8") == generated
    rrf_line = next(
        line for line in generated.splitlines() if line.startswith("| rrf_fuse |")
    )
    bm25_line = next(
        line
        for line in generated.splitlines()
        if line.startswith("| Bm25Retriever.search |")
    )
    assert "| F4.3 |" in rrf_line and rrf_line.endswith("| implemented |")
    assert "| F4.1 | Lead | stub |" in bm25_line
