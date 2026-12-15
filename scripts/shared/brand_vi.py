#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Opt-In Enterprise Brand VI & Vector Logo Loader (100% Offline, Non-Destructive).
Design Principles:
  1. Purely Opt-In (默认不接管): Unless `use_brand_logo=True` or `use_brand_palette=True`
     is explicitly requested, existing posters are 100% untouched pixel-for-pixel.
  2. Multi-BU Neutral: Never injects a default brand when brand_id / brand_mark is empty.
  3. Graceful Fallback: If a brand ID or SVG file is missing, silently falls back to
     the original crisp text brand_mark without ever breaking rendering.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

BRANDS_DIR = Path(__file__).resolve().parents[2] / "assets" / "brands"
REGISTRY_PATH = BRANDS_DIR / "brands.json"


@lru_cache(maxsize=1)
def load_brand_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.exists():
        return {"brands": {}}
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def resolve_brand(brand_hint: str | None) -> dict[str, Any] | None:
    """Resolve brand_id or alias (e.g., 'BYD', '腾势', 'yangwang', '方程豹') to brand entry."""
    if not brand_hint:
        return None
    key = str(brand_hint).strip().lower()
    if not key:
        return None
    brands = load_brand_registry().get("brands", {})
    if key in brands:
        return brands[key]
    for entry in brands.values():
        aliases = [str(a).strip().lower() for a in (entry.get("aliases") or [])]
        if key in aliases:
            return entry
    return None


def get_brand_palette(brand_hint: str | None, dark: bool = False) -> dict[str, Any] | None:
    """Return WCAG-calibrated brand VI palette dict for light or dark canvas."""
    entry = resolve_brand(brand_hint)
    if not entry:
        return None
    mode = "dark" if dark else "light"
    pal = (entry.get("palettes") or {}).get(mode)
    return dict(pal) if pal else None


def list_available_brands() -> list[str]:
    return sorted(load_brand_registry().get("brands", {}).keys())


def get_logo_right_bounds(
    svg_path: Path | None,
    right_x: float = 912.0,
    top_y: float = 32.0,
    height: float = 30.0,
    max_w: float = 116.0,
) -> list[int]:
    """Compute flush-right [x, y, w, h] bounds matching the SVG's natural viewBox aspect ratio."""
    ratio = 3.2
    if svg_path and svg_path.exists():
        raw = svg_path.read_text(encoding="utf-8", errors="ignore")[:1000]
        m = re.search(r'viewBox\s*=\s*["\']\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)\s*["\']', raw, re.I)
        if m:
            vw, vh = float(m.group(1)), float(m.group(2))
            if vh > 0:
                ratio = vw / vh
    w = int(round(max(height, min(max_w, height * ratio))))
    h = int(round(height))
    x = int(round(right_x - w))
    return [x, int(round(top_y)), w, h]
