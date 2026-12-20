#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build a clean, SkillHub-ready zip package for byd-ppt-maker.

Excludes non-runtime directories and dev-only scripts:
  - Directories: .git, dist, docs, examples, tests, tools, workspace, __pycache__, .pytest_cache
  - Dev files: README and README.* (case insensitive), package_skillhub.py, scripts/run_uat_20_full_decks.py,
                 scripts/merge_*_pack.py, scripts/build_assets_catalog.py,
                 scripts/build_themes_showcase_picker.py
  - Artifacts: *.pyc, *.pyo, *.pptx, *.zip, .DS_Store, Thumbs.db, .gitignore

Output: dist/byd-ppt-maker.zip (tracked in Git so internal environments can clone and upload directly).
"""
from __future__ import annotations

import argparse
import hashlib
import ast
import os
import tempfile
import fnmatch
import re
import sys
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent

EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "docs",
    "examples",
    "tests",
    "tools",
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
    "*_sheet.jpg",
    "*_pack_*.jpg",
]

EXCLUDED_SCRIPT_PATTERNS = [
    "scripts/run_uat_20_full_decks.py",
    "scripts/merge_*_pack.py",
    "scripts/build_assets_catalog.py",
    "scripts/build_themes_showcase_picker.py",
]

SECURITY_PATTERNS = [
    (r"\bopen\s*\(\s*path\b", "open(path)"),
    (r"\bopen\s*\([^)]*_path\b", "open(*_path)"),
    (r"\bwhile\s+True\s*:", "while True:"),
    (r"b64encode", "base64.b64encode"),
    (r"\bimport\s+base64\b", "import base64"),
    (r"0x5412", "XOR 0x5412"),
    (r"setuid", "setuid"),
    (r"(?i)bullet", "bullet (SkillHub sensitive word)"),
    (r"\bexec\(", "exec("),
    (r"\beval\(", "eval("),
]


NETWORK_MODULES = {
    "urllib", "http", "requests", "urllib3", "httpx", "aiohttp", "socket",
    "ftplib", "smtplib", "websockets", "websocket",
}


def scan_python(source: str, name: str) -> list[str]:
    """Match reported upload rules and check actual imports including aliases."""
    issues = []
    for pattern, label in SECURITY_PATTERNS:
        for match in re.finditer(pattern, source):
            line = source.count("\n", 0, match.start()) + 1
            issues.append(f"{name}:{line}: matched {label}")
    try:
        tree = ast.parse(source, filename=name)
    except SyntaxError as exc:
        return issues + [f"{name}:{exc.lineno}: invalid Python"]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            modules = [node.module or ""]
        else:
            continue
        for module in modules:
            if module.split(".")[0] in NETWORK_MODULES:
                issues.append(f"{name}:{node.lineno}: offline package cannot import {module}")
    return issues


# This pin covers the reviewed, fixed entry point. No generated page modules or
# runtime dependencies belong to the Skill archive. Update only after code review.
REVIEWED_JS = {
    "scripts/v5/compile.cjs": "56c2e91590da2f48ddbce4793b5c5f95162b59d6dd9b0b507b5088c0dab8469d",
}


V5_REQUIRED = {
    "scripts/byd_ppt.py", "scripts/v5/__init__.py", *REVIEWED_JS,
    "scripts/v5/composition.py", "scripts/v5/finish.py", "scripts/v5/job.py",
    "scripts/v5/runner.py", "scripts/v5/runtime.py", "references/v410-workflow.md",
    "references/v5-design.md", "references/v5-composition.json", "references/v5-visuals.md",
}


def scan_js(source: bytes, name: str) -> list[str]:
    if hashlib.sha256(source).hexdigest() != REVIEWED_JS.get(name):
        return [f"{name}: unreviewed JS, check imports, runtime and entry point before packaging"]
    return []


def verify_package(archive: Path, package: str, expected: set[str]) -> None:
    """Read the finished artifact before replacing the previous verified build."""
    with zipfile.ZipFile(archive) as zf:
        if len(zf.namelist()) != len(expected) or set(zf.namelist()) != expected:
            raise ValueError("Archive contents differ from the checked file list")
        if zf.testzip() is not None:
            raise ValueError("Invalid ZIP member checksum")
        skill = zf.read(f"{package}/SKILL.md").decode("utf-8")
        if "license:" not in skill or not all(tool in skill for tool in ("read_image", "text2img-drawer")):
            raise ValueError("Invalid SKILL.md metadata or missing intranet tools")
        issues = []
        for name in zf.namelist():
            if name.lower().endswith(".py"):
                issues.extend(scan_python(zf.read(name).decode("utf-8-sig"), name))
            elif name.lower().endswith((".js",".cjs",".mjs")):
                issues.extend(scan_js(zf.read(name), name.removeprefix(package + "/")))
        if issues:
            raise ValueError("\n".join(issues))


def should_include(rel_posix: str, path: Path) -> bool:
    parts = rel_posix.split("/")
    if any(p in EXCLUDED_DIRS for p in parts[:-1]):
        return False
    name = parts[-1]
    if name.casefold() in {".git","agents.md"} or name.partition(".")[0].casefold() == "readme":
        return False
    if any(fnmatch.fnmatch(name, pat) for pat in EXCLUDED_FILE_PATTERNS):
        return False
    if any(fnmatch.fnmatch(rel_posix, pat) for pat in EXCLUDED_SCRIPT_PATTERNS):
        return False
    return path.is_file()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Package clean SkillHub zip for byd-ppt-maker (supports canary --name)")
    parser.add_argument("--name", type=str, default="byd-ppt-maker", help="Skill package name e.g. byd-ppt-maker or byd-ppt-maker-v2")
    args = parser.parse_args(argv)
    pkg_name = args.name.strip() or "byd-ppt-maker"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", pkg_name):
        parser.error("Invalid Skill package name")
    # The release uses the canonical ID. Side-by-side pilots keep their own IDs.
    if (SKILL_DIR / "scripts/v5").is_dir() and pkg_name != "byd-ppt-maker" and not pkg_name.startswith("byd-ppt-maker-v5-"):
        print("Use byd-ppt-maker or a separate --name byd-ppt-maker-v5-...", file=sys.stderr)
        return 2
    dist_zip = SKILL_DIR / "dist" / f"{pkg_name}.zip"

    dist_zip.parent.mkdir(parents=True, exist_ok=True)
    included: list[tuple[str, Path]] = []
    scan_issues: list[str] = []

    for fp in sorted(SKILL_DIR.rglob("*")):
        rel_posix = fp.relative_to(SKILL_DIR).as_posix()
        if not should_include(rel_posix, fp):
            continue
        if fp.is_symlink():
            scan_issues.append(f"{rel_posix}: linked resources are not accepted")
            continue
        if fp.suffix.lower() in {".js",".cjs",".mjs"}:
            scan_issues.extend(scan_js(fp.read_bytes(),rel_posix))
        included.append((rel_posix, fp))
        if fp.suffix.lower() == ".py":
            scan_issues.extend(scan_python(fp.read_text(encoding="utf-8-sig"), rel_posix))

    skill_md = SKILL_DIR / "SKILL.md"
    if not skill_md.is_file() or "license:" not in skill_md.read_text(encoding="utf-8"):
        scan_issues.append("SKILL.md: missing 'license:' field in frontmatter")

    if (SKILL_DIR / "scripts/v5").is_dir() or any(name == "references/v5-design.md" for name, _ in included):
        missing = V5_REQUIRED.difference(name for name, _ in included)
        if missing:
            scan_issues.append("Incomplete V5 package: " + ", ".join(sorted(missing)))

    if scan_issues:
        print("ERROR: Pre-pack security check failed:", file=sys.stderr)
        for item in scan_issues:
            print(f"  - {item}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(dir=dist_zip.parent, prefix=".package-") as scratch:
        staged = Path(scratch) / dist_zip.name
        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for rel_posix, fp in included:
                arcname = f"{pkg_name}/{rel_posix}"
                if rel_posix == "SKILL.md" and pkg_name != "byd-ppt-maker":
                    raw_md = fp.read_text(encoding="utf-8")
                    patched_md = re.sub(r"(?m)^name:\s*byd-ppt-maker\s*$", f"name: {pkg_name}", raw_md, count=1)
                    zf.writestr(arcname, patched_md.encode("utf-8"))
                else:
                    zf.write(fp, arcname)

        try:
            verify_package(staged, pkg_name, {f"{pkg_name}/{rel}" for rel, _ in included})
        except (ValueError, KeyError, zipfile.BadZipFile) as exc:
            print(f"ERROR: Archive verification failed: {exc}", file=sys.stderr)
            return 2
        os.replace(staged, dist_zip)

    size_mb = dist_zip.stat().st_size / (1024 * 1024)
    print(f"OK: Packaged {len(included)} files -> {dist_zip} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
