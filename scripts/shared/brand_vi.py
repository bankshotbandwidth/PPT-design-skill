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
import base64
import html as html_lib
import json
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


def get_brand_logo_data_uri(brand_hint: str | None, dark_bg: bool = False) -> tuple[str, dict[str, Any]] | tuple[None, None]:
    """Return (data:image/svg+xml;base64,..., brand_entry) for self-contained offline HTML embedding."""
    entry = resolve_brand(brand_hint)
    if not entry:
        return None, None
    rel = entry.get("logo_dark_bg") if dark_bg else entry.get("logo_light_bg")
    if not rel:
        return None, None
    svg_path = BRANDS_DIR / rel
    if not svg_path.exists():
        return None, None
    raw = svg_path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}", entry


def render_brand_mark_html(
    brand_mark: str,
    accent: str,
    dark_bg: bool = False,
    use_brand_logo: bool = False,
    brand_id: str | None = None,
    text_font_css: str = "var(--font-numeric)",
    text_size_px: int = 32,
) -> str:
    """
    Render either the opt-in vector SVG logo or the classic crisp text brand_mark.
    When `use_brand_logo` is False (default), returns exact classic text markup.
    """
    bm_raw = str(brand_mark or "").strip()
    bm_esc = html_lib.escape(bm_raw, quote=True)
    if use_brand_logo:
        hint = brand_id or bm_raw
        data_uri, entry = get_brand_logo_data_uri(hint, dark_bg=dark_bg)
        if data_uri and entry:
            h_px = int(entry.get("logo_height_px", 30))
            alt = html_lib.escape(entry.get("name", bm_raw or "Brand"), quote=True)
            img_html = (
                f'<img src="{data_uri}" alt="{alt}" '
                f'style="height:{h_px}px;width:auto;max-width:170px;object-fit:contain;display:block;flex-shrink:0;">'
            )
            if entry.get("show_text_alongside") and bm_esc:
                label_col = "#F8FAFC" if dark_bg else accent
                return (
                    f'<span style="display:inline-flex;align-items:center;gap:10px;">'
                    f'{img_html}'
                    f'<span style="font-size:24px;font-weight:900;letter-spacing:0.08em;color:{label_col};">{bm_esc}</span>'
                    f'</span>'
                )
            return img_html
    if not bm_esc:
        return ""
    return f'<span style="font-family:{text_font_css};font-size:{text_size_px}px;font-weight:900;letter-spacing:0.14em;color:{accent};">{bm_esc}</span>'


def list_available_brands() -> list[str]:
    return sorted(load_brand_registry().get("brands", {}).keys())
