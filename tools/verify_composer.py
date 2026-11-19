#!/usr/bin/env python3
"""Capture tight composer screenshots at rest and focused across all 4 themes (F6.1)."""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))
from smoke import _launch_browser, _start_dev_server

OUTPUT_DIR = REPO_ROOT / "docs" / "screenshots" / "recovery"


def capture_composer_screenshots(base_url: str = "http://127.0.0.1:5173") -> list[Path]:
    """Capture tight screenshots of the composer container at rest and focused."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    server_proc = _start_dev_server(5173)
    saved: list[Path] = []

    palettes_and_themes = [
        ("neutral", "light", "neutral-light"),
        ("neutral", "dark", "neutral-dark"),
        ("caramel", "light", "caramel-light"),
        ("caramel", "dark", "caramel-dark"),
    ]

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            page = browser.new_page(viewport={"width": 1280, "height": 800})

            for pal, thm, label in palettes_and_themes:
                url = f"{base_url}/?lang=en&palette={pal}&theme={thm}"
                page.goto(url, wait_until="networkidle", timeout=10000)
                page.wait_for_timeout(300)

                composer_el = page.locator(".composer-focus").first
                if not composer_el.count():
                    raise RuntimeError(f"Composer element not found on {url}")

                # 1. Rest state (blur any input, click blank area)
                page.mouse.click(100, 100)
                page.wait_for_timeout(150)
                rest_path = OUTPUT_DIR / f"composer-{label}-rest.png"
                composer_el.screenshot(path=str(rest_path))
                print(f"Captured: {rest_path}")
                saved.append(rest_path)

                # 2. Focused state (focus textarea)
                textarea = composer_el.locator("textarea").first
                textarea.focus()
                page.wait_for_timeout(180)
                focused_path = OUTPUT_DIR / f"composer-{label}-focused.png"
                composer_el.screenshot(path=str(focused_path))
                print(f"Captured: {focused_path}")
                saved.append(focused_path)

            browser.close()
    finally:
        if server_proc is not None:
            server_proc.terminate()

    return saved


if __name__ == "__main__":
    capture_composer_screenshots()
