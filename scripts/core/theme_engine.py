#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Theme resolution, dark-stage color derivation, Chameleon auto-palette, and Opt-In brand VI setup."""
from __future__ import annotations

import colorsys
import json
import shutil
from pathlib import Path
from typing import Any

from .schema import HEX_RE, contrast_ratio, parse_hex_rgba

SKILL_ROOT = Path(__file__).resolve().parents[2]
THEMES_PATH = SKILL_ROOT / "assets" / "themes" / "themes.json"

LEGACY_THEME_ALIASES: dict[str, str] = {
    "warm_paper_pine": "editorial_ink_green",
    "apple_cleanroom_silver": "cleanroom_optical_silver",
    "smartisan_obsidian_red": "obsidian_pioneer_red",
}


def load_themes() -> dict[str, Any]:
    if not THEMES_PATH.exists():
        return {}
    return json.loads(THEMES_PATH.read_text(encoding="utf-8")).get("themes", {})


def resolve_theme_id(theme_ref: Any, *, strict: bool = False) -> str:
    """Resolve exact theme ID, legacy alias, OR 1-based picker number (e.g. '1', '#13', 13) to canonical theme_id."""
    themes = load_themes()
    if not themes:
        return "cleanroom_optical_silver"
    keys = list(themes.keys())
    raw = str(theme_ref or "").strip()
    if raw in themes:
        return raw
    if raw in LEGACY_THEME_ALIASES and LEGACY_THEME_ALIASES[raw] in themes:
        return LEGACY_THEME_ALIASES[raw]
    cleaned = raw.lstrip("#")
    if cleaned.isdigit():
        idx = int(cleaned)
        if 1 <= idx <= len(keys):
            return keys[idx - 1]
    if strict:
        raise ValueError("Unknown --theme. See ppt example for theme IDs and --brand IDs.")
    return keys[0]


def derive_dark_gradient_stops(base_hex: str) -> tuple[str, str, str]:
    """Derive 135-degree micro-luminance (top, mid, bottom) hex stops from a theme's darkBg color."""
    r, g, b, _ = parse_hex_rgba(base_hex or "#0F213A")
    h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    top_l = min(0.30, l + 0.055)
    bot_l = max(0.02, l - 0.025)
    tr, tg, tb = colorsys.hls_to_rgb(h, top_l, min(1.0, s * 1.06))
    br, bg_c, bb = colorsys.hls_to_rgb(h, bot_l, s)
    top_hex = f"#{int(round(tr * 255)):02X}{int(round(tg * 255)):02X}{int(round(tb * 255)):02X}"
    mid_hex = f"#{r:02X}{g:02X}{b:02X}"
    bot_hex = f"#{int(round(br * 255)):02X}{int(round(bg_c * 255)):02X}{int(round(bb * 255)):02X}"
    return top_hex, mid_hex, bot_hex


def derive_dark_muted_color(dark_bg_hex: str, dark_text_hex: str = "#F8FAFC") -> str:
    """Derive a WCAG-safe secondary text color for any dark/warm/colored darkBg stage."""
    bg_h = dark_bg_hex if (isinstance(dark_bg_hex, str) and HEX_RE.match(dark_bg_hex.strip())) else "#0F213A"
    fg_h = dark_text_hex if (isinstance(dark_text_hex, str) and HEX_RE.match(dark_text_hex.strip())) else "#F8FAFC"
    top_hex, _, _ = derive_dark_gradient_stops(bg_h)
    br, bg_c, bb, _ = parse_hex_rgba(bg_h)
    fr, fg_c, fb, _ = parse_hex_rgba(fg_h)
    for weight in (0.78, 0.85, 0.91, 0.96, 1.0):
        mr = int(round(fr * weight + br * (1.0 - weight)))
        mg = int(round(fg_c * weight + bg_c * (1.0 - weight)))
        mb = int(round(fb * weight + bb * (1.0 - weight)))
        cand = f"#{mr:02X}{mg:02X}{mb:02X}"
        if min(contrast_ratio(cand, bg_h), contrast_ratio(cand, top_hex)) >= 5.2:
            return cand
    best_white = contrast_ratio("#FFFFFF", bg_h)
    best_ink = contrast_ratio("#0F172A", bg_h)
    best_fg = contrast_ratio(fg_h, bg_h)
    if best_fg >= best_white and best_fg >= best_ink:
        return fg_h
    return "#FFFFFF" if best_white >= best_ink else "#0F172A"


def build_pptd_theme_block(theme_id: str) -> dict[str, Any]:
    themes = load_themes()
    resolved_id = resolve_theme_id(theme_id)
    t = themes.get(resolved_id) or next(iter(themes.values()))
    c = dict(t["colors"])
    if "darkAccent" not in c:
        c["darkAccent"] = c.get("accent", "#E5C384")
    top_hex, _mid_hex, bot_hex = derive_dark_gradient_stops(str(c.get("darkBg") or "#0F213A"))
    c.setdefault("darkBgLight", top_hex)
    c.setdefault("darkBgDeep", bot_hex)
    c.setdefault("darkMuted", derive_dark_muted_color(str(c.get("darkBg") or "#0F213A"), str(c.get("darkText") or "#F8FAFC")))
    f = t["fonts"]
    raw_lat = str(f.get("latin") or "Arial").strip()
    safe_lat = raw_lat if raw_lat in ("Arial", "Calibri", "Segoe UI") else "Arial"
    raw_disp = str(f.get("display") or "微软雅黑").strip()
    raw_body = str(f.get("body") or "微软雅黑").strip()
    safe_disp = raw_disp if raw_disp in ("微软雅黑", "思源黑体") else "微软雅黑"
    safe_body = raw_body if raw_body in ("微软雅黑", "思源黑体") else "微软雅黑"
    disp_font = {"latin": safe_lat, "ea": safe_disp}
    body_font = {"latin": safe_lat, "ea": safe_body}
    num_font = {"latin": safe_lat, "ea": safe_disp}
    return {
        "colors": dict(c),
        "textStyles": {
            "coverTitle": {"fontSize": 44, "bold": True, "color": "$text", "fontFamily": disp_font, "lineHeight": 1.15},
            "coverSub": {"fontSize": 16, "color": "$muted", "fontFamily": body_font, "lineHeight": 1.45},
            "pageTitle": {"fontSize": 24, "bold": True, "color": "$text", "fontFamily": disp_font, "lineHeight": 1.25},
            "kicker": {"fontSize": 10, "bold": True, "color": "$primary", "fontFamily": body_font, "letterSpacing": 1.5},
            "heading": {"fontSize": 15, "bold": True, "color": "$text", "fontFamily": body_font, "lineHeight": 1.3},
            "body": {"fontSize": 13, "color": "$text", "fontFamily": body_font, "lineHeight": 1.5},
            "muted": {"fontSize": 11.5, "color": "$muted", "fontFamily": body_font, "lineHeight": 1.4},
            "bigNum": {"fontSize": 54, "bold": True, "color": "$primary", "fontFamily": num_font, "lineHeight": 1.0},
            "caption": {"fontSize": 9, "color": "$muted", "fontFamily": body_font, "lineHeight": 1.3},
        },
        "tableStyles": {
            "threeLine": {
                "cellStyle": {
                    "fontSize": 12,
                    "color": "$text",
                    "fontFamily": body_font,
                    "align": ["left", "middle"],
                    "border": [None, None, {"style": "solid", "width": 0.75, "color": "$line"}, None],
                },
                "firstRowStyle": {
                    "fontSize": 12,
                    "bold": True,
                    "color": "$primary",
                    "fill": {"type": "solid", "color": "$surface"},
                    "border": [
                        {"style": "solid", "width": 2, "color": "$primary"},
                        None,
                        {"style": "solid", "width": 1.2, "color": "$primary"},
                        None,
                    ],
                },
                "lastRowStyle": {
                    "border": [None, None, {"style": "solid", "width": 1.5, "color": "$primary"}, None],
                },
            }
        },
        "chartPalette": list(t.get("chartPalette") or [c["primary"], c["accent"]]),
    }


def apply_auto_palette_from_cover(
    cover_img: Path,
    theme_block: dict[str, Any],
    is_dark: bool,
) -> None:
    """Chameleon Auto-Palette: extract harmonious WCAG-AA primary/accent/surface/chartPalette from cover image."""
    from ..shared.color_extractor import extract_palette_from_image

    pal = extract_palette_from_image(cover_img, force_mode="dark" if is_dark else "light")
    if not pal:
        return
    colors = theme_block.setdefault("colors", {})
    prim = pal.get("accent")
    acc2 = pal.get("accent2")
    if isinstance(prim, str) and HEX_RE.match(prim):
        colors["primary"] = prim
        r, g, b, _ = parse_hex_rgba(prim)
        h, l, s = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
        if not is_dark:
            sr, sg, sb = colorsys.hls_to_rgb(h, 0.955, min(0.45, max(0.18, s * 0.55)))
            lr, lg, lb = colorsys.hls_to_rgb(h, 0.87, min(0.35, max(0.14, s * 0.45)))
            colors["surface"] = f"#{int(sr*255):02X}{int(sg*255):02X}{int(sb*255):02X}"
            colors["line"] = f"#{int(lr*255):02X}{int(lg*255):02X}{int(lb*255):02X}"
        ar, ag, ab = colorsys.hls_to_rgb((h + 0.42) % 1.0, 0.52 if not is_dark else 0.64, min(0.82, max(0.55, s)))
        comp_hex = f"#{int(ar*255):02X}{int(ag*255):02X}{int(ab*255):02X}"
        colors["accent"] = comp_hex
        m1r, m1g, m1b = colorsys.hls_to_rgb((h + 0.08) % 1.0, 0.58, min(0.70, max(0.35, s * 0.8)))
        mid_hex = f"#{int(m1r*255):02X}{int(m1g*255):02X}{int(m1b*255):02X}"
        theme_block["chartPalette"] = [
            prim,
            comp_hex,
            mid_hex,
            "#94A3B8",
            acc2 if isinstance(acc2, str) and HEX_RE.match(acc2) else prim,
            "#CBD5E1",
        ]


def resolve_deck_theme_and_brand(
    bp: dict[str, Any],
    blueprint_path: Path,
    media_dir: Path,
) -> tuple[str, dict[str, Any], dict[str, Any], str, str, list[str]]:
    """Resolve theme, style_reference/auto_palette, theme_override, dark tokens, layout_profile & Opt-In brand VI."""
    theme_id = resolve_theme_id(bp.get("theme_id") or "cleanroom_optical_silver")
    theme_block = build_pptd_theme_block(theme_id)
    orig_dark_bg = str((theme_block.get("colors") or {}).get("darkBg") or "")
    orig_dark_text = str((theme_block.get("colors") or {}).get("darkText") or "#F8FAFC")
    themes_all = load_themes()
    is_dark_theme = (themes_all.get(theme_id, {}).get("mode") == "dark")

    style_warnings: list[str] = []
    ref_img_spec = bp.get("style_reference")
    if ref_img_spec:
        ref_p = Path(str(ref_img_spec))
        if not ref_p.is_absolute():
            c1 = blueprint_path.parent / ref_p
            c2 = SKILL_ROOT / "assets" / "curated_media" / ref_p
            ref_p = c1 if c1.exists() else c2
        if ref_p.suffix.lower() in (".pptx", ".potx"):
            raise ValueError("style_reference accepts images only. Use convert for PowerPoint templates.")
        if not ref_p.is_file():
            style_warnings.append("style_reference not found. No reference colors applied.")
        else:
            from ..shared.color_extractor import extract_style_dna
            try:
                dna = extract_style_dna(ref_p, THEMES_PATH)
            except (OSError, ValueError):
                dna = {}
            if not dna.get("colors"):
                style_warnings.append("Cannot read style_reference. No reference colors applied.")
            if dna.get("colors"):
                theme_block.setdefault("colors", {}).update(dna["colors"])
                if dna.get("chartPalette"):
                    theme_block["chartPalette"] = dna["chartPalette"]
                is_dark_theme = (dna.get("mode") == "dark")
    elif bp.get("auto_palette_from_cover"):
        cover_ref = bp.get("cover_image")
        if not cover_ref:
            for sl in (bp.get("slides") or bp.get("pages") or []):
                if isinstance(sl, dict) and sl.get("image"):
                    cover_ref = sl["image"]
                    break
        if cover_ref:
            c_path = Path(str(cover_ref))
            if not c_path.is_absolute():
                c1 = blueprint_path.parent / c_path
                c2 = SKILL_ROOT / "assets" / "curated_media" / c_path
                c_path = c1 if c1.exists() else c2
            if c_path.exists():
                apply_auto_palette_from_cover(c_path, theme_block, is_dark_theme)

    override_colors = bp.get("theme_override", {}).get("colors") if isinstance(bp.get("theme_override"), dict) else {}
    if not isinstance(override_colors, dict):
        override_colors = {}

    if isinstance(bp.get("theme_override"), dict):
        for k, v in bp["theme_override"].items():
            if k == "textStyles" and isinstance(v, dict):
                for name, fields in v.items():
                    if not isinstance(fields, dict):
                        raise ValueError(f"theme_override.textStyles.{name} requires a mapping")
                    theme_block[k].setdefault(name, {}).update(fields)
            elif isinstance(v, dict) and isinstance(theme_block.get(k), dict):
                theme_block[k].update(v)
            elif k == "chartPalette":
                if not isinstance(v, list) or not v or not all(isinstance(c, str) and c.strip() for c in v):
                    raise ValueError("theme_override.chartPalette requires a non-empty color list")
                theme_block[k] = list(v)

    final_colors = theme_block.setdefault("colors", {})
    final_dark_bg = str(final_colors.get("darkBg") or "").strip()
    final_dark_text = str(final_colors.get("darkText") or "#F8FAFC").strip()
    if final_dark_bg and final_dark_bg.upper() != orig_dark_bg.upper():
        top_hex, _mid_hex, bot_hex = derive_dark_gradient_stops(final_dark_bg)
        if "darkBgLight" not in override_colors:
            final_colors["darkBgLight"] = top_hex
        if "darkBgDeep" not in override_colors:
            final_colors["darkBgDeep"] = bot_hex
    if "darkMuted" not in override_colors and (
        not final_colors.get("darkMuted")
        or final_dark_bg.upper() != orig_dark_bg.upper()
        or final_dark_text.upper() != orig_dark_text.upper()
    ):
        final_colors["darkMuted"] = derive_dark_muted_color(final_dark_bg or "#0F213A", final_dark_text)

    layout_profile = str(
        bp.get("layout_profile") or themes_all.get(theme_id, {}).get("layout_profile") or "classic"
    ).strip().lower()
    deck_meta: dict[str, Any] = {
        "footer_text": str(bp.get("footer_text") or "").strip(),
        "is_dark_theme": is_dark_theme,
        "layout_profile": layout_profile,
        "style_warnings": style_warnings,
        "resolved_variants": [],
        "theme_colors": dict(theme_block.get("colors") or {}),
        "page_title_style": theme_block["textStyles"].get("pageTitle", {}),
        "body_leading": float(theme_block["textStyles"].get("body", {}).get("lineHeight", 1.35)),
    }

    brand_id = str(bp.get("brand_id") or "").strip()
    if bp.get("use_brand_logo") and brand_id:
        from ..shared.brand_vi import BRANDS_DIR, get_logo_right_bounds, resolve_brand
        entry = resolve_brand(brand_id)
        if entry:
            media_dir.mkdir(parents=True, exist_ok=True)
            for key, dest_key in [("logo_light_bg", "brand_logo_light"), ("logo_dark_bg", "brand_logo_dark")]:
                rel = entry.get(key)
                if rel and (BRANDS_DIR / rel).exists():
                    dst = media_dir / Path(rel).name
                    shutil.copy2(BRANDS_DIR / rel, dst)
                    deck_meta[dest_key] = f"media/{dst.name}"
                    if "brand_logo_bounds" not in deck_meta:
                        deck_meta["brand_logo_bounds"] = get_logo_right_bounds(BRANDS_DIR / rel)

    return theme_id, theme_block, deck_meta, layout_profile, brand_id, style_warnings
