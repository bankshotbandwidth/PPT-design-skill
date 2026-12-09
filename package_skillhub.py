#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build a clean, SkillHub-ready zip package for byd-ppt-maker.

Excludes non-runtime directories and dev-only scripts:
  - Directories: .git, dist, docs, examples, tests, workspace, __pycache__, .pytest_cache
  - Dev scripts: package_skillhub.py, scripts/run_uat_20_full_decks.py,
                 scripts/merge_*_pack.py, scripts/build_assets_catalog.py,
                 scripts/build_themes_showcase_picker.py
  - Artifacts: *.pyc, *.pyo, *.pptx, *.zip, .DS_Store, Thumbs.db, .gitignore

Output: dist/byd-ppt-maker.zip (tracked in Git so internal environments can clone and upload directly).
"""
from __future__ import annotations

import fnmatch
import re
import sys
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent
DIST_ZIP = SKILL_DIR / "dist" / "byd-ppt-maker.zip"

EXCLUDED_DIRS = {
    ".git",
    "dist",
    "docs",
    "examples",
    "tests",
    "workspace",
    "__pycache__",
    ".pytest_cache",
    ".check_tmp",
    ".snapshots",
}

EXCLUDED_FILE_PATTERNS = [
    ".gitignore",
    ".DS_Store",
    "Thumbs.db",
    "package_skillhub.py",
    "*.pyc",
    "*.pyo",
    "*.pptx",
    "*.zip",
]

EXCLUDED_SCRIPT_PATTERNS = [
    "scripts/run_uat_20_full_decks.py",
    "scripts/merge_*_pack.py",
    "scripts/build_assets_catalog.py",
    "scripts/build_themes_showcase_picker.py",
]

SECURITY_PATTERNS = [
    (r"open\(src_path\)", "open(src_path)"),
    (r"b64encode", "base64.b64encode"),
    (r"\bimport\s+base64\b", "import base64"),
    (r"0x5412", "XOR 0x5412"),
    (r"setuid", "setuid"),
]


def should_include(rel_posix: str, path: Path) -> bool:
    parts = rel_posix.split("/")
    if any(p in EXCLUDED_DIRS for p in parts[:-1]):
        return False
    name = parts[-1]
    if any(fnmatch.fnmatch(name, pat) for pat in EXCLUDED_FILE_PATTERNS):
        return False
    if any(fnmatch.fnmatch(rel_posix, pat) for pat in EXCLUDED_SCRIPT_PATTERNS):
        return False
    return path.is_file()


def main() -> int:
    DIST_ZIP.parent.mkdir(parents=True, exist_ok=True)
    included: list[tuple[str, Path]] = []
    scan_issues: list[str] = []

    for fp in sorted(SKILL_DIR.rglob("*")):
        rel_posix = fp.relative_to(SKILL_DIR).as_posix()
        if not should_include(rel_posix, fp):
            continue
        included.append((rel_posix, fp))
        if fp.suffix == ".py":
            text = fp.read_text(encoding="utf-8", errors="ignore")
            for pat, label in SECURITY_PATTERNS:
                if re.search(pat, text):
                    scan_issues.append(f"{rel_posix}: matched {label}")

    skill_md = SKILL_DIR / "SKILL.md"
    if not skill_md.is_file() or "license:" not in skill_md.read_text(encoding="utf-8"):
        scan_issues.append("SKILL.md: missing 'license:' field in frontmatter")

    if scan_issues:
        print("ERROR: Pre-pack security check failed:", file=sys.stderr)
        for item in scan_issues:
            print(f"  - {item}", file=sys.stderr)
        return 2

    with zipfile.ZipFile(DIST_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel_posix, fp in included:
            arcname = f"byd-ppt-maker/{rel_posix}"
            zf.write(fp, arcname)

    size_mb = DIST_ZIP.stat().st_size / (1024 * 1024)
    print(f"OK: Packaged {len(included)} files -> {DIST_ZIP} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
