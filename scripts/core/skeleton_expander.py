#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Editorial Swiss-Grid Layout Macro Expander for byd-ppt-maker.
Deterministically compiles high-level semantic slide specs into pure, standard
.pptd v2 atomic elements (text/shape/line/image/icon/table/chart) on [960, 540].
Strictly enforces Kimi's anti-AI-card-slop aesthetic: hairlines, whitespace,
asymmetric 12-column grids, oversized typography, and zero rounded-card clutter.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .schema import dump_yaml_clean, load_yaml_safe

SKILL_ROOT = Path(__file__).resolve().parents[2]
THEMES_PATH = SKILL_ROOT / "assets" / "themes" / "themes.json"


def load_themes() -> dict[str, Any]:
    if not THEMES_PATH.exists():
        return {}
    return json.loads(THEMES_PATH.read_text(encoding="utf-8")).get("themes", {})


def build_pptd_theme_block(theme_id: str) -> dict[str, Any]:
    themes = load_themes()
    t = themes.get(theme_id) or next(iter(themes.values()))
    c = dict(t["colors"])
    if "darkAccent" not in c:
        c["darkAccent"] = c.get("accent", "#E5C384")
    f = t["fonts"]
    disp_font = {"latin": f.get("latin", "Arial"), "ea": f.get("display", "MiSans")}
    body_font = {"latin": f.get("latin", "Arial"), "ea": f.get("body", "MiSans")}
    return {
        "colors": dict(c),
        "textStyles": {
            "coverTitle": {"fontSize": 42, "bold": True, "color": "$text", "fontFamily": disp_font, "lineHeight": 1.15},
            "coverSub": {"fontSize": 16, "color": "$muted", "fontFamily": body_font, "lineHeight": 1.45},
            "pageTitle": {"fontSize": 22, "bold": True, "color": "$text", "fontFamily": disp_font, "lineHeight": 1.25},
            "kicker": {"fontSize": 10, "bold": True, "color": "$primary", "fontFamily": body_font, "letterSpacing": 1.5},
            "heading": {"fontSize": 15, "bold": True, "color": "$text", "fontFamily": body_font, "lineHeight": 1.3},
            "body": {"fontSize": 13, "color": "$text", "fontFamily": body_font, "lineHeight": 1.5},
            "muted": {"fontSize": 11, "color": "$muted", "fontFamily": body_font, "lineHeight": 1.4},
            "bigNum": {"fontSize": 48, "bold": True, "color": "$primary", "fontFamily": disp_font, "lineHeight": 1.0},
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


def _header_and_footer(
    spec: dict[str, Any],
    page_num: int,
    total_pages: int,
    deck_meta: dict[str, Any],
    dark: bool = False,
) -> list[dict[str, Any]]:
    """Recurring editorial motif: top-left section tag + action title + hairline footer."""
    els: list[dict[str, Any]] = []
    is_dark = dark or bool(deck_meta.get("is_dark_theme", False))
    text_col = "$darkText" if is_dark else "$text"
    muted_col = "$muted"
    line_col = "$line"
    primary_col = "$darkAccent" if is_dark else "$primary"

    section = str(spec.get("section") or "").strip()
    title = str(spec.get("title") or "").strip()
    subtitle = str(spec.get("subtitle") or "").strip()

    # Recurring top-left accent bar + section kicker
    if section:
        els.append({
            "elementId": "motif_bar",
            "elementType": "shape",
            "bounds": [48, 28, 3, 12],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": primary_col},
        })
        els.append({
            "elementId": "kicker",
            "elementType": "text",
            "bounds": [58, 26, 420, 18],
            "content": {
                "style": "$kicker",
                "color": primary_col,
                "text": section.upper(),
                "align": ["left", "middle"],
                "wrap": False,
            },
        })

    # Action title (conclusion-first)
    if title:
        els.append({
            "elementId": "action_title",
            "elementType": "text",
            "bounds": [48, 48, 864, 34 if not subtitle else 32],
            "content": {
                "style": "$pageTitle",
                "color": text_col,
                "text": title,
                "align": ["left", "top"],
            },
        })

    if subtitle:
        els.append({
            "elementId": "page_subtitle",
            "elementType": "text",
            "bounds": [48, 82, 864, 20],
            "content": {
                "style": "$muted",
                "fontSize": 12,
                "color": muted_col,
                "text": subtitle,
                "align": ["left", "top"],
            },
        })

    # Crisp header divider rule
    rule_y = 106 if subtitle else 90
    els.append({
        "elementId": "header_rule",
        "elementType": "line",
        "bounds": [48, rule_y, 864, 1],
        "viewBox": [864, 1],
        "points": "0,0 864,0",
        "border": {"style": "solid", "width": 0.75, "color": line_col},
    })

    # Minimalist footer hairline + source/org + page number
    els.append({
        "elementId": "footer_rule",
        "elementType": "line",
        "bounds": [48, 504, 864, 1],
        "viewBox": [864, 1],
        "points": "0,0 864,0",
        "border": {"style": "solid", "width": 0.5, "color": line_col},
    })
    footnote = str(spec.get("source") or deck_meta.get("footer_text") or "").strip()
    if footnote:
        els.append({
            "elementId": "footer_left",
            "elementType": "text",
            "bounds": [48, 510, 680, 18],
            "content": {"style": "$caption", "text": footnote, "align": ["left", "middle"], "wrap": False},
        })
    els.append({
        "elementId": "footer_page",
        "elementType": "text",
        "bounds": [812, 510, 100, 18],
        "content": {
            "style": "$caption",
            "bold": True,
            "color": primary_col,
            "text": f"{page_num:02d} / {total_pages:02d}",
            "align": ["right", "middle"],
            "wrap": False,
        },
    })

    # Optional Opt-In brand logo in top-right corner
    logo_rel = deck_meta.get("brand_logo_dark" if is_dark else "brand_logo_light")
    if logo_rel:
        els.append({
            "elementId": "brand_logo",
            "elementType": "image",
            "bounds": [816, 22, 96, 22],
            "src": logo_rel,
            "fit": {"mode": "contain"},
        })

    return els


def _expand_cover_editorial(spec: dict[str, Any], deck_meta: dict[str, Any]) -> dict[str, Any]:
    els: list[dict[str, Any]] = []
    img = spec.get("image")
    dark = bool(spec.get("dark", False))

    if img:
        # Full-bleed split image on right 42%
        els.append({
            "elementId": "cover_photo",
            "elementType": "image",
            "bounds": [556, 0, 404, 540],
            "src": img,
            "fit": {"mode": "cover"},
        })
        els.append({
            "elementId": "cover_accent_strip",
            "elementType": "shape",
            "bounds": [552, 0, 4, 540],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$primary"},
        })
    else:
        # Swiss geometric right color panel
        els.append({
            "elementId": "cover_panel",
            "elementType": "shape",
            "bounds": [640, 0, 320, 540],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$primary"},
        })
        els.append({
            "elementId": "cover_panel_bar",
            "elementType": "shape",
            "bounds": [640, 380, 320, 6],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$accent"},
        })

    # Optional brand logo top-left
    logo_rel = deck_meta.get("brand_logo_dark" if dark else "brand_logo_light")
    if logo_rel:
        els.append({
            "elementId": "cover_logo",
            "elementType": "image",
            "bounds": [56, 42, 120, 28],
            "src": logo_rel,
            "fit": {"mode": "contain"},
        })

    kicker = str(spec.get("kicker") or spec.get("tag") or "").strip()
    if kicker:
        els.append({
            "elementId": "cover_kicker",
            "elementType": "text",
            "bounds": [56, 118, 460, 22],
            "content": {"style": "$kicker", "fontSize": 11, "text": kicker.upper(), "align": ["left", "middle"]},
        })

    els.append({
        "elementId": "cover_title",
        "elementType": "text",
        "bounds": [56, 152, 472, 148],
        "content": {
            "style": "$coverTitle",
            "fontSize": int(spec.get("title_size", 40)),
            "color": "$darkText" if dark else "$text",
            "text": str(spec.get("title") or "演示文稿标题"),
            "align": ["left", "top"],
        },
    })

    if spec.get("subtitle"):
        els.append({
            "elementId": "cover_sub",
            "elementType": "text",
            "bounds": [56, 312, 464, 66],
            "content": {
                "style": "$coverSub",
                "color": "$muted",
                "text": str(spec["subtitle"]),
                "align": ["left", "top"],
            },
        })

    # Core status line (Kimi management-report signature)
    if spec.get("status_line"):
        els.append({
            "elementId": "status_bar",
            "elementType": "shape",
            "bounds": [56, 396, 4, 34],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$accent"},
        })
        els.append({
            "elementId": "status_text",
            "elementType": "text",
            "bounds": [70, 396, 450, 36],
            "content": {
                "style": "$heading",
                "fontSize": 13,
                "color": "$primary",
                "text": str(spec["status_line"]),
                "align": ["left", "middle"],
            },
        })

    # Bottom metadata line (org / author / date)
    meta_parts = [str(spec.get(k)).strip() for k in ("org", "author", "date") if spec.get(k)]
    if meta_parts:
        els.append({
            "elementId": "cover_rule",
            "elementType": "line",
            "bounds": [56, 458, 450, 1],
            "viewBox": [450, 1],
            "points": "0,0 450,0",
            "border": {"style": "solid", "width": 0.75, "color": "$line"},
        })
        els.append({
            "elementId": "cover_meta",
            "elementType": "text",
            "bounds": [56, 470, 456, 24],
            "content": {
                "style": "$muted",
                "fontSize": 11,
                "text": "   |   ".join(meta_parts),
                "align": ["left", "middle"],
            },
        })

    return {
        "pageType": "cover",
        "background": {"type": "solid", "color": "$darkBg" if dark else "$bg"},
        "elements": els,
    }


def _expand_cover_split_image(spec: dict[str, Any], deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Full-bleed 16:9 curated cover image (designed with left 55% negative space) + crisp editorial typography."""
    els: list[dict[str, Any]] = []
    dark = bool(spec.get("dark", False))
    img = spec.get("image")
    bg: dict[str, Any] = {"type": "solid", "color": "$darkBg" if dark else "$bg"}
    if img:
        bg = {"type": "image", "src": img, "fit": {"mode": "cover"}}
        # Subtle left scrim for guaranteed WCAG contrast
        scrim_c = "#0F1218D9" if dark else "#F7F5EFE0"
        scrim_end = "#0F121800" if dark else "#F7F5EF00"
        els.append({
            "elementId": "cover_scrim",
            "elementType": "shape",
            "bounds": [0, 0, 620, 540],
            "shapeName": "rect",
            "fill": {
                "type": "gradient",
                "gradientType": "linear",
                "angle": 0,
                "stops": [
                    {"position": 0.0, "color": scrim_c},
                    {"position": 0.72, "color": scrim_c},
                    {"position": 1.0, "color": scrim_end},
                ],
            },
        })

    logo_rel = deck_meta.get("brand_logo_dark" if dark else "brand_logo_light")
    if logo_rel:
        els.append({
            "elementId": "cover_logo",
            "elementType": "image",
            "bounds": [56, 42, 120, 28],
            "src": logo_rel,
            "fit": {"mode": "contain"},
        })

    if spec.get("kicker"):
        els.append({
            "elementId": "cover_kicker",
            "elementType": "text",
            "bounds": [56, 120, 480, 22],
            "content": {
                "style": "$kicker",
                "fontSize": 11,
                "color": "$accent" if dark else "$primary",
                "text": str(spec["kicker"]).upper(),
                "align": ["left", "middle"],
            },
        })

    els.append({
        "elementId": "cover_title",
        "elementType": "text",
        "bounds": [56, 154, 496, 152],
        "content": {
            "style": "$coverTitle",
            "fontSize": int(spec.get("title_size", 42)),
            "color": "$darkText" if dark else "$text",
            "text": str(spec.get("title") or "演示文稿标题"),
            "align": ["left", "top"],
        },
    })

    if spec.get("subtitle"):
        els.append({
            "elementId": "cover_sub",
            "elementType": "text",
            "bounds": [56, 316, 480, 62],
            "content": {
                "style": "$coverSub",
                "color": "#CBD5E1" if dark else "$muted",
                "text": str(spec["subtitle"]),
                "align": ["left", "top"],
            },
        })

    meta_parts = [str(spec.get(k)).strip() for k in ("org", "author", "date") if spec.get(k)]
    if meta_parts:
        els.append({
            "elementId": "cover_rule",
            "elementType": "line",
            "bounds": [56, 446, 420, 1],
            "viewBox": [420, 1],
            "points": "0,0 420,0",
            "border": {"style": "solid", "width": 1.0, "color": "$accent" if dark else "$primary"},
        })
        els.append({
            "elementId": "cover_meta",
            "elementType": "text",
            "bounds": [56, 458, 460, 24],
            "content": {
                "style": "$muted",
                "fontSize": 11,
                "color": "#CBD5E1" if dark else "$muted",
                "text": "   |   ".join(meta_parts),
                "align": ["left", "middle"],
            },
        })

    return {"pageType": "cover", "background": bg, "elements": els}


def _expand_chapter_divider(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els: list[dict[str, Any]] = []
    img = spec.get("image")
    bg: dict[str, Any] = {"type": "solid", "color": "$darkBg"}
    if img:
        bg = {"type": "image", "src": img, "fit": {"mode": "cover"}}
        els.append({
            "elementId": "chapter_overlay",
            "elementType": "shape",
            "bounds": [0, 0, 960, 540],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "#0D1520B8"},
        })

    num = str(spec.get("number") or "01").zfill(2)
    els.append({
        "elementId": "chapter_num",
        "elementType": "text",
        "bounds": [64, 128, 220, 108],
        "content": {
            "style": "$bigNum",
            "fontSize": 92,
            "color": "$accent",
            "text": num,
            "align": ["left", "top"],
            "wrap": False,
        },
    })
    els.append({
        "elementId": "chapter_rule",
        "elementType": "line",
        "bounds": [64, 248, 832, 1],
        "viewBox": [832, 1],
        "points": "0,0 832,0",
        "border": {"style": "solid", "width": 1.0, "color": "$accent"},
    })
    els.append({
        "elementId": "chapter_title",
        "elementType": "text",
        "bounds": [64, 270, 820, 68],
        "content": {
            "style": "$coverTitle",
            "fontSize": 36,
            "color": "$darkText",
            "text": str(spec.get("title") or "章节标题"),
            "align": ["left", "top"],
        },
    })
    if spec.get("subtitle"):
        els.append({
            "elementId": "chapter_sub",
            "elementType": "text",
            "bounds": [64, 348, 720, 54],
            "content": {
                "style": "$coverSub",
                "fontSize": 15,
                "color": "#CBD5E1",
                "text": str(spec["subtitle"]),
                "align": ["left", "top"],
            },
        })
    els.append({
        "elementId": "footer_page",
        "elementType": "text",
        "bounds": [812, 504, 100, 18],
        "content": {
            "style": "$caption",
            "color": "$accent",
            "text": f"{page_num:02d} / {total_pages:02d}",
            "align": ["right", "middle"],
            "wrap": False,
        },
    })
    return {"pageType": "chapter", "background": bg, "elements": els}


def _expand_toc_editorial(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    items = list(spec.get("items") or [])[:6]
    # Left 32% narrative anchor
    els.append({
        "elementId": "toc_label",
        "elementType": "text",
        "bounds": [48, 134, 260, 44],
        "content": {
            "style": "$bigNum",
            "fontSize": 34,
            "color": "$primary",
            "text": str(spec.get("toc_heading") or "CONTENTS"),
            "align": ["left", "top"],
        },
    })
    if spec.get("toc_desc"):
        els.append({
            "elementId": "toc_desc",
            "elementType": "text",
            "bounds": [48, 194, 256, 220],
            "content": {"style": "$body", "color": "$muted", "text": str(spec["toc_desc"]), "align": ["left", "top"]},
        })

    # Right 62% hairline editorial index
    n = max(1, len(items))
    top_y = 128
    avail_h = 356
    row_h = min(78, avail_h / n)
    for i, item in enumerate(items):
        y = top_y + i * row_h
        it_title = item.get("title", "") if isinstance(item, dict) else str(item)
        it_desc = item.get("desc", "") if isinstance(item, dict) else ""
        els.append({
            "elementId": f"toc_num_{i+1}",
            "elementType": "text",
            "bounds": [348, y + 6, 48, 32],
            "content": {
                "style": "$heading",
                "fontSize": 22,
                "color": "$accent",
                "text": f"{i+1:02d}",
                "align": ["left", "top"],
                "wrap": False,
            },
        })
        els.append({
            "elementId": f"toc_t_{i+1}",
            "elementType": "text",
            "bounds": [404, y + 6, 508, 26],
            "content": {"style": "$heading", "fontSize": 16, "text": it_title, "align": ["left", "top"]},
        })
        if it_desc:
            els.append({
                "elementId": f"toc_d_{i+1}",
                "elementType": "text",
                "bounds": [404, y + 34, 508, max(20, row_h - 40)],
                "content": {"style": "$muted", "fontSize": 12, "text": it_desc, "align": ["left", "top"]},
            })
        if i < n - 1:
            els.append({
                "elementId": f"toc_line_{i+1}",
                "elementType": "line",
                "bounds": [348, y + row_h - 4, 564, 1],
                "viewBox": [564, 1],
                "points": "0,0 564,0",
                "border": {"style": "solid", "width": 0.75, "color": "$line"},
            })

    return {"pageType": "table_of_contents", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_asymmetric_3_7(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Editorial 3:7 split: Left bold thesis + vertical rule; Right hairline-separated structured items."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 126 if spec.get("subtitle") else 112

    # Left 30% thesis column
    if spec.get("left_metric"):
        els.append({
            "elementId": "left_metric",
            "elementType": "text",
            "bounds": [48, top_y, 250, 62],
            "content": {"style": "$bigNum", "fontSize": 46, "text": str(spec["left_metric"]), "align": ["left", "top"], "wrap": False},
        })
    thesis_y = top_y + 72 if spec.get("left_metric") else top_y + 6
    els.append({
        "elementId": "left_thesis",
        "elementType": "text",
        "bounds": [48, thesis_y, 254, 120],
        "content": {
            "style": "$heading",
            "fontSize": 18,
            "color": "$primary",
            "lineHeight": 1.38,
            "text": str(spec.get("left_heading") or ""),
            "align": ["left", "top"],
        },
    })
    if spec.get("left_body"):
        els.append({
            "elementId": "left_body",
            "elementType": "text",
            "bounds": [48, thesis_y + 126, 254, 160],
            "content": {"style": "$body", "color": "$muted", "text": str(spec["left_body"]), "align": ["left", "top"]},
        })

    # Crisp vertical divider
    els.append({
        "elementId": "v_divider",
        "elementType": "line",
        "bounds": [324, top_y, 1, 360],
        "viewBox": [1, 360],
        "points": "0,0 0,360",
        "border": {"style": "solid", "width": 1.0, "color": "$line"},
    })

    # Right 64% hairline-separated evidence points
    points = list(spec.get("points") or [])[:5]
    n = max(1, len(points))
    avail_h = 492 - top_y
    row_h = avail_h / n
    for i, pt in enumerate(points):
        y = top_y + i * row_h
        p_head = pt.get("heading", "") if isinstance(pt, dict) else str(pt)
        p_body = pt.get("body", "") if isinstance(pt, dict) else ""
        p_tag = pt.get("tag", f"{i+1:02d}") if isinstance(pt, dict) else f"{i+1:02d}"
        els.append({
            "elementId": f"pt_num_{i+1}",
            "elementType": "text",
            "bounds": [350, y + 6, 44, 28],
            "content": {"style": "$heading", "fontSize": 18, "color": "$accent", "text": str(p_tag), "align": ["left", "top"], "wrap": False},
        })
        els.append({
            "elementId": f"pt_head_{i+1}",
            "elementType": "text",
            "bounds": [400, y + 6, 512, 24],
            "content": {"style": "$heading", "fontSize": 15, "text": p_head, "align": ["left", "top"]},
        })
        if p_body:
            els.append({
                "elementId": f"pt_body_{i+1}",
                "elementType": "text",
                "bounds": [400, y + 32, 512, max(24, row_h - 40)],
                "content": {"style": "$body", "fontSize": 12.5, "color": "$muted", "text": p_body, "align": ["left", "top"]},
            })
        if i < n - 1:
            els.append({
                "elementId": f"pt_rule_{i+1}",
                "elementType": "line",
                "bounds": [350, y + row_h - 6, 562, 1],
                "viewBox": [562, 1],
                "points": "0,0 562,0",
                "border": {"style": "solid", "width": 0.75, "color": "$line"},
            })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_kpi_editorial_row(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """De-carded editorial KPI strip separated by vertical hairlines + bottom analytical takeaway."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 128 if spec.get("subtitle") else 114
    metrics = list(spec.get("metrics") or [])[:4]
    n = max(1, len(metrics))
    col_w = 864 / n

    for i, m in enumerate(metrics):
        x = 48 + i * col_w
        inner_x = x + (18 if i > 0 else 0)
        inner_w = col_w - (24 if i > 0 else 14)

        if i > 0:
            els.append({
                "elementId": f"kpi_vrule_{i}",
                "elementType": "line",
                "bounds": [x, top_y + 6, 1, 210],
                "viewBox": [1, 210],
                "points": "0,0 0,210",
                "border": {"style": "solid", "width": 0.75, "color": "$line"},
            })

        # Top 2.5pt structural bar
        els.append({
            "elementId": f"kpi_top_{i+1}",
            "elementType": "shape",
            "bounds": [inner_x, top_y, 36, 3],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$primary" if i == 0 else "$accent"},
        })
        els.append({
            "elementId": f"kpi_label_{i+1}",
            "elementType": "text",
            "bounds": [inner_x, top_y + 14, inner_w, 22],
            "content": {"style": "$muted", "fontSize": 12, "bold": True, "text": str(m.get("label", "")), "align": ["left", "top"]},
        })
        els.append({
            "elementId": f"kpi_val_{i+1}",
            "elementType": "text",
            "bounds": [inner_x, top_y + 44, inner_w, 60],
            "content": {
                "style": "$bigNum",
                "fontSize": 42 if n <= 3 else 36,
                "color": "$primary",
                "text": str(m.get("value", "")),
                "align": ["left", "middle"],
                "wrap": False,
            },
        })
        if m.get("delta"):
            delta_s = str(m["delta"])
            d_col = "$danger" if delta_s.startswith("-") else "$success"
            els.append({
                "elementId": f"kpi_delta_{i+1}",
                "elementType": "text",
                "bounds": [inner_x, top_y + 110, inner_w, 22],
                "content": {"style": "$heading", "fontSize": 12, "color": d_col, "text": delta_s, "align": ["left", "top"]},
            })
        if m.get("note"):
            els.append({
                "elementId": f"kpi_note_{i+1}",
                "elementType": "text",
                "bounds": [inner_x, top_y + 138, inner_w, 84],
                "content": {"style": "$body", "fontSize": 12, "color": "$muted", "text": str(m["note"]), "align": ["left", "top"]},
            })

    # Bottom synthesis takeaway band (hairline top + left accent bar, no box)
    if spec.get("takeaway"):
        els.append({
            "elementId": "takeaway_rule",
            "elementType": "line",
            "bounds": [48, 368, 864, 1],
            "viewBox": [864, 1],
            "points": "0,0 864,0",
            "border": {"style": "solid", "width": 1.0, "color": "$primary"},
        })
        els.append({
            "elementId": "takeaway_tag",
            "elementType": "text",
            "bounds": [48, 384, 120, 24],
            "content": {"style": "$kicker", "fontSize": 11, "text": str(spec.get("takeaway_label", "核心结论")), "align": ["left", "top"]},
        })
        els.append({
            "elementId": "takeaway_body",
            "elementType": "text",
            "bounds": [176, 382, 736, 102],
            "content": {"style": "$body", "fontSize": 13.5, "text": str(spec["takeaway"]), "align": ["left", "top"]},
        })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_chart_left_insights(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 122 if spec.get("subtitle") else 108
    chart_cfg = dict(spec.get("chart") or {})
    chart_cfg["elementId"] = "main_chart"
    chart_cfg["elementType"] = "chart"
    chart_cfg["bounds"] = [48, top_y, 530, 368]
    els.append(chart_cfg)

    # Right vertical divider
    els.append({
        "elementId": "insight_vrule",
        "elementType": "line",
        "bounds": [596, top_y + 8, 1, 352],
        "viewBox": [1, 352],
        "points": "0,0 0,352",
        "border": {"style": "solid", "width": 0.75, "color": "$line"},
    })

    if spec.get("callout_number"):
        els.append({
            "elementId": "callout_num",
            "elementType": "text",
            "bounds": [616, top_y + 4, 296, 56],
            "content": {"style": "$bigNum", "fontSize": 44, "text": str(spec["callout_number"]), "align": ["left", "top"], "wrap": False},
        })
        if spec.get("callout_label"):
            els.append({
                "elementId": "callout_lbl",
                "elementType": "text",
                "bounds": [616, top_y + 62, 296, 22],
                "content": {"style": "$muted", "fontSize": 12, "bold": True, "text": str(spec["callout_label"]), "align": ["left", "top"]},
            })
        ins_y = top_y + 98
    else:
        ins_y = top_y + 6

    insights = list(spec.get("insights") or [])[:4]
    n = max(1, len(insights))
    row_h = (488 - ins_y) / n
    for i, ins in enumerate(insights):
        y = ins_y + i * row_h
        ih = ins.get("heading", "") if isinstance(ins, dict) else ""
        ib = ins.get("body", "") if isinstance(ins, dict) else str(ins)
        if ih:
            els.append({
                "elementId": f"ins_h_{i+1}",
                "elementType": "text",
                "bounds": [616, y + 4, 296, 22],
                "content": {"style": "$heading", "fontSize": 13.5, "color": "$primary", "text": ih, "align": ["left", "top"]},
            })
            els.append({
                "elementId": f"ins_b_{i+1}",
                "elementType": "text",
                "bounds": [616, y + 28, 296, max(24, row_h - 36)],
                "content": {"style": "$body", "fontSize": 12, "color": "$muted", "text": ib, "align": ["left", "top"]},
            })
        else:
            els.append({
                "elementId": f"ins_b_{i+1}",
                "elementType": "text",
                "bounds": [616, y + 6, 296, max(24, row_h - 14)],
                "content": {"style": "$body", "fontSize": 12.5, "text": ib, "align": ["left", "top"]},
            })
        if i < n - 1:
            els.append({
                "elementId": f"ins_r_{i+1}",
                "elementType": "line",
                "bounds": [616, y + row_h - 6, 296, 1],
                "viewBox": [296, 1],
                "points": "0,0 296,0",
                "border": {"style": "solid", "width": 0.5, "color": "$line"},
            })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_two_col_compare(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 124 if spec.get("subtitle") else 110
    left = spec.get("left") or {}
    right = spec.get("right") or {}

    for col_idx, (col, x_start, bar_color) in enumerate([(left, 48, "$muted"), (right, 496, "$primary")]):
        w = 416
        els.append({
            "elementId": f"cmp_bar_{col_idx}",
            "elementType": "shape",
            "bounds": [x_start, top_y, w, 3],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": bar_color},
        })
        els.append({
            "elementId": f"cmp_title_{col_idx}",
            "elementType": "text",
            "bounds": [x_start, top_y + 12, w, 28],
            "content": {"style": "$heading", "fontSize": 17, "color": "$primary" if col_idx == 1 else "$text", "text": str(col.get("title", "")), "align": ["left", "top"]},
        })
        items = list(col.get("items") or [])[:5]
        n = max(1, len(items))
        row_h = (486 - (top_y + 48)) / n
        for i, it in enumerate(items):
            y = top_y + 48 + i * row_h
            ih = it.get("heading", "") if isinstance(it, dict) else ""
            ib = it.get("body", "") if isinstance(it, dict) else str(it)
            if ih:
                els.append({
                    "elementId": f"cmp_{col_idx}_h_{i}",
                    "elementType": "text",
                    "bounds": [x_start, y + 6, w, 22],
                    "content": {"style": "$heading", "fontSize": 13.5, "text": ih, "align": ["left", "top"]},
                })
                els.append({
                    "elementId": f"cmp_{col_idx}_b_{i}",
                    "elementType": "text",
                    "bounds": [x_start, y + 29, w, max(20, row_h - 36)],
                    "content": {"style": "$body", "fontSize": 12, "color": "$muted", "text": ib, "align": ["left", "top"]},
                })
            else:
                els.append({
                    "elementId": f"cmp_{col_idx}_b_{i}",
                    "elementType": "text",
                    "bounds": [x_start, y + 8, w, max(24, row_h - 14)],
                    "content": {"style": "$body", "fontSize": 13, "text": ib, "align": ["left", "top"]},
                })
            if i < n - 1:
                els.append({
                    "elementId": f"cmp_{col_idx}_r_{i}",
                    "elementType": "line",
                    "bounds": [x_start, y + row_h - 4, w, 1],
                    "viewBox": [w, 1],
                    "points": f"0,0 {w},0",
                    "border": {"style": "solid", "width": 0.5, "color": "$line"},
                })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_timeline_horizontal(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    stages = list(spec.get("stages") or [])[:5]
    n = max(1, len(stages))
    axis_y = 228
    els.append({
        "elementId": "tl_axis",
        "elementType": "line",
        "bounds": [48, axis_y, 864, 2],
        "viewBox": [864, 2],
        "points": "0,1 864,1",
        "arrow": [None, "stealth"],
        "border": {"style": "solid", "width": 1.5, "color": "$primary"},
    })
    step_w = 840 / n
    for i, st in enumerate(stages):
        x = 48 + i * step_w
        # Node dot
        els.append({
            "elementId": f"tl_dot_{i+1}",
            "elementType": "shape",
            "bounds": [x, axis_y - 6, 14, 14],
            "shapeName": "ellipse",
            "fill": {"type": "solid", "color": "$accent" if st.get("highlight") else "$primary"},
        })
        # Time label above axis
        els.append({
            "elementId": f"tl_time_{i+1}",
            "elementType": "text",
            "bounds": [x, axis_y - 54, step_w - 14, 38],
            "content": {"style": "$bigNum", "fontSize": 22, "color": "$accent" if st.get("highlight") else "$primary", "text": str(st.get("time", f"P{i+1}")), "align": ["left", "bottom"]},
        })
        # Stage title & body below axis
        els.append({
            "elementId": f"tl_title_{i+1}",
            "elementType": "text",
            "bounds": [x, axis_y + 22, step_w - 16, 30],
            "content": {"style": "$heading", "fontSize": 14.5, "text": str(st.get("title", "")), "align": ["left", "top"]},
        })
        els.append({
            "elementId": f"tl_desc_{i+1}",
            "elementType": "text",
            "bounds": [x, axis_y + 56, step_w - 16, 178],
            "content": {"style": "$body", "fontSize": 12, "color": "$muted", "text": str(st.get("desc", "")), "align": ["left", "top"]},
        })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_table_three_line(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 126 if spec.get("subtitle") else 112
    headers = list(spec.get("headers") or [])
    rows_raw = list(spec.get("rows") or [])
    ncols = max(1, len(headers))
    nrows = len(rows_raw) + 1
    col_widths = spec.get("columnWidths") or [round(1.0 / ncols, 4)] * ncols
    # Normalize sum to 1.0
    s_cw = sum(col_widths)
    col_widths = [round(c / s_cw, 4) for c in col_widths]
    col_widths[-1] = round(1.0 - sum(col_widths[:-1]), 4)

    hdr_ratio = min(0.24, max(0.14, 1.3 / nrows))
    body_ratio = (1.0 - hdr_ratio) / max(1, len(rows_raw))
    row_heights = [round(hdr_ratio, 4)] + [round(body_ratio, 4)] * len(rows_raw)
    row_heights[-1] = round(1.0 - sum(row_heights[:-1]), 4)

    t_rows = [[{"text": str(h)} for h in headers]]
    for r in rows_raw:
        t_rows.append([{"text": str(c)} for c in r])

    table_h = 300 if spec.get("note") else 366
    els.append({
        "elementId": "editorial_table",
        "elementType": "table",
        "bounds": [48, top_y, 864, table_h],
        "style": "$threeLine",
        "columnWidths": col_widths,
        "rowHeights": row_heights,
        "rows": t_rows,
    })

    if spec.get("note"):
        els.append({
            "elementId": "table_note_bar",
            "elementType": "shape",
            "bounds": [48, top_y + table_h + 16, 4, 42],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$accent"},
        })
        els.append({
            "elementId": "table_note",
            "elementType": "text",
            "bounds": [62, top_y + table_h + 14, 850, 48],
            "content": {"style": "$body", "fontSize": 12.5, "text": str(spec["note"]), "align": ["left", "middle"]},
        })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_architecture_layers(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Sharp-corner technical architecture diagram: stacked system layers + modules + directional connectors."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 122 if spec.get("subtitle") else 108
    layers = list(spec.get("layers") or [])[:4]
    n = max(1, len(layers))
    gap = 18
    avail_h = 486 - top_y
    layer_h = (avail_h - gap * (n - 1)) / n

    for li, layer in enumerate(layers):
        y = top_y + li * (layer_h + gap)
        is_core = bool(layer.get("highlight", False))
        # Left layer label block (sharp rectangle, architectural discipline)
        els.append({
            "elementId": f"arch_tag_bg_{li+1}",
            "elementType": "shape",
            "bounds": [48, y, 148, layer_h],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$primary" if is_core else "$surface"},
            "border": {"style": "solid", "width": 0.75, "color": "$primary" if is_core else "$line"},
        })
        els.append({
            "elementId": f"arch_tag_{li+1}",
            "elementType": "text",
            "bounds": [56, y + 6, 132, layer_h - 12],
            "content": {
                "style": "$heading",
                "fontSize": 13,
                "color": "$darkText" if is_core else "$primary",
                "text": str(layer.get("name", f"Layer {li+1}")),
                "align": ["center", "middle"],
            },
        })

        # Right module zone
        mods = list(layer.get("modules") or [])[:5]
        m_n = max(1, len(mods))
        mod_gap = 12
        mod_w = (700 - mod_gap * (m_n - 1)) / m_n
        for mi, mod in enumerate(mods):
            mx = 212 + mi * (mod_w + mod_gap)
            m_title = mod.get("name", "") if isinstance(mod, dict) else str(mod)
            m_sub = mod.get("detail", "") if isinstance(mod, dict) else ""
            els.append({
                "elementId": f"arch_mod_bg_{li+1}_{mi+1}",
                "elementType": "shape",
                "bounds": [mx, y, mod_w, layer_h],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$bg"},
                "border": {"style": "solid", "width": 1.2 if is_core else 0.75, "color": "$accent" if is_core else "$line"},
            })
            if m_sub:
                els.append({
                    "elementId": f"arch_mod_t_{li+1}_{mi+1}",
                    "elementType": "text",
                    "bounds": [mx + 8, y + 8, mod_w - 16, 22],
                    "content": {"style": "$heading", "fontSize": 12.5, "text": m_title, "align": ["center", "top"]},
                })
                els.append({
                    "elementId": f"arch_mod_s_{li+1}_{mi+1}",
                    "elementType": "text",
                    "bounds": [mx + 8, y + 32, mod_w - 16, max(18, layer_h - 38)],
                    "content": {"style": "$muted", "fontSize": 10.5, "text": m_sub, "align": ["center", "top"]},
                })
            else:
                els.append({
                    "elementId": f"arch_mod_t_{li+1}_{mi+1}",
                    "elementType": "text",
                    "bounds": [mx + 8, y + 6, mod_w - 16, layer_h - 12],
                    "content": {"style": "$heading", "fontSize": 12.5, "text": m_title, "align": ["center", "middle"]},
                })

        # Downward connector arrow between layers
        if li < n - 1:
            els.append({
                "elementId": f"arch_arrow_{li+1}",
                "elementType": "line",
                "bounds": [556, y + layer_h + 2, 2, gap - 4],
                "viewBox": [2, max(4, gap - 4)],
                "points": f"1,0 1,{max(4, gap - 4)}",
                "arrow": [None, "stealth"],
                "border": {"style": "solid", "width": 1.2, "color": "$accent"},
            })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_image_left_points(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 124 if spec.get("subtitle") else 110
    if spec.get("image"):
        els.append({
            "elementId": "left_img",
            "elementType": "image",
            "bounds": [48, top_y, 396, 332],
            "src": spec["image"],
            "fit": {"mode": "cover"},
        })
    if spec.get("image_caption"):
        els.append({
            "elementId": "left_img_cap",
            "elementType": "text",
            "bounds": [48, top_y + 340, 396, 22],
            "content": {"style": "$caption", "fontSize": 10, "text": str(spec["image_caption"]), "align": ["left", "top"]},
        })

    points = list(spec.get("points") or [])[:4]
    n = max(1, len(points))
    row_h = 360 / n
    for i, pt in enumerate(points):
        y = top_y + i * row_h
        ph = pt.get("heading", "") if isinstance(pt, dict) else str(pt)
        pb = pt.get("body", "") if isinstance(pt, dict) else ""
        els.append({
            "elementId": f"ip_num_{i+1}",
            "elementType": "text",
            "bounds": [472, y + 4, 34, 24],
            "content": {"style": "$heading", "fontSize": 15, "color": "$accent", "text": f"{i+1:02d}", "align": ["left", "top"], "wrap": False},
        })
        els.append({
            "elementId": f"ip_h_{i+1}",
            "elementType": "text",
            "bounds": [512, y + 4, 400, 24],
            "content": {"style": "$heading", "fontSize": 15, "text": ph, "align": ["left", "top"]},
        })
        if pb:
            els.append({
                "elementId": f"ip_b_{i+1}",
                "elementType": "text",
                "bounds": [512, y + 30, 400, max(22, row_h - 38)],
                "content": {"style": "$body", "fontSize": 12.5, "color": "$muted", "text": pb, "align": ["left", "top"]},
            })
        if i < n - 1:
            els.append({
                "elementId": f"ip_r_{i+1}",
                "elementType": "line",
                "bounds": [472, y + row_h - 6, 440, 1],
                "viewBox": [440, 1],
                "points": "0,0 440,0",
                "border": {"style": "solid", "width": 0.75, "color": "$line"},
            })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_quote_manifesto(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    dark = bool(spec.get("dark", True))
    acc_col = "$darkAccent" if dark else "$accent"
    els: list[dict[str, Any]] = [
        {
            "elementId": "manifesto_bar",
            "elementType": "shape",
            "bounds": [72, 140, 48, 4],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": acc_col},
        },
        {
            "elementId": "manifesto_text",
            "elementType": "text",
            "bounds": [72, 168, 816, 210],
            "content": {
                "style": "$coverTitle",
                "fontSize": int(spec.get("font_size", 34)),
                "lineHeight": 1.38,
                "color": "$darkText" if dark else "$text",
                "text": str(spec.get("quote") or spec.get("title") or ""),
                "align": ["left", "top"],
            },
        },
    ]
    if spec.get("attribution"):
        els.append({
            "elementId": "manifesto_attr",
            "elementType": "text",
            "bounds": [72, 406, 680, 28],
            "content": {
                "style": "$muted",
                "fontSize": 13,
                "color": acc_col,
                "text": f"—  {spec['attribution']}",
                "align": ["left", "middle"],
            },
        })
    els.append({
        "elementId": "footer_page",
        "elementType": "text",
        "bounds": [812, 504, 100, 18],
        "content": {"style": "$caption", "color": acc_col, "text": f"{page_num:02d} / {total_pages:02d}", "align": ["right", "middle"], "wrap": False},
    })
    return {"pageType": "content", "background": {"type": "solid", "color": "$darkBg" if dark else "$bg"}, "elements": els}


def _expand_closing_loop(spec: dict[str, Any], deck_meta: dict[str, Any]) -> dict[str, Any]:
    dark = bool(spec.get("dark", True))
    acc_col = "$darkAccent" if dark else "$accent"
    els: list[dict[str, Any]] = [
        {
            "elementId": "close_bar",
            "elementType": "shape",
            "bounds": [64, 136, 56, 4],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": acc_col},
        },
        {
            "elementId": "close_title",
            "elementType": "text",
            "bounds": [64, 160, 720, 76],
            "content": {
                "style": "$coverTitle",
                "fontSize": 38,
                "color": "$darkText" if dark else "$text",
                "text": str(spec.get("title") or "感谢聆听 · 敬请指正"),
                "align": ["left", "top"],
            },
        },
    ]
    if spec.get("subtitle"):
        els.append({
            "elementId": "close_sub",
            "elementType": "text",
            "bounds": [64, 246, 640, 56],
            "content": {"style": "$coverSub", "color": "#CBD5E1" if dark else "$muted", "text": str(spec["subtitle"]), "align": ["left", "top"]},
        })

    actions = list(spec.get("next_steps") or [])[:3]
    for i, act in enumerate(actions):
        y = 324 + i * 38
        els.append({
            "elementId": f"close_act_{i+1}",
            "elementType": "text",
            "bounds": [64, y, 680, 30],
            "content": {
                "style": "$body",
                "fontSize": 13.5,
                "color": "$darkText" if dark else "$text",
                "text": f"<p><span style=\"color:{acc_col};\"><strong>0{i+1}</strong></span>   {act}</p>",
                "align": ["left", "middle"],
            },
        })

    meta_parts = [str(spec.get(k)).strip() for k in ("org", "contact", "date") if spec.get(k)]
    if meta_parts:
        els.append({
            "elementId": "close_meta",
            "elementType": "text",
            "bounds": [64, 474, 720, 24],
            "content": {"style": "$muted", "fontSize": 11, "color": "#94A3B8" if dark else "$muted", "text": "   |   ".join(meta_parts), "align": ["left", "middle"]},
        })

    logo_rel = deck_meta.get("brand_logo_dark" if dark else "brand_logo_light")
    if logo_rel:
        els.append({
            "elementId": "close_logo",
            "elementType": "image",
            "bounds": [784, 466, 112, 28],
            "src": logo_rel,
            "fit": {"mode": "contain"},
        })

    return {"pageType": "final", "background": {"type": "solid", "color": "$darkBg" if dark else "$bg"}, "elements": els}


MACRO_REGISTRY = {
    "cover_editorial": lambda s, p, t, m: _expand_cover_editorial(s, m),
    "cover_split_image": lambda s, p, t, m: _expand_cover_split_image(s, m),
    "chapter_divider": _expand_chapter_divider,
    "toc_editorial": _expand_toc_editorial,
    "asymmetric_3_7": _expand_asymmetric_3_7,
    "kpi_editorial_row": _expand_kpi_editorial_row,
    "chart_left_insights": _expand_chart_left_insights,
    "two_col_compare": _expand_two_col_compare,
    "timeline_horizontal": _expand_timeline_horizontal,
    "table_three_line": _expand_table_three_line,
    "architecture_layers": _expand_architecture_layers,
    "image_left_points": _expand_image_left_points,
    "quote_manifesto": _expand_quote_manifesto,
    "closing_loop": lambda s, p, t, m: _expand_closing_loop(s, m),
}


def compile_blueprint_to_pptd(blueprint_path: Path, out_dir: Path) -> Path:
    """
    Compile a high-level deck blueprint YAML (using macros or raw elements)
    into a standard, self-contained .pptd v2 directory (deck.pptd + pages/*.page + media/).
    """
    bp, err = load_yaml_safe(blueprint_path)
    if err or not isinstance(bp, dict):
        raise ValueError(f"Invalid blueprint YAML: {err}")

    out_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = out_dir / "pages"
    media_dir = out_dir / "media"
    pages_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    theme_id = str(bp.get("theme_id") or "editorial_ink_green")
    theme_block = build_pptd_theme_block(theme_id)
    if isinstance(bp.get("theme_override"), dict):
        for k, v in bp["theme_override"].items():
            if isinstance(v, dict) and isinstance(theme_block.get(k), dict):
                theme_block[k].update(v)

    themes_all = load_themes()
    deck_meta: dict[str, Any] = {
        "footer_text": str(bp.get("footer_text") or "").strip(),
        "is_dark_theme": (themes_all.get(theme_id, {}).get("mode") == "dark"),
    }

    # Optional Opt-In brand VI logo copy into media/
    brand_id = str(bp.get("brand_id") or "").strip()
    if bp.get("use_brand_logo") and brand_id:
        from ..shared.brand_vi import BRANDS_DIR, resolve_brand
        entry = resolve_brand(brand_id)
        if entry:
            for key, dest_key in [("logo_light_bg", "brand_logo_light"), ("logo_dark_bg", "brand_logo_dark")]:
                rel = entry.get(key)
                if rel and (BRANDS_DIR / rel).exists():
                    dst = media_dir / Path(rel).name
                    shutil.copy2(BRANDS_DIR / rel, dst)
                    deck_meta[dest_key] = f"media/{dst.name}"

    slides_in = list(bp.get("slides") or [])
    total = len(slides_in)
    page_refs: list[str] = []

    for idx, slide_spec in enumerate(slides_in, start=1):
        # Copy any referenced external local images into media/
        spec_copy = dict(slide_spec)
        if spec_copy.get("image"):
            src_img = Path(str(spec_copy["image"]))
            if not src_img.is_absolute():
                # Resolve relative to blueprint or curated_media
                c1 = blueprint_path.parent / src_img
                c2 = SKILL_ROOT / "assets" / "curated_media" / src_img
                src_img = c1 if c1.exists() else c2
            if src_img.exists():
                dst_img = media_dir / src_img.name
                if not dst_img.exists():
                    shutil.copy2(src_img, dst_img)
                spec_copy["image"] = f"media/{dst_img.name}"

        macro = spec_copy.get("macro")
        if macro and macro in MACRO_REGISTRY:
            page_obj = MACRO_REGISTRY[macro](spec_copy, idx, total, deck_meta)
        elif "elements" in spec_copy:
            page_obj = {
                "pageType": spec_copy.get("pageType", "content"),
                "background": spec_copy.get("background", {"type": "solid", "color": "$bg"}),
                "elements": spec_copy["elements"],
            }
        else:
            raise ValueError(f"Slide {idx} must specify a valid 'macro' or raw 'elements'")

        if spec_copy.get("notes"):
            page_obj["notes"] = str(spec_copy["notes"])

        slug = str(spec_copy.get("slug") or page_obj.get("pageType") or "slide")
        fname = f"{idx:02d}_{slug}.page"
        (pages_dir / fname).write_text(dump_yaml_clean(page_obj), encoding="utf-8")
        page_refs.append(f"pages/{fname}")

    pptd_obj: dict[str, Any] = {
        "version": "v2",
        "title": str(bp.get("title") or "未命名演示文稿"),
        "size": list(bp.get("size") or [960, 540]),
        "themeId": theme_id,
        "theme": theme_block,
        "pages": page_refs,
    }
    if brand_id:
        pptd_obj["brandId"] = brand_id
    entry_path = out_dir / "deck.pptd"
    entry_path.write_text(dump_yaml_clean(pptd_obj), encoding="utf-8")
    return entry_path
