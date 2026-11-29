#!/usr/bin/env python3
"""Playwright end-to-end smoke runner for Jurideazor frontend (F6).

Starts the Vite dev server (if not already listening), visits every route
and interactive flow in English and French across palettes/themes, and
fails on any uncaught pageerror, console.error, raw translation key, or
broken dismissable layer.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_501_PATHS = {"/api/graph", "/api/review/items", "/api/collect/run"}
RAW_KEY_REGEX = re.compile(r"^[A-Za-z]+(\.[A-Za-z0-9_]+)+$")
ALLOWED_DOTTED_LITERALS = {
    "robots.txt",
    "politedownloader.fetch",
    "pdfextractor.extract",
    "issuesplitter.split",
    "relevancescorer.score",
    "relevancefilter.score",
    "articlesegmenter.segment",
    "versiontimeline.apply",
    "decisions.md",
}


def _is_port_open(host: str, port: int) -> bool:
    """Return True if a TCP server is accepting connections on host:port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def _start_backend_server(port: int = 8000) -> subprocess.Popen | None:
    """Start FastAPI backend with LLM_MODE=fake if port is not already open."""
    if _is_port_open("127.0.0.1", port):
        return None

    venv_py = (
        REPO_ROOT / ".venv" / "Scripts" / "python.exe"
        if sys.platform == "win32"
        else REPO_ROOT / ".venv" / "bin" / "python"
    )
    py = str(venv_py) if venv_py.is_file() else sys.executable
    env = os.environ.copy()
    backend_dir = str(REPO_ROOT / "backend")
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{backend_dir}{os.pathsep}{REPO_ROOT}{os.pathsep}{existing_pp}"
        if existing_pp
        else f"{backend_dir}{os.pathsep}{REPO_ROOT}"
    )
    env["LLM_MODE"] = "fake"

    proc = subprocess.Popen(
        [
            py,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 25.0
    while time.time() < deadline:
        if _is_port_open("127.0.0.1", port):
            return proc
        time.sleep(0.25)
    proc.terminate()
    raise RuntimeError(f"FastAPI backend did not start on 127.0.0.1:{port} within 25s")


def _start_dev_server(port: int = 5173) -> subprocess.Popen | None:
    """Start Vite dev server if port is not already open."""
    if _is_port_open("127.0.0.1", port):
        return None

    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm") or "npm"
    proc = subprocess.Popen(
        [npm, "run", "dev", "--", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(REPO_ROOT / "frontend"),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.time() + 25.0
    while time.time() < deadline:
        if _is_port_open("127.0.0.1", port):
            return proc
        time.sleep(0.25)
    proc.terminate()
    raise RuntimeError(f"Vite dev server did not start on 127.0.0.1:{port} within 25s")


def _launch_browser(playwright_instance):
    """Launch headless Chromium, falling back to system msedge/chrome if needed."""
    from playwright.sync_api import Error as PlaywrightError

    last_err: PlaywrightError | None = None
    for channel in (None, "msedge", "chrome"):
        try:
            if channel is None:
                return playwright_instance.chromium.launch(headless=True)
            return playwright_instance.chromium.launch(channel=channel, headless=True)
        except PlaywrightError as exc:
            last_err = exc
    raise RuntimeError(
        f"Could not launch Chromium, msedge, or chrome via Playwright: {last_err}"
    )


def find_raw_keys_on_page(page) -> list[str]:
    """Return any visible text nodes matching raw translation key pattern a.b."""
    texts: list[str] = page.evaluate(
        """() => {
            const out = [];
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
            let node;
            while ((node = walker.nextNode())) {
                const parent = node.parentElement;
                if (!parent) continue;
                const tag = parent.tagName.toLowerCase();
                if (tag === 'script' || tag === 'style' || tag === 'code' || tag === 'pre') continue;
                const style = window.getComputedStyle(parent);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') continue;
                const raw = (node.nodeValue || '').trim();
                if (!raw) continue;
                out.push(raw);
            }
            return out;
        }"""
    )
    bad: list[str] = []
    for txt in texts:
        # Check whole text node or tokens inside it
        if RAW_KEY_REGEX.match(txt) and txt.lower() not in ALLOWED_DOTTED_LITERALS:
            bad.append(txt)
            continue
        for token in txt.split():
            cleaned = token.strip("():,·«»\"'")
            if (
                RAW_KEY_REGEX.match(cleaned)
                and cleaned.lower() not in ALLOWED_DOTTED_LITERALS
                and not cleaned.lower().startswith("art.")
                and not cleaned.lower().startswith("m.")
                and not any(ch.isdigit() for ch in cleaned.split(".")[0])
            ):
                bad.append(cleaned)
    return sorted(set(bad))


def check_dismissable_layers(page, base_url: str, errors: list[str]) -> None:
    """Verify pointerdown composedPath inside/outside, Escape, and toggle contracts across all 11 floating layers."""
    from playwright.sync_api import Error as PlaywrightError

    step = "layers"

    def expect_visible(loc, name: str) -> bool:
        if not loc.is_visible():
            err = f"[{step}] Expected {name} to be visible"
            print(f"FAILED: {err}", file=sys.stderr)
            errors.append(err)
            return False
        return True

    def expect_hidden(loc, name: str) -> bool:
        if loc.is_visible():
            err = f"[{step}] Expected {name} to be hidden/closed"
            print(f"FAILED: {err}", file=sys.stderr)
            errors.append(err)
            return False
        return True

    try:
        # Reset viewport to desktop standard
        page.set_viewport_size({"width": 1366, "height": 768})
        page.goto(f"{base_url}/?lang=en", wait_until="networkidle", timeout=10000)
        page.wait_for_timeout(200)

        # 1. Settings Popover
        step = "layer:settings-popover"
        settings_btn = (
            page.locator("aside button[aria-expanded]")
            .filter(has_text="Settings")
            .first
        )
        if not settings_btn.count():
            settings_btn = page.locator("aside button[title='Settings']").first
        if settings_btn.count():
            settings_pop = page.locator(
                "div[role='dialog'][aria-label='Settings']"
            ).first
            # Open
            settings_btn.click()
            page.wait_for_timeout(100)
            if expect_visible(settings_pop, "Settings popover"):
                # Click inside (Language header) -> stays open
                lang_hdr = settings_pop.locator("div", has_text="Language").first
                if lang_hdr.count():
                    lang_hdr.click()
                else:
                    settings_pop.click(position={"x": 10, "y": 10})
                page.wait_for_timeout(100)
                expect_visible(settings_pop, "Settings popover after click inside")

                # Click outside (center main canvas) -> closes
                page.mouse.click(650, 300)
                page.wait_for_timeout(100)
                expect_hidden(settings_pop, "Settings popover after click outside")

                # Reopen and Escape -> closes
                settings_btn.click()
                page.wait_for_timeout(100)
                expect_visible(settings_pop, "Settings popover reopened")
                page.keyboard.press("Escape")
                page.wait_for_timeout(100)
                expect_hidden(settings_pop, "Settings popover after Escape")

                # Toggle by clicking trigger twice
                settings_btn.click()
                page.wait_for_timeout(100)
                expect_visible(settings_pop, "Settings popover on toggle open")
                settings_btn.click()
                page.wait_for_timeout(100)
                expect_hidden(settings_pop, "Settings popover on toggle close")

        # 2. Composer "+" Menu
        step = "layer:plus-menu"
        plus_btn = page.locator("button[aria-label='Attach or set parameters']").first
        if plus_btn.count():
            plus_menu = page.locator(
                ".composer-focus .btn-secondary + div, .composer-focus div.w-60"
            ).first
            plus_btn.click()
            page.wait_for_timeout(100)
            if expect_visible(plus_menu, "Composer + menu"):
                # Click inside empty padding -> stays open
                plus_menu.click(position={"x": 5, "y": 5})
                page.wait_for_timeout(100)
                expect_visible(plus_menu, "Composer + menu after click inside")

                # Click outside -> closes
                page.mouse.click(100, 100)
                page.wait_for_timeout(100)
                expect_hidden(plus_menu, "Composer + menu after click outside")

                # Reopen -> Escape -> closes
                plus_btn.click()
                page.wait_for_timeout(100)
                expect_visible(plus_menu, "Composer + menu reopened")
                page.keyboard.press("Escape")
                page.wait_for_timeout(100)
                expect_hidden(plus_menu, "Composer + menu after Escape")

                # Toggle with trigger
                plus_btn.click()
                page.wait_for_timeout(100)
                expect_visible(plus_menu, "Composer + menu on toggle open")
                plus_btn.click()
                page.wait_for_timeout(100)
                expect_hidden(plus_menu, "Composer + menu on toggle close")

        # 3. Composer Date Popover
        step = "layer:date-popover"
        date_btn = page.locator(".composer-focus button").filter(has_text="Date:").first
        if date_btn.count():
            date_pop = page.locator("div.w-76").first
            date_btn.click()
            page.wait_for_timeout(100)
            if expect_visible(date_pop, "Date chip popover"):
                # Click inside (header label) -> stays open
                hdr = date_pop.locator("span.small-caps-label").first
                if hdr.count():
                    hdr.click()
                else:
                    date_pop.click(position={"x": 10, "y": 10})
                page.wait_for_timeout(100)
                expect_visible(date_pop, "Date chip popover after click inside")

                # Click outside -> closes
                page.mouse.click(100, 100)
                page.wait_for_timeout(100)
                expect_hidden(date_pop, "Date chip popover after click outside")

                # Reopen -> Escape -> closes
                date_btn.click()
                page.wait_for_timeout(100)
                expect_visible(date_pop, "Date chip popover reopened")
                page.keyboard.press("Escape")
                page.wait_for_timeout(100)
                expect_hidden(date_pop, "Date chip popover after Escape")

                # Toggle
                date_btn.click()
                page.wait_for_timeout(100)
                expect_visible(date_pop, "Date chip popover on toggle open")
                date_btn.click()
                page.wait_for_timeout(100)
                expect_hidden(date_pop, "Date chip popover on toggle close")

        # 4. Composer @ Menu
        step = "layer:at-menu"
        textarea = page.locator(".composer-focus textarea").first
        if textarea.count():
            textarea.fill("@")
            page.wait_for_timeout(100)
            at_menu = page.locator("div.w-72").filter(has_text="CITE A TEXT").first
            if expect_visible(at_menu, "@ mention menu"):
                at_menu.locator(".small-caps-label").first.click()
                page.wait_for_timeout(100)
                expect_visible(at_menu, "@ mention menu after click inside")

                page.mouse.click(100, 100)
                page.wait_for_timeout(100)
                expect_hidden(at_menu, "@ mention menu after click outside")
            textarea.fill("")
            page.wait_for_timeout(50)

        # 5. Composer / Menu
        step = "layer:slash-menu"
        if textarea.count():
            textarea.fill("/")
            page.wait_for_timeout(100)
            slash_menu = page.locator("div.w-72").filter(has_text="QUICK ACTIONS").first
            if expect_visible(slash_menu, "/ slash actions menu"):
                slash_menu.locator(".small-caps-label").first.click()
                page.wait_for_timeout(100)
                expect_visible(slash_menu, "/ slash actions menu after click inside")

                page.mouse.click(100, 100)
                page.wait_for_timeout(100)
                expect_hidden(slash_menu, "/ slash actions menu after click outside")
            textarea.fill("")
            page.wait_for_timeout(50)

        # 6. TopBar "..." Menu
        step = "layer:topbar-more-menu"
        more_btn = page.locator("header button[aria-label='More options']").first
        if more_btn.count():
            more_menu = page.locator("header div[role='menu']").first
            more_btn.click()
            page.wait_for_timeout(100)
            if expect_visible(more_menu, "TopBar more menu"):
                more_menu.locator(".small-caps-label").first.click()
                page.wait_for_timeout(100)
                expect_visible(more_menu, "TopBar more menu after click inside")

                page.mouse.click(600, 300)
                page.wait_for_timeout(100)
                expect_hidden(more_menu, "TopBar more menu after click outside")

                more_btn.click()
                page.wait_for_timeout(100)
                expect_visible(more_menu, "TopBar more menu reopened")
                page.keyboard.press("Escape")
                page.wait_for_timeout(100)
                expect_hidden(more_menu, "TopBar more menu after Escape")

                more_btn.click()
                page.wait_for_timeout(100)
                expect_visible(more_menu, "TopBar more menu on toggle open")
                more_btn.click()
                page.wait_for_timeout(100)
                expect_hidden(more_menu, "TopBar more menu on toggle close")

        # 7. CommandPalette (Ctrl+K)
        step = "layer:command-palette"
        page.keyboard.press("Control+k")
        page.wait_for_timeout(150)
        palette_dialog = page.locator(
            "div[role='dialog'][aria-label='Command and search palette']"
        ).first
        if expect_visible(palette_dialog, "Command Palette"):
            # Click inside input
            palette_dialog.locator("input").first.click()
            page.wait_for_timeout(100)
            expect_visible(palette_dialog, "Command Palette after click inside")

            # Click outside dialog on backdrop
            page.mouse.click(50, 50)
            page.wait_for_timeout(100)
            expect_hidden(palette_dialog, "Command Palette after backdrop click")

            # Reopen and Escape
            page.keyboard.press("Control+k")
            page.wait_for_timeout(150)
            expect_visible(palette_dialog, "Command Palette reopened")
            page.keyboard.press("Escape")
            page.wait_for_timeout(100)
            expect_hidden(palette_dialog, "Command Palette after Escape")

        # 8. Graph Legend Popover
        step = "layer:graph-legend"
        page.goto(
            f"{base_url}/?lang=en&page=graphe", wait_until="networkidle", timeout=10000
        )
        page.wait_for_timeout(200)
        legend_btn = page.locator("button").filter(has_text="Legend & Reset").first
        if legend_btn.count():
            legend_pop = page.locator(
                "div[role='dialog'][aria-label='Legend & Reset']"
            ).first
            legend_btn.click()
            page.wait_for_timeout(100)
            if expect_visible(legend_pop, "Graph legend popover"):
                # Click inside
                legend_pop.click(position={"x": 10, "y": 10})
                page.wait_for_timeout(100)
                expect_visible(legend_pop, "Graph legend popover after click inside")

                # Click outside
                page.mouse.click(100, 100)
                page.wait_for_timeout(100)
                expect_hidden(legend_pop, "Graph legend popover after click outside")

                # Reopen -> Escape
                legend_btn.click()
                page.wait_for_timeout(100)
                expect_visible(legend_pop, "Graph legend popover reopened")
                page.keyboard.press("Escape")
                page.wait_for_timeout(100)
                expect_hidden(legend_pop, "Graph legend popover after Escape")

                # Toggle
                legend_btn.click()
                page.wait_for_timeout(100)
                expect_visible(legend_pop, "Graph legend popover on toggle open")
                legend_btn.click()
                page.wait_for_timeout(100)
                expect_hidden(legend_pop, "Graph legend popover on toggle close")

        # 9. Sidebar Recent Item "..." Menu
        step = "layer:sidebar-recent-menu"
        page.goto(f"{base_url}/?lang=en", wait_until="networkidle", timeout=10000)
        page.wait_for_timeout(200)
        recent_item = (
            page.locator("aside button")
            .filter(
                has_text=re.compile(
                    r"core rights|Article 15|termination", re.IGNORECASE
                )
            )
            .first.locator("..")
        )
        if recent_item.count():
            recent_item.hover()
            page.wait_for_timeout(100)
            dots_btn = recent_item.locator(
                "button[aria-label='Question actions']"
            ).first
            if dots_btn.count():
                dots_btn.click()
                page.wait_for_timeout(100)
                rec_menu = recent_item.locator("div[role='menu']").first
                if expect_visible(rec_menu, "Sidebar recent item menu"):
                    rec_menu.click(position={"x": 5, "y": 5})
                    page.wait_for_timeout(100)
                    expect_visible(
                        rec_menu, "Sidebar recent item menu after click inside"
                    )

                    page.mouse.click(600, 300)
                    page.wait_for_timeout(100)
                    expect_hidden(
                        rec_menu, "Sidebar recent item menu after click outside"
                    )

                    recent_item.hover()
                    page.wait_for_timeout(100)
                    dots_btn.click()
                    page.wait_for_timeout(100)
                    expect_visible(rec_menu, "Sidebar recent item menu reopened")
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(100)
                    expect_hidden(rec_menu, "Sidebar recent item menu after Escape")

        # 10. Mobile Drawer (< 768px)
        step = "layer:mobile-drawer"
        page.set_viewport_size({"width": 500, "height": 800})
        page.wait_for_timeout(150)
        drawer_btn = page.locator("header button[aria-label='Show sidebar']").first
        if drawer_btn.count():
            drawer_aside = page.locator(".fixed.inset-0 aside").first
            drawer_btn.click()
            page.wait_for_timeout(150)
            if expect_visible(drawer_aside, "Mobile drawer"):
                drawer_aside.locator(".small-caps-label").first.click()
                page.wait_for_timeout(100)
                expect_visible(drawer_aside, "Mobile drawer after click inside")

                # Click outside on backdrop (x: 450, y: 100)
                page.mouse.click(450, 100)
                page.wait_for_timeout(150)
                expect_hidden(drawer_aside, "Mobile drawer after click outside")

                # Reopen -> Escape
                drawer_btn.click()
                page.wait_for_timeout(150)
                expect_visible(drawer_aside, "Mobile drawer reopened")
                page.keyboard.press("Escape")
                page.wait_for_timeout(150)
                expect_hidden(drawer_aside, "Mobile drawer after Escape")

        # 11. WorkbenchPane Slide-over Overlay (< 1280px)
        step = "layer:workbench-overlay"
        page.set_viewport_size({"width": 1024, "height": 768})
        page.goto(
            f"{base_url}/?lang=en&turn=turn-direct&pane=citation",
            wait_until="networkidle",
            timeout=10000,
        )
        page.wait_for_timeout(200)
        overlay_aside = page.locator(
            ".xl\\:hidden aside[aria-label='Legal inspection workbench']"
        ).first
        if expect_visible(overlay_aside, "Workbench overlay (<1280px)"):
            # Click inside tab
            overlay_aside.locator("span", has_text="Article").first.click()
            page.wait_for_timeout(100)
            expect_visible(overlay_aside, "Workbench overlay after click inside")

            # Click outside on backdrop at (x: 100, y: 100)
            page.mouse.click(100, 100)
            page.wait_for_timeout(150)
            expect_hidden(overlay_aside, "Workbench overlay after click outside")

            # Reopen via TopBar toggle
            pane_toggle = page.locator(
                "header button[aria-label='Toggle workbench panel']"
            ).first
            if pane_toggle.count():
                pane_toggle.click()
                page.wait_for_timeout(150)
                expect_visible(overlay_aside, "Workbench overlay reopened")
                page.keyboard.press("Escape")
                page.wait_for_timeout(150)
                expect_hidden(overlay_aside, "Workbench overlay after Escape")

    except (PlaywrightError, AssertionError, RuntimeError) as exc:
        err = f"[{step}] Unexpected exception: {exc}"
        print(f"FAILED: {err}", file=sys.stderr)
        errors.append(err)
    finally:
        # Reset back to desktop standard
        page.set_viewport_size({"width": 1366, "height": 768})


def run_smoke(
    base_url: str = "http://127.0.0.1:5173",
    check_keys: bool = True,
    check_layers: bool = True,
) -> int:
    """Execute Playwright smoke checks across routes and interactions."""
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    backend_proc = _start_backend_server(8000)
    server_proc = _start_dev_server(5173)
    errors: list[str] = []
    raw_key_hits: list[str] = []
    current_step = "init"
    pending_expected_501 = 0

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            context = browser.new_context(viewport={"width": 1366, "height": 768})
            page = context.new_page()

            def on_page_error(exc) -> None:
                msg = f"[PAGEERROR @ {current_step}] {exc}"
                print(msg, file=sys.stderr)
                errors.append(msg)

            def on_response(resp) -> None:
                nonlocal pending_expected_501
                path = urlparse(resp.url).path
                if resp.status == 501 and path in EXPECTED_501_PATHS:
                    pending_expected_501 += 1
                elif resp.status >= 400 and path.startswith("/api/"):
                    entry = f"[HTTP_{resp.status} @ {current_step}] {path}"
                    print(entry, file=sys.stderr)
                    errors.append(entry)

            def on_console(msg) -> None:
                nonlocal pending_expected_501
                if msg.type == "error":
                    if pending_expected_501 > 0 and "status of 501" in msg.text:
                        pending_expected_501 -= 1
                        return
                    entry = f"[CONSOLE.ERROR @ {current_step}] {msg.text}"
                    print(entry, file=sys.stderr)
                    errors.append(entry)

            page.on("pageerror", on_page_error)
            page.on("response", on_response)
            page.on("console", on_console)

            # 1. Visit every route via query params and sidebar in EN and FR
            locales = ["en", "fr"]
            routes = [
                ("home", ""),
                ("library", "&page=bibliotheque"),
                ("graph", "&page=graphe"),
                ("collect", "&page=collecte"),
                ("review", "&page=revue"),
                ("evaluation", "&page=evaluation"),
                ("thread-direct", "&turn=turn-direct"),
                ("thread-practical", "&turn=turn-practical"),
                ("thread-refusal", "&turn=turn-refusal"),
                ("thread-clarify", "&turn=turn-clarify"),
            ]

            for lang in locales:
                for route_name, query_suffix in routes:
                    current_step = f"{lang}:{route_name}"
                    url = f"{base_url}/?lang={lang}&palette=neutral&theme=light{query_suffix}"
                    try:
                        page.goto(url, wait_until="networkidle", timeout=10000)
                        page.wait_for_timeout(200)
                    except PlaywrightError as exc:
                        err = f"[NAVIGATION_ERROR @ {current_step}] {exc}"
                        print(err, file=sys.stderr)
                        errors.append(err)
                        continue

                    if check_keys:
                        try:
                            found_keys = find_raw_keys_on_page(page)
                            for k in found_keys:
                                hit = f"[RAW_KEY @ {current_step}] {k}"
                                print(hit, file=sys.stderr)
                                raw_key_hits.append(hit)
                        except PlaywrightError as exc:
                            errors.append(f"[KEY_SCAN_ERROR @ {current_step}] {exc}")

            # 2. Interactive sidebar clicks from Home (EN)
            current_step = "interactive:sidebar-navigation"
            page.goto(f"{base_url}/?lang=en", wait_until="networkidle", timeout=10000)
            page.wait_for_timeout(200)

            # Click Library in sidebar if present
            lib_btn = page.locator("aside button", has_text="Library").first
            if lib_btn.count() > 0:
                lib_btn.click()
                page.wait_for_timeout(200)
                # Open an article in Library reader
                current_step = "interactive:library-open-article"
                first_text_row = page.locator("main .cursor-pointer").first
                if first_text_row.count() > 0:
                    first_text_row.click()
                    page.wait_for_timeout(200)

            # Click Text graph in sidebar
            current_step = "interactive:sidebar-graph"
            graph_btn = page.locator("aside button", has_text="Text graph").first
            if graph_btn.count() > 0:
                graph_btn.click()
                page.wait_for_timeout(200)

            # Expand Workshop and click Collect, Review, Evaluation
            current_step = "interactive:sidebar-workshop"
            workshop_btn = page.locator("aside button[aria-expanded]").first
            if workshop_btn.count() > 0:
                if workshop_btn.get_attribute("aria-expanded") == "false":
                    workshop_btn.click()
                    page.wait_for_timeout(150)
                for item_label in ("Collect", "Review", "Evaluation"):
                    current_step = f"interactive:sidebar-{item_label.lower()}"
                    btn = page.locator("aside button", has_text=item_label).first
                    if btn.count() > 0:
                        btn.click()
                        page.wait_for_timeout(200)

            # 2b. Open the right WorkbenchPane and click through all 5 tabs
            current_step = "interactive:workbench-tabs"
            page.goto(
                f"{base_url}/?lang=en&turn=turn-direct&pane=citation",
                wait_until="networkidle",
                timeout=10000,
            )
            page.wait_for_timeout(200)
            for tab_id in ("citation", "timemachine", "comparatif", "preuve", "source"):
                current_step = f"interactive:workbench-tab-{tab_id}"
                page.goto(
                    f"{base_url}/?lang=en&turn=turn-direct&pane={tab_id}",
                    wait_until="networkidle",
                    timeout=10000,
                )
                page.wait_for_timeout(150)

            # 3. Submit each of the 4 example questions with Enter in the composer
            example_prompts = [
                "What are the employee's core rights under Law 90-11?",
                "How did Article 15 read on 12 March 1993?",
                "Calculate termination notice for 7 years of seniority",
                "Does Circular 004 override Article 15 of Law 90-11?",
            ]
            for idx, prompt in enumerate(example_prompts, start=1):
                current_step = f"interactive:submit-example-{idx}"
                page.goto(
                    f"{base_url}/?lang=en", wait_until="networkidle", timeout=10000
                )
                page.wait_for_timeout(150)
                textarea = page.locator("textarea").first
                if textarea.count() > 0:
                    textarea.fill(prompt)
                    textarea.press("Enter")
                    page.wait_for_timeout(700)
                else:
                    errors.append(
                        f"[MISSING_TEXTAREA @ {current_step}] No textarea found"
                    )

            # 4. Also test all 4 palette/theme combinations on Home and Thread
            for pal in ("neutral", "caramel"):
                for thm in ("light", "dark"):
                    current_step = f"theme:{pal}-{thm}"
                    page.goto(
                        f"{base_url}/?lang=en&palette={pal}&theme={thm}&turn=turn-direct",
                        wait_until="networkidle",
                        timeout=10000,
                    )
                    page.wait_for_timeout(150)

            # 5. Dismissable layer contracts (Step 3: click inside stays open, click outside closes, Esc closes, toggle)
            if check_layers:
                current_step = "dismissable-layers"
                check_dismissable_layers(page, base_url, errors)

            browser.close()
    finally:
        if server_proc is not None:
            server_proc.terminate()
        if backend_proc is not None:
            backend_proc.terminate()

    if errors or raw_key_hits:
        print(
            f"\nSmoke FAILED: {len(errors)} error(s), {len(raw_key_hits)} raw key hit(s).",
            file=sys.stderr,
        )
        return 1

    print("Smoke PASSED: 0 page errors, 0 console errors, 0 raw translation keys.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Jurideazor Playwright smoke checks."
    )
    parser.add_argument(
        "--no-check-keys", action="store_true", help="Skip raw key check"
    )
    parser.add_argument(
        "--no-check-layers", action="store_true", help="Skip dismissable layer checks"
    )
    args = parser.parse_args()
    return run_smoke(
        check_keys=not args.no_check_keys,
        check_layers=not args.no_check_layers,
    )


if __name__ == "__main__":
    sys.exit(main())
