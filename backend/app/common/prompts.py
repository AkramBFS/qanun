"""Prompt file loader and renderer (Feature X1).

Prompts live in the repository's prompts/ folder as <name>.v<N>.txt files.
"""

import re
from pathlib import Path

from app.common.llm_types import PromptError

_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_PLACEHOLDER_RE = re.compile(r"\{\{([a-z_][a-z0-9_]*)\}\}")


# @feature X1  default_prompts_dir - the repository prompts folder
# @tests   backend/tests/common/test_prompts.py
# @demo    make demo F=X1
def default_prompts_dir() -> Path:
    """Return the repository's prompts/ folder, computed from this file's location.

    Inputs: none.
    Outputs: absolute Path.
    Example: default_prompts_dir().name -> 'prompts'
    """
    return Path(__file__).resolve().parents[3] / "prompts"


# @feature X1  prompt_label - label of a prompt version
# @tests   backend/tests/common/test_prompts.py
# @demo    make demo F=X1
def prompt_label(name: str, version: int) -> str:
    """Return the label 'name.vN' used as LLMRequest.prompt_version.

    Inputs: prompt name and version number.
    Outputs: label string.
    Example: prompt_label('query_analysis', 1) -> 'query_analysis.v1'
    """
    return f"{name}.v{version}"


# @feature X1  load_prompt - reads a versioned prompt file
# @tests   backend/tests/common/test_prompts.py
# @demo    make demo F=X1
def load_prompt(name: str, version: int, prompts_dir: Path | None = None) -> str:
    """Read <name>.v<version>.txt and return its text with LF line endings.

    Inputs: name (^[a-z][a-z0-9_]*$), version (>= 1), optional folder.
    Outputs: prompt text. Raises PromptError for a bad name or version or a missing file.
    Example: load_prompt('query_analysis', 1)
    """
    if not _NAME_RE.match(name):
        raise PromptError(f"Invalid prompt name {name!r}: use lowercase letters, digits, _")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise PromptError(f"Invalid prompt version {version!r}: must be an integer >= 1")
    folder = prompts_dir if prompts_dir is not None else default_prompts_dir()
    path = folder / f"{prompt_label(name, version)}.txt"
    if not path.is_file():
        raise PromptError(f"Prompt file not found: {path}")
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


# @feature X1  render_prompt - fills {{placeholders}} in a prompt template
# @tests   backend/tests/common/test_prompts.py
# @demo    make demo F=X1
def render_prompt(template: str, /, **variables: str) -> str:
    """Replace each {{name}} placeholder with its variable in a single pass.

    A value that itself looks like {{other}} is inserted verbatim, never expanded.

    Inputs: template text and one keyword argument per placeholder.
    Outputs: rendered text. Raises PromptError listing every missing or unused name.
    Example: render_prompt('Hi {{who}}', who='you') -> 'Hi you'
    """
    found = set(_PLACEHOLDER_RE.findall(template))
    missing = sorted(found - set(variables))
    unused = sorted(set(variables) - found)
    if missing:
        raise PromptError("Missing prompt variables: " + ", ".join(missing))
    if unused:
        raise PromptError("Unused prompt variables: " + ", ".join(unused))
    return _PLACEHOLDER_RE.sub(lambda m: variables[m.group(1)], template)
