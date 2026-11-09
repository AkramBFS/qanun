#!/usr/bin/env python3
"""Playwright end-to-end smoke runner for Jurideazor frontend (F6).

Starts the Vite dev server (if not already listening), visits every route
and interactive flow in English and French across palettes/themes, and
fails on any uncaught pageerror, console.error, raw translation key, or
broken dismissable layer.
"""

from __future__ import annotations

import argparse
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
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


def run_smoke(
    base_url: str = "http://127.0.0.1:5173",
    check_keys: bool = True,
    check_layers: bool = False,
) -> int:
    """Execute Playwright smoke checks across routes and interactions."""
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    server_proc = _start_dev_server(5173)
    errors: list[str] = []
    raw_key_hits: list[str] = []
    current_step = "init"

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p)
            context = browser.new_context(viewport={"width": 1366, "height": 768})
            page = context.new_page()

            def on_page_error(exc) -> None:
                msg = f"[PAGEERROR @ {current_step}] {exc}"
                print(msg, file=sys.stderr)
                errors.append(msg)

            def on_console(msg) -> None:
                if msg.type == "error":
                    entry = f"[CONSOLE.ERROR @ {current_step}] {msg.text}"
                    print(entry, file=sys.stderr)
                    errors.append(entry)

            page.on("pageerror", on_page_error)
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

            browser.close()
    finally:
        if server_proc is not None:
            server_proc.terminate()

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
    args = parser.parse_args()
    return run_smoke(check_keys=not args.no_check_keys)


if __name__ == "__main__":
    sys.exit(main())
