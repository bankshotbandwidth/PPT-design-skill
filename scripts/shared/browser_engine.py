#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared 100% Offline Headless Browser Engine & Font Loader for byd-ppt-maker.
- Auto-discovers corporate Edge / Chrome on Windows & Mac (zero Chromium download)
- Strictly blocks external http/https requests to guarantee intranet parity
- Loads compressed local TTF fonts from assets/fonts/fonts.json via @font-face
"""
from __future__ import annotations

import base64
import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[2]
FONTS_DIR = SKILL_ROOT / "assets" / "fonts"

BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/microsoft-edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]


def find_local_browser() -> str | None:
    for p in BROWSER_CANDIDATES:
        if Path(p).exists():
            return p
    return None


def get_browser_launch_args() -> dict[str, Any]:
    """Return cross-platform Playwright launch kwargs (Windows Edge/Chrome & Linux Docker sandbox safe)."""
    launch_args: dict[str, Any] = {"headless": True}
    exe = find_local_browser()
    if exe:
        launch_args["executable_path"] = exe
    if not sys.platform.startswith("win"):
        launch_args["args"] = ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
    return launch_args


@lru_cache(maxsize=1)
def load_font_registry() -> list[dict[str, Any]]:
    fp = FONTS_DIR / "fonts.json"
    if not fp.exists():
        return []
    return json.loads(fp.read_text(encoding="utf-8"))


def resolve_font_file(font_name: str) -> Path | None:
    """Resolve a font family name or alias to a bundled compressed local .ttf file."""
    if not font_name:
        return None
    key = font_name.strip().lower()
    for entry in load_font_registry():
        names = [entry.get("family", "")] + list(entry.get("nameList") or [])
        if any(str(n).strip().lower() == key for n in names):
            p = FONTS_DIR / entry["file"]
            if p.exists():
                return p
    return None


def build_offline_font_css(used_fonts: set[str] | None = None) -> str:
    """
    Generate @font-face CSS pointing to local file:/// URIs (fast, zero base64 bloat)
    for bundled fonts used in the presentation.
    """
    rules: list[str] = []
    seen_families: set[str] = set()
    reg = load_font_registry()
    want_lower = {f.strip().lower() for f in (used_fonts or set()) if f}

    for entry in reg:
        fp = FONTS_DIR / entry["file"]
        if not fp.exists():
            continue
        names = [entry.get("family", "")] + list(entry.get("nameList") or [])
        # Always include MiSans as global fallback, plus any matched used font
        is_default = entry.get("family") in ("MiSans", "Noto Sans SC")
        if want_lower and not is_default:
            if not any(str(n).strip().lower() in want_lower for n in names):
                continue
        uri = fp.resolve().as_uri()
        for alias in names:
            alias_s = str(alias).strip()
            if not alias_s or alias_s.lower() in seen_families:
                continue
            # Do not hijack OS system fonts like 微软雅黑 / Microsoft YaHei when rendering on Windows
            if alias_s.lower() in ("微软雅黑", "microsoft yahei", "ms yahei", "arial", "calibri", "simhei", "黑体", "宋体", "simsun"):
                continue
            seen_families.add(alias_s.lower())
            rules.append(
                f"@font-face {{ font-family: '{alias_s}'; src: url('{uri}') format('truetype'); font-display: block; }}"
            )
    return "\n".join(rules)


def make_intranet_route_blocker(blocked_list: list[str]):
    """Playwright route handler that aborts all external HTTP/HTTPS requests."""
    def _handler(route):
        url = route.request.url
        if url.startswith(("http://", "https://")):
            blocked_list.append(url)
            route.abort()
        else:
            route.continue_()
    return _handler
