#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lightweight, Transparent Layout Variants for the 5 Portal Macros in byd-ppt-maker.
- Keeps skeleton_expander.py lean while giving Cover, TOC, Chapter, Timeline, and Closing
  distinct architectural compositions with zero hidden magic.
- Every resolved variant is recorded transparently into deck_meta["resolved_variants"].
- All variants use dynamic theme tokens ($bg, $darkBg, $darkAccent, $primary, $text, $muted)
  so both light and dark themes + `patch theme` stay 100% WCAG-clean.
"""
from __future__ import annotations

from typing import Any, Callable

# 5 transparent theme layout profiles (each theme declares its default in themes.json;
# explicit `variant:` on any slide always takes precedence).
LAYOUT_PROFILES: dict[str, dict[str, str]] = {
    "classic": {
        "cover_split_image": "split_overlay",
        "toc_editorial": "split_list",
        "chapter_divider": "classic_line",
        "timeline_horizontal": "horizontal",
        "closing_loop": "action_list",
    },
    "editorial": {
        "cover_split_image": "top_bottom_editorial",
        "toc_editorial": "grid_cards",
        "chapter_divider": "split_panel",
        "timeline_horizontal": "horizontal",
        "closing_loop": "split_summary",
    },
    "poster": {
        "cover_split_image": "center_poster",
        "toc_editorial": "columns",
        "chapter_divider": "center_minimal",
        "timeline_horizontal": "vertical_steps",
        "closing_loop": "center_signoff",
    },
    "split": {
        "cover_split_image": "left_solid_split",
        "toc_editorial": "dark_split",
        "chapter_divider": "split_panel",
        "timeline_horizontal": "horizontal",
        "closing_loop": "split_summary",
    },
    "showcase": {
        "cover_split_image": "left_solid_split",
        "toc_editorial": "dark_split",
        "chapter_divider": "bottom_band",
        "timeline_horizontal": "horizontal",
        "closing_loop": "banner_echo",
    },
}

ALLOWED_VARIANTS: dict[str, tuple[str, ...]] = {
    "cover_split_image": ("split_overlay", "top_bottom_editorial", "left_solid_split", "center_poster"),
    "toc_editorial": ("split_list", "grid_cards", "columns", "dark_split"),
    "chapter_divider": ("classic_line", "split_panel", "center_minimal", "bottom_band"),
    "timeline_horizontal": ("horizontal", "vertical_steps"),
    "closing_loop": ("action_list", "center_signoff", "split_summary", "banner_echo"),
}


def resolve_macro_variant(
    macro_name: str,
    spec: dict[str, Any],
    deck_meta: dict[str, Any],
) -> str:
    """Resolve effective variant (explicit > content-safe profile > classic) and record transparently."""
    allowed = ALLOWED_VARIANTS.get(macro_name, ())
    profile = str(deck_meta.get("layout_profile") or "classic").strip().lower()
    prof_map = LAYOUT_PROFILES.get(profile, LAYOUT_PROFILES["classic"])
    default_v = prof_map.get(macro_name, allowed[0] if allowed else "")

    raw_v = str(spec.get("variant") or "").strip().lower()
    explicit = False
    if raw_v and raw_v != "auto":
        if raw_v in allowed:
            chosen = raw_v
            explicit = True
        else:
            sw = deck_meta.get("style_warnings")
            if isinstance(sw, list):
                sw.append(
                    f"Page {deck_meta.get('_cur_page', '?')} ({macro_name}): unknown variant '{raw_v}', "
                    f"using '{default_v}' (supported: {', '.join(allowed)})"
                )
            chosen = default_v
    else:
        chosen = default_v
        # Never let an implicit theme layout_profile silently discard user-supplied slide content.
        if macro_name == "cover_split_image":
            if spec.get("status_line") and chosen != "split_overlay":
                chosen = "split_overlay"
        elif macro_name == "chapter_divider":
            if spec.get("items") and chosen != "split_panel":
                chosen = "split_panel"
            elif spec.get("cutout") and not spec.get("image"):
                chosen = "classic_line"
            elif spec.get("image") and chosen in ("split_panel", "center_minimal"):
                chosen = "bottom_band"
        elif macro_name == "closing_loop":
            if spec.get("next_steps") and chosen in ("center_signoff", "banner_echo"):
                use_dark = bool(spec["dark"]) if "dark" in spec else bool(deck_meta.get("is_dark_theme", False))
                chosen = "action_list" if use_dark else "split_summary"

    # Resolve capability fallbacks up front so resolved_variants always reports the actual rendered variant.
    if macro_name == "chapter_divider" and chosen == "bottom_band" and not spec.get("image"):
        chosen = "split_panel"
    elif macro_name == "toc_editorial" and chosen == "columns" and len(spec.get("items") or []) > 5:
        chosen = "grid_cards"
    elif macro_name == "closing_loop" and chosen == "banner_echo" and not (spec.get("image") or deck_meta.get("cover_image")):
        chosen = "split_summary"

    _ = explicit
    deck_meta["_last_variant"] = chosen
    rv = deck_meta.setdefault("resolved_variants", [])
    rv.append({"page": int(deck_meta.get("_cur_page") or 0), "macro": macro_name, "variant": chosen})
    return chosen


def _append_cover_logo(
    els: list[dict[str, Any]],
    deck_meta: dict[str, Any],
    on_dark_corner: bool,
    y_override: float | None = None,
    right_x: float | None = None,
) -> None:
    logo_rel = deck_meta.get("brand_logo_dark" if on_dark_corner else "brand_logo_light")
    if logo_rel:
        logo_bounds = list(deck_meta.get("brand_logo_bounds") or [808, 32, 104, 30])
        if right_x is not None:
            logo_bounds[0] = round(float(right_x) - float(logo_bounds[2]), 1)
        if y_override is not None:
            logo_bounds[1] = float(y_override)
        els.append({
            "elementId": "cover_logo",
            "elementType": "image",
            "bounds": logo_bounds,
            "src": logo_rel,
            "fit": {"mode": "contain"},
        })


# =============================================================================
# 1. COVER VARIANTS (top_bottom_editorial | left_solid_split | center_poster)
# =============================================================================

def expand_cover_variant(
    variant: str,
    spec: dict[str, Any],
    deck_meta: dict[str, Any],
    balance_title: Callable[[str, float, float], str],
) -> dict[str, Any] | None:
    if variant == "split_overlay":
        return None

    img = spec.get("image")
    is_dark = bool(spec.get("dark", False)) or bool(deck_meta.get("is_dark_theme", False))
    kicker_txt = str(spec.get("kicker") or spec.get("tag") or "").strip()
    title_txt = str(spec.get("title") or "演示文稿标题")
    sub_txt = str(spec.get("subtitle") or "").strip()
    meta_parts = [str(spec.get(k)).strip() for k in ("org", "author", "date") if spec.get(k)]
    meta_str = "   |   ".join(meta_parts)

    if variant == "top_bottom_editorial":
        bg_col = "$darkBg" if is_dark else "$bg"
        txt_col = "$darkText" if is_dark else "$text"
        pri_col = "$darkAccent" if is_dark else "$primary"
        mut_col = "$darkMuted" if is_dark else "$muted"
        els: list[dict[str, Any]] = [
            {
                "elementId": "cover_accent_bar",
                "elementType": "shape",
                "bounds": [48, 36, 42, 4],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": pri_col},
            }
        ]
        if kicker_txt:
            els.append({
                "elementId": "cover_kicker",
                "elementType": "text",
                "bounds": [102, 28, 480, 20],
                "content": {
                    "style": "$kicker",
                    "fontSize": 10.5,
                    "color": pri_col,
                    "text": kicker_txt.upper(),
                    "align": ["left", "middle"],
                },
            })
        has_logo = bool(deck_meta.get("brand_logo_dark" if is_dark else "brand_logo_light"))
        _append_cover_logo(els, deck_meta, on_dark_corner=is_dark)
        if meta_str and not has_logo:
            els.append({
                "elementId": "cover_meta",
                "elementType": "text",
                "bounds": [600, 28, 312, 20],
                "content": {"style": "$muted", "fontSize": 10.5, "color": mut_col, "text": meta_str, "align": ["right", "middle"]},
            })
        t_fs = min(40, int(spec.get("title_size", 38)))
        els.append({
            "elementId": "cover_title",
            "elementType": "text",
            "bounds": [48, 68, 864, 82],
            "content": {
                "style": "$coverTitle",
                "fontSize": t_fs,
                "color": txt_col,
                "text": balance_title(title_txt, float(t_fs), 864.0),
                "align": ["left", "top"],
            },
        })
        if sub_txt:
            els.append({
                "elementId": "cover_sub",
                "elementType": "text",
                "bounds": [48, 156, 740, 38],
                "content": {"style": "$coverSub", "fontSize": 14.5, "color": mut_col, "text": sub_txt, "align": ["left", "top"]},
            })
        els.append({
            "elementId": "cover_rule",
            "elementType": "line",
            "bounds": [48, 206, 864, 2],
            "viewBox": [864, 2],
            "points": "0,1 864,1",
            "border": {"style": "solid", "width": 1.0, "color": "$line"},
        })
        if img:
            els.append({
                "elementId": "cover_banner",
                "elementType": "image",
                "bounds": [48, 224, 864, 274],
                "src": img,
                "fit": {"mode": "cover"},
            })
        else:
            els.append({
                "elementId": "cover_banner_placeholder",
                "elementType": "shape",
                "bounds": [48, 224, 864, 274],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$surface"},
            })
        if meta_str and has_logo:
            els.append({
                "elementId": "cover_meta",
                "elementType": "text",
                "bounds": [48, 506, 864, 20],
                "content": {"style": "$muted", "fontSize": 10.5, "color": mut_col, "text": meta_str, "align": ["left", "middle"]},
            })
        return {"pageType": "cover", "background": {"type": "solid", "color": bg_col}, "elements": els}

    if variant == "left_solid_split":
        els = [
            {
                "elementId": "cover_left_panel",
                "elementType": "shape",
                "bounds": [0, 0, 412, 540],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkBg"},
            }
        ]
        if img:
            els.append({
                "elementId": "cover_right_img",
                "elementType": "image",
                "bounds": [412, 0, 548, 540],
                "src": img,
                "fit": {"mode": "cover"},
            })
        else:
            els.append({
                "elementId": "cover_right_panel",
                "elementType": "shape",
                "bounds": [412, 0, 548, 540],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$surface"},
            })
        _append_cover_logo(els, deck_meta, on_dark_corner=is_dark)
        els.append({
            "elementId": "cover_accent_bar",
            "elementType": "shape",
            "bounds": [48, 84, 38, 4],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$darkAccent"},
        })
        if kicker_txt:
            els.append({
                "elementId": "cover_kicker",
                "elementType": "text",
                "bounds": [48, 102, 320, 22],
                "content": {
                    "style": "$kicker",
                    "fontSize": 10.5,
                    "color": "$darkAccent",
                    "text": kicker_txt.upper(),
                    "align": ["left", "middle"],
                },
            })
        t_fs = min(36, int(spec.get("title_size", 34)))
        els.append({
            "elementId": "cover_title",
            "elementType": "text",
            "bounds": [48, 144, 320, 166],
            "content": {
                "style": "$coverTitle",
                "fontSize": t_fs,
                "color": "$darkText",
                "lineHeight": 1.24,
                "text": balance_title(title_txt, float(t_fs), 320.0),
                "align": ["left", "top"],
            },
        })
        if sub_txt:
            els.append({
                "elementId": "cover_sub",
                "elementType": "text",
                "bounds": [48, 326, 316, 72],
                "content": {
                    "style": "$coverSub",
                    "fontSize": 13.5,
                    "color": "$darkMuted",
                    "lineHeight": 1.5,
                    "text": sub_txt,
                    "align": ["left", "top"],
                },
            })
        if meta_str:
            els.append({
                "elementId": "cover_rule",
                "elementType": "line",
                "bounds": [48, 444, 316, 2],
                "viewBox": [316, 2],
                "points": "0,1 316,1",
                "border": {"style": "solid", "width": 0.75, "color": "#FFFFFF44"},
            })
            els.append({
                "elementId": "cover_meta",
                "elementType": "text",
                "bounds": [48, 460, 316, 26],
                "content": {"style": "$muted", "fontSize": 11, "color": "$darkMuted", "text": meta_str, "align": ["left", "middle"]},
            })
        return {"pageType": "cover", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    if variant == "center_poster":
        bg_col = "$darkBg" if is_dark else "$bg"
        txt_col = "$darkText" if is_dark else "$text"
        pri_col = "$darkAccent" if is_dark else "$primary"
        mut_col = "$darkMuted" if is_dark else "$muted"
        bg: dict[str, Any] = {"type": "image", "src": img, "fit": {"mode": "cover"}} if img else {"type": "solid", "color": bg_col}
        els = []
        if img:
            els.append({
                "elementId": "cover_wash",
                "elementType": "shape",
                "bounds": [0, 0, 960, 540],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": bg_col, "alpha": 0.85},
            })
        els.extend([
            {
                "elementId": "cover_frame_outer",
                "elementType": "shape",
                "bounds": [36, 32, 888, 476],
                "shapeName": "rect",
                "fill": {"type": "none"},
                "border": {"style": "solid", "width": 1.2, "color": pri_col},
            },
            {
                "elementId": "cover_frame_inner",
                "elementType": "shape",
                "bounds": [44, 40, 872, 460],
                "shapeName": "rect",
                "fill": {"type": "none"},
                "border": {"style": "solid", "width": 0.5, "color": "$line"},
            },
        ])
        _append_cover_logo(els, deck_meta, on_dark_corner=is_dark, y_override=54.0, right_x=896.0)
        if kicker_txt:
            els.append({
                "elementId": "cover_kicker",
                "elementType": "text",
                "bounds": [160, 114, 640, 24],
                "content": {
                    "style": "$kicker",
                    "fontSize": 11,
                    "color": pri_col,
                    "letterSpacing": 2.0,
                    "text": f"—  {kicker_txt.upper()}  —",
                    "align": ["center", "middle"],
                },
            })
        t_fs = min(42, int(spec.get("title_size", 40)))
        els.append({
            "elementId": "cover_title",
            "elementType": "text",
            "bounds": [110, 158, 740, 126],
            "content": {
                "style": "$coverTitle",
                "fontSize": t_fs,
                "color": txt_col,
                "lineHeight": 1.24,
                "text": balance_title(title_txt, float(t_fs), 740.0),
                "align": ["center", "middle"],
            },
        })
        els.append({
            "elementId": "cover_divider",
            "elementType": "shape",
            "bounds": [440, 302, 80, 3],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": pri_col},
        })
        if sub_txt:
            els.append({
                "elementId": "cover_sub",
                "elementType": "text",
                "bounds": [170, 324, 620, 48],
                "content": {
                    "style": "$coverSub",
                    "fontSize": 15,
                    "color": mut_col,
                    "lineHeight": 1.45,
                    "text": sub_txt,
                    "align": ["center", "middle"],
                },
            })
        if meta_str:
            els.append({
                "elementId": "cover_meta",
                "elementType": "text",
                "bounds": [200, 428, 560, 24],
                "content": {"style": "$muted", "fontSize": 11.5, "color": mut_col, "text": meta_str, "align": ["center", "middle"]},
            })
        return {"pageType": "cover", "background": bg, "elements": els}

    return None


# =============================================================================
# 2. CHAPTER DIVIDER VARIANTS (split_panel | center_minimal | bottom_band)
# =============================================================================

def expand_chapter_variant(
    variant: str,
    spec: dict[str, Any],
    page_num: int,
    total_pages: int,
    deck_meta: dict[str, Any],
    balance_title: Callable[[str, float, float], str],
) -> dict[str, Any] | None:
    if variant == "classic_line":
        return None

    img = spec.get("image")
    # Graceful fallback: bottom_band needs a hero photo; without image, use split_panel
    if variant == "bottom_band" and not img:
        variant = "split_panel"

    num = str(spec.get("number") or "01").zfill(2)
    title_txt = str(spec.get("title") or "章节标题")
    sub_txt = str(spec.get("subtitle") or "").strip()
    is_dark = bool(deck_meta.get("is_dark_theme", False))
    txt_col = "$darkText" if is_dark else "$text"
    pri_col = "$darkAccent" if is_dark else "$primary"
    mut_col = "$darkMuted" if is_dark else "$muted"

    if variant == "split_panel":
        raw_guide_items = list(spec.get("items") or [])
        if len(raw_guide_items) > 4:
            deck_meta.setdefault("truncated_warnings", []).append(
                f"P{page_num} (chapter_divider/split_panel): items truncated from {len(raw_guide_items)} to 4"
            )
        guide_items = raw_guide_items[:4]
        has_right_detail = bool(guide_items or spec.get("cutout"))
        els: list[dict[str, Any]] = [
            {
                "elementId": "chapter_left_panel",
                "elementType": "shape",
                "bounds": [0, 0, 336, 540],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkBg"},
            },
            {
                "elementId": "chapter_kicker",
                "elementType": "text",
                "bounds": [48, 72, 240, 22],
                "content": {
                    "style": "$kicker",
                    "fontSize": 11,
                    "color": "$darkAccent",
                    "letterSpacing": 1.5,
                    "text": f"CHAPTER {num}",
                    "align": ["left", "middle"],
                },
            },
            {
                "elementId": "chapter_num",
                "elementType": "text",
                "bounds": [44, 148, 248, 152],
                "content": {
                    "style": "$bigNum",
                    "fontSize": 116,
                    "color": "$darkText",
                    "lineHeight": 1.0,
                    "text": num,
                    "align": ["left", "top"],
                    "wrap": False,
                },
            },
            {
                "elementId": "chapter_bar",
                "elementType": "shape",
                "bounds": [48, 326, 48, 4],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkAccent"},
            },
        ]
        # Avoid rendering subtitle twice: show on left dark panel only when right panel holds items/cutout.
        if sub_txt and has_right_detail:
            els.append({
                "elementId": "chapter_left_note",
                "elementType": "text",
                "bounds": [48, 348, 240, 82],
                "content": {
                    "style": "$body",
                    "fontSize": 12.5,
                    "color": "$darkMuted",
                    "lineHeight": 1.55,
                    "text": sub_txt,
                    "align": ["left", "top"],
                },
            })
        els.append({
            "elementId": "chapter_title",
            "elementType": "text",
            "bounds": [392, 136, 512, 96],
            "content": {
                "style": "$coverTitle",
                "fontSize": 32,
                "color": txt_col,
                "lineHeight": 1.24,
                "text": balance_title(title_txt, 32.0, 512.0),
                "align": ["left", "top"],
            },
        })
        els.append({
            "elementId": "chapter_rule",
            "elementType": "line",
            "bounds": [392, 248, 512, 2],
            "viewBox": [512, 2],
            "points": "0,1 512,1",
            "border": {"style": "solid", "width": 1.0, "color": "$line"},
        })
        if guide_items:
            els.append({
                "elementId": "chapter_guide_lbl",
                "elementType": "text",
                "bounds": [392, 268, 240, 20],
                "content": {"style": "$kicker", "fontSize": 11, "color": pri_col, "text": "本篇章核心导览", "align": ["left", "middle"]},
            })
            for gi, g_item in enumerate(guide_items):
                g_txt = g_item.get("title", str(g_item)) if isinstance(g_item, dict) else str(g_item)
                els.append({
                    "elementId": f"chapter_guide_{gi+1}",
                    "elementType": "text",
                    "bounds": [392, 302 + gi * 42, 512, 34],
                    "content": {
                        "style": "$body",
                        "fontSize": 14,
                        "color": txt_col,
                        "text": f"<strong style='color:{pri_col}'>{int(num) if num.isdigit() else num}.{gi+1}</strong>   {g_txt}",
                        "align": ["left", "middle"],
                    },
                })
        elif spec.get("cutout"):
            els.append({
                "elementId": "chapter_cutout",
                "elementType": "image",
                "bounds": [548, 268, 240, 210],
                "src": spec["cutout"],
                "fit": {"mode": "contain"},
            })
        elif sub_txt:
            els.append({
                "elementId": "chapter_sub",
                "elementType": "text",
                "bounds": [392, 274, 512, 84],
                "content": {"style": "$coverSub", "fontSize": 15, "color": mut_col, "lineHeight": 1.5, "text": sub_txt, "align": ["left", "top"]},
            })
        els.append({
            "elementId": "footer_page",
            "elementType": "text",
            "bounds": [812, 504, 100, 18],
            "content": {"style": "$caption", "color": mut_col, "text": f"{page_num:02d} / {total_pages:02d}", "align": ["right", "middle"], "wrap": False},
        })
        return {"pageType": "chapter", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    if variant == "center_minimal":
        els = [
            {
                "elementId": "chapter_left_rule",
                "elementType": "line",
                "bounds": [180, 152, 224, 2],
                "viewBox": [224, 2],
                "points": "0,1 224,1",
                "border": {"style": "solid", "width": 1.2, "color": pri_col},
            },
            {
                "elementId": "chapter_num",
                "elementType": "text",
                "bounds": [414, 110, 132, 82],
                "content": {
                    "style": "$bigNum",
                    "fontSize": 68,
                    "color": pri_col,
                    "lineHeight": 1.0,
                    "text": num,
                    "align": ["center", "middle"],
                    "wrap": False,
                },
            },
            {
                "elementId": "chapter_right_rule",
                "elementType": "line",
                "bounds": [556, 152, 224, 2],
                "viewBox": [224, 2],
                "points": "0,1 224,1",
                "border": {"style": "solid", "width": 1.2, "color": pri_col},
            },
            {
                "elementId": "chapter_kicker",
                "elementType": "text",
                "bounds": [220, 198, 520, 26],
                "content": {
                    "style": "$kicker",
                    "fontSize": 13,
                    "color": pri_col,
                    "letterSpacing": 2.4,
                    "text": f"CHAPTER {num}",
                    "align": ["center", "middle"],
                },
            },
            {
                "elementId": "chapter_title",
                "elementType": "text",
                "bounds": [110, 238, 740, 92],
                "content": {
                    "style": "$coverTitle",
                    "fontSize": 36,
                    "color": txt_col,
                    "lineHeight": 1.24,
                    "text": balance_title(title_txt, 36.0, 740.0),
                    "align": ["center", "middle"],
                },
            },
            {
                "elementId": "chapter_bot_line",
                "elementType": "line",
                "bounds": [380, 404, 200, 2],
                "viewBox": [200, 2],
                "points": "0,1 200,1",
                "border": {"style": "solid", "width": 1.2, "color": "$line"},
            },
            {
                "elementId": "footer_page",
                "elementType": "text",
                "bounds": [812, 504, 100, 18],
                "content": {"style": "$caption", "color": mut_col, "text": f"{page_num:02d} / {total_pages:02d}", "align": ["right", "middle"], "wrap": False},
            },
        ]
        if sub_txt:
            els.append({
                "elementId": "chapter_sub",
                "elementType": "text",
                "bounds": [180, 338, 600, 44],
                "content": {"style": "$coverSub", "fontSize": 15, "color": mut_col, "lineHeight": 1.45, "text": sub_txt, "align": ["center", "middle"]},
            })
        return {"pageType": "chapter", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    if variant == "bottom_band":
        els = [
            {
                "elementId": "chapter_hero_img",
                "elementType": "image",
                "bounds": [0, 0, 960, 344],
                "src": img,
                "fit": {"mode": "cover"},
            },
            {
                "elementId": "chapter_band",
                "elementType": "shape",
                "bounds": [0, 344, 960, 196],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkBg"},
            },
            {
                "elementId": "chapter_accent_rule",
                "elementType": "shape",
                "bounds": [0, 344, 960, 4],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkAccent"},
            },
            {
                "elementId": "chapter_num",
                "elementType": "text",
                "bounds": [48, 374, 132, 112],
                "content": {
                    "style": "$bigNum",
                    "fontSize": 80,
                    "color": "$darkAccent",
                    "lineHeight": 1.0,
                    "text": num,
                    "align": ["left", "middle"],
                    "wrap": False,
                },
            },
            {
                "elementId": "chapter_vbar",
                "elementType": "shape",
                "bounds": [194, 386, 2, 92],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "#FFFFFF33"},
            },
            {
                "elementId": "chapter_title",
                "elementType": "text",
                "bounds": [224, 378, 680, 56],
                "content": {
                    "style": "$coverTitle",
                    "fontSize": 28,
                    "color": "$darkText",
                    "lineHeight": 1.2,
                    "text": title_txt,
                    "align": ["left", "middle"],
                },
            },
            {
                "elementId": "footer_page",
                "elementType": "text",
                "bounds": [812, 504, 100, 18],
                "content": {"style": "$caption", "color": "$darkAccent", "text": f"{page_num:02d} / {total_pages:02d}", "align": ["right", "middle"], "wrap": False},
            },
        ]
        if sub_txt:
            els.append({
                "elementId": "chapter_sub",
                "elementType": "text",
                "bounds": [224, 440, 660, 42],
                "content": {"style": "$coverSub", "fontSize": 14.5, "color": "$darkMuted", "lineHeight": 1.45, "text": sub_txt, "align": ["left", "top"]},
            })
        return {"pageType": "chapter", "background": {"type": "solid", "color": "$darkBg"}, "elements": els}

    return None


# =============================================================================
# 3. TOC VARIANTS (grid_cards | columns | dark_split)
# =============================================================================

def expand_toc_variant(
    variant: str,
    spec: dict[str, Any],
    items: list[Any],
    page_num: int,
    total_pages: int,
    deck_meta: dict[str, Any],
    header_and_footer: Callable[..., list[dict[str, Any]]],
    strip_index: Callable[[str], str],
) -> dict[str, Any] | None:
    if variant == "split_list":
        return None

    n = max(1, len(items))
    # Columns work best for 2-5 items; gracefully switch to grid_cards for 6 items
    if variant == "columns" and n > 5:
        variant = "grid_cards"

    is_dark = bool(deck_meta.get("is_dark_theme", False))
    txt_col = "$darkText" if is_dark else "$text"
    pri_col = "$darkAccent" if is_dark else "$primary"
    mut_col = "$darkMuted" if is_dark else "$muted"

    hdr_spec = dict(spec)
    if not hdr_spec.get("title") and hdr_spec.get("toc_heading"):
        hdr_spec["title"] = hdr_spec["toc_heading"]
    if not hdr_spec.get("subtitle") and hdr_spec.get("toc_desc"):
        hdr_spec["subtitle"] = hdr_spec["toc_desc"]

    if variant == "grid_cards":
        els = header_and_footer(hdr_spec, page_num, total_pages, deck_meta, dark=is_dark)
        cols = 2 if n <= 4 else 3
        rows = (n + cols - 1) // cols
        gap_x, gap_y = 18.0, 18.0
        top_y = 126.0 if hdr_spec.get("subtitle") else 112.0
        avail_h = 482.0 - top_y
        cw = (864.0 - gap_x * (cols - 1)) / cols
        ch = (avail_h - gap_y * (rows - 1)) / rows
        for i, item in enumerate(items):
            r, c = divmod(i, cols)
            x = 48.0 + c * (cw + gap_x)
            y = top_y + r * (ch + gap_y)
            it_title = strip_index(item.get("title", "") if isinstance(item, dict) else str(item))
            it_desc = (item.get("desc", "") if isinstance(item, dict) else "").strip()
            els.extend([
                {
                    "elementId": f"toc_card_{i+1}",
                    "elementType": "shape",
                    "bounds": [x, y, cw, ch],
                    "shapeName": "rect",
                    "fill": {"type": "solid", "color": "$surface"},
                },
                {
                    "elementId": f"toc_top_{i+1}",
                    "elementType": "shape",
                    "bounds": [x, y, cw, 3.5],
                    "shapeName": "rect",
                    "fill": {"type": "solid", "color": pri_col},
                },
                {
                    "elementId": f"toc_num_{i+1}",
                    "elementType": "text",
                    "bounds": [x + 22, y + 18, 90, 48],
                    "content": {
                        "style": "$bigNum",
                        "fontSize": 38 if rows == 2 else 34,
                        "color": pri_col,
                        "lineHeight": 1.0,
                        "text": f"{i+1:02d}",
                        "align": ["left", "top"],
                        "wrap": False,
                    },
                },
                {
                    "elementId": f"toc_t_{i+1}",
                    "elementType": "text",
                    "bounds": [x + 22, y + 72, cw - 44, 32],
                    "content": {"style": "$heading", "fontSize": 18 if cols == 2 else 16, "color": txt_col, "text": it_title, "align": ["left", "top"]},
                },
            ])
            if it_desc:
                els.append({
                    "elementId": f"toc_d_{i+1}",
                    "elementType": "text",
                    "bounds": [x + 22, y + 108, cw - 44, max(24.0, ch - 122.0)],
                    "content": {"style": "$muted", "fontSize": 12, "color": mut_col, "lineHeight": 1.45, "text": it_desc, "align": ["left", "top"]},
                })
        return {"pageType": "table_of_contents", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    if variant == "columns":
        els = header_and_footer(hdr_spec, page_num, total_pages, deck_meta, dark=is_dark)
        top_y = 138.0 if hdr_spec.get("subtitle") else 126.0
        els.append({
            "elementId": "toc_top_rule",
            "elementType": "line",
            "bounds": [48, top_y, 864, 2],
            "viewBox": [864, 2],
            "points": "0,1 864,1",
            "border": {"style": "solid", "width": 1.5, "color": pri_col},
        })
        col_w = 864.0 / n
        for i, item in enumerate(items):
            x = 48.0 + i * col_w
            pad_l = 0.0 if i == 0 else 16.0
            inner_w = col_w - pad_l - (14.0 if i < n - 1 else 0.0)
            it_title = strip_index(item.get("title", "") if isinstance(item, dict) else str(item))
            it_desc = (item.get("desc", "") if isinstance(item, dict) else "").strip()
            els.extend([
                {
                    "elementId": f"toc_num_{i+1}",
                    "elementType": "text",
                    "bounds": [x + pad_l, top_y + 24, inner_w, 72],
                    "content": {
                        "style": "$bigNum",
                        "fontSize": 54 if n <= 4 else 46,
                        "color": pri_col,
                        "lineHeight": 1.0,
                        "text": f"{i+1:02d}",
                        "align": ["left", "top"],
                        "wrap": False,
                    },
                },
                {
                    "elementId": f"toc_t_{i+1}",
                    "elementType": "text",
                    "bounds": [x + pad_l, top_y + 110, inner_w, 48],
                    "content": {"style": "$heading", "fontSize": 17 if n <= 4 else 15.5, "color": txt_col, "lineHeight": 1.3, "text": it_title, "align": ["left", "top"]},
                },
            ])
            if it_desc:
                els.append({
                    "elementId": f"toc_d_{i+1}",
                    "elementType": "text",
                    "bounds": [x + pad_l, top_y + 166, inner_w, 170],
                    "content": {"style": "$muted", "fontSize": 12.5, "color": mut_col, "lineHeight": 1.55, "text": it_desc, "align": ["left", "top"]},
                })
            if i < n - 1:
                els.append({
                    "elementId": f"toc_vsep_{i+1}",
                    "elementType": "line",
                    "bounds": [x + col_w - 2, top_y + 24, 2, 290],
                    "viewBox": [2, 290],
                    "points": "1,0 1,290",
                    "border": {"style": "solid", "width": 0.75, "color": "$line"},
                })
        return {"pageType": "table_of_contents", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    if variant == "dark_split":
        els = [
            {
                "elementId": "toc_left_panel",
                "elementType": "shape",
                "bounds": [0, 0, 324, 540],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkBg"},
            },
            *(
                [{
                    "elementId": "toc_split_rule",
                    "elementType": "line",
                    "bounds": [324, 0, 2, 540],
                    "viewBox": [2, 540],
                    "points": "1,0 1,540",
                    "border": {"style": "solid", "width": 1.0, "color": "$line"},
                }] if is_dark else []
            ),
            {
                "elementId": "toc_left_bar",
                "elementType": "shape",
                "bounds": [48, 84, 36, 4],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkAccent"},
            },
            {
                "elementId": "toc_kicker",
                "elementType": "text",
                "bounds": [48, 102, 232, 22],
                "content": {
                    "style": "$kicker",
                    "fontSize": 11,
                    "color": "$darkAccent",
                    "letterSpacing": 1.5,
                    "text": str(spec.get("section") or spec.get("kicker") or "CONTENTS").upper(),
                    "align": ["left", "middle"],
                },
            },
            {
                "elementId": "toc_label",
                "elementType": "text",
                "bounds": [48, 144, 236, 118],
                "content": {
                    "style": "$coverTitle",
                    "fontSize": 30,
                    "color": "$darkText",
                    "lineHeight": 1.28,
                    "text": str(spec.get("toc_heading") or spec.get("title") or "目录总览"),
                    "align": ["left", "top"],
                },
            },
        ]
        if spec.get("toc_desc"):
            els.append({
                "elementId": "toc_desc",
                "elementType": "text",
                "bounds": [48, 280, 232, 128],
                "content": {"style": "$body", "fontSize": 12.5, "color": "$darkMuted", "lineHeight": 1.55, "text": str(spec["toc_desc"]), "align": ["left", "top"]},
            })
        top_y = 76.0
        avail_h = 408.0
        row_h = min(92.0, avail_h / n)
        for i, item in enumerate(items):
            y = top_y + i * row_h
            it_title = strip_index(item.get("title", "") if isinstance(item, dict) else str(item))
            it_desc = (item.get("desc", "") if isinstance(item, dict) else "").strip()
            els.extend([
                {
                    "elementId": f"toc_num_{i+1}",
                    "elementType": "text",
                    "bounds": [376, y + 8, 64, 42],
                    "content": {
                        "style": "$bigNum",
                        "fontSize": 30 if n <= 5 else 26,
                        "color": pri_col,
                        "lineHeight": 1.0,
                        "text": f"{i+1:02d}",
                        "align": ["left", "top"],
                        "wrap": False,
                    },
                },
                {
                    "elementId": f"toc_t_{i+1}",
                    "elementType": "text",
                    "bounds": [452, y + 8, 460, 28],
                    "content": {"style": "$heading", "fontSize": 16.5, "color": txt_col, "text": it_title, "align": ["left", "top"]},
                },
            ])
            if it_desc:
                els.append({
                    "elementId": f"toc_d_{i+1}",
                    "elementType": "text",
                    "bounds": [452, y + 38, 460, max(22.0, row_h - 46.0)],
                    "content": {"style": "$muted", "fontSize": 12, "color": mut_col, "text": it_desc, "align": ["left", "top"]},
                })
            if i < n - 1:
                els.append({
                    "elementId": f"toc_line_{i+1}",
                    "elementType": "line",
                    "bounds": [376, y + row_h - 4, 536, 1],
                    "viewBox": [536, 1],
                    "points": "0,0 536,0",
                    "border": {"style": "solid", "width": 0.75, "color": "$line"},
                })
        els.append({
            "elementId": "footer_page",
            "elementType": "text",
            "bounds": [812, 504, 100, 18],
            "content": {"style": "$caption", "color": mut_col, "text": f"{page_num:02d} / {total_pages:02d}", "align": ["right", "middle"], "wrap": False},
        })
        return {"pageType": "table_of_contents", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    return None


# =============================================================================
# 4. TIMELINE VARIANT (vertical_steps)
# =============================================================================

def expand_timeline_variant(
    variant: str,
    spec: dict[str, Any],
    stages: list[Any],
    page_num: int,
    total_pages: int,
    deck_meta: dict[str, Any],
    header_and_footer: Callable[..., list[dict[str, Any]]],
    make_synthesis_strip: Callable[..., list[dict[str, Any]]],
) -> dict[str, Any] | None:
    if variant == "horizontal":
        return None

    is_dark = bool(deck_meta.get("is_dark_theme", False))
    txt_col = "$darkText" if is_dark else "$text"
    pri_col = "$darkAccent" if is_dark else "$primary"
    acc_col = "$darkAccent" if is_dark else "$accent"
    mut_col = "$darkMuted" if is_dark else "$muted"

    els = header_and_footer(spec, page_num, total_pages, deck_meta, dark=is_dark)
    synth_els = make_synthesis_strip(spec, deck_meta)
    n = max(1, len(stages))
    top_y = 132.0 if spec.get("subtitle") else 118.0
    bot_y = (synth_els[0]["bounds"][1] - 12.0) if synth_els else 486.0
    row_h = min(84.0, (bot_y - top_y) / n)

    axis_x = 208.0
    axis_top = top_y + 12.0
    axis_bot = top_y + (n - 1) * row_h + 18.0
    if n > 1:
        els.append({
            "elementId": "tl_axis",
            "elementType": "line",
            "bounds": [axis_x, axis_top, 2, max(10.0, axis_bot - axis_top)],
            "viewBox": [2, max(10.0, axis_bot - axis_top)],
            "points": f"1,0 1,{max(10.0, axis_bot - axis_top):.1f}",
            "border": {"style": "solid", "width": 1.5, "color": "$line"},
        })

    for i, st in enumerate(stages):
        y = top_y + i * row_h
        is_hl = bool(st.get("highlight"))
        time_str = str(st.get("time") or f"阶段 {i+1}")
        title_str = str(st.get("title") or "")
        desc_str = str(st.get("desc") or "")
        dot_sz = 14.0 if is_hl else 11.0
        if is_hl:
            els.extend([
                {
                    "elementId": f"tl_hl_bg_{i+1}",
                    "elementType": "shape",
                    "bounds": [228, y + 2, 684, row_h - 8],
                    "shapeName": "rect",
                    "fill": {"type": "solid", "color": "$surface"},
                },
                {
                    "elementId": f"tl_hl_bar_{i+1}",
                    "elementType": "shape",
                    "bounds": [228, y + 2, 4, row_h - 8],
                    "shapeName": "rect",
                    "fill": {"type": "solid", "color": acc_col},
                },
            ])
        els.extend([
            {
                "elementId": f"tl_time_{i+1}",
                "elementType": "text",
                "bounds": [48, y + 6, 144, row_h - 12],
                "content": {
                    "style": "$heading",
                    "fontSize": 14.5,
                    "color": acc_col if is_hl else pri_col,
                    "text": time_str,
                    "align": ["right", "top"],
                },
            },
            {
                "elementId": f"tl_dot_{i+1}",
                "elementType": "shape",
                "bounds": [axis_x - dot_sz / 2.0 + 1.0, y + 10.0, dot_sz, dot_sz],
                "shapeName": "ellipse",
                "fill": {"type": "solid", "color": acc_col if is_hl else pri_col},
            },
            {
                "elementId": f"tl_title_{i+1}",
                "elementType": "text",
                "bounds": [242, y + 6, 660, 24],
                "content": {
                    "style": "$heading",
                    "fontSize": 14.5,
                    "color": pri_col if is_hl else txt_col,
                    "text": title_str,
                    "align": ["left", "top"],
                },
            },
        ])
        if desc_str:
            els.append({
                "elementId": f"tl_desc_{i+1}",
                "elementType": "text",
                "bounds": [242, y + 32, 660, max(22.0, row_h - 38.0)],
                "content": {"style": "$body", "fontSize": 12, "color": txt_col if is_hl else mut_col, "lineHeight": 1.4, "text": desc_str, "align": ["left", "top"]},
            })
        if i < n - 1 and not is_hl:
            els.append({
                "elementId": f"tl_rule_{i+1}",
                "elementType": "line",
                "bounds": [242, y + row_h - 3, 670, 1],
                "viewBox": [670, 1],
                "points": "0,0 670,0",
                "border": {"style": "solid", "width": 0.6, "color": "$line"},
            })

    els.extend(synth_els)
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


# =============================================================================
# 5. CLOSING VARIANTS (center_signoff | split_summary | banner_echo)
# =============================================================================

def expand_closing_variant(
    variant: str,
    spec: dict[str, Any],
    actions: list[str],
    deck_meta: dict[str, Any],
    balance_title: Callable[[str, float, float], str],
    strip_index: Callable[[str], str],
) -> dict[str, Any] | None:
    if variant == "action_list":
        return None

    echo_img = spec.get("image") or deck_meta.get("cover_image")
    if variant == "banner_echo" and not echo_img:
        variant = "split_summary"

    title_txt = str(spec.get("title") or "感谢聆听 · 敬请指正")
    sub_txt = str(spec.get("subtitle") or "").strip()
    meta_parts = [str(spec.get(k)).strip() for k in ("org", "contact", "date") if spec.get(k)]
    meta_str = "   |   ".join(meta_parts)
    is_dark = bool(spec["dark"]) if "dark" in spec else bool(deck_meta.get("is_dark_theme", False))
    txt_col = "$darkText" if is_dark else "$text"
    pri_col = "$darkAccent" if is_dark else "$primary"
    mut_col = "$darkMuted" if is_dark else "$muted"

    if variant == "center_signoff":
        bg_col = "$darkBg" if is_dark else "$bg"
        bg: dict[str, Any] = {"type": "image", "src": echo_img, "fit": {"mode": "cover"}} if echo_img else {"type": "solid", "color": bg_col}
        els: list[dict[str, Any]] = []
        if echo_img:
            els.append({
                "elementId": "close_wash",
                "elementType": "shape",
                "bounds": [0, 0, 960, 540],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": bg_col, "alpha": 0.87},
            })
        els.extend([
            {
                "elementId": "close_frame_outer",
                "elementType": "shape",
                "bounds": [36, 32, 888, 476],
                "shapeName": "rect",
                "fill": {"type": "none"},
                "border": {"style": "solid", "width": 1.2, "color": pri_col},
            },
            {
                "elementId": "close_frame_inner",
                "elementType": "shape",
                "bounds": [44, 40, 872, 460],
                "shapeName": "rect",
                "fill": {"type": "none"},
                "border": {"style": "solid", "width": 0.5, "color": "$line"},
            },
            {
                "elementId": "close_kicker",
                "elementType": "text",
                "bounds": [200, 118, 560, 24],
                "content": {
                    "style": "$kicker",
                    "fontSize": 11.5,
                    "color": pri_col,
                    "letterSpacing": 2.2,
                    "text": "—  CLOSING · 结语  —",
                    "align": ["center", "middle"],
                },
            },
            {
                "elementId": "close_title",
                "elementType": "text",
                "bounds": [110, 164, 740, 120],
                "content": {
                    "style": "$coverTitle",
                    "fontSize": min(40, float(spec.get("title_size") or 38)),
                    "color": txt_col,
                    "lineHeight": 1.26,
                    "text": balance_title(title_txt, min(40.0, float(spec.get("title_size") or 38)), 740.0),
                    "align": ["center", "middle"],
                },
            },
            {
                "elementId": "close_bar",
                "elementType": "shape",
                "bounds": [444, 304, 72, 3],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": pri_col},
            },
        ])
        if sub_txt:
            els.append({
                "elementId": "close_sub",
                "elementType": "text",
                "bounds": [170, 326, 620, 44],
                "content": {"style": "$coverSub", "fontSize": 15, "color": mut_col, "lineHeight": 1.45, "text": sub_txt, "align": ["center", "middle"]},
            })
        signoff = meta_str or "感谢聆听 · 欢迎交流 / Q&A"
        els.append({
            "elementId": "close_meta",
            "elementType": "text",
            "bounds": [160, 424, 640, 28],
            "content": {"style": "$heading", "fontSize": 12, "color": pri_col, "text": signoff, "align": ["center", "middle"]},
        })
        return {"pageType": "final", "background": bg, "elements": els}

    if variant == "split_summary":
        els = [
            {
                "elementId": "close_left_panel",
                "elementType": "shape",
                "bounds": [0, 0, 404, 540],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkBg"},
            },
            {
                "elementId": "close_bar",
                "elementType": "shape",
                "bounds": [48, 84, 42, 4],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkAccent"},
            },
            {
                "elementId": "close_kicker",
                "elementType": "text",
                "bounds": [48, 102, 308, 22],
                "content": {
                    "style": "$kicker",
                    "fontSize": 11,
                    "color": "$darkAccent",
                    "letterSpacing": 1.5,
                    "text": "KEY TAKEAWAYS · 核心收束",
                    "align": ["left", "middle"],
                },
            },
            {
                "elementId": "close_title",
                "elementType": "text",
                "bounds": [48, 146, 312, 138],
                "content": {
                    "style": "$coverTitle",
                    "fontSize": min(34, float(spec.get("title_size") or 32)),
                    "color": "$darkText",
                    "lineHeight": 1.26,
                    "text": balance_title(title_txt, min(34.0, float(spec.get("title_size") or 32)), 312.0),
                    "align": ["left", "top"],
                },
            },
        ]
        if sub_txt:
            els.append({
                "elementId": "close_sub",
                "elementType": "text",
                "bounds": [48, 300, 308, 76],
                "content": {"style": "$coverSub", "fontSize": 13.5, "color": "$darkMuted", "lineHeight": 1.55, "text": sub_txt, "align": ["left", "top"]},
            })
        els.append({
            "elementId": "close_meta",
            "elementType": "text",
            "bounds": [48, 456, 312, 28],
            "content": {"style": "$heading", "fontSize": 12, "color": "$darkAccent", "text": meta_str or "感谢聆听 · 欢迎交流 / Q&A", "align": ["left", "middle"]},
        })
        els.append({
            "elementId": "close_rhdr",
            "elementType": "text",
            "bounds": [456, 90, 456, 24],
            "content": {"style": "$kicker", "fontSize": 12, "color": pri_col, "text": "核心行动与关键结论", "align": ["left", "middle"]},
        })
        shown_acts = actions or ["感谢聆听，欢迎交流与指正"]
        for i, act in enumerate(shown_acts[:3]):
            y = 134 + i * 114
            clean_act = strip_index(act)
            els.extend([
                {
                    "elementId": f"close_card_{i+1}",
                    "elementType": "shape",
                    "bounds": [456, y, 456, 96],
                    "shapeName": "rect",
                    "fill": {"type": "solid", "color": "$surface"},
                },
                {
                    "elementId": f"close_cbar_{i+1}",
                    "elementType": "shape",
                    "bounds": [456, y, 4, 96],
                    "shapeName": "rect",
                    "fill": {"type": "solid", "color": pri_col},
                },
                {
                    "elementId": f"close_act_{i+1}",
                    "elementType": "text",
                    "bounds": [478, y + 14, 418, 68],
                    "content": {
                        "style": "$body",
                        "fontSize": 14,
                        "color": txt_col,
                        "lineHeight": 1.5,
                        "text": f"<strong style='color:{pri_col}'>0{i+1}</strong>   {clean_act}",
                        "align": ["left", "middle"],
                    },
                },
            ])
        return {"pageType": "final", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    if variant == "banner_echo":
        els = [
            {
                "elementId": "close_hero_img",
                "elementType": "image",
                "bounds": [0, 0, 960, 316],
                "src": echo_img,
                "fit": {"mode": "cover"},
            },
            {
                "elementId": "close_band",
                "elementType": "shape",
                "bounds": [0, 316, 960, 224],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkBg"},
            },
            {
                "elementId": "close_bar",
                "elementType": "shape",
                "bounds": [0, 316, 960, 4],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$darkAccent"},
            },
            {
                "elementId": "close_title",
                "elementType": "text",
                "bounds": [48, 350, 620, 52],
                "content": {
                    "style": "$coverTitle",
                    "fontSize": min(32, float(spec.get("title_size") or 30)),
                    "color": "$darkText",
                    "lineHeight": 1.2,
                    "text": title_txt,
                    "align": ["left", "middle"],
                },
            },
            {
                "elementId": "close_vsep",
                "elementType": "shape",
                "bounds": [704, 356, 1.5, 132],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "#FFFFFF33"},
            },
            {
                "elementId": "close_qa_big",
                "elementType": "text",
                "bounds": [732, 368, 180, 56],
                "content": {"style": "$bigNum", "fontSize": 38, "color": "$darkAccent", "lineHeight": 1.0, "text": "Q & A", "align": ["left", "top"], "wrap": False},
            },
            {
                "elementId": "close_qa_sub",
                "elementType": "text",
                "bounds": [732, 434, 180, 44],
                "content": {"style": "$body", "fontSize": 13.5, "color": "$darkText", "lineHeight": 1.5, "text": "感谢聆听<br/>欢迎交流与探讨", "align": ["left", "top"]},
            },
        ]
        if sub_txt:
            els.append({
                "elementId": "close_sub",
                "elementType": "text",
                "bounds": [48, 410, 620, 40],
                "content": {"style": "$coverSub", "fontSize": 14.5, "color": "$darkMuted", "lineHeight": 1.45, "text": sub_txt, "align": ["left", "top"]},
            })
        if meta_str:
            els.append({
                "elementId": "close_meta",
                "elementType": "text",
                "bounds": [48, 474, 620, 24],
                "content": {"style": "$muted", "fontSize": 11.5, "color": "$darkMuted", "text": meta_str, "align": ["left", "middle"]},
            })
        return {"pageType": "final", "background": {"type": "solid", "color": "$darkBg"}, "elements": els}

    return None
