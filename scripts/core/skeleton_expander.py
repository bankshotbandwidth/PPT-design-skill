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

import colorsys
import hashlib
import json
import math
import re
import shutil
from pathlib import Path
from typing import Any

from .layout_solver import (
    _est_text_w as _estimate_text_width_pt,
    estimate_block_height,
    fit_rows,
    validate_blueprint_null_keys,
    validate_layout_inputs,
)
from .layout_variants import (
    expand_chapter_variant,
    expand_closing_variant,
    expand_cover_variant,
    expand_timeline_variant,
    expand_toc_variant,
    resolve_macro_variant,
)
from .schema import (
    HEX_RE,
    atomic_write_text,
    cap_items_with_feedback,
    check_compile_overwrite_guard,
    contrast_ratio,
    deck_write_lock,
    dump_yaml_clean,
    load_yaml_safe,
    make_image_fit,
    parse_hex_rgba,
    resolve_deck_media_path,
    write_deck_state,
)

_LEADING_INDEX_RE = re.compile(r"^\s*(?:0\d\s+|\d{1,2}\s*[｜|、\.．:：])\s*")


def _strip_leading_index(text: Any) -> str:
    """Strip redundant leading index prefixes like '01｜', '01 ', '1.' when macro renders its own index."""
    s = str(text or "").strip()
    cleaned = _LEADING_INDEX_RE.sub("", s, count=1).strip()
    return cleaned or s


def _cap_items(
    items: list[Any],
    limit: int,
    deck_meta: dict[str, Any],
    page_num: int,
    macro_name: str,
    field_name: str,
    parent: str | None = None,
) -> list[Any]:
    """Slice list to macro capacity and record unified compile warnings & structured details if truncated."""
    return cap_items_with_feedback(
        items, limit, deck_meta, page_num, macro_name, field_name, parent=parent
    )

SKILL_ROOT = Path(__file__).resolve().parents[2]
THEMES_PATH = SKILL_ROOT / "assets" / "themes" / "themes.json"


def load_themes() -> dict[str, Any]:
    if not THEMES_PATH.exists():
        return {}
    return json.loads(THEMES_PATH.read_text(encoding="utf-8")).get("themes", {})


LEGACY_THEME_ALIASES: dict[str, str] = {
    "warm_paper_pine": "editorial_ink_green",
    "apple_cleanroom_silver": "cleanroom_optical_silver",
    "smartisan_obsidian_red": "obsidian_pioneer_red",
}


def resolve_theme_id(theme_ref: Any) -> str:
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


_METRIC_UNIT_RE = re.compile(
    r"^([~≈±+\-¥$€]?\s*\d[\d,.\s/~–—-]*?(?:[kKmMbBtT](?=\s+[a-zA-Z])|[×xX+]+(?=\s+[\u4e00-\u9fff]))?)"
    r"(\s*(?:[%‰×xX+]+|/[a-zA-Z\u4e00-\u9fff]+|[a-zA-Z]+(?:[\s/][a-zA-Z]+)?[\+]*|[\u4e00-\u9fff]{1,4}[\+$%‰+]*))$"
)

_PROTECTED_CJK_COMPOUNDS = {
    "底座", "规划", "方案", "复盘", "大赛", "边界", "跃迁", "演进", "升级", "架构",
    "平台", "报告", "体系", "战略", "创新", "闭环", "攻坚", "治理", "协同", "生态",
    "实践", "指南", "洞察", "决策", "转型", "落地", "效能", "智驾", "座舱", "算力",
    "中台", "模型", "引擎", "矩阵", "看板", "总结", "汇报", "分析", "评估", "建设",
    "基地", "中心", "工程", "研发", "管理", "系统", "产线", "工厂", "质量", "品质",
    "技术", "产品", "数据", "智能", "安全", "能源", "汽车", "电动", "制造", "经营",
}


def _format_metric_unit_html(raw_val: Any, base_fs: float) -> str:
    """Split hero KPI numerals and trailing units into dual-scale inline typography while preserving exact plain text."""
    s = str(raw_val if raw_val is not None else "").strip()
    if not s or "<" in s or ">" in s:
        return s
    m = _METRIC_UNIT_RE.match(s)
    if not m:
        return s
    num_part, unit_part = m.group(1), m.group(2)
    unit_stripped = unit_part.strip()
    if not unit_stripped or any(ch.isdigit() for ch in unit_stripped):
        return s
    # Keep single compact symbols (%, ×, +) slightly larger (0.56x) and word/CJK units crisp (0.48x)
    ratio = 0.56 if all(ch in "%‰×xX+" for ch in unit_stripped) else 0.48
    unit_fs = round(max(12.5, float(base_fs) * ratio), 1)
    import html as _html
    return f'<p>{_html.escape(num_part)}<span style="font-size:{unit_fs:g}px;">{_html.escape(unit_part)}</span></p>'


def _balance_display_title(raw_title: Any, font_size: float, box_w: float) -> str:
    """Insert a single semantically balanced line break into 2-line display titles to prevent 1~3 char widows & split compounds."""
    s = str(raw_title or "").strip()
    if not s or "\n" in s or "<" in s or float(font_size) < 30 or float(box_w) <= 120:
        return s
    fs = float(font_size)
    bw = float(box_w)
    total_w = _estimate_text_width_pt(s, fs)
    # Single-line fit or 3+ line long paragraph -> leave untouched
    if total_w <= bw * 0.95 or total_w > bw * 1.88:
        return s

    # Simulate where greedy wrapping breaks and check if line 2 is an unbalanced short tail or tears a compound
    acc_w = 0.0
    greedy_k = len(s)
    for idx_c, ch in enumerate(s):
        cw = _estimate_text_width_pt(ch, fs)
        if acc_w + cw > bw * 0.98 and idx_c > 0:
            greedy_k = idx_c
            break
        acc_w += cw
    rem_str = s[greedy_k:].lstrip()
    rem_w = _estimate_text_width_pt(rem_str, fs)
    tears_compound = (0 < greedy_k < len(s)) and (s[greedy_k - 1 : greedy_k + 1] in _PROTECTED_CJK_COMPOUNDS)
    starts_awkward = bool(rem_str) and (rem_str[0] in "的了着过：:，,。、；;！？!?)）】」》")
    has_mid_delimiter = any(d in s[2:-2] for d in ("：", ":", "｜", "—"))
    if rem_w >= bw * 0.44 and not tears_compound and not starts_awkward and not has_mid_delimiter:
        return s

    best_k: int | None = None
    best_cost = 1e9
    no_start = set("：:，,。、；;！？!?)）】」》·—")
    no_end = set("(（【「《“\"")
    major_punct = set("：:｜|—·，、")
    lead_conj = ("与", "及", "和", "向", "从", "以", "赋能", "驱动", "面向", "构建", "助力", "打通")

    for k in range(2, len(s) - 1):
        left = s[:k].rstrip()
        right = s[k:].lstrip()
        if not left or not right:
            continue
        if right[0] in no_start or left[-1] in no_end:
            continue
        # Never split inside an ASCII word or number
        if left[-1].isascii() and right[0].isascii() and (left[-1].isalnum() or left[-1] in "._-") and (right[0].isalnum() or right[0] in "._-"):
            continue
        w1 = _estimate_text_width_pt(left, fs)
        w2 = _estimate_text_width_pt(right, fs)
        if w1 > bw * 0.94 or w2 > bw * 0.94 or w2 < fs * 2.8:
            continue

        cost = abs(w1 - w2) / max(1.0, total_w)
        if w1 >= w2 * 0.86:
            cost -= 0.03
        if left[-1] in major_punct:
            cost -= 0.36
        elif left[-1] == "的":
            cost -= 0.14
        if any(right.startswith(cj) for cj in lead_conj):
            cost -= 0.16
        elif s[k - 1] == " " or s[k] == " ":
            cost -= 0.10
        if right[0] == "的":
            cost += 0.24
        if s[k - 1 : k + 1] in _PROTECTED_CJK_COMPOUNDS:
            cost += 0.34

        if cost < best_cost:
            best_cost = cost
            best_k = k

    if best_k is not None:
        return f"{s[:best_k].rstrip()}\n{s[best_k:].lstrip()}"
    return s


def _make_pastel_pill(
    el_prefix: str,
    text: str,
    x: float,
    y: float,
    color: str = "$primary",
    bg_alpha: float = 0.12,
    font_size: float = 10.5,
    height: float = 22.0,
    min_w: float = 48.0,
    max_w: float = 220.0,
) -> tuple[list[dict[str, Any]], float]:
    """Build a borderless full-pill native roundRect + centered label (100% editable OOXML)."""
    txt = str(text or "").strip()
    est_w = _estimate_text_width_pt(txt, font_size) + 20.0
    pill_w = round(max(min_w, min(max_w, est_w)), 1)
    els = [
        {
            "elementId": f"{el_prefix}_bg",
            "elementType": "shape",
            "bounds": [round(x, 1), round(y, 1), pill_w, height],
            "shapeName": "roundRect",
            "adjustments": [50000],
            "fill": {"type": "solid", "color": color, "alpha": bg_alpha},
        },
        {
            "elementId": f"{el_prefix}_txt",
            "elementType": "text",
            "bounds": [round(x + 6, 1), round(y, 1), round(pill_w - 12, 1), height],
            "content": {
                "style": "$kicker",
                "fontSize": font_size,
                "bold": True,
                "color": color,
                "letterSpacing": 0.4,
                "text": txt,
                "align": ["center", "middle"],
                "wrap": False,
            },
        },
    ]
    return els, pill_w


def _make_highlighter_bar(
    el_id: str,
    full_text: str,
    phrase: Any,
    text_x: float,
    text_y: float,
    font_size: float = 22.0,
    max_w: float = 864.0,
    color: str = "#FDE04788",
    bar_h: float = 8.5,
) -> dict[str, Any] | None:
    """Build a semi-transparent native rect highlighter bar positioned behind a target phrase."""
    full_s = str(full_text or "")
    if not full_s or not phrase:
        return None
    if isinstance(phrase, bool):
        hx = text_x
        hw = min(max_w, _estimate_text_width_pt(full_s, font_size) + 6.0)
    else:
        sub = str(phrase).strip()
        if not sub:
            return None
        pos = full_s.find(sub)
        if pos >= 0:
            prefix_w = _estimate_text_width_pt(full_s[:pos], font_size)
            sub_w = _estimate_text_width_pt(sub, font_size) + 4.0
            hx = text_x + max(0.0, prefix_w - 2.0)
            hw = min(max_w - max(0.0, hx - text_x), sub_w)
        else:
            hx = text_x
            hw = min(max_w, _estimate_text_width_pt(sub, font_size) + 6.0)
    if hw <= 6:
        return None
    hy = text_y + font_size * 0.82
    return {
        "elementId": el_id,
        "elementType": "shape",
        "bounds": [round(hx, 1), round(hy, 1), round(hw, 1), bar_h],
        "shapeName": "rect",
        "fill": {"type": "solid", "color": color},
    }


def _make_bleed_watermark(text: str, dark: bool = False) -> dict[str, Any]:
    """Build a subtle 6.5% opacity oversized bleed watermark element placed behind slide content."""
    txt = str(text or "").strip().upper()
    fs = 196 if len(txt) <= 3 else (142 if len(txt) <= 6 else 108)
    return {
        "elementId": "watermark_bleed",
        "elementType": "text",
        "bounds": [480, 290, 464, 240],
        "opacity": 0.075 if dark else 0.065,
        "content": {
            "style": "$bigNum",
            "fontSize": fs,
            "bold": True,
            "color": "$darkText" if dark else "$primary",
            "text": txt,
            "align": ["right", "bottom"],
            "wrap": False,
        },
    }


def _surface_field_fill(deck_meta: dict[str, Any], elevated: bool = True) -> dict[str, Any]:
    """Cleanroom tonal surface fill (3-5% luminance lift without heavy shadows)."""
    is_dark = bool(deck_meta.get("is_dark_theme", False))
    if is_dark:
        return {"type": "solid", "color": "$primary", "alpha": 0.16 if elevated else 0.09}
    bg_hex = str((deck_meta.get("theme_colors") or {}).get("bg") or "#F2F5FA")
    r, g, b, _ = parse_hex_rgba(bg_hex)
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    if lum < 0.965:
        return {"type": "solid", "color": "#FFFFFF"} if elevated else {"type": "solid", "color": "$surface"}
    return {"type": "solid", "color": "$surface"} if elevated else {"type": "solid", "color": "$surface", "alpha": 0.65}


def _surface_field_border(deck_meta: dict[str, Any], elevated: bool = True) -> dict[str, Any]:
    """Crisp 0.6pt optical hairline border preventing white fields from washing out on conference room projectors."""
    return {"style": "solid", "width": 0.6 if elevated else 0.5, "color": "$line"}


def _make_dark_stage_background(deck_meta: dict[str, Any]) -> dict[str, Any]:
    """135-degree Apple Keynote micro-luminance native OOXML gradient background bound to theme tokens."""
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


def _make_synthesis_strip(spec: dict[str, Any], deck_meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Grow upwards from the footer, leaving the main area usable even on overflow."""
    so_what = str(spec.get("so_what") or spec.get("synthesis") or "").strip()
    if not so_what:
        return []
    is_dark = bool(deck_meta.get("is_dark_theme", False))
    acc_col = "$darkAccent" if is_dark else "$primary"
    txt_col = "$darkText" if is_dark else "$text"
    label = str(spec.get("so_what_label") or "核心结论").strip()
    lbl_w = max(56.0, min(116.0, _estimate_text_width_pt(label, 11.0) + 12.0))
    needed = estimate_block_height(so_what, 832 - lbl_w, 12.5, 12.5 * deck_meta["body_leading"])
    # A footer can use up to 1/4 of the content area. Preserve longer text for check.
    height = min(92, max(38, needed + 16))
    top = 494 - height
    return [
        {
            "elementId": "so_what_bg",
            "elementType": "shape",
            "bounds": [48, top, 864, height],
            "shapeName": "roundRect",
            "adjustments": [5500],
            "fill": _surface_field_fill(deck_meta, elevated=True),
            "border": _surface_field_border(deck_meta, elevated=True),
        },
        {
            "elementId": "so_what_bar",
            "elementType": "shape",
            "bounds": [48, top, 3.5, height],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": acc_col},
        },
        {
            "elementId": "so_what_lbl",
            "elementType": "text",
            "bounds": [62, top + 8, round(lbl_w, 1), height - 16],
            "content": {
                "style": "$kicker",
                "fontSize": 11,
                "bold": True,
                "color": acc_col,
                "text": label,
                "align": ["left", "middle"],
                "wrap": False,
            },
        },
        {
            "elementId": "so_what_text",
            "elementType": "text",
            "bounds": [round(68 + lbl_w, 1), top + 6, round(832 - lbl_w, 1), height - 12],
            "content": {
                "style": "$body",
                "fontSize": 12.5,
                "bold": True,
                "color": txt_col,
                "text": so_what,
                "align": ["left", "middle"],
            },
        },
    ]


def _fits_shared_header(spec: dict[str, Any], top: float, bottom: float) -> bool:
    """Never move absolute artwork or duplicate a manually supplied heading."""
    if spec.get("pageType", "content") != "content":
        return False
    for item in spec.get("elements") or []:
        if not isinstance(item, dict):
            return False
        content = item.get("content") or {}
        if item.get("elementId") in {"action_title", "kicker", "footer_page"}:
            return False
        if content.get("style") == "$pageTitle" or (spec.get("title") and content.get("text") == spec["title"]):
            return False
        try:
            _, y, _, h = map(float, item["bounds"])
        except (KeyError, TypeError, ValueError):
            return False
        if y < top or y + h > bottom:
            return False
    return True


def _header_and_footer(
    spec: dict[str, Any],
    page_num: int,
    total_pages: int,
    deck_meta: dict[str, Any],
    dark: bool = False,
) -> list[dict[str, Any]]:
    """Recurring editorial motif: top-left section tag + optional pastel pills + action title + highlighter + hairline footer."""
    els: list[dict[str, Any]] = []
    is_dark = dark or bool(deck_meta.get("is_dark_theme", False))
    text_col = "$darkText" if is_dark else "$text"
    muted_col = "$muted"
    line_col = "$line"
    primary_col = "$darkAccent" if is_dark else "$primary"

    section = str(spec.get("section") or spec.get("kicker") or "").strip()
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

    # Optional top-right pastel pill tags (brand logos only appear on cover & closing slides)
    raw_tags = spec.get("tags") or ([spec["badge"]] if spec.get("badge") else [])
    if isinstance(raw_tags, list) and raw_tags:
        cursor_right = 912.0
        tag_macro = str(spec.get("macro") or "custom")
        pill_items = _cap_items(list(raw_tags), 3, deck_meta, page_num, tag_macro, "tags")
        for ti, tg in enumerate(reversed(pill_items)):
            t_txt = tg.get("text", "") if isinstance(tg, dict) else str(tg)
            t_col = (tg.get("color") if isinstance(tg, dict) else None) or ("$accent" if ti == 0 and len(pill_items) > 1 else primary_col)
            if not str(t_txt).strip():
                continue
            est_w = max(48.0, min(160.0, _estimate_text_width_pt(str(t_txt).strip(), 10.0) + 20.0))
            px = cursor_right - est_w
            if px < 420.0:
                break
            p_els, p_w = _make_pastel_pill(
                f"hdr_pill_{len(pill_items) - ti}",
                str(t_txt).strip(),
                px,
                23.0,
                color=t_col,
                bg_alpha=0.18 if is_dark else 0.12,
                font_size=10.0,
                height=21.0,
                min_w=48.0,
                max_w=160.0,
            )
            els.extend(p_els)
            cursor_right = px - 8.0

    # Action title (conclusion-first)
    if title:
        els.append({
            "elementId": "action_title",
            "elementType": "text",
            "bounds": [48, 47, 864, 36 if not subtitle else 34],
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
            "bounds": [48, 83, 864, 20],
            "content": {
                "style": "$muted",
                "fontSize": 12,
                "color": muted_col,
                "text": subtitle,
                "align": ["left", "top"],
            },
        })

    # Crisp header divider rule
    rule_y = 107 if subtitle else 91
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

    return els


def _expand_cover_editorial(spec: dict[str, Any], deck_meta: dict[str, Any]) -> dict[str, Any]:
    els: list[dict[str, Any]] = []
    img = spec.get("image")
    cutout = spec.get("cutout")
    dark = bool(spec.get("dark", False))

    if img:
        # Delegate 16:9 cover photography directly to full-bleed cover layout (no awkward 42% right-slice crop)
        return _expand_cover_split_image(spec, deck_meta)
    elif cutout:
        # Clean floating 3D transparent hero cutout on right (zero redundant background circles or detached ovals)
        els.append({
            "elementId": "cover_cutout",
            "elementType": "image",
            "bounds": [568, 76, 344, 388],
            "src": cutout,
            "fit": {"mode": "contain"},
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
        logo_bounds = deck_meta.get("brand_logo_bounds") or [808, 32, 104, 30]
        els.append({
            "elementId": "cover_logo",
            "elementType": "image",
            "bounds": list(logo_bounds),
            "src": logo_rel,
            "fit": {"mode": "contain"},
        })

    kicker = str(spec.get("kicker") or spec.get("tag") or "").strip()
    if kicker:
        els.append({
            "elementId": "cover_kicker",
            "elementType": "text",
            "bounds": [56, 118, 460, 22],
            "content": {
                "style": "$kicker",
                "fontSize": 11,
                "color": "$darkAccent" if dark else "$primary",
                "text": kicker.upper(),
                "align": ["left", "middle"],
            },
        })

    c_title_fs = int(spec.get("title_size", 40))
    els.append({
        "elementId": "cover_title",
        "elementType": "text",
        "bounds": [56, 152, 472, 148],
        "content": {
            "style": "$coverTitle",
            "fontSize": c_title_fs,
            "color": "$darkText" if dark else "$text",
            "text": _balance_display_title(spec.get("title") or "演示文稿标题", c_title_fs, 472.0),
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
                "color": "$darkMuted" if dark else "$muted",
                "text": str(spec["subtitle"]),
                "align": ["left", "top"],
            },
        })

    # Core status line (Kimi management-report signature)
    if spec.get("status_line"):
        status_w = 486 if cutout else 548
        els.append({
            "elementId": "status_bar",
            "elementType": "shape",
            "bounds": [56, 396, 4, 34],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$darkAccent" if dark else "$accent"},
        })
        els.append({
            "elementId": "status_text",
            "elementType": "text",
            "bounds": [70, 396, status_w, 36],
            "content": {
                "style": "$heading",
                "fontSize": 12.5,
                "color": "$darkText" if dark else "$primary",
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
            "border": {"style": "solid", "width": 0.75, "color": "$darkAccent" if dark else "$line"},
        })
        els.append({
            "elementId": "cover_meta",
            "elementType": "text",
            "bounds": [56, 470, 456, 24],
            "content": {
                "style": "$muted",
                "fontSize": 11,
                "color": "$darkMuted" if dark else "$muted",
                "text": "   |   ".join(meta_parts),
                "align": ["left", "middle"],
            },
        })

    return {
        "pageType": "cover",
        "background": _make_dark_stage_background(deck_meta) if dark else {"type": "solid", "color": "$bg"},
        "elements": els,
    }


def _expand_cover_split_image(spec: dict[str, Any], deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Full-bleed 16:9 curated cover image (designed with left 55% negative space) + crisp editorial typography."""
    variant = resolve_macro_variant("cover_split_image", spec, deck_meta)
    alt = expand_cover_variant(variant, spec, deck_meta, _balance_display_title)
    if alt is not None:
        return alt
    els: list[dict[str, Any]] = []
    dark = bool(spec.get("dark", False))
    img = spec.get("image")
    bg: dict[str, Any] = {"type": "solid", "color": "$darkBg" if dark else "$bg"}
    if img:
        bg = {"type": "image", "src": img, "fit": make_image_fit("cover", spec.get("image_position"))}
        # Subtle left scrim derived from exact theme bg/darkBg for seamless WCAG contrast
        t_cols = deck_meta.get("theme_colors") or {}
        base_hex = (t_cols.get("darkBg") if dark else t_cols.get("bg")) or ("#0B0D12" if dark else "#F2F5FA")
        base_hex6 = base_hex[:7] if isinstance(base_hex, str) and base_hex.startswith("#") and len(base_hex) >= 7 else ("#0B0D12" if dark else "#F2F5FA")
        scrim_c = f"{base_hex6}D9" if dark else f"{base_hex6}E2"
        scrim_end = f"{base_hex6}00"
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
        logo_bounds = deck_meta.get("brand_logo_bounds") or [808, 32, 104, 30]
        els.append({
            "elementId": "cover_logo",
            "elementType": "image",
            "bounds": list(logo_bounds),
            "src": logo_rel,
            "fit": {"mode": "contain"},
        })

    kicker_txt = str(spec.get("kicker") or spec.get("tag") or "").strip()
    if kicker_txt:
        els.append({
            "elementId": "cover_kicker",
            "elementType": "text",
            "bounds": [56, 120, 480, 22],
            "content": {
                "style": "$kicker",
                "fontSize": 11,
                "color": "$darkAccent" if dark else "$primary",
                "text": kicker_txt.upper(),
                "align": ["left", "middle"],
            },
        })

    cs_title_fs = int(spec.get("title_size", 42))
    els.append({
        "elementId": "cover_title",
        "elementType": "text",
        "bounds": [56, 154, 496, 152],
        "content": {
            "style": "$coverTitle",
            "fontSize": cs_title_fs,
            "color": "$darkText" if dark else "$text",
            "text": _balance_display_title(spec.get("title") or "演示文稿标题", cs_title_fs, 496.0),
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
                "color": "$darkMuted" if dark else "$muted",
                "text": str(spec["subtitle"]),
                "align": ["left", "top"],
            },
        })

    if spec.get("status_line"):
        els.append({
            "elementId": "status_bar",
            "elementType": "shape",
            "bounds": [56, 392, 4, 34],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$darkAccent" if dark else "$primary"},
        })
        els.append({
            "elementId": "status_text",
            "elementType": "text",
            "bounds": [68, 392, 492, 34],
            "content": {
                "style": "$heading",
                "fontSize": 12.5,
                "color": "$darkText" if dark else "$primary",
                "text": str(spec["status_line"]),
                "align": ["left", "middle"],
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
                "color": "$darkMuted" if dark else "$muted",
                "text": "   |   ".join(meta_parts),
                "align": ["left", "middle"],
            },
        })

    return {"pageType": "cover", "background": bg, "elements": els}


def _expand_chapter_divider(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    variant = resolve_macro_variant("chapter_divider", spec, deck_meta)
    alt = expand_chapter_variant(variant, spec, page_num, total_pages, deck_meta, _balance_display_title)
    if alt is not None:
        return alt
    els: list[dict[str, Any]] = []
    img = spec.get("image")
    cutout = spec.get("cutout")
    bg: dict[str, Any] = _make_dark_stage_background(deck_meta)
    if img:
        bg = {"type": "image", "src": img, "fit": make_image_fit("cover", spec.get("image_position"))}
        els.append({
            "elementId": "chapter_overlay",
            "elementType": "shape",
            "bounds": [0, 0, 960, 540],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "#0D1520B8"},
        })

    txt_w = 500 if cutout else 820
    rule_w = 500 if cutout else 832
    sub_w = 500 if cutout else 720

    num = str(spec.get("number") or "01").zfill(2)
    els.append({
        "elementId": "chapter_num",
        "elementType": "text",
        "bounds": [64, 128, 220, 108],
        "content": {
            "style": "$bigNum",
            "fontSize": 92,
            "color": "$darkAccent",
            "text": num,
            "align": ["left", "top"],
            "wrap": False,
        },
    })
    els.append({
        "elementId": "chapter_rule",
        "elementType": "line",
        "bounds": [64, 248, rule_w, 1],
        "viewBox": [rule_w, 1],
        "points": f"0,0 {rule_w},0",
        "border": {"style": "solid", "width": 1.0, "color": "$darkAccent"},
    })
    ch_title_balanced = _balance_display_title(spec.get("title") or "章节标题", 36.0, float(txt_w))
    ch_is_multiline = ("\n" in ch_title_balanced) or (_estimate_text_width_pt(ch_title_balanced, 36.0) > txt_w * 0.96)
    ch_title_h = 92 if ch_is_multiline else 68
    els.append({
        "elementId": "chapter_title",
        "elementType": "text",
        "bounds": [64, 270, txt_w, ch_title_h],
        "content": {
            "style": "$coverTitle",
            "fontSize": 36,
            "color": "$darkText",
            "text": ch_title_balanced,
            "align": ["left", "top"],
        },
    })
    if spec.get("subtitle"):
        els.append({
            "elementId": "chapter_sub",
            "elementType": "text",
            "bounds": [64, 368 if ch_is_multiline else 348, sub_w, 54],
            "content": {
                "style": "$coverSub",
                "fontSize": 15,
                "color": "$darkMuted",
                "text": str(spec["subtitle"]),
                "align": ["left", "top"],
            },
        })
    if cutout:
        els.append({
            "elementId": "chapter_cutout",
            "elementType": "image",
            "bounds": [602, 118, 300, 308],
            "src": cutout,
            "fit": {"mode": "contain"},
        })
    els.append({
        "elementId": "footer_page",
        "elementType": "text",
        "bounds": [812, 504, 100, 18],
        "content": {
            "style": "$caption",
            "color": "$darkAccent",
            "text": f"{page_num:02d} / {total_pages:02d}",
            "align": ["right", "middle"],
            "wrap": False,
        },
    })
    return {"pageType": "chapter", "background": bg, "elements": els}


def _expand_toc_editorial(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    items = _cap_items(list(spec.get("items") or []), 6, deck_meta, page_num, "toc_editorial", "items")
    variant = resolve_macro_variant("toc_editorial", spec, deck_meta)
    alt = expand_toc_variant(variant, spec, items, page_num, total_pages, deck_meta, _header_and_footer, _strip_leading_index)
    if alt is not None:
        return alt
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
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
            "content": {"style": "$heading", "fontSize": 16, "text": _strip_leading_index(it_title), "align": ["left", "top"]},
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


def _point_rows(points, top, bottom, width, size, offset, deck_meta):
    """Share spare space between separated text rows without changing font size."""
    leading = size * deck_meta["body_leading"]
    heights = []
    for point in points:
        body = str(point.get("body") or "") if isinstance(point, dict) else ""
        # Leave breathing room for the hairline 6pt above the following row.
        heights.append(offset + estimate_block_height(body, width, size, leading) + 14)
    y = top
    for i, height in enumerate(fit_rows(bottom - top, heights)):
        yield i, points[i], y, height
        y += height


def _expand_asymmetric_3_7(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Editorial 3:7 split: Left tonal surface thesis field + Right hairline-separated structured items."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 126 if spec.get("subtitle") else 112
    synth_els = _make_synthesis_strip(spec, deck_meta)
    bot_y = synth_els[0]["bounds"][1] - 10 if synth_els else 492
    field_h = bot_y - top_y

    # Left 30% tonal surface field with crisp 0.6pt projector-safe hairline
    els.append({
        "elementId": "left_field_bg",
        "elementType": "shape",
        "bounds": [48, top_y, 264, field_h],
        "shapeName": "rect",
        "fill": _surface_field_fill(deck_meta, elevated=True),
        "border": _surface_field_border(deck_meta, elevated=True),
    })
    els.append({
        "elementId": "left_field_bar",
        "elementType": "shape",
        "bounds": [48, top_y, 264, 3],
        "shapeName": "rect",
        "fill": {"type": "solid", "color": "$primary"},
    })

    # Left 30% thesis column (with optional bottom-left 3D transparent cutout anchor)
    cutout = spec.get("cutout")
    lx = 64
    lw = 232
    if spec.get("left_metric"):
        els.append({
            "elementId": "left_metric",
            "elementType": "text",
            "bounds": [lx, top_y + 14, lw, 58],
            "content": {"style": "$bigNum", "fontSize": 48, "text": _format_metric_unit_html(spec["left_metric"], 48), "align": ["left", "top"], "wrap": False},
        })
    thesis_y = top_y + 78 if spec.get("left_metric") else top_y + 18
    thesis_h = 68 if cutout else 112
    els.append({
        "elementId": "left_thesis",
        "elementType": "text",
        "bounds": [lx, thesis_y, lw, thesis_h],
        "content": {
            "style": "$heading",
            "fontSize": 17.5,
            "color": "$primary",
            "lineHeight": 1.38,
            "text": str(spec.get("left_heading") or ""),
            "align": ["left", "top"],
        },
    })
    if spec.get("left_body"):
        body_y = thesis_y + (72 if cutout else 118)
        body_h = max(48, (64 if cutout else (bot_y - body_y - 16)))
        els.append({
            "elementId": "left_body",
            "elementType": "text",
            "bounds": [lx, body_y, lw, body_h],
            "content": {"style": "$body", "color": "$muted", "text": str(spec["left_body"]), "align": ["left", "top"]},
        })
    if cutout:
        cut_y = max(top_y + 184, (thesis_y + 146) if spec.get("left_body") else (thesis_y + 78))
        cut_h = max(92, bot_y - cut_y - 10)
        els.append({
            "elementId": "left_cutout",
            "elementType": "image",
            "bounds": [70, cut_y, 220, cut_h],
            "src": cutout,
            "fit": {"mode": "contain"},
        })

    # Right 64% hairline-separated evidence points
    points = _cap_items(list(spec.get("points") or []), 5, deck_meta, page_num, "asymmetric_3_7", "points")
    n = len(points)
    for i, pt, y, row_h in _point_rows(points, top_y, bot_y, 486, 12.5, 32, deck_meta):
        p_head = pt.get("heading", "") if isinstance(pt, dict) else str(pt)
        p_body = pt.get("body", "") if isinstance(pt, dict) else ""
        p_tag = pt.get("tag", f"{i+1:02d}") if isinstance(pt, dict) else f"{i+1:02d}"
        tag_str = str(p_tag)
        tag_fs = 15 if len(tag_str) > 3 else 18
        els.append({
            "elementId": f"pt_num_{i+1}",
            "elementType": "text",
            "bounds": [342, y + 6, 76, 28],
            "content": {"style": "$heading", "fontSize": tag_fs, "color": "$accent", "text": tag_str, "align": ["left", "top"], "wrap": False},
        })
        els.append({
            "elementId": f"pt_head_{i+1}",
            "elementType": "text",
            "bounds": [426, y + 6, 486, 24],
            "content": {"style": "$heading", "fontSize": 15, "text": p_head, "align": ["left", "top"]},
        })
        if p_body:
            els.append({
                "elementId": f"pt_body_{i+1}",
                "elementType": "text",
                "bounds": [426, y + 32, 486, max(24, row_h - 40)],
                "content": {"style": "$body", "fontSize": 12.5, "color": "$muted", "text": p_body, "align": ["left", "top"]},
            })
        if i < n - 1:
            els.append({
                "elementId": f"pt_rule_{i+1}",
                "elementType": "line",
                "bounds": [342, y + row_h - 6, 570, 1],
                "viewBox": [570, 1],
                "points": "0,0 570,0",
                "border": {"style": "solid", "width": 0.75, "color": "$line"},
            })

    els.extend(synth_els)
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_kpi_editorial_row(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Borderless tonal-surface KPI row + bottom analytical takeaway band."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 128 if spec.get("subtitle") else 114
    metrics = _cap_items(list(spec.get("metrics") or []), 4, deck_meta, page_num, "kpi_editorial_row", "metrics")
    n = max(1, len(metrics))
    gap = 14.0
    col_w = (864.0 - gap * (n - 1)) / n
    takeaway_txt = str(spec.get("takeaway") or spec.get("so_what") or spec.get("synthesis") or "").strip()
    card_h = 330.0
    if takeaway_txt:
        needed = estimate_block_height(takeaway_txt, 718, 13, 13 * deck_meta["body_leading"])
        tk_h = min(92, max(64, needed + 16))
        card_h = min(282, 492 - top_y - 18 - tk_h)

    for i, m in enumerate(metrics):
        x = 48.0 + i * (col_w + gap)
        inner_x = x + 18.0
        inner_w = col_w - 36.0

        # Tonal surface field per KPI column (clean elevation + projector-safe 0.6pt hairline)
        els.append({
            "elementId": f"kpi_bg_{i+1}",
            "elementType": "shape",
            "bounds": [round(x, 1), top_y, round(col_w, 1), card_h],
            "shapeName": "rect",
            "fill": _surface_field_fill(deck_meta, elevated=True),
            "border": _surface_field_border(deck_meta, elevated=True),
        })

        # Top 3pt structural bar + optional vector icon
        bar_col = "$primary" if i == 0 else "$accent"
        els.append({
            "elementId": f"kpi_top_{i+1}",
            "elementType": "shape",
            "bounds": [round(x, 1), top_y, round(col_w, 1), 3],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": bar_col},
        })
        has_icon = bool(m.get("icon"))
        if has_icon:
            els.append({
                "elementId": f"kpi_icon_{i+1}",
                "elementType": "icon",
                "bounds": [round(inner_x + inner_w - 22, 1), top_y + 14, 20, 20],
                "iconName": str(m["icon"]),
                "fill": {"type": "solid", "color": bar_col},
            })
        els.append({
            "elementId": f"kpi_label_{i+1}",
            "elementType": "text",
            "bounds": [round(inner_x, 1), top_y + 16, round(inner_w - (28 if has_icon else 0), 1), 22],
            "content": {"style": "$muted", "fontSize": 12, "bold": True, "text": str(m.get("label", "")), "align": ["left", "top"]},
        })
        kpi_fs = 42 if n <= 3 else 34
        els.append({
            "elementId": f"kpi_val_{i+1}",
            "elementType": "text",
            "bounds": [round(inner_x, 1), top_y + 46, round(inner_w, 1), 60],
            "content": {
                "style": "$bigNum",
                "fontSize": kpi_fs,
                "color": "$primary",
                "text": _format_metric_unit_html(m.get("value", ""), kpi_fs),
                "align": ["left", "middle"],
                "wrap": False,
            },
        })
        if m.get("delta"):
            delta_s = str(m["delta"])
            d_col = "$danger" if delta_s.startswith("-") else "$success"
            if spec.get("pill_deltas", False):
                p_els, _ = _make_pastel_pill(
                    f"kpi_delta_pill_{i+1}",
                    delta_s,
                    inner_x,
                    top_y + 110,
                    color=d_col,
                    bg_alpha=0.12,
                    font_size=11.0,
                    height=22.0,
                    min_w=56.0,
                    max_w=inner_w,
                )
                els.extend(p_els)
            else:
                els.append({
                    "elementId": f"kpi_delta_{i+1}",
                    "elementType": "text",
                    "bounds": [round(inner_x, 1), top_y + 112, round(inner_w, 1), 22],
                    "content": {"style": "$heading", "fontSize": 12, "color": d_col, "text": delta_s, "align": ["left", "top"]},
                })
        if m.get("note"):
            note_h = max(68.0, card_h - 152.0)
            els.append({
                "elementId": f"kpi_note_{i+1}",
                "elementType": "text",
                "bounds": [round(inner_x, 1), top_y + 140, round(inner_w, 1), round(note_h, 1)],
                "content": {"style": "$body", "fontSize": 12, "color": "$muted", "text": str(m["note"]), "align": ["left", "top"]},
            })

    # Compact bottom synthesis takeaway band (consistent with _make_synthesis_strip, no oversized empty box)
    if takeaway_txt:
        tk_y = int(top_y + card_h + 18)
        els.append({
            "elementId": "takeaway_bg",
            "elementType": "shape",
            "bounds": [48, tk_y, 864, tk_h],
            "shapeName": "roundRect",
            "adjustments": [5000],
            "fill": _surface_field_fill(deck_meta, elevated=True),
            "border": _surface_field_border(deck_meta, elevated=True),
        })
        els.append({
            "elementId": "takeaway_bar",
            "elementType": "shape",
            "bounds": [48, tk_y, 4, tk_h],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$primary"},
        })
        els.append({
            "elementId": "takeaway_tag",
            "elementType": "text",
            "bounds": [66, tk_y + 10, 108, tk_h - 20],
            "content": {"style": "$kicker", "fontSize": 11, "text": str(spec.get("takeaway_label") or spec.get("so_what_label") or "核心结论"), "align": ["left", "middle"]},
        })
        els.append({
            "elementId": "takeaway_body",
            "elementType": "text",
            "bounds": [178, tk_y + 8, 718, tk_h - 16],
            "content": {"style": "$body", "fontSize": 13, "text": takeaway_txt, "align": ["left", "middle"]},
        })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_chart_left_insights(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 122 if spec.get("subtitle") else 108
    synth_els = _make_synthesis_strip(spec, deck_meta)
    bot_y = synth_els[0]["bounds"][1] - 10 if synth_els else 488
    chart_h = bot_y - top_y - 8
    chart_cfg = dict(spec.get("chart") or {})
    chart_cfg["elementId"] = "main_chart"
    chart_cfg["elementType"] = "chart"
    chart_cfg["bounds"] = [48, top_y, 530, chart_h]
    els.append(chart_cfg)

    # Right vertical divider
    els.append({
        "elementId": "insight_vrule",
        "elementType": "line",
        "bounds": [596, top_y + 8, 1, max(120, chart_h - 16)],
        "viewBox": [1, max(120, chart_h - 16)],
        "points": f"0,0 0,{max(120, chart_h - 16)}",
        "border": {"style": "solid", "width": 0.75, "color": "$line"},
    })

    if spec.get("callout_number"):
        els.append({
            "elementId": "callout_num",
            "elementType": "text",
            "bounds": [616, top_y + 4, 296, 56],
            "content": {"style": "$bigNum", "fontSize": 44, "text": _format_metric_unit_html(spec["callout_number"], 44), "align": ["left", "top"], "wrap": False},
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

    insights = _cap_items(list(spec.get("insights") or []), 4, deck_meta, page_num, "chart_left_insights", "insights")
    n = max(1, len(insights))
    row_h = (bot_y - ins_y) / n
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

    els.extend(synth_els)
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_two_col_compare(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 124 if spec.get("subtitle") else 110
    synth_els = _make_synthesis_strip(spec, deck_meta)
    bot_y = synth_els[0]["bounds"][1] - 10 if synth_els else 490
    panel_h = bot_y - top_y
    left = spec.get("left") or {}
    right = spec.get("right") or {}

    for col_idx, (col, x_start, bar_color) in enumerate([(left, 48, "$muted"), (right, 492, "$primary")]):
        w = 420
        pad = 20
        inner_x = x_start + pad
        inner_w = w - pad * 2
        # Left column uses subtle recessed surface; right column uses elevated bright cleanroom field
        els.append({
            "elementId": f"cmp_bg_{col_idx}",
            "elementType": "shape",
            "bounds": [x_start, top_y, w, panel_h],
            "shapeName": "rect",
            "fill": _surface_field_fill(deck_meta, elevated=(col_idx == 1)),
            "border": _surface_field_border(deck_meta, elevated=(col_idx == 1)),
        })
        els.append({
            "elementId": f"cmp_bar_{col_idx}",
            "elementType": "shape",
            "bounds": [x_start, top_y, w, 3],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": bar_color},
        })
        has_col_icon = bool(col.get("icon"))
        if has_col_icon:
            els.append({
                "elementId": f"cmp_icon_{col_idx}",
                "elementType": "icon",
                "bounds": [inner_x, top_y + 16, 20, 20],
                "iconName": str(col["icon"]),
                "fill": {"type": "solid", "color": "$primary" if col_idx == 1 else "$muted"},
            })
        els.append({
            "elementId": f"cmp_title_{col_idx}",
            "elementType": "text",
            "bounds": [inner_x + (28 if has_col_icon else 0), top_y + 15, inner_w - (28 if has_col_icon else 0), 28],
            "content": {"style": "$heading", "fontSize": 17, "color": "$primary" if col_idx == 1 else "$text", "text": str(col.get("title", "")), "align": ["left", "top"]},
        })
        col_field = "left.items" if col_idx == 0 else "right.items"
        col_parent = str(col.get("title") or ("left" if col_idx == 0 else "right")).strip()
        items = _cap_items(
            list(col.get("items") or []),
            5,
            deck_meta,
            page_num,
            "two_col_compare",
            col_field,
            parent=col_parent or None,
        )
        n = max(1, len(items))
        row_h = (bot_y - 12 - (top_y + 50)) / n
        for i, it in enumerate(items):
            y = top_y + 50 + i * row_h
            ih = it.get("heading", "") if isinstance(it, dict) else ""
            ib = it.get("body", "") if isinstance(it, dict) else str(it)
            if ih:
                els.append({
                    "elementId": f"cmp_{col_idx}_h_{i}",
                    "elementType": "text",
                    "bounds": [inner_x, y + 4, inner_w, 22],
                    "content": {"style": "$heading", "fontSize": 13.5, "text": ih, "align": ["left", "top"]},
                })
                els.append({
                    "elementId": f"cmp_{col_idx}_b_{i}",
                    "elementType": "text",
                    "bounds": [inner_x, y + 27, inner_w, max(20, row_h - 34)],
                    "content": {"style": "$body", "fontSize": 12, "color": "$muted", "text": ib, "align": ["left", "top"]},
                })
            else:
                els.append({
                    "elementId": f"cmp_{col_idx}_b_{i}",
                    "elementType": "text",
                    "bounds": [inner_x, y + 6, inner_w, max(24, row_h - 14)],
                    "content": {"style": "$body", "fontSize": 13, "text": ib, "align": ["left", "top"]},
                })
            if i < n - 1:
                els.append({
                    "elementId": f"cmp_{col_idx}_r_{i}",
                    "elementType": "line",
                    "bounds": [inner_x, y + row_h - 4, inner_w, 1],
                    "viewBox": [inner_w, 1],
                    "points": f"0,0 {inner_w},0",
                    "border": {"style": "solid", "width": 0.5, "color": "$line"},
                })

    els.extend(synth_els)
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_timeline_horizontal(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    stages = _cap_items(list(spec.get("stages") or []), 5, deck_meta, page_num, "timeline_horizontal", "stages")
    variant = resolve_macro_variant("timeline_horizontal", spec, deck_meta)
    alt = expand_timeline_variant(variant, spec, stages, page_num, total_pages, deck_meta, _header_and_footer, _make_synthesis_strip)
    if alt is not None:
        return alt
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    synth_els = _make_synthesis_strip(spec, deck_meta)
    n = max(1, len(stages))
    axis_y = 208 if synth_els else 228
    desc_h = min(166, synth_els[0]["bounds"][1] - axis_y - 66) if synth_els else 178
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
            "bounds": [x, axis_y - 46, step_w - 14, 32],
            "content": {"style": "$heading", "fontSize": 15, "color": "$accent" if st.get("highlight") else "$primary", "text": str(st.get("time", f"P{i+1}")), "align": ["left", "bottom"]},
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
            "bounds": [x, axis_y + 56, step_w - 16, desc_h],
            "content": {"style": "$body", "fontSize": 12, "color": "$muted", "text": str(st.get("desc", "")), "align": ["left", "top"]},
        })

    els.extend(synth_els)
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

    # Auto-detect numeric/percentage/currency columns (excluding col 0 label column) for editorial right-alignment
    _num_cell_re = re.compile(
        r"^[+\-−~≈<>≤≥¥$€]?\s*\d[\d,]*(?:\.\d+)?\s*(?:%|‰|pp|bps|ms|s|μs|ns|万|亿|千|元|万元|亿元|台|辆|次|人|天|小时|MW|kW|GWh|MWh|kWh|GB|TB|MB|TB/s|QPS|TPS|TPM|倍|×|x)?$",
        re.IGNORECASE,
    )
    numeric_cols: set[int] = set()
    if rows_raw:
        for ci in range(1, ncols):
            vals_c = [str(r[ci]).strip() for r in rows_raw if ci < len(r) and str(r[ci]).strip() not in ("", "-", "—", "N/A")]
            if vals_c and sum(1 for v in vals_c if _num_cell_re.match(v)) >= max(1, int(len(vals_c) * 0.7)):
                numeric_cols.add(ci)

    t_rows = []
    hdr_row = []
    for ci, h in enumerate(headers):
        cell_h: dict[str, Any] = {"text": str(h)}
        if ci in numeric_cols:
            cell_h["align"] = ["right", "middle"]
        hdr_row.append(cell_h)
    t_rows.append(hdr_row)
    for r in rows_raw:
        b_row = []
        for ci, c in enumerate(r):
            cell_b: dict[str, Any] = {"text": str(c)}
            if ci in numeric_cols:
                cell_b["align"] = ["right", "middle"]
            b_row.append(cell_b)
        t_rows.append(b_row)

    synth_els = _make_synthesis_strip(spec, deck_meta)
    bottom = synth_els[0]["bounds"][1] - 12 if synth_els else (444 if spec.get("note") else 486)
    table_h = bottom - top_y
    els.append({
        "elementId": "editorial_table",
        "elementType": "table",
        "bounds": [48, top_y, 864, table_h],
        "style": "$threeLine",
        "columnWidths": col_widths,
        "rowHeights": row_heights,
        "rows": t_rows,
    })

    if synth_els:
        els.extend(synth_els)
    elif spec.get("note"):
        els.append({
            "elementId": "table_note_bar",
            "elementType": "shape",
            "bounds": [48, top_y + table_h + 12, 4, 38],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": "$accent"},
        })
        els.append({
            "elementId": "table_note",
            "elementType": "text",
            "bounds": [62, top_y + table_h + 10, 850, 42],
            "content": {"style": "$body", "fontSize": 12.5, "text": str(spec["note"]), "align": ["left", "middle"]},
        })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_architecture_layers(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Sharp-corner technical architecture diagram: stacked system layers + modules + directional connectors."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 122 if spec.get("subtitle") else 108
    synth_els = _make_synthesis_strip(spec, deck_meta)
    bot_y = synth_els[0]["bounds"][1] - 10 if synth_els else 486
    layers = _cap_items(list(spec.get("layers") or []), 4, deck_meta, page_num, "architecture_layers", "layers")
    n = max(1, len(layers))
    gap = 16 if synth_els else 18
    avail_h = bot_y - top_y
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
        layer_label = str(layer.get("name", f"Layer {li+1}"))
        mods = _cap_items(
            list(layer.get("modules") or []),
            5,
            deck_meta,
            page_num,
            "architecture_layers",
            f"layers[{li}].modules",
            parent=layer_label,
        )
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
                "fill": _surface_field_fill(deck_meta, elevated=True),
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

    els.extend(synth_els)
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_image_left_points(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 124 if spec.get("subtitle") else 110
    synth_els = _make_synthesis_strip(spec, deck_meta)
    bot_y = synth_els[0]["bounds"][1] - 10 if synth_els else 488
    img_h = (bot_y - top_y - (26 if spec.get("image_caption") else 4))
    img_src = str(spec.get("image") or "")
    img_shape = str(spec.get("image_shape") or "").strip()
    img_frame = str(spec.get("image_frame") or "").strip().lower()
    is_window_frame = img_frame in ("window", "mockup", "browser")
    is_cutout = (not is_window_frame) and (
        (img_shape == "cutout") or (not img_shape and ("cutouts_png" in img_src or img_src.lower().endswith(".png") and "cut_" in img_src.lower()))
    )

    if img_src:
        if is_window_frame:
            # Minimalist Apple/Cleanroom native window mockup frame for UI/code/architecture screenshots
            bar_h = 24
            els.append({
                "elementId": "win_frame_outer",
                "elementType": "shape",
                "bounds": [48, top_y, 396, img_h],
                "shapeName": "roundRect",
                "adjustments": [3500],
                "fill": {"type": "solid", "color": "#FFFFFF"},
                "border": {"style": "solid", "width": 0.75, "color": "$line"},
            })
            els.append({
                "elementId": "win_frame_topbar",
                "elementType": "shape",
                "bounds": [48, top_y, 396, bar_h],
                "shapeName": "rect",
                "fill": {"type": "solid", "color": "$surface"},
                "border": {"style": "solid", "width": 0.5, "color": "$line"},
            })
            for di, dcol in enumerate(["#FCA5A5", "#FCD34D", "#6EE7B7"]):
                els.append({
                    "elementId": f"win_dot_{di+1}",
                    "elementType": "shape",
                    "bounds": [60 + di * 12, top_y + 9, 6, 6],
                    "shapeName": "ellipse",
                    "fill": {"type": "solid", "color": dcol},
                })
            if spec.get("frame_title"):
                els.append({
                    "elementId": "win_frame_title",
                    "elementType": "text",
                    "bounds": [104, top_y + 3, 284, 18],
                    "content": {
                        "style": "$caption",
                        "fontSize": 9.5,
                        "color": "$muted",
                        "text": str(spec["frame_title"]),
                        "align": ["center", "middle"],
                        "wrap": False,
                    },
                })
            img_fit = str(spec.get("image_fit") or "contain").strip().lower()
            if img_fit not in ("cover", "contain", "fill"):
                img_fit = "contain"
            els.append({
                "elementId": "left_img",
                "elementType": "image",
                "bounds": [52, top_y + bar_h + 4, 388, max(80, img_h - bar_h - 8)],
                "src": img_src,
                "fit": make_image_fit(img_fit, spec.get("image_position")),
            })
        elif is_cutout:
            # Pastel backdrop card + transparent PNG slightly breaking out of top/right edge
            els.append({
                "elementId": "left_cutout_backdrop",
                "elementType": "shape",
                "bounds": [48, top_y + 20, 372, max(160, img_h - 24)],
                "shapeName": "roundRect",
                "adjustments": [6000],
                "fill": {"type": "solid", "color": "$primary", "alpha": 0.08},
            })
            els.append({
                "elementId": "left_img",
                "elementType": "image",
                "bounds": [62, top_y - 4, 376, max(180, img_h - 4)],
                "src": img_src,
                "fit": {"mode": "contain"},
            })
        else:
            img_fit = str(spec.get("image_fit") or "cover").strip().lower()
            if img_fit not in ("cover", "contain", "fill"):
                img_fit = "cover"
            img_el: dict[str, Any] = {
                "elementId": "left_img",
                "elementType": "image",
                "bounds": [48, top_y, 396, img_h],
                "src": img_src,
                "fit": make_image_fit(img_fit, spec.get("image_position")),
            }
            if img_shape in ("arch", "pill", "roundRect", "ellipse"):
                img_el["cropShape"] = {"shapeName": img_shape}
            els.append(img_el)

    # Optional floating stat badge at bottom-right of image (100% native editable)
    fbadge = spec.get("floating_badge")
    if isinstance(fbadge, dict) and (fbadge.get("value") or fbadge.get("label")):
        fb_w = 152.0
        fb_h = 64.0
        fb_x = 48.0 + 396.0 - fb_w - 10.0
        fb_y = top_y + float(img_h) - fb_h - 10.0
        fb_col = str(fbadge.get("color") or "$primary")
        els.append({
            "elementId": "floating_badge_bg",
            "elementType": "shape",
            "bounds": [fb_x, fb_y, fb_w, fb_h],
            "shapeName": "roundRect",
            "adjustments": [14000],
            "fill": {"type": "solid", "color": "#FFFFFF"},
            "border": {"style": "solid", "width": 0.75, "color": "$line"},
        })
        els.append({
            "elementId": "floating_badge_val",
            "elementType": "text",
            "bounds": [fb_x + 12, fb_y + 8, fb_w - 24, 28],
            "content": {
                "style": "$bigNum",
                "fontSize": 22,
                "color": fb_col,
                "text": str(fbadge.get("value", "")),
                "align": ["left", "middle"],
                "wrap": False,
            },
        })
        els.append({
            "elementId": "floating_badge_lbl",
            "elementType": "text",
            "bounds": [fb_x + 12, fb_y + 38, fb_w - 24, 18],
            "content": {
                "style": "$caption",
                "fontSize": 10.5,
                "color": "$muted",
                "text": str(fbadge.get("label", "")),
                "align": ["left", "middle"],
                "wrap": False,
            },
        })

    if spec.get("image_caption"):
        els.append({
            "elementId": "left_img_cap",
            "elementType": "text",
            "bounds": [48, top_y + img_h + 6, 396, 20],
            "content": {"style": "$caption", "fontSize": 10, "text": str(spec["image_caption"]), "align": ["left", "top"]},
        })

    points = _cap_items(list(spec.get("points") or []), 5, deck_meta, page_num, "image_left_points", "points")
    n = max(1, len(points))
    is_compact = n >= 5
    h_fs = 14 if is_compact else 15
    b_fs = 12 if is_compact else 12.5
    b_off = 26 if is_compact else 30
    for i, pt, y, row_h in _point_rows(points, top_y, bot_y, 400, b_fs, b_off, deck_meta):
        ph = _strip_leading_index(pt.get("heading", "") if isinstance(pt, dict) else str(pt))
        pb = pt.get("body", "") if isinstance(pt, dict) else ""
        els.append({
            "elementId": f"ip_num_{i+1}",
            "elementType": "text",
            "bounds": [472, y + 4, 34, 24],
            "content": {"style": "$heading", "fontSize": h_fs, "color": "$accent", "text": f"{i+1:02d}", "align": ["left", "top"], "wrap": False},
        })
        els.append({
            "elementId": f"ip_h_{i+1}",
            "elementType": "text",
            "bounds": [512, y + 4, 400, 22 if is_compact else 24],
            "content": {"style": "$heading", "fontSize": h_fs, "text": ph, "align": ["left", "top"]},
        })
        if pb:
            els.append({
                "elementId": f"ip_b_{i+1}",
                "elementType": "text",
                "bounds": [512, y + b_off, 400, max(20, row_h - b_off - 6)],
                "content": {"style": "$body", "fontSize": b_fs, "color": "$muted", "text": pb, "align": ["left", "top"]},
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

    els.extend(synth_els)
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_quote_manifesto(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    dark = bool(spec.get("dark", True))
    acc_col = "$darkAccent" if dark else "$accent"
    q_text = str(spec.get("quote") or spec.get("title") or "")
    q_fs = int(spec.get("font_size", 34))
    els: list[dict[str, Any]] = [
        {
            "elementId": "manifesto_bar",
            "elementType": "shape",
            "bounds": [72, 140, 48, 4],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": acc_col},
        },
    ]
    # Legacy quote_highlight / highlight_color silently ignored to avoid misaligned yellow highlighter bars
    els.append({
        "elementId": "manifesto_text",
        "elementType": "text",
        "bounds": [72, 168, 816, 210],
        "content": {
            "style": "$coverTitle",
            "fontSize": q_fs,
            "lineHeight": 1.38,
            "color": "$darkText" if dark else "$text",
            "text": q_text,
            "align": ["left", "top"],
        },
    })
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
    return {
        "pageType": "content",
        "background": _make_dark_stage_background(deck_meta) if dark else {"type": "solid", "color": "$bg"},
        "elements": els,
    }


def _expand_closing_loop(spec: dict[str, Any], deck_meta: dict[str, Any]) -> dict[str, Any]:
    actions = _cap_items(list(spec.get("next_steps") or []), 3, deck_meta, int(deck_meta.get("_cur_page") or 0), "closing_loop", "next_steps")
    variant = resolve_macro_variant("closing_loop", spec, deck_meta)
    alt = expand_closing_variant(variant, spec, actions, deck_meta, _balance_display_title, _strip_leading_index)
    if alt is not None:
        return alt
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
            "bounds": [64, 152, 720, 96],
            "content": {
                "style": "$coverTitle",
                "fontSize": float(spec.get("title_size") or 36),
                "color": "$darkText" if dark else "$text",
                "text": _balance_display_title(spec.get("title") or "感谢聆听 · 敬请指正", float(spec.get("title_size") or 36), 720.0),
                "align": ["left", "top"],
            },
        },
    ]
    if spec.get("subtitle"):
        els.append({
            "elementId": "close_sub",
            "elementType": "text",
            "bounds": [64, 258, 640, 56],
            "content": {"style": "$coverSub", "color": "$darkMuted" if dark else "$muted", "text": str(spec["subtitle"]), "align": ["left", "top"]},
        })

    for i, act in enumerate(actions):
        y = 324 + i * 38
        clean_act = _strip_leading_index(act)
        els.append({
            "elementId": f"close_act_{i+1}",
            "elementType": "text",
            "bounds": [64, y, 680, 30],
            "content": {
                "style": "$body",
                "fontSize": 13.5,
                "color": "$darkText" if dark else "$text",
                "text": f"<p><span style=\"color:{acc_col};\"><strong>0{i+1}</strong></span>   {clean_act}</p>",
                "align": ["left", "middle"],
            },
        })

    meta_parts = [str(spec.get(k)).strip() for k in ("org", "contact", "date") if spec.get(k)]
    if meta_parts:
        els.append({
            "elementId": "close_meta",
            "elementType": "text",
            "bounds": [64, 474, 720, 24],
            "content": {"style": "$muted", "fontSize": 11, "color": "$darkMuted" if dark else "$muted", "text": "   |   ".join(meta_parts), "align": ["left", "middle"]},
        })

    return {
        "pageType": "final",
        "background": _make_dark_stage_background(deck_meta) if dark else {"type": "solid", "color": "$bg"},
        "elements": els,
    }


def _bento_tile_fill(tone: str, default_color: str = "$surface", default_alpha: float | None = None) -> tuple[dict[str, Any], bool]:
    """Return (fill_dict, is_dark_tile) for borderless Apple Keynote Bento tiles."""
    t = str(tone or "").strip().lower()
    if t == "dark":
        return {"type": "solid", "color": "$darkBg"}, True
    if t == "primary":
        return {"type": "solid", "color": "$primary", "alpha": 0.08}, False
    if t == "accent":
        return {"type": "solid", "color": "$accent", "alpha": 0.10}, False
    if t == "success":
        return {"type": "solid", "color": "$success", "alpha": 0.09}, False
    if t == "surface":
        return {"type": "solid", "color": "$surface"}, False
    fill: dict[str, Any] = {"type": "solid", "color": default_color}
    if default_alpha is not None:
        fill["alpha"] = default_alpha
    return fill, False


def _expand_bento_asymmetric(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """Apple Keynote-grade asymmetric borderless Editorial Bento grid (1 hero + 1 wide + 2 small)."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 122 if spec.get("subtitle") else 108
    synth_els = _make_synthesis_strip(spec, deck_meta)
    bot_y = synth_els[0]["bounds"][1] - 10 if synth_els else 492
    avail_h = bot_y - top_y
    gap = 14 if synth_els else 16
    top_h = int(round((avail_h - gap) * 0.46))
    sub_y = top_y + top_h + gap
    sub_h = avail_h - top_h - gap

    # Support either explicit keys (hero/top_right/bottom_left/bottom_right) or a 4-item `tiles` list
    tiles_list = _cap_items(list(spec.get("tiles") or []), 4, deck_meta, page_num, "bento_asymmetric", "tiles")
    hero = dict(spec.get("hero") or (tiles_list[0] if len(tiles_list) > 0 else {}))
    top_r = dict(spec.get("top_right") or (tiles_list[1] if len(tiles_list) > 1 else {}))
    bot_l = dict(spec.get("bottom_left") or (tiles_list[2] if len(tiles_list) > 2 else {}))
    bot_r = dict(spec.get("bottom_right") or (tiles_list[3] if len(tiles_list) > 3 else {}))

    # 1) Left Hero Vertical Block (380 x avail_h)
    hx, hy, hw, hh = 48.0, float(top_y), 380.0, float(avail_h)
    h_fill, h_dark = _bento_tile_fill(hero.get("tone", "primary"), "$primary", 0.08)
    h_txt = "$darkText" if h_dark else "$text"
    h_muted = "$darkMuted" if h_dark else "$muted"
    h_accent = "$darkAccent" if h_dark else "$primary"
    els.append({
        "elementId": "bento_hero_bg",
        "elementType": "shape",
        "bounds": [hx, hy, hw, hh],
        "shapeName": "roundRect",
        "adjustments": [4500],
        "fill": h_fill,
        "border": {"style": "solid", "width": 0.6, "color": "#FFFFFF1F" if h_dark else "$line"},
    })
    cur_y = hy + 22.0
    if hero.get("tag"):
        p_els, _ = _make_pastel_pill(
            "bento_hero_pill",
            str(hero["tag"]),
            hx + 24.0,
            cur_y,
            color=h_accent,
            bg_alpha=0.22 if h_dark else 0.13,
            font_size=10.5,
            height=22.0,
            max_w=240.0,
        )
        els.extend(p_els)
    if hero.get("icon"):
        els.append({
            "elementId": "bento_hero_icon",
            "elementType": "icon",
            "bounds": [hx + hw - 52.0, hy + 20.0, 28.0, 28.0],
            "iconName": str(hero["icon"]),
            "fill": {"type": "solid", "color": h_accent},
        })
    if hero.get("tag") or hero.get("icon"):
        cur_y += 40.0
    if hero.get("value"):
        els.append({
            "elementId": "bento_hero_val",
            "elementType": "text",
            "bounds": [hx + 24.0, cur_y, hw - 48.0, 58.0],
            "content": {
                "style": "$bigNum",
                "fontSize": 52,
                "color": h_accent,
                "text": _format_metric_unit_html(hero["value"], 52),
                "align": ["left", "middle"],
                "wrap": False,
            },
        })
        cur_y += 62.0
    if hero.get("delta"):
        ds = str(hero["delta"])
        dc = "$danger" if ds.startswith("-") else ("$darkAccent" if h_dark else "$success")
        p_els, _ = _make_pastel_pill(
            "bento_hero_delta",
            ds,
            hx + 24.0,
            cur_y,
            color=dc,
            bg_alpha=0.20 if h_dark else 0.13,
            font_size=11.0,
            height=22.0,
            max_w=200.0,
        )
        els.extend(p_els)
        cur_y += 32.0
    if hero.get("title"):
        els.append({
            "elementId": "bento_hero_title",
            "elementType": "text",
            "bounds": [hx + 24.0, cur_y + 4.0, hw - 48.0, 52.0],
            "content": {
                "style": "$heading",
                "fontSize": 18,
                "color": h_txt,
                "text": str(hero["title"]),
                "align": ["left", "top"],
            },
        })
        cur_y += 58.0
    hero_cutout = hero.get("cutout") or spec.get("cutout")
    if hero.get("body"):
        rem_h = max(36.0, hy + hh - cur_y - 20.0)
        body_w = (hw - 178.0) if hero_cutout else (hw - 48.0)
        els.append({
            "elementId": "bento_hero_body",
            "elementType": "text",
            "bounds": [hx + 24.0, cur_y, body_w, rem_h],
            "content": {
                "style": "$body",
                "fontSize": 13,
                "color": h_muted,
                "text": str(hero["body"]),
                "align": ["left", "top"],
            },
        })
    if hero_cutout:
        els.append({
            "elementId": "bento_hero_cutout",
            "elementType": "image",
            "bounds": [hx + hw - 150.0, hy + hh - 150.0, 136.0, 136.0],
            "src": str(hero_cutout),
            "fit": {"mode": "contain"},
        })

    # 2) Right-Top Wide Horizontal Block (468 x top_h)
    tx, ty, tw, th = 444.0, float(top_y), 468.0, float(top_h)
    t_fill, t_dark = _bento_tile_fill(top_r.get("tone", "accent"), "$accent", 0.10)
    t_txt = "$darkText" if t_dark else "$text"
    t_muted = "$darkMuted" if t_dark else "$muted"
    t_accent = "$darkAccent" if t_dark else "$accent"
    els.append({
        "elementId": "bento_top_bg",
        "elementType": "shape",
        "bounds": [tx, ty, tw, th],
        "shapeName": "roundRect",
        "adjustments": [9000],
        "fill": t_fill,
        "border": {"style": "solid", "width": 0.6, "color": "#FFFFFF1F" if t_dark else "$line"},
    })
    if top_r.get("value"):
        if top_r.get("tag"):
            p_els, _ = _make_pastel_pill(
                "bento_top_pill",
                str(top_r["tag"]),
                tx + 20.0,
                ty + 18.0,
                color=t_accent,
                bg_alpha=0.20 if t_dark else 0.14,
                font_size=10.0,
                height=21.0,
                max_w=166.0,
            )
            els.extend(p_els)
        els.append({
            "elementId": "bento_top_val",
            "elementType": "text",
            "bounds": [tx + 20.0, ty + (46.0 if top_r.get("tag") else 28.0), 174.0, 50.0],
            "content": {
                "style": "$bigNum",
                "fontSize": 36,
                "color": t_accent,
                "text": _format_metric_unit_html(top_r["value"], 36),
                "align": ["left", "middle"],
                "wrap": False,
            },
        })
        if top_r.get("delta"):
            ds = str(top_r["delta"])
            dc = "$danger" if ds.startswith("-") else "$success"
            p_els, _ = _make_pastel_pill(
                "bento_top_delta",
                ds,
                tx + 20.0,
                ty + th - 36.0,
                color=dc,
                bg_alpha=0.14,
                font_size=10.5,
                height=21.0,
                max_w=166.0,
            )
            els.extend(p_els)
        els.append({
            "elementId": "bento_top_vrule",
            "elementType": "line",
            "bounds": [tx + 202.0, ty + 22.0, 1.0, th - 44.0],
            "viewBox": [1, max(10, th - 44.0)],
            "points": f"0,0 0,{max(10, th - 44.0)}",
            "border": {"style": "solid", "width": 0.75, "color": "$line"},
        })
        if top_r.get("title"):
            els.append({
                "elementId": "bento_top_title",
                "elementType": "text",
                "bounds": [tx + 218.0, ty + 20.0, tw - 236.0, 44.0],
                "content": {
                    "style": "$heading",
                    "fontSize": 15.5,
                    "color": t_txt,
                    "text": str(top_r["title"]),
                    "align": ["left", "top"],
                },
            })
        if top_r.get("body"):
            els.append({
                "elementId": "bento_top_body",
                "elementType": "text",
                "bounds": [tx + 218.0, ty + 68.0, tw - 236.0, max(36.0, th - 84.0)],
                "content": {
                    "style": "$body",
                    "fontSize": 12,
                    "color": t_muted,
                    "text": str(top_r["body"]),
                    "align": ["left", "top"],
                },
            })
    else:
        ty_c = ty + 18.0
        if top_r.get("tag"):
            p_els, _ = _make_pastel_pill("bento_top_pill", str(top_r["tag"]), tx + 20.0, ty_c, color=t_accent, font_size=10.0, height=21.0)
            els.extend(p_els)
            ty_c += 30.0
        if top_r.get("title"):
            els.append({
                "elementId": "bento_top_title",
                "elementType": "text",
                "bounds": [tx + 20.0, ty_c, tw - 40.0, 30.0],
                "content": {"style": "$heading", "fontSize": 17, "color": t_txt, "text": str(top_r["title"]), "align": ["left", "top"]},
            })
            ty_c += 34.0
        if top_r.get("body"):
            els.append({
                "elementId": "bento_top_body",
                "elementType": "text",
                "bounds": [tx + 20.0, ty_c, tw - 40.0, max(36.0, ty + th - ty_c - 16.0)],
                "content": {"style": "$body", "fontSize": 12.5, "color": t_muted, "text": str(top_r["body"]), "align": ["left", "top"]},
            })

    # 3) Right-Bottom Two Paired Small Blocks (226 x sub_h each)
    for idx_s, (tile, sx, def_tone) in enumerate([(bot_l, 444.0, "surface"), (bot_r, 686.0, "surface")]):
        sw, sh = 226.0, float(sub_h)
        s_fill, s_dark = _bento_tile_fill(tile.get("tone", def_tone), "$surface")
        s_txt = "$darkText" if s_dark else "$text"
        s_muted = "$darkMuted" if s_dark else "$muted"
        s_acc = "$darkAccent" if s_dark else ("$primary" if idx_s == 0 else "$accent")
        pfx = f"bento_sub{idx_s + 1}"
        els.append({
            "elementId": f"{pfx}_bg",
            "elementType": "shape",
            "bounds": [sx, float(sub_y), sw, sh],
            "shapeName": "roundRect",
            "adjustments": [7500],
            "fill": s_fill,
            "border": {"style": "solid", "width": 0.6, "color": "#FFFFFF1F" if s_dark else "$line"},
        })
        sy_c = float(sub_y) + 16.0
        if tile.get("tag"):
            p_els, _ = _make_pastel_pill(
                f"{pfx}_pill",
                str(tile["tag"]),
                sx + 18.0,
                sy_c,
                color=s_acc,
                bg_alpha=0.20 if s_dark else 0.13,
                font_size=9.5,
                height=20.0,
                min_w=44.0,
                max_w=146.0,
            )
            els.extend(p_els)
        if tile.get("icon"):
            els.append({
                "elementId": f"{pfx}_icon",
                "elementType": "icon",
                "bounds": [sx + sw - 40.0, float(sub_y) + 14.0, 22.0, 22.0],
                "iconName": str(tile["icon"]),
                "fill": {"type": "solid", "color": s_acc},
            })
        if tile.get("tag") or tile.get("icon"):
            sy_c += 30.0
        if tile.get("value"):
            els.append({
                "elementId": f"{pfx}_val",
                "elementType": "text",
                "bounds": [sx + 18.0, sy_c, sw - 36.0, 38.0],
                "content": {
                    "style": "$bigNum",
                    "fontSize": 30,
                    "color": s_acc,
                    "text": _format_metric_unit_html(tile["value"], 30),
                    "align": ["left", "middle"],
                    "wrap": False,
                },
            })
            sy_c += 42.0
        if tile.get("title"):
            els.append({
                "elementId": f"{pfx}_title",
                "elementType": "text",
                "bounds": [sx + 18.0, sy_c, sw - 36.0, 26.0],
                "content": {
                    "style": "$heading",
                    "fontSize": 14,
                    "color": s_txt,
                    "text": str(tile["title"]),
                    "align": ["left", "top"],
                },
            })
            sy_c += 28.0
        if tile.get("body"):
            els.append({
                "elementId": f"{pfx}_body",
                "elementType": "text",
                "bounds": [sx + 18.0, sy_c, sw - 36.0, max(28.0, float(sub_y) + sh - sy_c - 14.0)],
                "content": {
                    "style": "$body",
                    "fontSize": 11.5,
                    "color": s_muted,
                    "text": str(tile["body"]),
                    "align": ["left", "top"],
                },
            })

    els.extend(synth_els)
    return {"pageType": "bento", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _arc_cubic_segments(cx: float, cy: float, r: float, a0: float, a1: float, steps: int = 2) -> list[tuple[float, float, float, float, float, float]]:
    """Approximate circular arc from angle a0 to a1 (radians) using cubic Bezier segments (exact for OOXML custGeom)."""
    segs = []
    da = (a1 - a0) / max(1, steps)
    for k in range(max(1, steps)):
        t0 = a0 + k * da
        t1 = t0 + da
        alpha = (4.0 / 3.0) * math.tan((t1 - t0) / 4.0)
        x0, y0 = cx + r * math.cos(t0), cy + r * math.sin(t0)
        x3, y3 = cx + r * math.cos(t1), cy + r * math.sin(t1)
        x1, y1 = x0 - alpha * r * math.sin(t0), y0 + alpha * r * math.cos(t0)
        x2, y2 = x3 + alpha * r * math.sin(t1), y3 - alpha * r * math.cos(t1)
        segs.append((x1, y1, x2, y2, x3, y3))
    return segs


def _annular_wedge_svg_path(cx: float, cy: float, r_in: float, r_out: float, a0: float, a1: float) -> str:
    """Build an M/C/L/Z SVG path for an annular arc segment (100% compatible with HTML SVG & OOXML custGeom)."""
    sx, sy = cx + r_out * math.cos(a0), cy + r_out * math.sin(a0)
    parts = [f"M {sx:.1f},{sy:.1f}"]
    for x1, y1, x2, y2, x3, y3 in _arc_cubic_segments(cx, cy, r_out, a0, a1, steps=2):
        parts.append(f"C {x1:.1f},{y1:.1f} {x2:.1f},{y2:.1f} {x3:.1f},{y3:.1f}")
    ix0, iy0 = cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)
    parts.append(f"L {ix0:.1f},{iy0:.1f}")
    for x1, y1, x2, y2, x3, y3 in _arc_cubic_segments(cx, cy, r_in, a1, a0, steps=2):
        parts.append(f"C {x1:.1f},{y1:.1f} {x2:.1f},{y2:.1f} {x3:.1f},{y3:.1f}")
    parts.append("Z")
    return " ".join(parts)


def _expand_flywheel_cycle(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """100% native editable vector flywheel / closed-loop cycle infographic (3~5 annular arc segments + center hub)."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 122 if spec.get("subtitle") else 108
    fw_field = "stages" if spec.get("stages") is not None else "items"
    stages = _cap_items(list(spec.get("stages") or spec.get("items") or []), 5, deck_meta, page_num, "flywheel_cycle", fw_field)
    n = max(3, min(5, len(stages))) if stages else 4
    if not stages:
        stages = [{"title": f"阶段 {i+1}", "desc": ""} for i in range(n)]

    # Centered flywheel ring box [330, top_y+26, 300, 300]
    box_x, box_y, box_s = 330.0, float(top_y + 32), 300.0
    cx, cy = box_s / 2.0, box_s / 2.0
    r_out, r_in = 142.0, 88.0
    gap_rad = 0.085
    step_rad = (2.0 * math.pi) / n
    start_offset = -math.pi / 2.0

    ring_styles = [
        {"type": "solid", "color": "$primary"},
        {"type": "solid", "color": "$accent"},
        {"type": "solid", "color": "$primary", "alpha": 0.72},
        {"type": "solid", "color": "$accent", "alpha": 0.74},
        {"type": "solid", "color": "$primary", "alpha": 0.50},
    ]

    for i, st in enumerate(stages[:n]):
        a0 = start_offset + i * step_rad + gap_rad / 2.0
        a1 = start_offset + (i + 1) * step_rad - gap_rad / 2.0
        svg_d = _annular_wedge_svg_path(cx, cy, r_in, r_out, a0, a1)
        els.append({
            "elementId": f"fw_arc_{i+1}",
            "elementType": "shape",
            "bounds": [box_x, box_y, box_s, box_s],
            "shapeName": "custom",
            "viewBox": [int(box_s), int(box_s)],
            "path": svg_d,
            "fill": ring_styles[i % len(ring_styles)],
        })
        # Stage number label inside the arc midpoint
        amid = (a0 + a1) / 2.0
        rmid = (r_in + r_out) / 2.0
        nx = box_x + cx + rmid * math.cos(amid) - 18.0
        ny = box_y + cy + rmid * math.sin(amid) - 12.0
        els.append({
            "elementId": f"fw_num_{i+1}",
            "elementType": "text",
            "bounds": [round(nx, 1), round(ny, 1), 36.0, 24.0],
            "content": {
                "style": "$heading",
                "fontSize": 14,
                "bold": True,
                "color": "#FFFFFF",
                "text": f"0{i+1}",
                "align": ["center", "middle"],
                "wrap": False,
            },
        })

    # Center anchor hub
    hub_d = 152.0
    hub_x = box_x + (box_s - hub_d) / 2.0
    hub_y = box_y + (box_s - hub_d) / 2.0
    els.append({
        "elementId": "fw_hub_bg",
        "elementType": "shape",
        "bounds": [hub_x, hub_y, hub_d, hub_d],
        "shapeName": "ellipse",
        "fill": {"type": "solid", "color": "$surface"},
        "border": {"style": "solid", "width": 1.2, "color": "$line"},
    })
    els.append({
        "elementId": "fw_hub_title",
        "elementType": "text",
        "bounds": [hub_x + 14, hub_y + (44 if spec.get("center_sub") else 56), hub_d - 28, 36],
        "content": {
            "style": "$heading",
            "fontSize": 16,
            "color": "$primary",
            "text": str(spec.get("center_title") or "增长飞轮"),
            "align": ["center", "middle"],
        },
    })
    if spec.get("center_sub"):
        els.append({
            "elementId": "fw_hub_sub",
            "elementType": "text",
            "bounds": [hub_x + 16, hub_y + 82, hub_d - 32, 34],
            "content": {
                "style": "$caption",
                "fontSize": 10.5,
                "color": "$muted",
                "text": str(spec["center_sub"]),
                "align": ["center", "top"],
            },
        })

    # Place stage callout descriptions symmetrically on right & left columns
    right_slots = []
    left_slots = []
    for i, st in enumerate(stages[:n]):
        amid = start_offset + (i + 0.5) * step_rad
        if math.cos(amid) >= -0.05:
            right_slots.append((i, st))
        else:
            left_slots.append((i, st))

    def _emit_side_notes(slot_list: list[tuple[int, Any]], x_text: float, align_h: str) -> None:
        m = len(slot_list)
        if not m:
            return
        avail = 320.0
        row_h = min(130.0, avail / m)
        start_y = box_y + max(0.0, (box_s - row_h * m) / 2.0)
        for k, (idx_orig, st) in enumerate(slot_list):
            sy = start_y + k * row_h
            st_t = st.get("title", "") if isinstance(st, dict) else str(st)
            st_d = st.get("desc", "") if isinstance(st, dict) else ""
            col = "$primary" if idx_orig % 2 == 0 else "$accent"
            els.append({
                "elementId": f"fw_st_h_{idx_orig+1}",
                "elementType": "text",
                "bounds": [x_text, sy + 4, 248.0, 24.0],
                "content": {
                    "style": "$heading",
                    "fontSize": 14,
                    "color": col,
                    "text": f"0{idx_orig+1}  {st_t}",
                    "align": [align_h, "top"],
                },
            })
            if st_d:
                els.append({
                    "elementId": f"fw_st_b_{idx_orig+1}",
                    "elementType": "text",
                    "bounds": [x_text, sy + 30, 248.0, max(36.0, row_h - 38.0)],
                    "content": {
                        "style": "$body",
                        "fontSize": 12,
                        "color": "$muted",
                        "text": st_d,
                        "align": [align_h, "top"],
                    },
                })

    _emit_side_notes(left_slots, 48.0, "right")
    _emit_side_notes(right_slots, 664.0, "left")

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_funnel_pyramid(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """100% native editable vector funnel or pyramid layers (custom trapezoids + leader lines + right annotations)."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 124 if spec.get("subtitle") else 110
    fp_field = "layers" if spec.get("layers") is not None else "stages"
    layers = _cap_items(list(spec.get("layers") or spec.get("stages") or []), 5, deck_meta, page_num, "funnel_pyramid", fp_field)
    n = max(1, len(layers))
    is_pyramid = str(spec.get("variant") or "funnel").strip().lower() == "pyramid"

    avail_h = 486.0 - top_y
    gap = 10.0
    layer_h = (avail_h - gap * (n - 1)) / n
    center_x = 248.0
    max_w, min_w = 380.0, 128.0

    fills = [
        {"type": "solid", "color": "$primary"},
        {"type": "solid", "color": "$primary", "alpha": 0.80},
        {"type": "solid", "color": "$primary", "alpha": 0.62},
        {"type": "solid", "color": "$accent", "alpha": 0.85},
        {"type": "solid", "color": "$accent"},
    ]

    for i, ly in enumerate(layers):
        y = top_y + i * (layer_h + gap)
        t0 = i / n
        t1 = (i + 1) / n
        if is_pyramid:
            w_top = min_w + (max_w - min_w) * t0
            w_bot = min_w + (max_w - min_w) * t1
        else:
            w_top = max_w - (max_w - min_w) * t0
            w_bot = max_w - (max_w - min_w) * t1

        box_w = max(w_top, w_bot)
        bx = center_x - box_w / 2.0
        dx_top = (box_w - w_top) / 2.0
        dx_bot = (box_w - w_bot) / 2.0
        path_d = (
            f"M {dx_top:.1f},0 L {dx_top + w_top:.1f},0 "
            f"L {dx_bot + w_bot:.1f},{layer_h:.1f} L {dx_bot:.1f},{layer_h:.1f} Z"
        )
        els.append({
            "elementId": f"fp_trap_{i+1}",
            "elementType": "shape",
            "bounds": [round(bx, 1), round(y, 1), round(box_w, 1), round(layer_h, 1)],
            "shapeName": "custom",
            "viewBox": [int(round(box_w)), int(round(layer_h))],
            "path": path_d,
            "fill": fills[i % len(fills)],
        })

        lbl = ly.get("label", ly.get("title", f"Layer {i+1}")) if isinstance(ly, dict) else str(ly)
        val = str(ly.get("value", "")) if isinstance(ly, dict) else ""
        desc = str(ly.get("desc", ly.get("note", ""))) if isinstance(ly, dict) else ""
        in_txt = f"{lbl}  {val}".strip() if (val and len(lbl) <= 8) else lbl
        els.append({
            "elementId": f"fp_in_{i+1}",
            "elementType": "text",
            "bounds": [round(center_x - min(w_top, w_bot) * 0.48, 1), round(y + 4, 1), round(min(w_top, w_bot) * 0.96, 1), round(layer_h - 8, 1)],
            "content": {
                "style": "$heading",
                "fontSize": 13.5,
                "bold": True,
                "color": "#FFFFFF",
                "text": in_txt,
                "align": ["center", "middle"],
            },
        })

        # Horizontal leader line from right trapezoid midpoint to right annotation column
        right_edge = center_x + ((w_top + w_bot) / 4.0) + 8.0
        line_end = 472.0
        mid_y = y + layer_h / 2.0
        if line_end > right_edge + 6:
            els.append({
                "elementId": f"fp_line_{i+1}",
                "elementType": "line",
                "bounds": [round(right_edge, 1), round(mid_y, 1), round(line_end - right_edge, 1), 1],
                "viewBox": [max(1, int(round(line_end - right_edge))), 1],
                "points": f"0,0 {max(1, int(round(line_end - right_edge)))},0",
                "border": {"style": "dash", "width": 0.9, "color": "$line"},
            })

        if val:
            els.append({
                "elementId": f"fp_val_{i+1}",
                "elementType": "text",
                "bounds": [482.0, round(y + 4, 1), 108.0, round(layer_h - 8, 1)],
                "content": {
                    "style": "$bigNum",
                    "fontSize": 22,
                    "color": "$primary" if i < n - 1 else "$accent",
                    "text": val,
                    "align": ["left", "middle"],
                    "wrap": False,
                },
            })
        els.append({
            "elementId": f"fp_desc_{i+1}",
            "elementType": "text",
            "bounds": [598.0 if val else 482.0, round(y + 4, 1), 314.0 if val else 430.0, round(layer_h - 8, 1)],
            "content": {
                "style": "$body",
                "fontSize": 12.5,
                "color": "$text" if not val else "$muted",
                "text": desc or lbl,
                "align": ["left", "middle"],
            },
        })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_progress_bars_board(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """100% native editable pill progress bars or before/after dumbbell comparison board."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 126 if spec.get("subtitle") else 112
    items = _cap_items(list(spec.get("items") or []), 6, deck_meta, page_num, "progress_bars_board", "items")
    n = max(1, len(items))
    avail_h = 486.0 - top_y
    row_h = min(72.0, avail_h / n)
    track_x, track_w, track_h = 316.0, 388.0, 14.0

    for i, it in enumerate(items):
        y = top_y + i * row_h
        lbl = str(it.get("label", f"指标 {i+1}"))
        note = str(it.get("note", ""))
        status = str(it.get("status", ""))
        els.append({
            "elementId": f"pb_lbl_{i+1}",
            "elementType": "text",
            "bounds": [48.0, round(y + 6, 1), 252.0, 22.0],
            "content": {"style": "$heading", "fontSize": 13.5, "text": lbl, "align": ["left", "middle"]},
        })
        if note:
            els.append({
                "elementId": f"pb_note_{i+1}",
                "elementType": "text",
                "bounds": [48.0, round(y + 28, 1), 252.0, 20.0],
                "content": {"style": "$caption", "fontSize": 10.5, "color": "$muted", "text": note, "align": ["left", "top"]},
            })

        bar_y = y + 16.0
        # Background pill track
        els.append({
            "elementId": f"pb_trk_{i+1}",
            "elementType": "shape",
            "bounds": [track_x, round(bar_y, 1), track_w, track_h],
            "shapeName": "roundRect",
            "adjustments": [50000],
            "fill": {"type": "solid", "color": "$surface"},
        })

        if "before" in it and "after" in it:
            # Dumbbell before -> after comparison mode
            b_pct = max(0.0, min(100.0, float(it["before"])))
            a_pct = max(0.0, min(100.0, float(it["after"])))
            lo_x = track_x + (min(b_pct, a_pct) / 100.0) * track_w
            hi_x = track_x + (max(b_pct, a_pct) / 100.0) * track_w
            els.append({
                "elementId": f"pb_span_{i+1}",
                "elementType": "shape",
                "bounds": [round(lo_x, 1), round(bar_y + 3, 1), max(6.0, round(hi_x - lo_x, 1)), track_h - 6],
                "shapeName": "roundRect",
                "adjustments": [50000],
                "fill": {"type": "solid", "color": "$primary", "alpha": 0.45},
            })
            for tag_k, px_v, col_v in [("b", b_pct, "$muted"), ("a", a_pct, "$primary")]:
                dx = track_x + (px_v / 100.0) * track_w - 8.0
                els.append({
                    "elementId": f"pb_dot_{tag_k}_{i+1}",
                    "elementType": "shape",
                    "bounds": [round(dx, 1), round(bar_y - 1, 1), 16.0, 16.0],
                    "shapeName": "ellipse",
                    "fill": {"type": "solid", "color": col_v},
                })
            val_txt = str(it.get("value") or f"{b_pct:g}% → {a_pct:g}%")
        else:
            pct = max(0.0, min(100.0, float(it.get("percent", 0))))
            fill_w = max(14.0, round((pct / 100.0) * track_w, 1))
            bar_col = str(it.get("color") or ("$accent" if it.get("highlight") else "$primary"))
            els.append({
                "elementId": f"pb_fill_{i+1}",
                "elementType": "shape",
                "bounds": [track_x, round(bar_y, 1), fill_w, track_h],
                "shapeName": "roundRect",
                "adjustments": [50000],
                "fill": {"type": "solid", "color": bar_col},
            })
            val_txt = str(it.get("value") or f"{pct:g}%")

        els.append({
            "elementId": f"pb_val_{i+1}",
            "elementType": "text",
            "bounds": [718.0, round(y + 8, 1), 94.0, 28.0],
            "content": {
                "style": "$heading",
                "fontSize": 16,
                "bold": True,
                "color": "$accent" if it.get("highlight") else "$primary",
                "text": val_txt,
                "align": ["right", "middle"],
                "wrap": False,
            },
        })
        if status:
            st_col = "$danger" if any(k in status for k in ("风险", "滞后", "预警")) else ("$success" if any(k in status for k in ("达标", "完成", "闭环", "超额")) else "$primary")
            p_els, _ = _make_pastel_pill(
                f"pb_st_{i+1}",
                status,
                822.0,
                round(y + 12, 1),
                color=st_col,
                bg_alpha=0.12,
                font_size=10.0,
                height=21.0,
                min_w=54.0,
                max_w=90.0,
            )
            els.extend(p_els)
        if i < n - 1:
            els.append({
                "elementId": f"pb_rule_{i+1}",
                "elementType": "line",
                "bounds": [48.0, round(y + row_h - 4, 1), 864.0, 1],
                "viewBox": [864, 1],
                "points": "0,0 864,0",
                "border": {"style": "solid", "width": 0.5, "color": "$line"},
            })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_pictogram_stats(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """100% native editable vector pictogram / waffle icon grid (e.g. 7 out of 10 icons highlighted)."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 126 if spec.get("subtitle") else 112

    total_cnt = max(5, min(25, int(spec.get("total", 10))))
    active_cnt = max(0, min(total_cnt, int(spec.get("active", 7))))
    icon_name = str(spec.get("icon") or "fas:car")
    active_col = str(spec.get("active_color") or "$primary")
    inactive_col = str(spec.get("inactive_color") or "#CBD5E1")

    # Left hero insight zone (x=48..366)
    ly = float(top_y + 18)
    if spec.get("tag"):
        p_els, _ = _make_pastel_pill("pic_tag", str(spec["tag"]), 48.0, ly, color=active_col, bg_alpha=0.12)
        els.extend(p_els)
        ly += 34.0
    val_str = str(spec.get("value") or f"{active_cnt} / {total_cnt}")
    els.append({
        "elementId": "pic_val",
        "elementType": "text",
        "bounds": [48.0, ly, 316.0, 74.0],
        "content": {"style": "$bigNum", "fontSize": 56, "color": active_col, "text": _format_metric_unit_html(val_str, 56), "align": ["left", "middle"], "wrap": False},
    })
    ly += 82.0
    if spec.get("headline"):
        els.append({
            "elementId": "pic_head",
            "elementType": "text",
            "bounds": [48.0, ly, 316.0, 56.0],
            "content": {"style": "$heading", "fontSize": 18, "color": "$text", "text": str(spec["headline"]), "align": ["left", "top"]},
        })
        ly += 62.0
    if spec.get("body"):
        els.append({
            "elementId": "pic_body",
            "elementType": "text",
            "bounds": [48.0, ly, 316.0, max(48.0, 482.0 - ly)],
            "content": {"style": "$body", "fontSize": 13, "color": "$muted", "text": str(spec["body"]), "align": ["left", "top"]},
        })

    # Right soft backdrop + native icon matrix (x=396..912)
    panel_x, panel_y, panel_w, panel_h = 396.0, float(top_y + 6), 516.0, 356.0
    els.append({
        "elementId": "pic_panel_bg",
        "elementType": "shape",
        "bounds": [panel_x, panel_y, panel_w, panel_h],
        "shapeName": "roundRect",
        "adjustments": [5500],
        "fill": {"type": "solid", "color": "$surface"},
    })
    cols = 5
    rows = math.ceil(total_cnt / cols)
    pad_x, pad_y = 44.0, 40.0
    grid_w = panel_w - pad_x * 2
    grid_h = panel_h - pad_y * 2 - 36.0
    cell_w = grid_w / cols
    cell_h = grid_h / max(1, rows)
    icon_sz = min(58.0, cell_w * 0.64, cell_h * 0.68)

    for idx in range(total_cnt):
        r, c = divmod(idx, cols)
        ix = panel_x + pad_x + c * cell_w + (cell_w - icon_sz) / 2.0
        iy = panel_y + pad_y + r * cell_h + (cell_h - icon_sz) / 2.0
        els.append({
            "elementId": f"pic_ic_{idx+1}",
            "elementType": "icon",
            "bounds": [round(ix, 1), round(iy, 1), round(icon_sz, 1), round(icon_sz, 1)],
            "iconName": icon_name,
            "fill": {"type": "solid", "color": active_col if idx < active_cnt else inactive_col},
        })

    # Bottom legend inside panel
    leg_y = panel_y + panel_h - 34.0
    els.append({
        "elementId": "pic_leg_dot1",
        "elementType": "shape",
        "bounds": [panel_x + 44, leg_y + 4, 10, 10],
        "shapeName": "ellipse",
        "fill": {"type": "solid", "color": active_col},
    })
    els.append({
        "elementId": "pic_leg_txt1",
        "elementType": "text",
        "bounds": [panel_x + 60, leg_y, 180, 18],
        "content": {"style": "$caption", "fontSize": 11, "bold": True, "color": "$text", "text": str(spec.get("active_label") or f"已达成 / 选装 ({active_cnt})"), "align": ["left", "middle"], "wrap": False},
    })
    els.append({
        "elementId": "pic_leg_dot2",
        "elementType": "shape",
        "bounds": [panel_x + 260, leg_y + 4, 10, 10],
        "shapeName": "ellipse",
        "fill": {"type": "solid", "color": inactive_col},
    })
    els.append({
        "elementId": "pic_leg_txt2",
        "elementType": "text",
        "bounds": [panel_x + 276, leg_y, 180, 18],
        "content": {"style": "$caption", "fontSize": 11, "color": "$muted", "text": str(spec.get("inactive_label") or f"其余 ({total_cnt - active_cnt})"), "align": ["left", "middle"], "wrap": False},
    })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


def _expand_matrix_2x2(spec: dict[str, Any], page_num: int, total_pages: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
    """100% native editable 2x2 bubble decision matrix (quadrant tints + axes + sized bubbles)."""
    els = _header_and_footer(spec, page_num, total_pages, deck_meta)
    top_y = 122 if spec.get("subtitle") else 108

    mx, my, mw, mh = 92.0, float(top_y + 12), 808.0, 344.0
    half_w, half_h = mw / 2.0, mh / 2.0
    q_labels = list(spec.get("quadrants") or ["高价值 · 审慎推进", "核心战略 · 优先投入", "维持现状 · 观察", "速赢项目 · 敏捷落地"])
    q_specs = [
        ("tl", mx, my, "$surface", 0.55, q_labels[0] if len(q_labels) > 0 else ""),
        ("tr", mx + half_w, my, "$primary", 0.08, q_labels[1] if len(q_labels) > 1 else ""),
        ("bl", mx, my + half_h, "$surface", 0.35, q_labels[2] if len(q_labels) > 2 else ""),
        ("br", mx + half_w, my + half_h, "$accent", 0.07, q_labels[3] if len(q_labels) > 3 else ""),
    ]
    for qid, qx, qy, qcol, qalpha, qtxt in q_specs:
        els.append({
            "elementId": f"mx_qbg_{qid}",
            "elementType": "shape",
            "bounds": [round(qx, 1), round(qy, 1), round(half_w, 1), round(half_h, 1)],
            "shapeName": "rect",
            "fill": {"type": "solid", "color": qcol, "alpha": qalpha},
        })
        if qtxt:
            is_right = qid in ("tr", "br")
            is_bot = qid in ("bl", "br")
            els.append({
                "elementId": f"mx_qlbl_{qid}",
                "elementType": "text",
                "bounds": [round(qx + 12, 1), round(qy + (half_h - 28 if is_bot else 10), 1), round(half_w - 24, 1), 20.0],
                "content": {
                    "style": "$kicker",
                    "fontSize": 10.5,
                    "color": "$primary" if qid == "tr" else "$muted",
                    "text": qtxt,
                    "align": ["right" if is_right else "left", "middle"],
                    "wrap": False,
                },
            })

    # Center crosshair axes with stealth arrowheads
    els.append({
        "elementId": "mx_axis_x",
        "elementType": "line",
        "bounds": [mx, round(my + half_h, 1), mw, 2],
        "viewBox": [int(mw), 2],
        "points": f"0,1 {int(mw)},1",
        "arrow": [None, "stealth"],
        "border": {"style": "solid", "width": 1.2, "color": "$muted"},
    })
    els.append({
        "elementId": "mx_axis_y",
        "elementType": "line",
        "bounds": [round(mx + half_w, 1), my, 2, mh],
        "viewBox": [2, int(mh)],
        "points": f"1,{int(mh)} 1,0",
        "arrow": [None, "stealth"],
        "border": {"style": "solid", "width": 1.2, "color": "$muted"},
    })

    # Axis labels
    x_lbl = str(spec.get("x_label") or "落地可行性 / 投入效率 →")
    y_lbl = str(spec.get("y_label") or "↑ 战略价值")
    els.append({
        "elementId": "mx_xlabel",
        "elementType": "text",
        "bounds": [mx + mw - 220, my + mh + 6, 220, 20],
        "content": {"style": "$caption", "fontSize": 10.5, "bold": True, "color": "$muted", "text": x_lbl, "align": ["right", "middle"], "wrap": False},
    })
    els.append({
        "elementId": "mx_ylabel",
        "elementType": "text",
        "bounds": [48, my, 42, 76],
        "content": {"style": "$caption", "fontSize": 10.5, "bold": True, "color": "$muted", "text": y_lbl, "align": ["center", "top"]},
    })

    # Plot native bubbles (x, y in 0..100; size in 1..5)
    mx_items = _cap_items(list(spec.get("items") or []), 10, deck_meta, page_num, "matrix_2x2", "items")
    for bi, item in enumerate(mx_items):
        xv = max(8.0, min(92.0, float(item.get("x", 50))))
        yv = max(10.0, min(90.0, float(item.get("y", 50))))
        sz = max(1.0, min(5.0, float(item.get("size", 3))))
        diam = 26.0 + sz * 9.0
        cx = mx + (xv / 100.0) * mw
        cy = my + (1.0 - yv / 100.0) * mh
        bcol = str(item.get("color") or ("$primary" if (xv >= 50 and yv >= 50) else ("$accent" if xv >= 50 else "$muted")))
        els.append({
            "elementId": f"mx_bub_{bi+1}",
            "elementType": "shape",
            "bounds": [round(cx - diam / 2.0, 1), round(cy - diam / 2.0, 1), round(diam, 1), round(diam, 1)],
            "shapeName": "ellipse",
            "fill": {"type": "solid", "color": bcol, "alpha": 0.86},
            "border": {"style": "solid", "width": 1.5, "color": "#FFFFFF"},
        })
        name = str(item.get("name", f"P{bi+1}"))
        els.append({
            "elementId": f"mx_blbl_{bi+1}",
            "elementType": "text",
            "bounds": [round(cx - 56.0, 1), round(cy + diam / 2.0 + 2.0, 1), 112.0, 18.0],
            "content": {
                "style": "$caption",
                "fontSize": 10.5,
                "bold": True,
                "color": "$text",
                "text": name,
                "align": ["center", "top"],
                "wrap": False,
            },
        })

    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": els}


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
    "bento_asymmetric": _expand_bento_asymmetric,
    "flywheel_cycle": _expand_flywheel_cycle,
    "funnel_pyramid": _expand_funnel_pyramid,
    "progress_bars_board": _expand_progress_bars_board,
    "pictogram_stats": _expand_pictogram_stats,
    "matrix_2x2": _expand_matrix_2x2,
}

_COMMON_SLIDE_META_FIELDS: frozenset[str] = frozenset({
    "macro", "slug", "pageType", "notes", "transition", "watermark", "dark",
})
_HEADER_CHROME_FIELDS: frozenset[str] = frozenset({
    "section", "kicker", "title", "subtitle", "source", "tags", "badge",
})
_SO_WHAT_FIELDS: frozenset[str] = frozenset({"so_what", "so_what_label", "synthesis"})

MACRO_CONSUMED_FIELDS: dict[str, frozenset[str]] = {
    "cover_editorial": _COMMON_SLIDE_META_FIELDS | {"kicker", "tag", "title", "title_size", "subtitle", "status_line", "image", "image_position", "cutout", "org", "author", "date"},
    "cover_split_image": _COMMON_SLIDE_META_FIELDS | {"variant", "kicker", "tag", "title", "title_size", "subtitle", "status_line", "image", "image_position", "org", "author", "date"},
    "chapter_divider": _COMMON_SLIDE_META_FIELDS | {"variant", "number", "title", "subtitle", "image", "image_position", "cutout", "items"},
    "toc_editorial": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | {"variant", "toc_heading", "toc_desc", "items"},
    "asymmetric_3_7": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"left_metric", "left_heading", "left_body", "cutout", "points"},
    "kpi_editorial_row": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"metrics", "pill_deltas", "takeaway", "takeaway_label"},
    "chart_left_insights": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"chart", "callout_number", "callout_label", "insights"},
    "two_col_compare": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"left", "right"},
    "timeline_horizontal": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"variant", "stages"},
    "table_three_line": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"headers", "rows", "columnWidths", "note"},
    "architecture_layers": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"layers"},
    "image_left_points": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"image", "image_fit", "image_position", "image_shape", "image_frame", "frame_title", "image_caption", "floating_badge", "points"},
    "quote_manifesto": _COMMON_SLIDE_META_FIELDS | {"quote", "title", "attribution", "font_size"},
    "closing_loop": _COMMON_SLIDE_META_FIELDS | {"variant", "title", "title_size", "subtitle", "next_steps", "image", "image_position", "org", "contact", "date"},
    "bento_asymmetric": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | _SO_WHAT_FIELDS | {"hero", "top_right", "bottom_left", "bottom_right", "tiles", "cutout"},
    "flywheel_cycle": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | {"center_title", "center_sub", "stages", "items"},
    "funnel_pyramid": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | {"variant", "layers", "stages"},
    "progress_bars_board": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | {"items"},
    "pictogram_stats": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | {"icon", "total", "active", "value", "headline", "body", "active_label", "inactive_label", "active_color", "inactive_color", "tag"},
    "matrix_2x2": _COMMON_SLIDE_META_FIELDS | _HEADER_CHROME_FIELDS | {"quadrants", "x_label", "y_label", "items"},
}

VARIANT_UNCONSUMED_FIELDS: dict[tuple[str, str], frozenset[str]] = {
    ("cover_split_image", "top_bottom_editorial"): frozenset({"status_line"}),
    ("cover_split_image", "center_poster"): frozenset({"status_line"}),
    ("chapter_divider", "classic_line"): frozenset({"items"}),
    ("chapter_divider", "split_panel"): frozenset({"image", "image_position"}),
    ("chapter_divider", "center_minimal"): frozenset({"image", "image_position", "cutout", "items"}),
    ("chapter_divider", "bottom_band"): frozenset({"cutout", "items"}),
    ("toc_editorial", "dark_split"): frozenset({"subtitle", "tags", "badge", "source"}),
    ("closing_loop", "center_signoff"): frozenset({"next_steps"}),
    ("closing_loop", "banner_echo"): frozenset({"next_steps"}),
    ("closing_loop", "action_list"): frozenset({"image", "image_position"}),
}


def _is_non_empty_field(val: Any) -> bool:
    if val is None or val is False:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    if isinstance(val, (list, dict, tuple, set)):
        return len(val) > 0
    return True


def _warn_unconsumed_macro_fields(
    macro: str,
    variant: str | None,
    spec: dict[str, Any],
    page_num: int,
    style_warnings: list[str],
) -> None:
    allowed = MACRO_CONSUMED_FIELDS.get(macro)
    if allowed is None:
        return
    unconsumed: list[str] = []
    for k, v in spec.items():
        if not _is_non_empty_field(v):
            continue
        if k not in allowed:
            unconsumed.append(k)
    if unconsumed:
        style_warnings.append(
            f"P{page_num} ({macro}): unconsumed field(s) {unconsumed} are not supported by this macro"
        )
    if variant:
        v_ignored = set(VARIANT_UNCONSUMED_FIELDS.get((macro, variant), ()))
        if macro == "toc_editorial" and variant in ("grid_cards", "columns"):
            if _is_non_empty_field(spec.get("title")):
                v_ignored.add("toc_heading")
            if _is_non_empty_field(spec.get("subtitle")):
                v_ignored.add("toc_desc")
        v_dropped = [k for k in sorted(v_ignored) if _is_non_empty_field(spec.get(k))]
        if v_dropped:
            style_warnings.append(
                f"P{page_num} ({macro}/{variant}): field(s) {v_dropped} are not rendered by variant '{variant}'"
            )


def _apply_auto_palette_from_cover(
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
        # Derive harmonious light pastel surface & border from extracted primary hue
        if not is_dark:
            sr, sg, sb = colorsys.hls_to_rgb(h, 0.955, min(0.45, max(0.18, s * 0.55)))
            lr, lg, lb = colorsys.hls_to_rgb(h, 0.87, min(0.35, max(0.14, s * 0.45)))
            colors["surface"] = f"#{int(sr*255):02X}{int(sg*255):02X}{int(sb*255):02X}"
            colors["line"] = f"#{int(lr*255):02X}{int(lg*255):02X}{int(lb*255):02X}"
        # Complementary warm/cool accent shift (+0.42 hue) for vibrant contrast
        ar, ag, ab = colorsys.hls_to_rgb((h + 0.42) % 1.0, 0.52 if not is_dark else 0.64, min(0.82, max(0.55, s)))
        comp_hex = f"#{int(ar*255):02X}{int(ag*255):02X}{int(ab*255):02X}"
        colors["accent"] = comp_hex
        # Derived 6-color harmonious chart palette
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


def compile_blueprint_to_pptd(
    blueprint_path: Path,
    out_dir: Path,
    report: dict[str, Any] | None = None,
    *,
    force: bool = False,
) -> Path:
    """
    Compile a high-level deck blueprint YAML (using macros or raw elements)
    into a standard, self-contained .pptd v2 directory (deck.pptd + pages/*.page + media/).
    """
    bp, err = load_yaml_safe(blueprint_path)
    if err or not isinstance(bp, dict):
        raise ValueError(f"Invalid blueprint YAML: {err}")

    validate_blueprint_null_keys(bp)
    slides_in = list(bp.get("slides") or bp.get("pages") or [])
    validate_layout_inputs(slides_in, valid_macros=frozenset(MACRO_REGISTRY.keys()))

    with deck_write_lock(out_dir, action="compile_force" if force else "compile"):
        return _compile_blueprint_locked(blueprint_path, out_dir, bp, slides_in, report=report, force=force)


def _compile_blueprint_locked(
    blueprint_path: Path,
    out_dir: Path,
    bp: dict[str, Any],
    slides_in: list[Any],
    report: dict[str, Any] | None = None,
    *,
    force: bool = False,
) -> Path:
    overwrite_backup_rev = check_compile_overwrite_guard(out_dir, force=force)

    out_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = out_dir / "pages"
    media_dir = out_dir / "media"
    pages_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    theme_id = resolve_theme_id(bp.get("theme_id") or "cleanroom_optical_silver")
    theme_block = build_pptd_theme_block(theme_id)
    orig_dark_bg = str((theme_block.get("colors") or {}).get("darkBg") or "")
    orig_dark_text = str((theme_block.get("colors") or {}).get("darkText") or "#F8FAFC")
    themes_all = load_themes()
    is_dark_theme = (themes_all.get(theme_id, {}).get("mode") == "dark")

    # Optional P1/P2 Chameleon Auto-Palette from cover image or explicit style_reference image
    style_warnings = []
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
                _apply_auto_palette_from_cover(c_path, theme_block, is_dark_theme)

    override_colors = bp.get("theme_override", {}).get("colors") if isinstance(bp.get("theme_override"), dict) else {}
    if not isinstance(override_colors, dict):
        override_colors = {}

    if isinstance(bp.get("theme_override"), dict):
        for k, v in bp["theme_override"].items():
            if isinstance(v, dict) and isinstance(theme_block.get(k), dict):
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

    layout_profile = str(bp.get("layout_profile") or themes_all.get(theme_id, {}).get("layout_profile") or "classic").strip().lower()
    deck_meta: dict[str, Any] = {
        "footer_text": str(bp.get("footer_text") or "").strip(),
        "is_dark_theme": is_dark_theme,
        "layout_profile": layout_profile,
        "style_warnings": style_warnings,
        "resolved_variants": [],
        "theme_colors": dict(theme_block.get("colors") or {}),
        "body_leading": float(theme_block["textStyles"].get("body", {}).get("lineHeight", 1.35)),
    }

    # Optional Opt-In brand VI logo copy into media/
    brand_id = str(bp.get("brand_id") or "").strip()
    if bp.get("use_brand_logo") and brand_id:
        from ..shared.brand_vi import BRANDS_DIR, get_logo_right_bounds, resolve_brand
        entry = resolve_brand(brand_id)
        if entry:
            for key, dest_key in [("logo_light_bg", "brand_logo_light"), ("logo_dark_bg", "brand_logo_dark")]:
                rel = entry.get(key)
                if rel and (BRANDS_DIR / rel).exists():
                    dst = media_dir / Path(rel).name
                    shutil.copy2(BRANDS_DIR / rel, dst)
                    deck_meta[dest_key] = f"media/{dst.name}"
                    if "brand_logo_bounds" not in deck_meta:
                        deck_meta["brand_logo_bounds"] = get_logo_right_bounds(BRANDS_DIR / rel)

    total = len(slides_in)
    page_refs: list[str] = []
    copied_media: list[str] = []
    missing_media: list[str] = []
    missing_media_details: list[dict[str, Any]] = []

    claimed_media: dict[str, str] = {}

    def _record_missing(ref: str, searched: list[str]) -> None:
        if ref not in missing_media:
            missing_media.append(ref)
            missing_media_details.append({"ref": ref, "searched": searched})

    def _localize_image_ref(ref_str: Any) -> str:
        s = str(ref_str or "").strip()
        if not s:
            return s
        if s.startswith(("http://", "https://", "media/")):
            if resolve_deck_media_path(out_dir, s) is None:
                _record_missing(s, [str((out_dir / s).resolve())])
            return s
        src_img = Path(s)
        searched: list[str] = []
        if src_img.is_absolute():
            searched.append(str(src_img))
        else:
            c1 = (blueprint_path.parent / src_img).resolve()
            c2 = (SKILL_ROOT / "assets" / "curated_media" / src_img).resolve()
            searched.extend([str(c1), str(c2)])
            src_img = c1 if c1.exists() else c2
        if src_img.exists() and src_img.is_file():
            src_bytes = src_img.read_bytes()
            src_hash = hashlib.sha256(src_bytes).hexdigest()
            dst_name = src_img.name
            if dst_name in claimed_media and claimed_media[dst_name] != src_hash:
                dst_name = f"{src_img.stem}_{src_hash[:8]}{src_img.suffix}"
            dst_img = media_dir / dst_name
            need_copy = True
            if dst_img.exists():
                try:
                    if hashlib.sha256(dst_img.read_bytes()).hexdigest() == src_hash:
                        need_copy = False
                except OSError:
                    need_copy = True
            if need_copy:
                shutil.copy2(src_img, dst_img)
            claimed_media[dst_name] = src_hash
            rel_media = f"media/{dst_img.name}"
            if rel_media not in copied_media:
                copied_media.append(rel_media)
            return rel_media
        _record_missing(s, searched)
        return s

    for idx, slide_spec in enumerate(slides_in, start=1):
        deck_meta["_cur_page"] = idx
        # Copy any referenced external local images (macro image, background image, or raw elements image) into media/
        spec_copy = dict(slide_spec)
        if spec_copy.get("image"):
            spec_copy["image"] = _localize_image_ref(spec_copy["image"])
            if idx == 1 and not deck_meta.get("cover_image"):
                deck_meta["cover_image"] = spec_copy["image"]
                if spec_copy.get("image_position") is not None:
                    deck_meta["cover_image_position"] = spec_copy["image_position"]
        if spec_copy.get("cutout"):
            spec_copy["cutout"] = _localize_image_ref(spec_copy["cutout"])
        if isinstance(spec_copy.get("hero"), dict) and spec_copy["hero"].get("cutout"):
            hero_c = dict(spec_copy["hero"])
            hero_c["cutout"] = _localize_image_ref(hero_c["cutout"])
            spec_copy["hero"] = hero_c
        if isinstance(spec_copy.get("tiles"), list):
            tiles_c = []
            for tl in spec_copy["tiles"]:
                if isinstance(tl, dict) and tl.get("cutout"):
                    tl_c = dict(tl)
                    tl_c["cutout"] = _localize_image_ref(tl_c["cutout"])
                    tiles_c.append(tl_c)
                else:
                    tiles_c.append(tl)
            spec_copy["tiles"] = tiles_c

        macro = spec_copy.get("macro")
        if macro and macro in MACRO_REGISTRY:
            deck_meta.pop("_last_variant", None)
            page_obj = MACRO_REGISTRY[macro](spec_copy, idx, total, deck_meta)
            _warn_unconsumed_macro_fields(
                macro,
                deck_meta.get("_last_variant"),
                slide_spec,
                idx,
                style_warnings,
            )
        elif "elements" in spec_copy or "layout" in spec_copy:
            from .layout_solver import LayoutSolver, solve_connectors

            is_dark_slide = bool(spec_copy.get("dark", False)) or is_dark_theme
            bg_default = {"type": "solid", "color": "$darkBg" if is_dark_slide else "$bg"}
            bg_raw = dict(spec_copy.get("background") or bg_default)
            if bg_raw.get("type") == "image" and bg_raw.get("src"):
                bg_raw["src"] = _localize_image_ref(bg_raw["src"])

            els_out: list[dict[str, Any]] = []
            use_chrome = spec_copy.get("chrome")
            top_y = 128.0 if spec_copy.get("subtitle") else (106.0 if spec_copy.get("title") else 48.0)
            synth_els = _make_synthesis_strip(spec_copy, deck_meta) if use_chrome is not False else []
            bot_y = synth_els[0]["bounds"][1] - 12 if synth_els else 490.0
            if use_chrome is None and (spec_copy.get("title") or spec_copy.get("section")):
                use_chrome = "layout" in spec_copy or _fits_shared_header(spec_copy, top_y, bot_y)
            if use_chrome:
                els_out.extend(_header_and_footer(spec_copy, idx, total, deck_meta, dark=is_dark_slide))
                els_out.extend(synth_els)
                body_bounds = [48.0, top_y, 864.0, max(60.0, bot_y - top_y)]
            else:
                body_bounds = [48.0, 48.0, 864.0, 444.0]

            solver = LayoutSolver(is_dark=is_dark_slide, localize_image=_localize_image_ref)
            if isinstance(spec_copy.get("layout"), dict):
                ly_spec = spec_copy["layout"]
                ly_bounds = list(ly_spec.get("bounds") or body_bounds)
                solver.solve_node(ly_spec, ly_bounds)
                els_out.extend(solver.elements)

            raw_els = spec_copy.get("elements")
            if isinstance(raw_els, list):
                els_localized = []
                for raw_el in raw_els:
                    el_c = dict(raw_el)
                    if el_c.get("elementType") == "image" and el_c.get("src"):
                        el_c["src"] = _localize_image_ref(el_c["src"])
                    elif isinstance(el_c.get("fill"), dict) and el_c["fill"].get("type") == "image" and el_c["fill"].get("src"):
                        fill_c = dict(el_c["fill"])
                        fill_c["src"] = _localize_image_ref(fill_c["src"])
                        el_c["fill"] = fill_c
                    els_localized.append(el_c)
                solver.register_raw_elements(els_localized)
                els_out.extend(els_localized)

            conns = list(spec_copy.get("connectors") or spec_copy.get("connect") or [])
            if isinstance(spec_copy.get("layout"), dict):
                ly_conns = spec_copy["layout"].get("connectors") or spec_copy["layout"].get("connect")
                if isinstance(ly_conns, list):
                    conns.extend(ly_conns)
            if conns:
                c_warns: list[str] = []
                els_out.extend(
                    solve_connectors(conns, solver.anchors, is_dark=is_dark_slide, existing_elements=els_out, warnings=c_warns)
                )
                if c_warns:
                    deck_meta.setdefault("connector_warnings", []).extend(f"P{idx}: {w}" for w in c_warns)

            page_obj = {
                "pageType": spec_copy.get("pageType", "content"),
                "background": bg_raw,
                "elements": els_out,
            }
            if spec_copy.get("chrome") is False:
                page_obj["chrome"] = False
        else:
            raise ValueError(f"Slide {idx} must specify a valid 'macro', 'layout', or raw 'elements'")

        # Legacy watermark field silently ignored by default for clean, distraction-free enterprise layouts

        if spec_copy.get("transition"):
            page_obj["transition"] = spec_copy["transition"]

        if spec_copy.get("notes"):
            page_obj["notes"] = str(spec_copy["notes"])

        slug = str(spec_copy.get("slug") or page_obj.get("pageType") or "slide")
        fname = f"{idx:02d}_{slug}.page"
        atomic_write_text(pages_dir / fname, dump_yaml_clean(page_obj))
        page_refs.append(f"pages/{fname}")

    pptd_obj: dict[str, Any] = {
        "version": "v2",
        "title": str(bp.get("title") or "未命名演示文稿"),
        "size": list(bp.get("size") or [960, 540]),
        "themeId": theme_id,
        "theme": theme_block,
        "pages": page_refs,
    }
    if bp.get("morph"):
        pptd_obj["morph"] = True
    if brand_id:
        pptd_obj["brandId"] = brand_id
    entry_path = out_dir / "deck.pptd"
    atomic_write_text(entry_path, dump_yaml_clean(pptd_obj))
    write_deck_state(
        out_dir,
        source="compile",
        patched=False,
        action="compile_force" if force else "compile",
        blueprint=str(blueprint_path),
    )
    if report is not None:
        report.update({
            "pages": len(page_refs),
            "theme_id": theme_id,
            "layout_profile": layout_profile,
            "resolved_variants": list(deck_meta.get("resolved_variants") or []),
            "style_warnings": style_warnings,
            "copied_media": len(copied_media),
            "missing_media": missing_media,
            "missing_media_details": missing_media_details,
            "truncated_warnings": list(deck_meta.get("truncated_warnings") or []),
            "truncated_details": list(deck_meta.get("truncated_details") or []),
            "connector_warnings": list(deck_meta.get("connector_warnings") or []),
        })
        if overwrite_backup_rev is not None:
            report["overwrite_backup_rev"] = overwrite_backup_rev
    return entry_path
