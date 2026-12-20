#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lightweight, transparent layout variants for editorial and content macros.
- Keeps skeleton_expander.py lean while giving Cover, TOC, Chapter, Timeline, and Closing
  distinct architectural compositions with zero hidden magic.
- Every resolved variant is recorded transparently into deck_meta["resolved_variants"].
- All variants use dynamic theme tokens ($bg, $darkBg, $darkAccent, $primary, $text, $muted)
  so both light and dark themes + `patch theme` stay 100% WCAG-clean.
"""
from __future__ import annotations

import math
from typing import Any, Callable

from .layout_solver import _est_text_w, compact_reading_size, estimate_block_height, fit_rows, metric_size
from .schema import cap_items_with_feedback, make_image_fit


def image_points_layout(variant, ratio, image_height, available, points, heading_size, size, offset, leading):
    """Fit a contained figure to its real aspect ratio using only spare column width."""
    # 864 pt body minus the 28 pt gutter and the 40 pt number column.
    usable = 796
    width = 400

    def row_heights(w):
        return [offset + estimate_block_height(body, w, size, size * leading) + 14
                for _, body in points]

    if points and ratio and ratio * image_height > usable - width:
        # Keep at least one third for the text and never squeeze a single-line heading.
        heading = max(_est_text_w(title, heading_size) for title, _ in points)
        proposed = round(max(usable / 3, usable - ratio * image_height, heading * 1.12))
        if proposed < width and sum(row_heights(proposed)) <= available:
            width = proposed

    image_width = usable - width
    image_x, points_x = (912 - image_width, 48) if variant == "image_right" else (48, 912 - width - 40)
    return image_x, points_x, image_width, width, fit_rows(available, row_heights(width))


def _make_dark_stage_background(deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Use the same native gradient on dark title, chapter and closing pages."""
    _ = deck_meta
    return {
        "type": "gradient",
        "gradientType": "linear",
        "angle": 45,
        "stops": [
            {"position": 0.0, "color": "$darkBgLight"},
            {"position": 0.56, "color": "$darkBg"},
            {"position": 1.0, "color": "$darkBgDeep"},
        ],
    }


def fit_display_title(text, width, height, default_size, requested_size, balance_title, leading=1.16):
    """Fit the actual lines, respecting author breaks and explicit sizes. Never truncate."""
    size = float(requested_size or default_size)
    if not math.isfinite(size) or size <= 0:
        raise ValueError("Title size must be positive and finite")
    steps = 0 if requested_size else max(0, math.ceil((size - 28) / 2))
    for step in range(steps + 1):
        title = balance_title(text, size, width)
        used = estimate_block_height(title, width * .95, size, size * leading) + 4
        if used <= height or step == steps:
            break
        size -= 2
    return title, size, min(used, height)


def _stage_text(key, bounds, text, style, size, color, align="left", leading=1.25, *, valign="middle"):
    return {"elementId": key, "elementType": "text", "bounds": bounds,
            "content": {"style": style, "fontSize": size, "color": color, "text": text,
                        "align": [align, valign], "lineHeight": leading}}


def compose_cover(spec, meta, balance_title, bg, dark, elements):
    """One editable title block. Give the right side to an actual subject, or to type."""
    cutout = spec.get("cutout") if not spec.get("image") else None
    illustrated = bool(cutout or spec.get("image"))
    ink = "$darkText" if dark else "$text"
    # Small type over a semi-transparent scrim needs more contrast than a solid page.
    accent = ink if spec.get("image") else ("$darkAccent" if dark else "$primary")
    muted = "$darkMuted" if dark else "$muted"
    width = 496 if illustrated else 848
    kicker = str(spec.get("kicker") or spec.get("tag") or "").strip()
    subtitle = str(spec.get("subtitle") or "").strip()
    status = str(spec.get("status_line") or "").strip()
    byline = "   |   ".join(str(spec[k]).strip() for k in ("org", "author", "date") if spec.get(k))
    if cutout:
        elements.append({"elementId": "cover_cutout", "elementType": "image",
                         "bounds": [568, 76, 344, 388], "src": cutout, "fit": {"mode": "contain"}})
    _append_cover_logo(elements, meta, on_dark_corner=dark)

    sub_size = 18 if cutout else 16 if illustrated else 20
    subtitle = balance_title(subtitle, sub_size, width)
    sub_h = estimate_block_height(subtitle, width * .96, sub_size, sub_size * 1.4) + 4 if subtitle else 0
    kicker_h = 34 if kicker else 0
    gap = (12 if illustrated else 22) if subtitle else 0
    top = 84
    bottom = 374 if status else (428 if byline else 456)
    room = max(60, bottom - top - kicker_h - gap - sub_h)
    raw = str(spec.get("title") or "演示文稿标题")
    preferred = 56 if cutout else 40 if illustrated else 74
    # A folded YAML line break becomes a space. Keep two phrases intact when
    # they fit at least as large as the regular illustrated-cover title.
    if cutout and not spec.get("title_size") and "\n" not in raw and _est_text_w(raw, preferred) > 1.9 * width:
        pairs = [(raw[:i].strip(), raw[i:].strip()) for i, ch in enumerate(raw) if ch.isspace()]
        if pairs:
            def longest(pair):
                return max(_est_text_w(half, 1) for half in pair)
            pair = min(pairs, key=longest)
            size = math.floor(width * .95 / max(1, longest(pair)))
            if size >= 40 and all(pair):
                raw, preferred = "\n".join(pair), min(preferred, size)
    title, size, height = fit_display_title(
        raw, width, room, preferred,
        spec.get("title_size"), balance_title)
    y = top + (room - height) / 2
    if kicker:
        elements.append(_stage_text("cover_kicker", [56, y, width, 24], kicker.upper(),
                                    "$kicker", 11 if illustrated else 12, accent))
    y += kicker_h
    elements.append(_stage_text("cover_title", [56, y, width, height], title,
                                "$coverTitle", size, ink, leading=1.16))
    if subtitle:
        elements.append(_stage_text("cover_sub", [56, y + height + gap, width, sub_h],
                                    subtitle, "$coverSub", sub_size, muted, leading=1.4))
    if status:
        elements.append({"elementId": "status_bar", "elementType": "shape", "shapeName": "rect",
                         "bounds": [56, 396, 4, 34],
                         "fill": {"type": "solid", "color": "$darkAccent" if dark else "$accent"}})
        elements.append(_stage_text("status_text", [70, 394, width - 14, 38], status,
                                    "$heading", 12.5 if spec.get("image") else 14, accent))
    if byline:
        elements.append({"elementId": "cover_rule", "elementType": "line",
                         "bounds": [56, 454, width, 1], "viewBox": [width, 1],
                         "points": f"0,0 {width},0", "border": {
                             "style": "solid", "width": .75, "color": "$darkAccent" if dark else "$line"}})
        elements.append(_stage_text("cover_meta", [56, 464, width, 32], byline, "$muted", 11, muted))
    return {"pageType": "cover", "background": bg, "elements": elements}


def reserve_title_space(header, deck_meta, top):
    fields = {el["elementId"]: el for el in header}
    title = fields.get("action_title")
    if title:
        style = deck_meta.get("page_title_style", {})
        size = float(style.get("fontSize", 24))
        line = float(style.get("lineHeightPx") or size * float(style.get("lineHeight", 1.25)))
        text = title["content"]["text"]
        # Preserve the header contract for compact pages and manually positioned figures.
        fit = min(int((title["bounds"][3] - 4) / 1.15),
                  int(title["bounds"][2] * .94 / max(1, _est_text_w(text, 1))))
        if fit > size and "\n" not in text and not style.get("lineHeightPx"):
            size = title["content"]["fontSize"] = fit
            title["content"]["lineHeight"] = 1.15
            line = 1.15 * fit
        height = estimate_block_height(text, title["bounds"][2], size, line)
        extra = max(0, height + 4 - title["bounds"][3])
        if extra:
            title["bounds"][3] += extra
            for key in ("page_subtitle", "header_rule"):
                if key in fields:
                    fields[key]["bounds"][1] += extra
            top += extra
    sub = fields.get("page_subtitle")
    if sub:
        box = sub["bounds"]
        needed = estimate_block_height(sub["content"]["text"], box[2], 12, 17)
        extra = max(0, needed + 3 - box[3])
        box[3] += extra
        if "header_rule" in fields:
            fields["header_rule"]["bounds"][1] += extra
        top += extra
    return top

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
        "closing_loop": "action_list",
    },
    "poster": {
        "cover_split_image": "center_poster",
        "toc_editorial": "columns",
        "chapter_divider": "center_minimal",
        "timeline_horizontal": "horizontal",
        "closing_loop": "center_signoff",
    },
    "split": {
        "cover_split_image": "top_bottom_editorial",
        "toc_editorial": "dark_split",
        "chapter_divider": "split_panel",
        "timeline_horizontal": "horizontal",
        "closing_loop": "action_list",
    },
    "showcase": {
        "cover_split_image": "split_overlay",
        "toc_editorial": "dark_split",
        "chapter_divider": "bottom_band",
        "timeline_horizontal": "horizontal",
        "closing_loop": "banner_echo",
    },
}

# Explicit composition choices share the macro name and the editable page format.
CONTENT_VARIANTS = {
    "kpi_editorial_row": ("goal_pair", "gap_focus"),
    "chart_left_insights": ("chart_pair", "chart_stack", "chart_wide"),
    "table_three_line": ("table_brief", "table_side"),
    "asymmetric_3_7": ("approval_top", "approval_side"),
    "image_left_points": ("image_steps", "image_center"),
    "image_series": ("image_lead",),
}


ALLOWED_VARIANTS: dict[str, tuple[str, ...]] = {
    "funnel_pyramid": ("funnel", "pyramid"),
    "feature_image": ("split", "panorama", "type_overlay"),
    "image_series": ("alternating", "magazine", "storyboard"),
    "image_left_points": ("image_left", "image_right", "contour"),
    "architecture_layers": ("flat", "isometric"),
    "kpi_editorial_row": ("row", "hero_left", "hero_right"),
    "cover_split_image": ("split_overlay", "top_bottom_editorial", "center_poster"),
    "toc_editorial": ("split_list", "grid_cards", "columns", "dark_split"),
    "chapter_divider": ("classic_line", "split_panel", "center_minimal", "bottom_band"),
    "timeline_horizontal": ("horizontal", "vertical_steps"),
    "closing_loop": ("action_list", "center_signoff", "banner_echo"),
}
for _name, _extra in CONTENT_VARIANTS.items():
    ALLOWED_VARIANTS[_name] = ALLOWED_VARIANTS.get(_name, ("classic",)) + _extra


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
    if macro_name == "kpi_editorial_row" and spec.get("hero") is not None:
        default_v = "hero_left"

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
            if spec.get("items"):
                chosen = "split_panel"
            elif spec.get("cutout"):
                chosen = "classic_line"
            elif spec.get("image") and chosen in ("split_panel", "center_minimal"):
                chosen = "bottom_band"
        elif macro_name == "closing_loop":
            if spec.get("next_steps"):
                chosen = "action_list"
            elif spec.get("image"):
                chosen = "banner_echo"
            elif chosen == "action_list":
                chosen = "center_signoff"

    # Resolve capability fallbacks up front so resolved_variants always reports the actual rendered variant.
    if (macro_name == "kpi_editorial_row" and chosen not in CONTENT_VARIANTS[macro_name]
            and (chosen == "row") != (spec.get("hero") is None)):
        deck_meta["style_warnings"].append(
            f"P{deck_meta['_cur_page']} KPI: {chosen} conflicts with hero input, using {default_v}")
        chosen = default_v
    if macro_name == "cover_split_image" and chosen == "top_bottom_editorial" and not spec.get("image"):
        chosen = "split_overlay"
    elif macro_name == "chapter_divider" and chosen == "bottom_band" and not spec.get("image"):
        chosen = "split_panel"
    elif macro_name == "toc_editorial" and chosen == "columns" and len(spec.get("items") or []) > 5:
        chosen = "grid_cards"
    elif macro_name == "closing_loop" and chosen == "banner_echo" and not (spec.get("image") or deck_meta.get("cover_image")):
        chosen = "action_list" if spec.get("next_steps") else "center_signoff"

    _ = explicit
    deck_meta["_last_variant"] = chosen
    rv = deck_meta.setdefault("resolved_variants", [])
    rv.append({"page": int(deck_meta.get("_cur_page") or 0), "macro": macro_name, "variant": chosen})
    return chosen


def metric_row_layout(metrics, width, height, leading):
    """Reserve the maximum caption depth per line so unlike units never stagger the row."""
    values = [item.get("value") for item in metrics]
    preferred = (104, 86, 60, 46)[len(values) - 1]
    for note in range((21, 20, 17, 16)[len(values) - 1], 11, -1):
        label = note + 3
        def depth(field, size):
            return max((estimate_block_height(str(item[field]), width - 28 if
                        field == "label" and item.get("icon") else width * .96,
                        size, size * max(1.42, leading)) + 6
                        for item in metrics if item.get(field)), default=0)
        lh = max(24, depth("label", label))
        dh = depth("delta", note)
        reserve = lh + dh + depth("note", note) + 10
        cap = min(preferred, (height - reserve - 12) / 1.35)
        if cap >= preferred * .72 or note == 12:
            value = metric_size(values, width, cap)
            if value < 14:
                raise ValueError("KPI row is too dense. Shorten the captions or use fewer columns.")
            vh = math.ceil(value * 1.35)
            return label, value, note, lh, vh, dh, int((height - reserve - vh) * .42)


def expand_metric_evidence(variant, hero, metrics, top, bottom, deck_meta, format_metric):
    """The author supplies one conclusion and its evidence. Never infer a result from the row."""

    result = []
    height = bottom - top
    focus_x, evidence_x = (48, 452) if variant == "hero_left" else (556, 48)
    focus_w = 356
    if not metrics:
        focus_x, focus_w = 48, 864

    def text(key, box, raw, size, style="$body", color="$text", align="left", *, number=False, valign="middle"):
        if raw is None or not str(raw).strip():
            return
        value = str(raw).strip()
        if number:
            # Reserve width for the entire signed value including the unit. No reformatting/rounding.
            size = metric_size([value], box[2] - 4, size)
            if size < 14:
                raise ValueError(f"{key}: value too wide for the metric column. Use a wider layout.")
            value = format_metric(value, size)
        result.append({"elementId": key, "elementType": "text", "bounds": list(box),
                       "content": {"text": value, "style": style, "fontSize": size, "color": color,
                                   "align": [align, valign], "wrap": not number}})

    def rule(key, x, y, width):
        result.append({"elementId": key, "elementType": "line", "bounds": [x, y, width, 1],
                       "viewBox": [width, 1], "points": f"0,0 {width},0",
                       "border": {"style": "solid", "width": .75, "color": "$line"}})

    note = hero.get("note")
    for note_size in range(20, 12, -1):
        label_size = note_size + 3
        label_h = estimate_block_height(str(hero["label"]), focus_w, label_size, label_size * 1.4) + 6
        note_h = estimate_block_height(str(note), focus_w, note_size, note_size * 1.5) + 6 if note else 0
        value_h = min(154, height - label_h - note_h - 16)
        if value_h >= 118:
            break
    if value_h < 60:
        raise ValueError("KPI hero has too little room. Shorten the heading or split the page.")
    color = "$darkAccent" if deck_meta.get("is_dark_theme") else "$primary"
    start = top + (height - label_h - note_h - value_h - 8) / 2
    text("kpi_hero_label", (focus_x, start, focus_w, label_h),
         hero["label"], label_size, "$heading", "$text", "center")
    text("kpi_hero_value", (focus_x, start + label_h, focus_w, value_h), hero["value"],
         int(value_h * .64), "$bigNum", color, "center", number=True)
    text("kpi_hero_note", (focus_x, start + label_h + value_h + 6, focus_w, note_h),
         note, note_size, "$body", "$text", "center")

    for i, item in enumerate(metrics, 1):
        row_h = height / len(metrics)
        y = top + (i - 1) * row_h
        if i > 1:
            rule(f"kpi_rule_{i}", evidence_x, y, 460)
        has_delta = item.get("delta") not in (None, "")
        value_y = y + row_h / 2 - (30 if has_delta else 22)
        text(f"kpi_val_{i}", (evidence_x, value_y, 148, 44), item.get("value"),
             30, "$bigNum", color, number=True)
        if has_delta:
            text(f"kpi_delta_{i}", (evidence_x, value_y + 44, 148, 20), item["delta"], 12, "$heading", "$muted")
        tx, tw = evidence_x + 164, 296
        if item.get("icon"):
            result.append({"elementId": f"kpi_icon_{i}", "elementType": "icon",
                           "bounds": [tx, y + row_h / 2 - 10, 20, 20],
                           "iconName": str(item["icon"]), "fill": {"type": "solid", "color": color}})
            tx, tw = tx + 28, tw - 28
        note = item.get("note")
        line_h = 14 * deck_meta["body_leading"]
        nh = max(24, estimate_block_height(str(note), tw, 14, line_h) + 5) if note is not None else 0
        lh = max(26, estimate_block_height(str(item.get("label", "")), tw, 16, 22) + 4)
        if lh + nh + 8 > row_h:
            deck_meta["style_warnings"].append(
                f"P{deck_meta['_cur_page']} metrics[{i-1}]: dense evidence, check wrapping or split the page")
        ny = y + max(3, (row_h - lh - nh) / 2)
        text(f"kpi_label_{i}", (tx, ny, tw, lh), item.get("label"), 16, "$heading")
        text(f"kpi_note_{i}", (tx, ny + lh, tw, max(1, min(nh, y + row_h - ny - lh - 3))),
             note, 14, "$body", "$muted")
    return result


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
# 1. COVER VARIANTS (top_bottom_editorial | center_poster)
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
        els.append({
            "elementId": "cover_banner",
            "elementType": "image",
            "bounds": [48, 224, 864, 274],
            "src": img,
            "fit": make_image_fit("cover", spec.get("image_position")),
        })
        if meta_str and has_logo:
            els.append({
                "elementId": "cover_meta",
                "elementType": "text",
                "bounds": [48, 506, 864, 20],
                "content": {"style": "$muted", "fontSize": 10.5, "color": mut_col, "text": meta_str, "align": ["left", "middle"]},
            })
        return {"pageType": "cover", "background": {"type": "solid", "color": bg_col}, "elements": els}

    if variant == "center_poster":
        bg_col = "$darkBg" if is_dark else "$bg"
        txt_col = "$darkText" if is_dark else "$text"
        pri_col = "$darkAccent" if is_dark else "$primary"
        mut_col = "$darkMuted" if is_dark else "$muted"
        bg: dict[str, Any] = {"type": "image", "src": img, "fit": make_image_fit("cover", spec.get("image_position"))} if img else {"type": "solid", "color": bg_col}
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
        guide_items = cap_items_with_feedback(
            raw_guide_items,
            4,
            deck_meta,
            page_num,
            "chapter_divider/split_panel",
            "items",
        )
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
        if img:
            # Keep the guide and the supplied photograph on separate planes.
            els[0]["fill"]["alpha"] = 0.76
            els.insert(0, {
                "elementId": "chapter_photo", "elementType": "image",
                "bounds": [0, 0, 336, 540], "src": img,
                "fit": make_image_fit("cover", spec.get("image_position")),
            })
        if guide_items and spec.get("cutout"):
            deck_meta.setdefault("style_warnings", []).append(
                f"P{page_num} chapter_divider/split_panel: items occupy the cutout slot")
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
        label, size, height = fit_display_title(title_txt, 512, 110 if has_right_detail else 184,
                                                34, None, balance_title)
        sub_h = estimate_block_height(sub_txt, 500, 16, 23) + 4 if sub_txt else 0
        rule_y = 248 if has_right_detail else 270 + (height - sub_h) / 2
        els.append(_stage_text("chapter_title", [392, rule_y - 20 - height, 512, height],
                               label, "$coverTitle", size, txt_col, leading=1.16))
        els.append({
            "elementId": "chapter_rule", "elementType": "line",
            "bounds": [392, rule_y, 512, 2], "viewBox": [512, 2], "points": "0,1 512,1",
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
            els.append(_stage_text("chapter_sub", [392, rule_y + 20, 512, sub_h],
                                   sub_txt, "$coverSub", 16, mut_col, leading=1.43))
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
                "elementId": "chapter_title",
                "elementType": "text",
                "bounds": [110, 218, 740, 102],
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
                "bounds": [180, 326, 600, 58],
                "content": {"style": "$coverSub", "fontSize": 15, "color": mut_col, "lineHeight": 1.45, "text": sub_txt, "align": ["center", "middle"]},
            })
        return {"pageType": "chapter", "background": {"type": "solid", "color": "$bg"}, "elements": els}

    if variant == "bottom_band":
        sub_h = min(62, estimate_block_height(sub_txt, 650, 14.5, 21) + 4) if sub_txt else 0
        title, size, height = fit_display_title(title_txt, 680, 128 - sub_h, 30, None, balance_title)
        y = 427 - (height + sub_h + (10 if sub_txt else 0)) / 2
        els = [
            {
                "elementId": "chapter_hero_img",
                "elementType": "image",
                "bounds": [0, 0, 960, 344],
                "src": img,
                "fit": make_image_fit("cover", spec.get("image_position")),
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
            _stage_text("chapter_title", [224, y, 680, height], title, "$coverTitle", size,
                        "$darkText", leading=1.16),
            {
                "elementId": "footer_page",
                "elementType": "text",
                "bounds": [812, 504, 100, 18],
                "content": {"style": "$caption", "color": "$darkAccent", "text": f"{page_num:02d} / {total_pages:02d}", "align": ["right", "middle"], "wrap": False},
            },
        ]
        if sub_txt:
            els.append(_stage_text("chapter_sub", [224, y + height + 10, 680, sub_h],
                                   sub_txt, "$coverSub", 14.5, "$darkMuted", leading=1.44))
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

def timeline_sizes(stages, width, height, time_width, leading=1.4):
    """Choose a common hierarchy from the real title widths and the space per stage."""
    for size in range(18, 12, -1):
        heading = size + 2
        if all(_est_text_w(str(st.get("title") or ""), heading) <= width * .94
               and _est_text_w(str(st.get("time") or ""), heading) <= time_width * .94
               and estimate_block_height(str(st.get("desc") or ""), width * .95,
                                         size, size * leading) + 4 <= height for st in stages):
            size = compact_reading_size([str(st.get("desc") or "") for st in stages], width * .98, size)
            return size + 2, size
    return 14.5, 12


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
    row_h = min(142.0, (bot_y - top_y) / n)
    title_fs, desc_fs = timeline_sizes(stages, 660, row_h - 44, 144)
    head_h = max(24, math.ceil(title_fs * 1.4))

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
                    "fontSize": title_fs, "lineHeight": 1.2,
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
                "bounds": [242, y + 6, 660, head_h],
                "content": {
                    "style": "$heading",
                    "fontSize": title_fs, "lineHeight": 1.2,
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
                "bounds": [242, y + 8 + head_h, 660, max(22.0, row_h - head_h - 16)],
                "content": {"style": "$body", "fontSize": desc_fs, "color": txt_col if is_hl else mut_col, "lineHeight": 1.4, "text": desc_str, "align": ["left", "top"]},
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
# 5. CLOSING VARIANTS (center_signoff | banner_echo)
# =============================================================================

def expand_closing_variant(variant, spec, steps, deck_meta, balance_title):
    """Reserve the actual action lines before centring the closing statement."""
    banner = variant == "banner_echo"
    centered = variant == "center_signoff"
    dark = bool(spec.get("dark", True))
    bg = _make_dark_stage_background(deck_meta) if dark else {"type": "solid", "color": "$bg"}
    accent = "$darkAccent" if dark else "$primary"
    ink = "$darkText" if dark else "$text"
    muted = "$darkMuted" if dark else "$muted"
    image = spec.get("image")
    position = spec.get("image_position")
    els = []
    if banner:
        if not image:
            image = deck_meta["cover_image"]
            if position is None:
                position = deck_meta.get("cover_image_position")
        els.append({"elementId": "close_hero_img", "elementType": "image",
                    "bounds": [0, 0, 960, 316], "src": image, "fit": make_image_fit("cover", position)})
    elif centered and image:
        bg = {"type": "image", "src": image, "fit": make_image_fit("cover", position)}
        els.append({"elementId": "close_wash", "elementType": "shape", "bounds": [0, 0, 960, 540],
                    "shapeName": "rect", "fill": {"type": "solid", "alpha": .87,
                                                  "color": "$darkBg" if dark else "$bg"}})

    subtitle = str(spec.get("subtitle") or "").strip()
    byline = "   |   ".join(str(spec[k]).strip() for k in ("org", "contact", "date") if spec.get(k))
    align = "center" if centered else "left"
    x = 80 if centered else 56
    width = 960 - 2 * x
    subtitle = balance_title(subtitle, 16, width)
    sub_h = estimate_block_height(subtitle, width * .96, 16, 22) + 4 if subtitle else 0
    gap = (10 if banner else 20) if subtitle else 0
    top = 334 if banner else 86
    bottom = (465 if banner else 424) if byline else (516 if banner else 454)
    for step_size in range(21, 14, -1):
        step_heights = [estimate_block_height(step, width - 72, step_size, step_size * 1.4) + 16
                        for step in steps]
        if sum(step_heights) + sub_h + gap + 130 <= bottom - top:
            break
    room = max(46, bottom - top - sub_h - gap - sum(step_heights) - (30 if steps else 0))
    title, size, height = fit_display_title(
        spec.get("title") or ("下一步" if steps else "谢谢"), width, room,
        50 if centered else 34, spec.get("title_size"), balance_title)
    y = top + (room - height) / 2
    bar_x = 448 if centered else x
    els.append({"elementId": "close_bar", "elementType": "shape", "shapeName": "rect",
                "bounds": [bar_x, 316 if banner else y - 30, 64, 4],
                "fill": {"type": "solid", "color": accent}})
    els.append(_stage_text("close_title", [x, y, width, height], title, "$coverTitle", size, ink, align, 1.16))
    if subtitle:
        els.append(_stage_text("close_sub", [x, y + height + gap, width, sub_h],
                               subtitle, "$coverSub", 16, muted, align, 1.36))
    step_y = y + height + gap + sub_h + 30
    for i, (step, h) in enumerate(zip(steps, step_heights), 1):
        text = f'<p><span style="color:{accent};"><strong>{i:02d}</strong></span>   {step}</p>'
        els.append(_stage_text(f"close_act_{i}", [x, step_y, width, h], text,
                               "$body", step_size, ink, leading=1.4))
        step_y += h
    if byline:
        els.append(_stage_text("close_meta", [x, 474 if banner else 438, width, 36],
                               byline, "$muted", 12, accent, align))
    return {"pageType": "final", "background": bg, "elements": els}
