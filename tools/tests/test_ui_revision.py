"""Tests for F6 UI Revision Pass 1: i18n key parity, search guard, and 4-way theming."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _flatten_keys(obj: dict, prefix: str = "") -> set[str]:
    """Recursively collect all dot-separated keys from a nested dictionary."""
    keys: set[str] = set()
    for k, v in obj.items():
        path = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            keys |= _flatten_keys(v, path)
        else:
            keys.add(path)
    return keys


def test_i18n_en_and_fr_have_identical_keys() -> None:
    """Verify en.json and fr.json have the exact same nested key set."""
    en_path = ROOT / "frontend" / "src" / "i18n" / "en.json"
    fr_path = ROOT / "frontend" / "src" / "i18n" / "fr.json"

    assert en_path.exists(), "frontend/src/i18n/en.json must exist"
    assert fr_path.exists(), "frontend/src/i18n/fr.json must exist"

    en_data = json.loads(en_path.read_text(encoding="utf-8"))
    fr_data = json.loads(fr_path.read_text(encoding="utf-8"))

    en_keys = _flatten_keys(en_data)
    fr_keys = _flatten_keys(fr_data)

    missing_in_fr = en_keys - fr_keys
    missing_in_en = fr_keys - en_keys

    assert not missing_in_fr, f"Keys missing in fr.json: {sorted(missing_in_fr)}"
    assert not missing_in_en, f"Keys missing in en.json: {sorted(missing_in_en)}"


def test_all_used_t_keys_exist_in_en_and_fr() -> None:
    """Verify every t('...') key referenced in frontend/src exists in en.json and fr.json."""
    src_root = ROOT / "frontend" / "src"
    en_data = json.loads((src_root / "i18n" / "en.json").read_text(encoding="utf-8"))
    fr_data = json.loads((src_root / "i18n" / "fr.json").read_text(encoding="utf-8"))

    used_keys: set[str] = {
        "rank.1.title",
        "rank.2.title",
        "rank.3.title",
        "rank.4.title",
        "rank.5.title",
    }

    for path in src_root.rglob("*"):
        if path.suffix not in (".js", ".jsx"):
            continue
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(
            r"""(?<![A-Za-z0-9_])t\(\s*['"]([A-Za-z0-9_.]+)['"]""", text
        ):
            used_keys.add(match.group(1))
        for match in re.finditer(r"""(?<![A-Za-z0-9_])t\(\s*`([^`]+)`""", text):
            raw = match.group(1)
            if "${" not in raw:
                used_keys.add(raw)

    missing_en = sorted(
        k
        for k in used_keys
        if k not in en_data or not isinstance(en_data[k], str) or not en_data[k].strip()
    )
    missing_fr = sorted(
        k
        for k in used_keys
        if k not in fr_data or not isinstance(fr_data[k], str) or not fr_data[k].strip()
    )

    assert not missing_en, f"Used t() keys missing or empty in en.json: {missing_en}"
    assert not missing_fr, f"Used t() keys missing or empty in fr.json: {missing_fr}"


def test_ui_revision_search_guard() -> None:
    """Verify removed strings and section-number symbols do not appear in frontend/src or docs."""
    forbidden_terms = [
        "Galerie",
        "Design gallery",
        "Sous le capot",
        "Enregistré sur ce navigateur",
        "Corpus à jour",
        "Dossier",
        "cache actif",
        "§1",
        "§2",
        "§",
    ]
    search_roots = [ROOT / "frontend" / "src", ROOT / "docs"]
    violations: list[str] = []

    for base in search_roots:
        for file_path in base.rglob("*"):
            if not file_path.is_file() or file_path.suffix.lower() in (
                ".png",
                ".jpg",
                ".jpeg",
                ".webp",
                ".ico",
                ".gif",
            ):
                continue
            text = file_path.read_text(encoding="utf-8", errors="ignore").lower()
            for term in forbidden_terms:
                if term.lower() in text:
                    rel = file_path.relative_to(ROOT)
                    violations.append(f"{rel}: contains '{term}'")

    assert not violations, "Search guard violations:\n" + "\n".join(violations)


def test_gallery_removed_and_four_themes_present() -> None:
    """Verify GalleryPage.jsx is removed and all 4 palette/theme combinations exist in index.css."""
    gallery_path = (
        ROOT / "frontend" / "src" / "components" / "pages" / "GalleryPage.jsx"
    )
    assert not gallery_path.exists(), "GalleryPage.jsx must be deleted"

    css_text = (ROOT / "frontend" / "src" / "index.css").read_text(encoding="utf-8")
    assert 'data-palette="neutral"' in css_text
    assert 'data-palette="caramel"' in css_text
    assert 'data-theme="light"' in css_text
    assert 'data-theme="dark"' in css_text
