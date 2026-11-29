#!/usr/bin/env python3
"""Unified CLI task runner for Jurideazor across all operating systems."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def get_venv_python() -> Path:
    """Locate the virtual environment Python interpreter."""
    if sys.platform == "win32":
        venv_py = REPO_ROOT / ".venv" / "Scripts" / "python.exe"
    else:
        venv_py = REPO_ROOT / ".venv" / "bin" / "python"

    if venv_py.is_file():
        return venv_py
    return Path(sys.executable)


def get_npm_cmd() -> str:
    """Return npm command suitable for the current operating system."""
    if sys.platform == "win32":
        return shutil.which("npm.cmd") or "npm"
    return shutil.which("npm") or "npm"


def run_command(
    cmd: list[str],
    cwd: Path | None = None,
    extra_env: dict[str, str] | None = None,
) -> int:
    """Run a subprocess command and stream output."""
    env = os.environ.copy()
    # Ensure backend and repo root are in PYTHONPATH
    backend_path = str(REPO_ROOT / "backend")
    repo_path = str(REPO_ROOT)
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{backend_path}{os.pathsep}{repo_path}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else f"{backend_path}{os.pathsep}{repo_path}"
    )
    if extra_env:
        env.update(extra_env)

    try:
        proc = subprocess.run(cmd, check=False, cwd=cwd or REPO_ROOT, env=env)
        return proc.returncode
    except (OSError, subprocess.SubprocessError) as e:
        print(f"Error executing {' '.join(cmd)}: {e}", file=sys.stderr)
        return 1


def cmd_setup(args: list[str]) -> int:
    """Bootstrap local environment: create .venv, install dependencies and git hooks."""
    print("=== [Jurideazor] Setting up environment ===")
    venv_dir = REPO_ROOT / ".venv"
    if not venv_dir.is_dir():
        print(f"Creating virtual environment at {venv_dir}...")
        rc = run_command([sys.executable, "-m", "venv", str(venv_dir)])
        if rc != 0:
            return rc

    py = str(get_venv_python())

    print("\nInstalling backend requirements-dev...")
    req_file = REPO_ROOT / "backend" / "requirements-dev.txt"
    rc = run_command([py, "-m", "pip", "install", "-r", str(req_file)])
    if rc != 0:
        return rc

    frontend_dir = REPO_ROOT / "frontend"
    if (frontend_dir / "package.json").is_file():
        print("\nInstalling frontend npm dependencies...")
        npm = get_npm_cmd()
        rc = run_command([npm, "install"], cwd=frontend_dir)
        if rc != 0:
            return rc

    print("\nInstalling pre-commit hooks for pre-commit and pre-push...")
    rc = run_command(
        [
            py,
            "-m",
            "pre_commit",
            "install",
            "--hook-type",
            "pre-commit",
            "--hook-type",
            "pre-push",
        ]
    )
    if rc != 0:
        return rc

    print("\nSetup completed successfully.")
    return 0


def cmd_dev_backend(args: list[str]) -> int:
    """Run FastAPI development server with uvicorn."""
    py = str(get_venv_python())
    print("Starting FastAPI development server on http://localhost:8000 ...")
    return run_command(
        [py, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"]
    )


def cmd_dev_frontend(args: list[str]) -> int:
    """Run Vite development server."""
    npm = get_npm_cmd()
    frontend_dir = REPO_ROOT / "frontend"
    print("Starting Vite development server on http://localhost:5173 ...")
    return run_command([npm, "run", "dev"], cwd=frontend_dir)


def cmd_test(args: list[str]) -> int:
    """Run pytest suite across backend and tools offline, then run smoke checks."""
    py = str(get_venv_python())
    test_paths = [
        str(REPO_ROOT / "backend" / "tests"),
        str(REPO_ROOT / "tools" / "tests"),
    ]
    # Filter only existing directories
    existing_paths = [p for p in test_paths if Path(p).is_dir()]
    cmd = [py, "-m", "pytest", "-c", str(REPO_ROOT / "backend" / "pyproject.toml")]
    cmd.extend(existing_paths)
    cmd.extend(args)
    rc = run_command(cmd, extra_env={"LLM_MODE": "fake"})
    if rc != 0:
        return rc
    if not args:
        return cmd_smoke([])
    return 0


def cmd_smoke(args: list[str]) -> int:
    """Run Playwright end-to-end smoke checks across all routes."""
    py = str(get_venv_python())
    return run_command([py, str(REPO_ROOT / "tools" / "smoke.py"), *args])


def cmd_lint(args: list[str]) -> int:
    """Run code formatting checks, ruff linter, tag contract check, and frontend linter."""
    py = str(get_venv_python())
    print("Checking backend & tools with ruff...")
    rc = run_command([py, "-m", "ruff", "check", "backend", "tools"])
    if rc != 0:
        return rc

    print("Checking formatting with ruff format...")
    rc = run_command([py, "-m", "ruff", "format", "--check", "backend", "tools"])
    if rc != 0:
        return rc

    print("Verifying tag contracts with check_tags.py...")
    rc = run_command([py, str(REPO_ROOT / "tools" / "check_tags.py")])
    if rc != 0:
        return rc

    frontend_pkg = REPO_ROOT / "frontend" / "package.json"
    if frontend_pkg.is_file():
        print("Linting frontend...")
        npm = get_npm_cmd()
        rc = run_command([npm, "run", "lint"], cwd=REPO_ROOT / "frontend")
        if rc != 0:
            return rc

    print("\nAll lint checks passed.")
    return 0


def cmd_format(args: list[str]) -> int:
    """Automatically fix lint issues and format Python files."""
    py = str(get_venv_python())
    print("Applying ruff fixes...")
    run_command([py, "-m", "ruff", "check", "--fix", "backend", "tools"])
    print("Formatting code with ruff format...")
    return run_command([py, "-m", "ruff", "format", "backend", "tools"])


def cmd_index(args: list[str]) -> int:
    """Regenerate or verify docs/FEATURE_INDEX.md."""
    py = str(get_venv_python())
    cmd = [py, str(REPO_ROOT / "tools" / "build_feature_index.py")]
    cmd.extend(args)
    return run_command(cmd)


def cmd_where(args: list[str]) -> int:
    """Find code locations for a feature ID or prefix."""
    py = str(get_venv_python())
    # Handle F=<ID> syntax from Make
    cleaned_args: list[str] = []
    for a in args:
        if a.startswith("F="):
            cleaned_args.append(a[2:])
        else:
            cleaned_args.append(a)
    cmd = [py, str(REPO_ROOT / "tools" / "where.py")]
    cmd.extend(cleaned_args)
    return run_command(cmd)


def cmd_demo(args: list[str]) -> int:
    """Run console demo for a given feature ID."""
    if not args:
        print(
            "Error: Feature ID required (e.g., python tools/run.py demo X3)",
            file=sys.stderr,
        )
        return 1

    raw_feat = args[0]
    raw_feat = raw_feat.removeprefix("F=")

    module_name = raw_feat.replace(".", "_").lower()
    demo_file = REPO_ROOT / "backend" / "app" / "demos" / f"{module_name}.py"

    if not demo_file.is_file():
        print(f"No demo registered yet for feature '{raw_feat}'.")
        return 0

    py = str(get_venv_python())
    return run_command([py, "-m", f"app.demos.{module_name}", *args[1:]])


def cmd_drill(args: list[str]) -> int:
    """Select a random implemented feature to practice oral defence explanation."""
    py = str(get_venv_python())
    cmd = [py, str(REPO_ROOT / "tools" / "drill.py")]
    cmd.extend(args)
    return run_command(cmd)


def cmd_eval(args: list[str]) -> int:
    """Run evaluation benchmark, list saved runs, or compare runs (F7.2)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f7_eval.runner", *args])


def cmd_db_init(args: list[str]) -> int:
    """Initialize database schema with migrations (X2)."""
    py = str(get_venv_python())
    cmd = [py, "-m", "app.common.migrate"]
    cmd.extend(args)
    return run_command(cmd)


def cmd_db_load(args: list[str]) -> int:
    """Load structured legal document into database (F2.1)."""
    loader_file = REPO_ROOT / "backend" / "app" / "f2_structure" / "loader.py"
    if not loader_file.is_file():
        print("Feature F2.1 (Document loader) is not available yet.")
        return 0
    py = str(get_venv_python())
    cmd = [py, "-m", "app.f2_structure.loader"]
    cmd.extend(args)
    return run_command(cmd)


def cmd_audit_gray(args: list[str]) -> int:
    """Run grayscale colour-independence audit script."""
    py = str(get_venv_python())
    return run_command([py, str(REPO_ROOT / "tools" / "audit_gray.py"), *args])


def cmd_llm_ping(args: list[str]) -> int:
    """Ping configured real LLM backend via gateway CLI (X1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.common.llm_gateway", "ping", *args])


def cmd_llm_stats(args: list[str]) -> int:
    """Print LLM gateway call statistics from SQLite (X1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.common.llm_gateway", "stats", *args])


def cmd_llm_ask(args: list[str]) -> int:
    """Ask one question via the LLM gateway CLI (X1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.common.llm_gateway", "ask", *args])


def cmd_search(args: list[str]) -> int:
    """Run unified retrieval search CLI across BM25, dense and hybrid (F4.1-F4.3)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f4_retrieval.search_cli", *args])


def cmd_export_articles(args: list[str]) -> int:
    """Export article texts as JSONL for external dense embedding (F4.2)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f4_retrieval.dense", "export", *args])


def cmd_embed(args: list[str]) -> int:
    """Compute and store dense embeddings locally using BGE-M3 (F4.2)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f4_retrieval.dense", "embed", *args])


def cmd_dump_embeddings(args: list[str]) -> int:
    """Export stored dense embeddings from SQLite to fp16 .npz archive (F4.2)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f4_retrieval.dense", "dump", *args])


def cmd_import_embeddings(args: list[str]) -> int:
    """Import fp16 .npz dense embeddings into SQLite (F4.2)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f4_retrieval.dense", "import", *args])


def cmd_embed_stats(args: list[str]) -> int:
    """Print version and stored dense embedding statistics (F4.2)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f4_retrieval.dense", "stats", *args])


def cmd_retrieval_compare(args: list[str]) -> int:
    """Compare BM25, dense and hybrid retrieval on annotated questions (F4.6)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f4_retrieval.compare", *args])


def cmd_ask(args: list[str]) -> int:
    """Run the F5.5 question-answering pipeline CLI."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f5_reasoning.pipeline", *args])


def cmd_llm_baseline(args: list[str]) -> int:
    """Run the LLM-alone baseline questions and write the results table (X1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.common.llm_gateway", "baseline", *args])


def cmd_llm_cache_export(args: list[str]) -> int:
    """Export llm_cache rows to deterministic JSON lines (X1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.common.llm_gateway", "cache-export", *args])


def cmd_llm_cache_import(args: list[str]) -> int:
    """Import shared llm_cache JSON lines without overwriting existing keys (X1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.common.llm_gateway", "cache-import", *args])


def cmd_collect(args: list[str]) -> int:
    """Run JORADP collector CLI (F1.2)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f1_collect.joradp", "collect", *args])


def cmd_register_local(args: list[str]) -> int:
    """Register local PDFs in source_document (F1.1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f1_collect.joradp", "register-local", *args])


def cmd_ocr_eval(args: list[str]) -> int:
    """Run OCR evaluation harness over hand-typed reference pages (F1.3)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f1_collect.ocr_eval", *args])


def cmd_ocr_pdf(args: list[str]) -> int:
    """Extract OCR text from PDF pages (F1.3)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f1_collect.ocr", *args])


def cmd_jo_index(args: list[str]) -> int:
    """Query JORADP archive catalog and reference cross-index (F1.1)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f1_collect.jo_index", *args])


def cmd_split_issue(args: list[str]) -> int:
    """Segment gazette issue pages into discrete legal texts (F1.4)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f1_collect.issue_splitter", *args])


def cmd_validate_law(args: list[str]) -> int:
    """Validate article sequence and structure of extracted legal texts (F2.6)."""
    py = str(get_venv_python())
    return run_command([py, "-m", "app.f2_structure.validation", *args])


def cmd_corpus_stats(args: list[str]) -> int:
    """Generate deterministic corpus statistics report (F1.5)."""
    py = str(get_venv_python())
    return run_command([py, str(REPO_ROOT / "tools" / "corpus_stats.py"), *args])


def cmd_bm25_audit(args: list[str]) -> int:
    """Run BM25 baseline, stop-word ablation, and prefix-stemming audits (F4.1)."""
    py = str(get_venv_python())
    return run_command([py, str(REPO_ROOT / "tools" / "bm25_audit.py"), *args])


def cmd_hybrid_depth_check(args: list[str]) -> int:
    """Measure hybrid RRF ranks across candidate depths (F4.3)."""
    py = str(get_venv_python())
    return run_command([py, str(REPO_ROOT / "tools" / "hybrid_depth_check.py"), *args])


# @feature F7.1  cmd_testset_build - runs testset-build CLI tool
# @tests   backend/tests/f7_eval/test_questions.py
# @demo    python tools/run.py testset-build --csv data/questions/test_set_v1.csv --out data/questions
def cmd_testset_build(args: list[str]) -> int:
    """Build dev and heldout test set JSONs and report from CSV (F7.1).

    Inputs: CLI args forwarded to tools/testset_build.py.
    Outputs: subprocess exit code.
    Example: cmd_testset_build(["--csv", "data/questions/test_set_v1.csv"])
    """
    py = str(get_venv_python())
    return run_command([py, str(REPO_ROOT / "tools" / "testset_build.py"), *args])


COMMANDS = {
    "setup": cmd_setup,
    "dev-backend": cmd_dev_backend,
    "dev-frontend": cmd_dev_frontend,
    "test": cmd_test,
    "lint": cmd_lint,
    "format": cmd_format,
    "index": cmd_index,
    "where": cmd_where,
    "demo": cmd_demo,
    "drill": cmd_drill,
    "eval": cmd_eval,
    "db-init": cmd_db_init,
    "db-load": cmd_db_load,
    "audit-gray": cmd_audit_gray,
    "llm-ping": cmd_llm_ping,
    "llm-stats": cmd_llm_stats,
    "llm-ask": cmd_llm_ask,
    "search": cmd_search,
    "export-articles": cmd_export_articles,
    "embed": cmd_embed,
    "dump-embeddings": cmd_dump_embeddings,
    "import-embeddings": cmd_import_embeddings,
    "embed-stats": cmd_embed_stats,
    "retrieval-compare": cmd_retrieval_compare,
    "ask": cmd_ask,
    "llm-baseline": cmd_llm_baseline,
    "llm-cache-export": cmd_llm_cache_export,
    "llm-cache-import": cmd_llm_cache_import,
    "collect": cmd_collect,
    "register-local": cmd_register_local,
    "ocr-eval": cmd_ocr_eval,
    "ocr-pdf": cmd_ocr_pdf,
    "jo-index": cmd_jo_index,
    "split-issue": cmd_split_issue,
    "validate-law": cmd_validate_law,
    "corpus-stats": cmd_corpus_stats,
    "bm25-audit": cmd_bm25_audit,
    "hybrid-depth-check": cmd_hybrid_depth_check,
    "testset-build": cmd_testset_build,
    "smoke": cmd_smoke,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Jurideazor project task runner.")
    parser.add_argument("command", choices=list(COMMANDS.keys()), help="Task to run")
    parser.add_argument(
        "args", nargs=argparse.REMAINDER, help="Additional task arguments"
    )

    parsed = parser.parse_args()
    handler = COMMANDS[parsed.command]
    return handler(parsed.args)


if __name__ == "__main__":
    sys.exit(main())
