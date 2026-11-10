#!/usr/bin/env python3
"""Capture full-screen recovery screenshots at 1366x640 across themes and pages (F6.1)."""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools"))
from smoke import _launch_browser, _start_dev_server

OUTPUT_DIR = REPO_ROOT / "docs" / "screenshots" / "recovery"


def capture_all(base_url: str = "http://127.0.0.1:5173") -> list[Path]:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    server_proc = _start_dev_server(5173)
    saved: list[Path] = []

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            context = browser.new_context(viewport={"width": 1366, "height": 640})
            page = context.new_page()

            # 01-home-en-light.png
            page.goto(
                f"{base_url}/?lang=en&palette=neutral&theme=light",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p1 = OUTPUT_DIR / "01-home-en-light.png"
            page.screenshot(path=str(p1))
            saved.append(p1)

            # 02-home-fr-dark.png
            page.goto(
                f"{base_url}/?lang=fr&palette=neutral&theme=dark",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p2 = OUTPUT_DIR / "02-home-fr-dark.png"
            page.screenshot(path=str(p2))
            saved.append(p2)

            # 03-answer-en-light.png
            page.goto(
                f"{base_url}/?lang=en&palette=neutral&theme=light&turn=turn-direct",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p3 = OUTPUT_DIR / "03-answer-en-light.png"
            page.screenshot(path=str(p3))
            saved.append(p3)

            # 04-answer-fr-dark.png
            page.goto(
                f"{base_url}/?lang=fr&palette=neutral&theme=dark&turn=turn-direct",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p4 = OUTPUT_DIR / "04-answer-fr-dark.png"
            page.screenshot(path=str(p4))
            saved.append(p4)

            # 05-library-en-light.png
            page.goto(
                f"{base_url}/?lang=en&palette=neutral&theme=light&page=bibliotheque",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p5 = OUTPUT_DIR / "05-library-en-light.png"
            page.screenshot(path=str(p5))
            saved.append(p5)

            # 06-graph-fr-dark.png
            page.goto(
                f"{base_url}/?lang=fr&palette=neutral&theme=dark&page=graphe",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p6 = OUTPUT_DIR / "06-graph-fr-dark.png"
            page.screenshot(path=str(p6))
            saved.append(p6)

            # 07-review-en-light.png
            page.goto(
                f"{base_url}/?lang=en&palette=neutral&theme=light&page=revue",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p7 = OUTPUT_DIR / "07-review-en-light.png"
            page.screenshot(path=str(p7))
            saved.append(p7)

            # 08-evaluation-fr-dark.png
            page.goto(
                f"{base_url}/?lang=fr&palette=neutral&theme=dark&page=evaluation",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            p8 = OUTPUT_DIR / "08-evaluation-fr-dark.png"
            page.screenshot(path=str(p8))
            saved.append(p8)

            # 09-settings-open-en-light.png
            page.goto(
                f"{base_url}/?lang=en&palette=neutral&theme=light",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            settings_btn = (
                page.locator("aside button[aria-expanded]")
                .filter(has_text="Settings")
                .first
            )
            if not settings_btn.count():
                settings_btn = page.locator("aside button[title='Settings']").first
            settings_btn.click()
            page.wait_for_timeout(200)
            p9 = OUTPUT_DIR / "09-settings-open-en-light.png"
            page.screenshot(path=str(p9))
            saved.append(p9)

            # 10-plus-menu-open-fr-dark.png
            page.goto(
                f"{base_url}/?lang=fr&palette=neutral&theme=dark",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(300)
            # Specifically the plus button in composer
            composer_plus = page.locator(".composer-focus button[aria-expanded]").first
            if composer_plus.count():
                composer_plus.click()
            else:
                page.locator(".composer-focus .btn-secondary").first.click()
            page.wait_for_timeout(200)
            p10 = OUTPUT_DIR / "10-plus-menu-open-fr-dark.png"
            page.screenshot(path=str(p10))
            saved.append(p10)

            browser.close()
    finally:
        if server_proc is not None:
            server_proc.terminate()

    for p in saved:
        print(f"Captured: {p}")
    return saved


if __name__ == "__main__":
    capture_all()
