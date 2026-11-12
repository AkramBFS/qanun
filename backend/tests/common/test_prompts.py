"""Tests for the prompt loader and renderer (Feature X1)."""

from pathlib import Path

import pytest

from app.common.llm_types import PromptError
from app.common.prompts import default_prompts_dir, load_prompt, prompt_label, render_prompt


def test_prompt_label_and_default_dir() -> None:
    """prompt_label joins name and version; the default folder is the repo prompts/ folder."""
    assert prompt_label("query_analysis", 1) == "query_analysis.v1"
    assert default_prompts_dir().name == "prompts"
    assert default_prompts_dir().is_dir()


def test_load_prompt_reads_file(tmp_path: Path) -> None:
    """A versioned prompt file is read as text."""
    (tmp_path / "demo_task.v2.txt").write_text("Hello {{who}}\n", encoding="utf-8")
    assert load_prompt("demo_task", 2, tmp_path) == "Hello {{who}}\n"


def test_load_prompt_missing_file_names_path(tmp_path: Path) -> None:
    """A missing file raises PromptError naming the expected path."""
    with pytest.raises(PromptError) as exc_info:
        load_prompt("nothing_here", 1, tmp_path)
    assert str(tmp_path / "nothing_here.v1.txt") in str(exc_info.value)


@pytest.mark.parametrize("name", ["", "Bad", "1abc", "a-b", "a.b", "../x", "a b"])
def test_load_prompt_bad_names(tmp_path: Path, name: str) -> None:
    """Names must match ^[a-z][a-z0-9_]*$."""
    with pytest.raises(PromptError):
        load_prompt(name, 1, tmp_path)


@pytest.mark.parametrize("version", [0, -1, True])
def test_load_prompt_bad_versions(tmp_path: Path, version: int) -> None:
    """Versions must be integers >= 1."""
    with pytest.raises(PromptError):
        load_prompt("demo_task", version, tmp_path)


def test_load_prompt_normalises_crlf(tmp_path: Path) -> None:
    """CRLF line endings become LF."""
    (tmp_path / "demo_task.v1.txt").write_bytes(b"line one\r\nline two\r\n")
    assert load_prompt("demo_task", 1, tmp_path) == "line one\nline two\n"


def test_render_prompt_success() -> None:
    """Every placeholder is replaced, repeated ones too."""
    out = render_prompt("{{a}} and {{b}} and {{a}}", a="1", b="2")
    assert out == "1 and 2 and 1"


def test_render_prompt_missing_variable_lists_all() -> None:
    """A placeholder without variable raises PromptError listing every missing name."""
    with pytest.raises(PromptError) as exc_info:
        render_prompt("{{b}} {{a}} {{c}}", a="1")
    assert "b, c" in str(exc_info.value)


def test_render_prompt_unused_variable_lists_all() -> None:
    """A variable without placeholder raises PromptError listing every unused name."""
    with pytest.raises(PromptError) as exc_info:
        render_prompt("{{a}}", a="1", z="2", y="3")
    assert "y, z" in str(exc_info.value)


def test_render_prompt_value_is_not_expanded_again() -> None:
    """A value that looks like a placeholder is inserted verbatim (single pass)."""
    out = render_prompt("X {{a}} Y {{b}}", a="{{b}}", b="done")
    assert out == "X {{b}} Y done"


def test_render_prompt_without_placeholders_is_unchanged() -> None:
    """A template with no placeholders and no variables comes back unchanged."""
    text = "Plain text with { single } braces and {{ not valid }}."
    assert render_prompt(text) == text
