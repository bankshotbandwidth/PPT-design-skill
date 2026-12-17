"""One-command, isolated install and smoke test or real 1017 run."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / "workspace" / "venv-v4"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIREMENTS = ROOT / "tests/requirements-v4.txt"


def run(*args):
    subprocess.run([str(PYTHON), "-X", "utf8", *args], cwd=ROOT, check=True)


def main():
    if sys.version_info < (3, 11):
        raise SystemExit("Use Python 3.11-3.14 for the V4 test environment.")
    if not PYTHON.is_file():
        print("Creating workspace/venv-v4 ...", flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    stamp = ENV / ".installed"
    fingerprint = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    if not stamp.exists() or stamp.read_text().strip() != fingerprint:
        run("-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check", "-r", str(REQUIREMENTS))
        run("-m", "pip", "check")
        stamp.write_text(fingerprint)
    run(__file__, "--check-browser")
    if sys.argv[1:] == ["--smoke"]:
        run("tests/test_run_1017.py", "-v")
    else:
        run("tests/eval/run_1017.py", *sys.argv[1:])


def check_browser():
    sys.path.insert(0, str(ROOT))
    from scripts.shared.browser_engine import find_local_browser
    from playwright.sync_api import sync_playwright

    if find_local_browser():
        return
    with sync_playwright() as pw:
        if Path(pw.chromium.executable_path).is_file():
            return
    run("-m", "playwright", "install", "chromium")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--check-browser"]:
            check_browser()
        else:
            main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from None
