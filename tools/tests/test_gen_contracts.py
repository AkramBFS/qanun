"""Tests for tools/gen_contracts.py contract generator."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from tools.gen_contracts import (
    HEADER_LINE,
    _portable_signature,
    generate_contracts,
    render_models_section,
    render_module_services,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

_FAKE_MODULE_SRC = (
    "from typing import Literal, Protocol\n"
    "from pydantic import BaseModel, ConfigDict, Field\n\n"
    "class Alpha(BaseModel):\n"
    "    model_config = ConfigDict(extra='forbid')\n"
    "    name: str\n"
    "    tags: list[str] = Field(default_factory=list)\n"
    "    meta: dict[str, int] = Field(default_factory=dict)\n\n"
    "class Zeta(BaseModel):\n"
    "    model_config = ConfigDict(extra='ignore')\n"
    "    mode: Literal['fr', 'ar'] = 'fr'\n"
    "    note: str | None = None\n\n"
    "class FakeProto(Protocol):\n"
    "    def ping(self, x: int) -> str:\n"
    "        ...\n"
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

_EXPECTED_FAKE_SERVICES_MD = (
    "### fake_models_mod\n\n"
    "| Class or function | Signature | Feature | Owner | Status |\n"
    "| --- | --- | --- | --- | --- |\n"
    "| Alpha | `(*, name: str, tags: list[str] = <factory>, "
    "meta: dict[str, int] = <factory>) -> None` |  |  | implemented |\n"
    "| Zeta | `(*, mode: Literal['fr', 'ar'] = 'fr', "
    "note: str \\| None = None) -> None` |  |  | implemented |\n"
    "| FakeProto | `(*args, **kwargs)` |  |  | implemented |\n"
    "| FakeProto.ping | `(self, x: int) -> str` |  |  | protocol |\n"
)


def test_render_models_section_exact_fake_two_models(tmp_path: Path) -> None:
    """Verify exact Markdown table output for a two-model and Protocol FAKE module."""
    mod_file = tmp_path / "fake_models_mod.py"
    mod_file.write_text(_FAKE_MODULE_SRC, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("fake_models_mod", mod_file)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fake_models_mod"] = mod
    spec.loader.exec_module(mod)
    try:
        actual = "\n".join(render_models_section([mod]))
        actual_services = "\n".join(render_module_services(mod))
    finally:
        sys.modules.pop("fake_models_mod", None)
    assert actual == _EXPECTED_FAKE_MD
    assert actual_services == _EXPECTED_FAKE_SERVICES_MD


def test_committed_contracts_doc_up_to_date_and_status_accuracy() -> None:
    """Verify committed docs/CONTRACTS.md matches generate_contracts() and key rows."""
    generated = generate_contracts()
    assert generated.startswith(HEADER_LINE)
    contracts_path = REPO_ROOT / "docs" / "CONTRACTS.md"
    assert contracts_path.read_text(encoding="utf-8") == generated
    lines = generated.splitlines()
    rrf_line = next(line for line in lines if line.startswith("| rrf_fuse |"))
    bm25_line = next(
        line for line in lines if line.startswith("| Bm25Retriever.search |")
    )
    dense_line = next(
        line for line in lines if line.startswith("| DenseRetriever.search |")
    )
    ont_line = next(
        line for line in lines if line.startswith("| OntologyService.expand |")
    )
    proto_line = next(line for line in lines if line.startswith("| Retriever.search |"))
    assert "| F4.3 |" in rrf_line and rrf_line.endswith("| implemented |")
    assert "| F4.1 | Lead | implemented |" in bm25_line
    assert "| F4.2 | Lead | implemented |" in dense_line
    assert "| F4.4 | Moundji | implemented |" in ont_line
    assert "| F4.1-F4.3 |" in proto_line and proto_line.endswith("| protocol |")


def test_path_default_is_written_the_same_on_every_os() -> None:
    def load(folder=Path("data/amending_texts")):
        """Fake function with a Path default."""

    assert _portable_signature(load) == "(folder=Path('data/amending_texts'))"
