#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
1:1 [960x540] Absolute-Position Offline HTML/SVG Mirror Renderer & Contact Sheet Builder.
- Zero external network calls (intranet safe)
- Renders all 7 PPTD v2 atomic elements (text/shape/line/image/icon/table/chart)
- Uses local Edge/Chrome via Playwright at @2x (1920x1080) for crisp screenshots
"""
from __future__ import annotations

import html as html_lib
import hashlib
import json
from contextlib import ExitStack
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import url2pathname
import math
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

from ..shared.browser_engine import (
    FONTS_DIR,
    build_offline_font_css,
    get_browser_launch_args,
    make_intranet_route_blocker,
)
from ..shared.icons import get_icon_svg
from .schema import (
    DEFAULT_CHART_PALETTE,
    chart_hole_percent,
    chart_series_color,
    lower_line_labels,
    chart_range,
    page_heading,
    secondary_series,
    secondary_scale,
    bar_label_color,
    show_combo_values,
    find_pptd_entry,
    format_css_object_position,
    image_fill_fit,
    parse_hex_rgba,
    resolve_color,
    resolve_deck_media_path,
    validate_deck_static,
)

def _hex_to_css(color: str, theme_colors: dict[str, str], default: str = "#000000") -> str:
    c = resolve_color(color, theme_colors, default)
    r, g, b, a = parse_hex_rgba(c)
    if a >= 0.999:
        return f"#{r:02x}{g:02x}{b:02x}"
    return f"rgba({r},{g},{b},{a:.3f})"


def _font_family_css(ff: Any) -> str:
    if isinstance(ff, dict):
        parts = []
        if ff.get("latin"):
            parts.append(f"'{ff['latin']}'")
        if ff.get("ea"):
            parts.append(f"'{ff['ea']}'")
        parts.extend(["'微软雅黑'", "'Microsoft YaHei'", "'MiSans'", "sans-serif"])
        return ", ".join(parts)
    if isinstance(ff, str) and ff.strip():
        s = ff.strip()
        if s in ("思源黑体", "Noto Sans SC"):
            return "'思源黑体', 'Noto Sans SC', '微软雅黑', 'Microsoft YaHei', 'MiSans', sans-serif"
        if s in ("黑体", "宋体", "Arial", "Calibri", "Segoe UI", "Helvetica", "Times New Roman", "Consolas"):
            return f"'{s}', '微软雅黑', 'Microsoft YaHei', 'MiSans', sans-serif"
        return "'微软雅黑', 'Microsoft YaHei', 'MiSans', sans-serif"
    return "'微软雅黑', 'Microsoft YaHei', 'MiSans', 'PingFang SC', Arial, sans-serif"


def _fill_to_css(fill: Any, theme_colors: dict[str, str], deck_root: Path) -> str:
    if not isinstance(fill, dict):
        return "transparent"
    ftype = fill.get("type", "solid")
    if ftype == "solid":
        c = resolve_color(fill.get("color", "#FFFFFF"), theme_colors, "#FFFFFF")
        r, g, b, a = parse_hex_rgba(c)
        if fill.get("alpha") is not None:
            a = max(0.0, min(1.0, a * float(fill["alpha"])))
        if a >= 0.999:
            return f"#{r:02x}{g:02x}{b:02x}"
        return f"rgba({r},{g},{b},{a:.3f})"
    if ftype == "gradient":
        gtype = fill.get("gradientType", "linear")
        stops = fill.get("stops") or []
        stop_parts = []
        for stop in stops:
            color = stop.get("color", "#000000")
            css = (_hex_to_css(color, theme_colors) if stop.get("alpha") is None else
                   _fill_to_css({"type": "solid", "color": color, "alpha": stop["alpha"]}, theme_colors, deck_root))
            stop_parts.append(f"{css} {float(stop.get('position', 0))*100:.1f}%")
        if not stop_parts:
            return "transparent"
        if gtype == "radial":
            return f"radial-gradient(50% 50% at 50% 50%, {', '.join(stop_parts)})"
        # PPTD angle: 0 = left->right, 90 = top->bottom => CSS linear-gradient: 90deg = left->right, 180deg = top->bottom
        angle = (float(fill.get("angle", 0)) + 90.0) % 360.0
        return f"linear-gradient({angle:.1f}deg, {', '.join(stop_parts)})"
    if ftype == "image":
        src = str(fill.get("src") or "")
        p = resolve_deck_media_path(deck_root, src)
        if p is not None:
            fit, position = image_fill_fit(fill)
            pos_css = format_css_object_position(position)
            sz = "100% 100%" if fit == "fill" else fit
            return f"url('{p.as_uri()}') {pos_css} / {sz} no-repeat"
    return "transparent"


def _border_to_css(border: Any, theme_colors: dict[str, str]) -> str:
    if not isinstance(border, dict):
        return "none"
    style_map = {"solid": "solid", "dash": "dashed", "dot": "dotted"}
    st = style_map.get(str(border.get("style", "solid")), "solid")
    w = float(border.get("width", 1))
    col = _hex_to_css(border.get("color", "#000000"), theme_colors)
    return f"{w}px {st} {col}"


def _shadow_to_css(shadow: Any, theme_colors: dict[str, str]) -> str:
    if not isinstance(shadow, dict):
        return "none"
    ox, oy = shadow.get("offset") or [0, 0]
    blur = float(shadow.get("blur", 6))
    col = _hex_to_css(shadow.get("color", "#00000033"), theme_colors)
    return f"{ox}px {oy}px {blur}px {col}"


def _resolve_rich_text_html(raw_text: str, theme_colors: dict[str, str]) -> str:
    """Resolve $theme color tokens inside inline HTML rich text and wrap plain text lines in <p>."""
    s = str(raw_text or "")
    # Replace $token inside style="..." attributes
    def _repl_token(m: re.Match) -> str:
        tok = m.group(1)
        if tok in theme_colors:
            return _hex_to_css("$" + tok, theme_colors)
        return m.group(0)

    s = re.sub(r"\$([a-zA-Z_][a-zA-Z0-9_]*)", _repl_token, s)
    if not re.search(r"<(p|ul|ol|div|span|strong|em|u|a|sup|sub|br|h[1-6])\b", s, re.IGNORECASE):
        lines = s.split("\n")
        return "".join(f"<p>{html_lib.escape(ln)}</p>" for ln in lines)
    return s


def _render_text_el(el: dict[str, Any], theme: dict[str, Any]) -> str:
    bx, by, bw, bh = el["bounds"]
    el_id = html_lib.escape(str(el.get("elementId", "")))
    tc = theme.get("colors") or {}
    tstyles = theme.get("textStyles") or {}
    content = el.get("content") or {}

    base: dict[str, Any] = {}
    st_ref = content.get("style")
    if isinstance(st_ref, str) and st_ref.startswith("$"):
        base.update(tstyles.get(st_ref[1:], {}))
    for k in ("color", "fontSize", "fontFamily", "bold", "italic", "backgroundColor", "lineHeight", "lineHeightPx", "letterSpacing", "marginTop"):
        if k in content and content[k] is not None:
            base[k] = content[k]

    color = _hex_to_css(base.get("color", "#000000"), tc)
    fsize = float(base.get("fontSize", 18))
    ff = _font_family_css(base.get("fontFamily"))
    fw = "700" if base.get("bold") else "400"
    fst = "italic" if base.get("italic") else "normal"
    lh = f"{base['lineHeightPx']}px" if base.get("lineHeightPx") else f"{base.get('lineHeight', 1.35)}"
    ls = f"{base.get('letterSpacing', 0)}px"
    align = content.get("align") or ["left", "top"]
    h_map = {"left": "left", "center": "center", "right": "right", "justify": "justify", "distributed": "justify"}
    v_map = {"top": "flex-start", "middle": "center", "bottom": "flex-end"}
    wrap = content.get("wrap", True)
    rot = float(el.get("rotation", 0))
    op = float(el.get("opacity", 1.0))
    vdir = "writing-mode:vertical-rl;" if content.get("textDirection") == "vertical" else ""

    inner = _resolve_rich_text_html(content.get("text", ""), tc)
    bg_css = f"background:{_hex_to_css(base['backgroundColor'], tc)};" if base.get("backgroundColor") else ""
    ws = "white-space:nowrap;" if wrap is False else "word-break:break-word;overflow-wrap:break-word;"
    tf = f"transform:rotate({rot}deg);" if rot else ""

    return (
        f'<div class="ppt-el ppt-text" data-id="{el_id}" data-type="text" '
        f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;'
        f'display:flex;flex-direction:column;justify-content:{v_map.get(align[1], "flex-start")};'
        f'text-align:{h_map.get(align[0], "left")};color:{color};font-size:{fsize}px;'
        f'font-family:{ff};font-weight:{fw};font-style:{fst};line-height:{lh};'
        f'letter-spacing:{ls};opacity:{op};{bg_css}{ws}{vdir}{tf}">'
        f'<div class="ppt-text-inner">{inner}</div></div>'
    )


def _preset_shape_svg_markup(
    sname: str,
    bw: float,
    bh: float,
    fill_val: str,
    stroke_col: str,
    stroke_w: float,
    dash_attr: str,
    adjustments: list[Any] | None = None,
) -> str | None:
    """Return crisp SVG inner markup for 40+ common engineering/infographic OOXML preset shapes."""
    w, h = max(2.0, bw), max(2.0, bh)
    sw = max(0.0, stroke_w)
    pad = sw / 2.0
    x0, y0, x1, y1 = pad, pad, w - pad, h - pad
    iw, ih = max(1.0, x1 - x0), max(1.0, y1 - y0)
    cx, cy = w / 2.0, h / 2.0
    st = f'fill="{fill_val}" stroke="{stroke_col}" stroke-width="{sw}"{dash_attr} stroke-linejoin="round"'
    st_open = f'fill="none" stroke="{stroke_col if stroke_col != "none" else fill_val}" stroke-width="{max(1.4, sw)}"{dash_attr} stroke-linecap="round" stroke-linejoin="round"'

    def _poly(pts: list[tuple[float, float]]) -> str:
        pstr = " ".join(f"{x0 + px * iw:.1f},{y0 + py * ih:.1f}" for px, py in pts)
        return f'<polygon points="{pstr}" {st}/>'

    if sname == "triangle":
        return _poly([((adjustments or [50000])[0] / 100000, 0), (1, 1), (0, 1)])
    if sname in ("diamond", "flowChartDecision"):
        return _poly([(0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5)])
    if sname in ("parallelogram", "flowChartInputOutput"):
        return _poly([(0.16, 0), (1, 0), (0.84, 1), (0, 1)])
    if sname in ("trapezoid", "funnel"):
        return _poly([(0.15, 0), (0.85, 0), (1, 1), (0, 1)])
    if sname == "pentagon":
        return _poly([(0.5, 0), (1, 0.38), (0.81, 1), (0.19, 1), (0, 0.38)])
    if sname in ("hexagon", "flowChartPreparation"):
        return _poly([(0.2, 0), (0.8, 0), (1, 0.5), (0.8, 1), (0.2, 1), (0, 0.5)])
    if sname == "octagon":
        return _poly([(0.29, 0), (0.71, 0), (1, 0.29), (1, 0.71), (0.71, 1), (0.29, 1), (0, 0.71), (0, 0.29)])
    if sname in ("chevron", "homePlate"):
        inset = min(iw, ih) * (adjustments or [50000])[0] / (100000 * max(iw, 1))
        pts = [(0, 0), (1-inset, 0), (1, 0.5), (1-inset, 1), (0, 1)]
        return _poly(pts + ([(inset, 0.5)] if sname == "chevron" else []))
    if sname in ("rightArrow", "notchedRightArrow", "stripedRightArrow"):
        return _poly([(0, 0.25), (0.65, 0.25), (0.65, 0), (1, 0.5), (0.65, 1), (0.65, 0.75), (0, 0.75)])
    if sname == "leftArrow":
        return _poly([(1, 0.25), (0.35, 0.25), (0.35, 0), (0, 0.5), (0.35, 1), (0.35, 0.75), (1, 0.75)])
    if sname == "upArrow":
        return _poly([(0.25, 1), (0.25, 0.35), (0, 0.35), (0.5, 0), (1, 0.35), (0.75, 0.35), (0.75, 1)])
    if sname == "downArrow":
        return _poly([(0.25, 0), (0.25, 0.65), (0, 0.65), (0.5, 1), (1, 0.65), (0.75, 0.65), (0.75, 0)])
    if sname == "leftRightArrow":
        return _poly([(0, 0.5), (0.24, 0), (0.24, 0.26), (0.76, 0.26), (0.76, 0), (1, 0.5), (0.76, 1), (0.76, 0.74), (0.24, 0.74), (0.24, 1)])
    if sname == "upDownArrow":
        return _poly([(0.5, 0), (1, 0.24), (0.74, 0.24), (0.74, 0.76), (1, 0.76), (0.5, 1), (0, 0.76), (0.26, 0.76), (0.26, 0.24), (0, 0.24)])
    if sname == "plus":
        return _poly([(0.32, 0), (0.68, 0), (0.68, 0.32), (1, 0.32), (1, 0.68), (0.68, 0.68), (0.68, 1), (0.32, 1), (0.32, 0.68), (0, 0.68), (0, 0.32), (0.32, 0.32)])
    if sname in ("snip1Rect",):
        c = min(0.22, min(iw, ih) * 0.22 / max(1.0, iw))
        cy_f = min(0.22, min(iw, ih) * 0.22 / max(1.0, ih))
        return _poly([(0, 0), (1 - c, 0), (1, cy_f), (1, 1), (0, 1)])
    if sname in ("snip2SameRect",):
        c = min(0.18, min(iw, ih) * 0.18 / max(1.0, iw))
        cy_f = min(0.22, min(iw, ih) * 0.22 / max(1.0, ih))
        return _poly([(c, 0), (1 - c, 0), (1, cy_f), (1, 1), (0, 1), (0, cy_f)])
    if sname in ("snip2DiagRect",):
        c = min(0.18, min(iw, ih) * 0.18 / max(1.0, iw))
        cy_f = min(0.22, min(iw, ih) * 0.22 / max(1.0, ih))
        return _poly([(c, 0), (1, 0), (1, 1 - cy_f), (1 - c, 1), (0, 1), (0, cy_f)])
    if sname in ("can", "flowChartMagneticDisk"):
        ry = max(4.0, min(ih * 0.18, 16.0))
        rx = iw / 2.0
        body_d = f"M {x0:.1f},{y0+ry:.1f} A {rx:.1f},{ry:.1f} 0 0 1 {x1:.1f},{y0+ry:.1f} L {x1:.1f},{y1-ry:.1f} A {rx:.1f},{ry:.1f} 0 0 1 {x0:.1f},{y1-ry:.1f} Z"
        rim_d = f"M {x0:.1f},{y0+ry:.1f} A {rx:.1f},{ry:.1f} 0 0 0 {x1:.1f},{y0+ry:.1f}"
        rim_col = stroke_col if stroke_col != "none" else "rgba(255,255,255,0.45)"
        return f'<path d="{body_d}" {st}/><path d="{rim_d}" fill="none" stroke="{rim_col}" stroke-width="{max(0.9, sw)}"/>'
    if sname == "cube":
        dx, dy = min(iw * 0.18, 18.0), min(ih * 0.18, 18.0)
        front = f'<rect x="{x0:.1f}" y="{y0+dy:.1f}" width="{iw-dx:.1f}" height="{ih-dy:.1f}" {st}/>'
        top = f'<polygon points="{x0:.1f},{y0+dy:.1f} {x0+dx:.1f},{y0:.1f} {x1:.1f},{y0:.1f} {x1-dx:.1f},{y0+dy:.1f}" {st} fill-opacity="0.88"/>'
        side = f'<polygon points="{x1-dx:.1f},{y0+dy:.1f} {x1:.1f},{y0:.1f} {x1:.1f},{y1-dy:.1f} {x1-dx:.1f},{y1:.1f}" {st} fill-opacity="0.72"/>'
        return front + top + side
    if sname == "donut":
        r_out = min(iw, ih) / 2.0
        thick = (float(adjustments[0]) / 100000.0) if adjustments else 0.25
        r_in = max(1.0, r_out * (1.0 - max(0.05, min(0.9, thick * 2.0))))
        d = (
            f"M {cx+r_out:.1f},{cy:.1f} A {r_out:.1f},{r_out:.1f} 0 1 0 {cx-r_out:.1f},{cy:.1f} "
            f"A {r_out:.1f},{r_out:.1f} 0 1 0 {cx+r_out:.1f},{cy:.1f} Z "
            f"M {cx+r_in:.1f},{cy:.1f} A {r_in:.1f},{r_in:.1f} 0 1 1 {cx-r_in:.1f},{cy:.1f} "
            f"A {r_in:.1f},{r_in:.1f} 0 1 1 {cx+r_in:.1f},{cy:.1f} Z"
        )
        return f'<path d="{d}" fill-rule="evenodd" {st}/>'
    if sname == "blockArc":
        r_out = min(iw, ih) / 2.0
        r_in = r_out * 0.62
        d = (
            f"M {cx-r_out:.1f},{cy:.1f} A {r_out:.1f},{r_out:.1f} 0 0 1 {cx+r_out:.1f},{cy:.1f} "
            f"L {cx+r_in:.1f},{cy:.1f} A {r_in:.1f},{r_in:.1f} 0 0 0 {cx-r_in:.1f},{cy:.1f} Z"
        )
        return f'<path d="{d}" {st}/>'
    if sname == "flowChartTerminator":
        r = min(iw, ih) / 2.0
        return f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{iw:.1f}" height="{ih:.1f}" rx="{r:.1f}" ry="{r:.1f}" {st}/>'
    if sname == "flowChartPredefinedProcess":
        ins = max(4.0, iw * 0.12)
        return (
            f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{iw:.1f}" height="{ih:.1f}" {st}/>'
            f'<line x1="{x0+ins:.1f}" y1="{y0:.1f}" x2="{x0+ins:.1f}" y2="{y1:.1f}" stroke="{stroke_col if stroke_col != "none" else "rgba(255,255,255,0.45)"}" stroke-width="{max(0.9, sw)}"/>'
            f'<line x1="{x1-ins:.1f}" y1="{y0:.1f}" x2="{x1-ins:.1f}" y2="{y1:.1f}" stroke="{stroke_col if stroke_col != "none" else "rgba(255,255,255,0.45)"}" stroke-width="{max(0.9, sw)}"/>'
        )
    if sname == "flowChartDocument":
        wave = min(ih * 0.18, 14.0)
        d = f"M {x0:.1f},{y0:.1f} L {x1:.1f},{y0:.1f} L {x1:.1f},{y1-wave:.1f} Q {x0+iw*0.75:.1f},{y1-wave*2:.1f} {cx:.1f},{y1-wave:.1f} Q {x0+iw*0.25:.1f},{y1+wave*0.2:.1f} {x0:.1f},{y1-wave*0.6:.1f} Z"
        return f'<path d="{d}" {st}/>'
    if sname == "leftBracket":
        d = f"M {x1:.1f},{y0:.1f} Q {x0:.1f},{y0:.1f} {x0:.1f},{y0+min(14.0, ih*0.2):.1f} L {x0:.1f},{y1-min(14.0, ih*0.2):.1f} Q {x0:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
        return f'<path d="{d}" {st_open}/>'
    if sname == "rightBracket":
        d = f"M {x0:.1f},{y0:.1f} Q {x1:.1f},{y0:.1f} {x1:.1f},{y0+min(14.0, ih*0.2):.1f} L {x1:.1f},{y1-min(14.0, ih*0.2):.1f} Q {x1:.1f},{y1:.1f} {x0:.1f},{y1:.1f}"
        return f'<path d="{d}" {st_open}/>'
    if sname == "leftBrace":
        d = f"M {x1:.1f},{y0:.1f} Q {cx:.1f},{y0:.1f} {cx:.1f},{y0+ih*0.2:.1f} L {cx:.1f},{cy-ih*0.08:.1f} Q {cx:.1f},{cy:.1f} {x0:.1f},{cy:.1f} Q {cx:.1f},{cy:.1f} {cx:.1f},{cy+ih*0.08:.1f} L {cx:.1f},{y1-ih*0.2:.1f} Q {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
        return f'<path d="{d}" {st_open}/>'
    if sname == "rightBrace":
        d = f"M {x0:.1f},{y0:.1f} Q {cx:.1f},{y0:.1f} {cx:.1f},{y0+ih*0.2:.1f} L {cx:.1f},{cy-ih*0.08:.1f} Q {cx:.1f},{cy:.1f} {x1:.1f},{cy:.1f} Q {cx:.1f},{cy:.1f} {cx:.1f},{cy+ih*0.08:.1f} L {cx:.1f},{y1-ih*0.2:.1f} Q {cx:.1f},{y1:.1f} {x0:.1f},{y1:.1f}"
        return f'<path d="{d}" {st_open}/>'
    if sname in ("star5", "star4"):
        n_pts = 5 if sname == "star5" else 4
        r_out = min(iw, ih) / 2.0
        r_in = r_out * 0.42
        pts = []
        for k in range(n_pts * 2):
            ang = -math.pi / 2.0 + k * math.pi / n_pts
            rr = r_out if k % 2 == 0 else r_in
            pts.append(((cx + rr * math.cos(ang) - x0) / iw, (cy + rr * math.sin(ang) - y0) / ih))
        return _poly(pts)
    return None


def _render_shape_el(el: dict[str, Any], theme: dict[str, Any], deck_root: Path) -> str:
    bx, by, bw, bh = el["bounds"]
    el_id = html_lib.escape(str(el.get("elementId", "")))
    tc = theme.get("colors") or {}
    sname = str(el.get("shapeName", "rect"))
    fill_css = _fill_to_css(el.get("fill"), tc, deck_root)
    border_css = _border_to_css(el.get("border"), tc)
    shadow_css = _shadow_to_css(el.get("shadow"), tc)
    rot = float(el.get("rotation", 0))
    op = float(el.get("opacity", 1.0))
    tf = f"transform:rotate({rot}deg);" if rot else ""

    def picture_layer(outline: str) -> str:
        # Clip the same CSS background as a rectangle to the SVG outline.
        if not fill_css.startswith("url("):
            return ""
        key = "clip_" + hashlib.sha256(str((el_id, outline)).encode()).hexdigest()[:16]
        return (f'<defs><clipPath id="{key}">{outline}</clipPath></defs>'
                f'<foreignObject width="{bw}" height="{bh}" clip-path="url(#{key})">'
                f'<div xmlns="http://www.w3.org/1999/xhtml" style="width:100%;height:100%;'
                f'background:{fill_css}"></div></foreignObject>')

    if sname == "custom" and el.get("path"):
        vw, vh = el.get("viewBox") or [bw, bh]
        f_col = "none"
        if isinstance(el.get("fill"), dict) and el["fill"].get("type") == "solid":
            f_col = _fill_to_css(el["fill"], tc, deck_root)
        b_col = "none"
        b_w = 0
        if isinstance(el.get("border"), dict):
            b_col = _hex_to_css(el["border"].get("color", "#000000"), tc)
            b_w = float(el["border"].get("width", 1))
        path = html_lib.escape(str(el["path"]))
        # Keep picture fitting in slide coordinates even with a different path viewBox.
        outline = f'<path d="{path}" transform="scale({bw / float(vw)} {bh / float(vh)})"/>'
        return (
            f'<div class="ppt-el ppt-shape" data-id="{el_id}" data-type="shape" '
            f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;opacity:{op};{tf}">'
            f'<svg width="100%" height="100%">{picture_layer(outline)}'
            f'<svg width="100%" height="100%" viewBox="0 0 {vw} {vh}" preserveAspectRatio="none">'
            f'<path d="{path}" fill="{f_col}" stroke="{b_col}" stroke-width="{b_w}"/></svg>'
            f'</svg></div>'
        )

    # Render engineering/infographic OOXML preset shapes as crisp SVG (preserving true stroke borders)
    b_cfg = el.get("border") if isinstance(el.get("border"), dict) else None
    b_col = _hex_to_css(b_cfg.get("color", "#000000"), tc) if b_cfg else "none"
    b_w = float(b_cfg.get("width", 1.0)) if b_cfg else 0.0
    b_style = str((b_cfg or {}).get("style", "solid"))
    dash_attr = ' stroke-dasharray="5,3"' if b_style == "dash" else (' stroke-dasharray="2,2"' if b_style == "dot" else "")
    svg_fill = fill_css if (fill_css and not fill_css.startswith(("linear-gradient", "radial-gradient", "url("))) else "none"
    if isinstance(el.get("fill"), dict) and el["fill"].get("type") == "gradient":
        stops = el["fill"].get("stops") or []
        if stops:
            svg_fill = _hex_to_css(stops[0].get("color", "#000000"), tc)
    preset_svg = _preset_shape_svg_markup(sname, bw, bh, svg_fill, b_col, b_w, dash_attr, el.get("adjustments"))
    if preset_svg is not None:
        return (
            f'<div class="ppt-el ppt-shape" data-id="{el_id}" data-type="shape" '
            f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;opacity:{op};{tf}">'
            f'<svg width="{bw}" height="{bh}" viewBox="0 0 {bw} {bh}" style="overflow:visible">{picture_layer(preset_svg)}{preset_svg}</svg></div>'
        )

    radius_css = ""
    if sname == "roundRect":
        adj = (el.get("adjustments") or [16667])[0]
        r_px = min(bw, bh) * (float(adj) / 100000.0)
        radius_css = f"border-radius:{r_px:.1f}px;"
    elif sname == "round2SameRect":
        r_px = min(bw, bh) * 0.16
        radius_css = f"border-radius:{r_px:.1f}px {r_px:.1f}px 0 0;"
    elif sname == "round2DiagRect":
        r_px = min(bw, bh) * 0.16
        radius_css = f"border-radius:{r_px:.1f}px 0 {r_px:.1f}px 0;"
    elif sname == "round1Rect":
        r_px = min(bw, bh) * 0.16
        radius_css = f"border-radius:0 {r_px:.1f}px 0 0;"
    elif sname == "ellipse":
        radius_css = "border-radius:50%;"

    return (
        f'<div class="ppt-el ppt-shape" data-id="{el_id}" data-type="shape" '
        f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;'
        f'background:{fill_css};border:{border_css};box-shadow:{shadow_css};'
        f'opacity:{op};{radius_css}{tf}"></div>'
    )


def _render_line_el(el: dict[str, Any], theme: dict[str, Any]) -> str:
    bx, by, bw, bh = el["bounds"]
    el_id = html_lib.escape(str(el.get("elementId", "")))
    tc = theme.get("colors") or {}
    vw, vh = el.get("viewBox") or [max(1, bw), max(1, bh)]
    border = el.get("border") or {}
    col = _hex_to_css(border.get("color", "#000000"), tc)
    sw = float(border.get("width", 1))
    lstyle = str(border.get("style", "solid"))
    dash = 'stroke-dasharray="6,4"' if lstyle == "dash" else ('stroke-dasharray="2,3"' if lstyle == "dot" else "")

    pts_raw = str(el.get("points") or f"0,0 {vw},{vh}").strip().split()
    coords: list[tuple[float, float]] = []
    for p in pts_raw:
        if "," in p:
            xs, ys = p.split(",", 1)
            coords.append((float(xs), float(ys)))
    if len(coords) < 2:
        coords = [(0.0, 0.0), (float(vw), float(vh))]

    # Map points directly into pixel coordinates [bw, bh] so arrowheads don't distort
    sx = (bw / vw) if vw else 1.0
    sy = (bh / vh) if vh else 1.0
    px_pts = [(x * sx, y * sy) for x, y in coords]
    pad = 8
    svg_w = max(bw, 2) + pad * 2
    svg_h = max(bh, 2) + pad * 2

    shifted = [(x + pad, y + pad) for x, y in px_pts]
    if el.get("curve") == "smooth" and len(shifted) == 4:
        d = f"M {shifted[0][0]:.1f},{shifted[0][1]:.1f} C {shifted[1][0]:.1f},{shifted[1][1]:.1f} {shifted[2][0]:.1f},{shifted[2][1]:.1f} {shifted[3][0]:.1f},{shifted[3][1]:.1f}"
    else:
        d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in shifted)

    arrow = el.get("arrow") or [None, None]
    defs = ""
    m_start = ""
    m_end = ""
    mid = re.sub(r"[^a-zA-Z0-9_]", "_", el_id)
    if arrow[0]:
        defs += f'<marker id="ms_{mid}" markerWidth="8" markerHeight="8" refX="2" refY="4" orient="auto"><path d="M8,0 L0,4 L8,8 Z" fill="{col}"/></marker>'
        m_start = f'marker-start="url(#ms_{mid})"'
    if arrow[1]:
        defs += f'<marker id="me_{mid}" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="{col}"/></marker>'
        m_end = f'marker-end="url(#me_{mid})"'

    return (
        f'<div class="ppt-el ppt-line" data-id="{el_id}" data-type="line" '
        f'style="left:{bx - pad}px;top:{by - pad}px;width:{svg_w}px;height:{svg_h}px;pointer-events:none;">'
        f'<svg width="{svg_w}" height="{svg_h}" viewBox="0 0 {svg_w} {svg_h}">'
        f'<defs>{defs}</defs>'
        f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw}" {dash} {m_start} {m_end}/>'
        f'</svg></div>'
    )


def _render_image_el(el: dict[str, Any], theme: dict[str, Any], deck_root: Path) -> str:
    bx, by, bw, bh = el["bounds"]
    el_id = html_lib.escape(str(el.get("elementId", "")))
    tc = theme.get("colors") or {}
    src = str(el.get("src") or "")
    p = resolve_deck_media_path(deck_root, src)
    uri = p.as_uri() if p is not None else src
    fit, position = image_fill_fit(el)
    fit_pos_css = format_css_object_position(position)
    op = float(el.get("opacity", 1.0))
    rot = float(el.get("rotation", 0))
    tf = f"transform:rotate({rot}deg);" if rot else ""
    border_css = _border_to_css(el.get("border"), tc)
    shadow_css = _shadow_to_css(el.get("shadow"), tc)
    cs = el.get("cropShape") or {}
    rad = ""
    cs_name = cs.get("shapeName")
    if cs_name == "roundRect":
        adj = (cs.get("adjustments") or [15000])[0]
        rad = f"border-radius:{min(bw, bh) * float(adj) / 100000.0:.1f}px;"
    elif cs_name == "ellipse":
        rad = "border-radius:50%;"
    elif cs_name == "arch":
        arch_r = min(bw / 2.0, bh * 0.72)
        rad = f"border-radius:{arch_r:.1f}px {arch_r:.1f}px 0 0;"
    elif cs_name == "pill":
        rad = f"border-radius:{min(bw, bh) / 2.0:.1f}px;"

    crop_cfg = el.get("crop")
    img_style = f"width:100%;height:100%;object-fit:{fit};object-position:{fit_pos_css};display:block;"
    if isinstance(crop_cfg, dict):
        cl = max(0.0, float(crop_cfg.get("left", 0)))
        ct = max(0.0, float(crop_cfg.get("top", 0)))
        cr = max(0.0, float(crop_cfg.get("right", 0)))
        cb = max(0.0, float(crop_cfg.get("bottom", 0)))
        rem_w, rem_h = 1.0 - cl - cr, 1.0 - ct - cb
        if (cl > 0 or ct > 0 or cr > 0 or cb > 0) and rem_w > 0.02 and rem_h > 0.02:
            sx, sy = 1.0 / rem_w, 1.0 / rem_h
            img_style = (
                f"position:absolute;left:{-cl * sx * 100:.2f}%;top:{-ct * sy * 100:.2f}%;"
                f"width:{sx * 100:.2f}%;height:{sy * 100:.2f}%;object-fit:fill;display:block;"
            )

    return (
        f'<div class="ppt-el ppt-image" data-id="{el_id}" data-type="image" '
        f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;overflow:hidden;'
        f'border:{border_css};box-shadow:{shadow_css};opacity:{op};{rad}{tf}">'
        f'<img src="{uri}" style="{img_style}"/>'
        f'</div>'
    )


def _render_icon_el(el: dict[str, Any], theme: dict[str, Any]) -> str:
    bx, by, bw, bh = el["bounds"]
    el_id = html_lib.escape(str(el.get("elementId", "")))
    tc = theme.get("colors") or {}
    fill = el.get("fill") or {}
    col = _hex_to_css(fill.get("color", "$primary"), tc, "#111827")
    svg = get_icon_svg(str(el.get("iconName", "fas:circle-check")), color=col, size=int(min(bw, bh)))
    return (
        f'<div class="ppt-el ppt-icon" data-id="{el_id}" data-type="icon" '
        f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;display:flex;align-items:center;justify-content:center;">'
        f'{svg}</div>'
    )


def _border_spec_to_css(spec: Any, tc: dict[str, str]) -> str:
    if spec is None:
        return "border:none;"
    if isinstance(spec, dict):
        return f"border:{_border_to_css(spec, tc)};"
    if isinstance(spec, list):
        if len(spec) == 2:
            tb, lr = spec
            return (
                f"border-top:{_border_to_css(tb, tc)};border-bottom:{_border_to_css(tb, tc)};"
                f"border-left:{_border_to_css(lr, tc)};border-right:{_border_to_css(lr, tc)};"
            )
        if len(spec) == 4:
            t, r, b, l = spec
            return (
                f"border-top:{_border_to_css(t, tc)};border-right:{_border_to_css(r, tc)};"
                f"border-bottom:{_border_to_css(b, tc)};border-left:{_border_to_css(l, tc)};"
            )
    return ""


def _render_table_el(el: dict[str, Any], theme: dict[str, Any], deck_root: Path) -> str:
    bx, by, bw, bh = el["bounds"]
    el_id = html_lib.escape(str(el.get("elementId", "")))
    tc = theme.get("colors") or {}
    tstyles = theme.get("tableStyles") or {}
    txt_styles = theme.get("textStyles") or {}

    tstyle_cfg: dict[str, Any] = {}
    st = el.get("style")
    if isinstance(st, str) and st.startswith("$"):
        tstyle_cfg = tstyles.get(st[1:], {})
    elif isinstance(st, dict):
        tstyle_cfg = st

    cwidths = el.get("columnWidths") or []
    rheights = el.get("rowHeights") or []
    rows = el.get("rows") or []
    nrows = len(rows)

    colgroup = "".join(f'<col style="width:{w*100:.2f}%">' for w in cwidths)
    trs: list[str] = []
    for ri, row in enumerate(rows):
        rh_px = (rheights[ri] * bh) if ri < len(rheights) else (bh / max(1, nrows))
        tds: list[str] = []
        for ci, cell in enumerate(row):
            if not isinstance(cell, dict):
                cell = {"text": str(cell)}
            # Merge style priority: cellStyle -> bodyStyles -> row/col overrides -> cell inline
            merged: dict[str, Any] = {}
            merged.update(tstyle_cfg.get("cellStyle") or {})
            body_st = tstyle_cfg.get("bodyStyles") or []
            if body_st and 0 < ri < nrows - 1:
                merged.update(body_st[(ri - 1) % len(body_st)])
            if ri == 0 and tstyle_cfg.get("firstRowStyle"):
                merged.update(tstyle_cfg["firstRowStyle"])
            if ri == nrows - 1 and nrows > 1 and tstyle_cfg.get("lastRowStyle"):
                merged.update(tstyle_cfg["lastRowStyle"])
            if ci == 0 and tstyle_cfg.get("firstColumnStyle"):
                if not tstyle_cfg.get("rowOverColumn", True) or (ri != 0 and ri != nrows - 1):
                    merged.update(tstyle_cfg["firstColumnStyle"])
            if cell.get("textStyle") and str(cell["textStyle"]).startswith("$"):
                merged.update(txt_styles.get(str(cell["textStyle"])[1:], {}))
            for k, v in cell.items():
                if k not in ("text", "rowSpan", "colSpan", "textStyle") and v is not None:
                    merged[k] = v

            col = _hex_to_css(merged.get("color", "#000000"), tc)
            fs = float(merged.get("fontSize", 12))
            ff = _font_family_css(merged.get("fontFamily"))
            fw = "700" if merged.get("bold") else "400"
            bg = _fill_to_css(merged.get("fill"), tc, deck_root)
            b_css = _border_spec_to_css(merged.get("border"), tc) if "border" in merged else "border-bottom:0.75px solid #D6D0C0;"
            al = merged.get("align") or ["left", "middle"]
            h_al, v_al = al[0], al[1]
            span_attr = ""
            if int(cell.get("rowSpan", 1)) > 1:
                span_attr += f' rowspan="{int(cell["rowSpan"])}"'
            if int(cell.get("colSpan", 1)) > 1:
                span_attr += f' colspan="{int(cell["colSpan"])}"'
            inner = _resolve_rich_text_html(cell.get("text", ""), tc)
            tds.append(
                f'<td{span_attr} style="color:{col};font-size:{fs}px;font-family:{ff};font-weight:{fw};'
                f'background:{bg};{b_css}text-align:{h_al};vertical-align:{v_al};padding:5px 8px;">{inner}</td>'
            )
        trs.append(f'<tr style="height:{rh_px:.1f}px;">{"".join(tds)}</tr>')

    return (
        f'<div class="ppt-el ppt-table" data-id="{el_id}" data-type="table" '
        f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;">'
        f'<table style="width:100%;height:100%;border-collapse:collapse;table-layout:fixed;">'
        f'<colgroup>{colgroup}</colgroup><tbody>{"".join(trs)}</tbody></table></div>'
    )


def _render_chart_svg(el: dict[str, Any], theme: dict[str, Any]) -> str:
    """Clean de-defaulted offline SVG renderer for bar/line/area/pie/waterfall/radar/scatter charts."""
    bx, by, bw, bh = el["bounds"]
    el_id = html_lib.escape(str(el.get("elementId", "")))
    tc = theme.get("colors") or {}
    palette = [resolve_color(c, tc, c) for c in (theme.get("chartPalette") or DEFAULT_CHART_PALETTE)]
    text_col = _hex_to_css("$text", tc, "#18211E")
    muted_col = _hex_to_css("$muted", tc, "#5C6863")
    grid_col = _hex_to_css("$line", tc, "#D6D0C0")

    data = el.get("data") or {}
    cols = list(data.get("cols") or [])
    rows = list(data.get("rows") or [])
    series = list(el.get("series") or [])
    col_idx = {str(c): i for i, c in enumerate(cols)}
    if not series or not rows:
        return ""

    title_raw = el.get("title")
    title_txt = title_raw.get("text", "") if isinstance(title_raw, dict) else (str(title_raw) if title_raw else "")

    # Parse Economist/Apple-style single-bar focus highlight & callout config
    scfg0 = series[0] if series else {}
    hl_cats: set[str] = set()
    hl_color_ref: str | None = el.get("highlight_color") or scfg0.get("highlight_color")
    dim_color_ref: str = str(el.get("dim_color") or scfg0.get("dim_color") or "#CBD5E1")
    hl_callouts: dict[str, str] = {}
    raw_hc = el.get("highlight_categories") or scfg0.get("highlight_categories")
    if isinstance(raw_hc, list):
        hl_cats.update(str(c) for c in raw_hc if c is not None)
    elif isinstance(raw_hc, str) and raw_hc.strip():
        hl_cats.add(raw_hc.strip())
    hl_obj = el.get("highlight") or scfg0.get("highlight")
    if isinstance(hl_obj, list):
        hl_cats.update(str(c) for c in hl_obj if c is not None)
    elif isinstance(hl_obj, str) and hl_obj.strip():
        hl_cats.add(hl_obj.strip())
    elif isinstance(hl_obj, dict):
        cv = hl_obj.get("categories") or hl_obj.get("category")
        if isinstance(cv, list):
            hl_cats.update(str(c) for c in cv if c is not None)
        elif isinstance(cv, str) and cv.strip():
            hl_cats.add(cv.strip())
        if hl_obj.get("color"):
            hl_color_ref = str(hl_obj["color"])
        if hl_obj.get("dimColor") or hl_obj.get("dim_color"):
            dim_color_ref = str(hl_obj.get("dimColor") or hl_obj.get("dim_color"))
        if isinstance(hl_obj.get("callouts"), dict):
            hl_callouts.update({str(k): str(v) for k, v in hl_obj["callouts"].items()})
        if hl_obj.get("callout") and hl_cats:
            tc_key = str(cv[-1]) if isinstance(cv, list) and cv else sorted(hl_cats)[-1]
            hl_callouts.setdefault(tc_key, str(hl_obj["callout"]))
    if isinstance(el.get("highlight_callouts"), dict):
        hl_callouts.update({str(k): str(v) for k, v in el["highlight_callouts"].items()})
    if el.get("highlight_callout") and hl_cats:
        tc_key = str(raw_hc[-1]) if isinstance(raw_hc, list) and raw_hc else sorted(hl_cats)[-1]
        hl_callouts.setdefault(tc_key, str(el["highlight_callout"]))

    # Floating callout bubbles over bars are disabled for WYSIWYG parity with PPTX export (prevents label collision)
    hl_callouts = {}
    top_pad = 30 if title_txt else 14
    legend_cfg = el.get("legend", True)
    show_legend = legend_cfg is not False and (not isinstance(legend_cfg, dict) or legend_cfg.get("show", True))
    series_types_all = {str(s.get("type", "bar")) for s in series}
    mixed = {"bar", "line"} <= series_types_all
    has_dual_axis = any(secondary_series(s, mixed) for s in series)
    if has_dual_axis:
        # A point can be exactly on the top tick. Reserve the label ascent above it.
        top_pad += 14 if title_txt else 7
    bot_pad = 44 if show_legend else 28
    left_pad = 44
    right_pad = 42 if has_dual_axis else 16
    plot_w = max(60, bw - left_pad - right_pad)
    plot_h = max(60, bh - top_pad - bot_pad)

    parts: list[str] = []
    if title_txt:
        parts.append(f'<text x="4" y="18" font-size="13" font-weight="700" fill="{text_col}">{html_lib.escape(title_txt)}</text>')

    first_type = series[0].get("type", "bar")
    is_horiz_bar = (first_type == "bar") and ((el.get("yAxis") or {}).get("type") == "category")
    stack_mode = str(el.get("stack") or next((s.get("stack") for s in series if s.get("stack")), "") or "").strip().lower()
    has_growth_bridge = isinstance(el.get("growth_bridge") or el.get("growthBridge"), dict)
    if has_growth_bridge:
        top_pad += 26
        plot_h = max(48, bh - top_pad - bot_pad)

    if first_type in ("sankey", "heatmap", "treemap", "sunburst"):
        # Clean defensive schematic preview box for specialized non-Cartesian charts
        parts.append(f'<rect x="4" y="{top_pad}" width="{bw-8}" height="{plot_h}" fill="none" stroke="{grid_col}" stroke-width="1" stroke-dasharray="4,3"/>')
        parts.append(f'<text x="{bw/2:.1f}" y="{top_pad + plot_h/2:.1f}" font-size="12" text-anchor="middle" fill="{muted_col}">[{first_type.upper()} CHART · {len(rows)} rows]</text>')
    elif first_type == "radar":
        enc0 = series[0].get("encode") or {}
        xi = col_idx.get(enc0.get("x") or enc0.get("category"), 0)
        cats = [str(r[xi]) for r in rows]
        ncat = max(3, len(cats))
        all_v = [0.0]
        for s in series:
            yi = col_idx.get((s.get("encode") or {}).get("y") or (s.get("encode") or {}).get("value"), 1)
            for r in rows:
                if yi < len(r) and r[yi] is not None:
                    try:
                        all_v.append(float(r[yi]))
                    except (ValueError, TypeError):
                        pass
        rmax = max(all_v) or 100.0
        cx, cy = bw * 0.5, top_pad + plot_h * 0.52
        rad = min(plot_w * 0.36, plot_h * 0.40)
        # Concentric rings + radial spokes
        for ring in range(1, 5):
            rr = rad * ring / 4.0
            rpts = " ".join(
                f"{cx + rr * math.cos(-math.pi/2 + 2*math.pi*k/ncat):.1f},{cy + rr * math.sin(-math.pi/2 + 2*math.pi*k/ncat):.1f}"
                for k in range(ncat)
            )
            parts.append(f'<polygon points="{rpts}" fill="none" stroke="{grid_col}" stroke-width="0.7"/>')
        for k, cat in enumerate(cats):
            ang = -math.pi / 2.0 + 2.0 * math.pi * k / ncat
            ex, ey = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
            lx, ly = cx + (rad + 14.0) * math.cos(ang), cy + (rad + 14.0) * math.sin(ang)
            parts.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{grid_col}" stroke-width="0.7"/>')
            anc = "middle" if abs(math.cos(ang)) < 0.25 else ("start" if math.cos(ang) > 0 else "end")
            parts.append(f'<text x="{lx:.1f}" y="{ly + 3.5:.1f}" font-size="10" text-anchor="{anc}" fill="{text_col}">{html_lib.escape(cat)}</text>')
        for s_idx, s in enumerate(series):
            yi = col_idx.get((s.get("encode") or {}).get("y") or (s.get("encode") or {}).get("value"), 1)
            col = _hex_to_css(s.get("lineColor") or s.get("fill") or palette[s_idx % len(palette)], tc, palette[s_idx % len(palette)])
            pts_r = []
            for k, r in enumerate(rows):
                v = float(r[yi] or 0) if yi < len(r) else 0.0
                ang = -math.pi / 2.0 + 2.0 * math.pi * k / ncat
                rr = rad * max(0.0, min(1.0, v / rmax))
                pts_r.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
            if pts_r:
                pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts_r)
                parts.append(f'<polygon points="{pstr}" fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="2.0"/>')
                for x, y in pts_r:
                    parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="#FFFFFF" stroke="{col}" stroke-width="1.8"/>')
        if show_legend and len(series) >= 1:
            lx, ly = left_pad, bh - 8
            for s_idx, s in enumerate(series):
                col = _hex_to_css(s.get("lineColor") or s.get("fill") or palette[s_idx % len(palette)], tc, palette[s_idx % len(palette)])
                name = str(s.get("name") or f"S{s_idx+1}")
                parts.append(f'<rect x="{lx}" y="{ly - 8}" width="10" height="8" rx="1.5" fill="{col}"/>')
                parts.append(f'<text x="{lx + 14}" y="{ly}" font-size="10.5" fill="{muted_col}">{html_lib.escape(name)}</text>')
                lx += 26 + len(name) * 9
    elif first_type in ("scatter", "bubble"):
        xs_all, ys_all, ss_all = [], [], []
        for s in series:
            enc = s.get("encode") or {}
            xi = col_idx.get(enc.get("x"), 0)
            yi = col_idx.get(enc.get("y"), 1)
            si = col_idx.get(enc.get("size"), 2) if first_type == "bubble" else None
            for r in rows:
                try:
                    xs_all.append(float(r[xi]))
                    ys_all.append(float(r[yi]))
                    if si is not None and si < len(r):
                        ss_all.append(float(r[si] or 1))
                except (ValueError, TypeError, IndexError):
                    pass
        xmin, xmax = (min(xs_all), max(xs_all)) if xs_all else (0.0, 10.0)
        ymin, ymax = (min(ys_all), max(ys_all)) if ys_all else (0.0, 10.0)
        if xmax == xmin:
            xmax = xmin + 10.0
        if ymax == ymin:
            ymax = ymin + 10.0
        xpad = (xmax - xmin) * 0.1
        ypad = (ymax - ymin) * 0.14
        xmin, xmax = xmin - xpad, xmax + xpad
        ymin, ymax = min(0.0, ymin - ypad), ymax + ypad
        smax = max(ss_all) if ss_all else 1.0
        for ti in range(5):
            yv = ymin + (ymax - ymin) * ti / 4.0
            ty = top_pad + plot_h - ((yv - ymin) / (ymax - ymin)) * plot_h
            parts.append(f'<line x1="{left_pad}" y1="{ty:.1f}" x2="{left_pad + plot_w}" y2="{ty:.1f}" stroke="{grid_col}" stroke-width="0.6" stroke-dasharray="3,3"/>')
            parts.append(f'<text x="{left_pad - 6}" y="{ty + 3:.1f}" font-size="10" text-anchor="end" fill="{muted_col}">{yv:.0f}</text>')
            xv = xmin + (xmax - xmin) * ti / 4.0
            tx = left_pad + ((xv - xmin) / (xmax - xmin)) * plot_w
            parts.append(f'<text x="{tx:.1f}" y="{top_pad + plot_h + 15:.1f}" font-size="10" text-anchor="middle" fill="{muted_col}">{xv:.0f}</text>')
        parts.append(f'<line x1="{left_pad}" y1="{top_pad + plot_h:.1f}" x2="{left_pad + plot_w}" y2="{top_pad + plot_h:.1f}" stroke="{muted_col}" stroke-width="0.9"/>')
        parts.append(f'<line x1="{left_pad}" y1="{top_pad:.1f}" x2="{left_pad}" y2="{top_pad + plot_h:.1f}" stroke="{muted_col}" stroke-width="0.9"/>')
        for s_idx, s in enumerate(series):
            enc = s.get("encode") or {}
            xi = col_idx.get(enc.get("x"), 0)
            yi = col_idx.get(enc.get("y"), 1)
            si = col_idx.get(enc.get("size"), 2) if first_type == "bubble" else None
            col = _hex_to_css(s.get("fill") or palette[s_idx % len(palette)], tc, palette[s_idx % len(palette)])
            for r in rows:
                try:
                    xv, yv = float(r[xi]), float(r[yi])
                    px = left_pad + ((xv - xmin) / (xmax - xmin)) * plot_w
                    py = top_pad + plot_h - ((yv - ymin) / (ymax - ymin)) * plot_h
                    rad_pt = 4.8 if si is None else max(5.0, min(20.0, 4.0 + 15.0 * math.sqrt(max(0.0, float(r[si] or 1)) / max(1e-6, smax))))
                    parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{rad_pt:.1f}" fill="{col}" fill-opacity="0.72" stroke="#FFFFFF" stroke-width="1.2"/>')
                except (ValueError, TypeError, IndexError):
                    pass
    elif is_horiz_bar:
        # Horizontal bar chart (yAxis.type == "category")
        def _col_is_numeric(c_idx: int) -> bool:
            seen = False
            for row in rows:
                if c_idx < len(row) and row[c_idx] is not None and str(row[c_idx]).strip() != "":
                    seen = True
                    try:
                        float(row[c_idx])
                    except (ValueError, TypeError):
                        return False
            return seen

        def _safe_float(v: Any) -> float:
            try:
                return float(v) if v is not None and str(v).strip() != "" else 0.0
            except (ValueError, TypeError):
                return 0.0

        enc0 = series[0].get("encode") or {}
        x_idx0 = col_idx.get(enc0.get("x"), 0)
        y_idx0 = col_idx.get(enc0.get("y"), 1)
        if _col_is_numeric(x_idx0) and not _col_is_numeric(y_idx0):
            cat_key, val_key = "y", "x"
            ci_idx = y_idx0
        else:
            cat_key, val_key = "x", "y"
            ci_idx = col_idx.get(enc0.get("x") or enc0.get("y"), 0)
        default_vi = 1 if ci_idx == 0 else 0
        cats = [str(r[ci_idx]) if ci_idx < len(r) else "" for r in rows]
        ncat = max(1, len(cats))
        lbl_pad = min(130.0, max(58.0, max((len(c) * 10.5 for c in cats), default=58.0)))
        h_plot_w = max(60.0, bw - lbl_pad - 36.0)
        vals_h = [0.0]
        for s in series:
            s_enc = s.get("encode") or {}
            vi = col_idx.get(s_enc.get(val_key) or s_enc.get(cat_key), default_vi)
            for r in rows:
                if vi < len(r) and r[vi] is not None:
                    vals_h.append(_safe_float(r[vi]))
        vmax_h = max(vals_h) * 1.15 if max(vals_h) > 0 else 10.0
        slot_h = plot_h / ncat
        dim_css = _hex_to_css(dim_color_ref, tc, "#CBD5E1")
        for ti in range(5):
            tv = vmax_h * ti / 4.0
            tx = lbl_pad + (tv / vmax_h) * h_plot_w
            parts.append(f'<line x1="{tx:.1f}" y1="{top_pad}" x2="{tx:.1f}" y2="{top_pad + plot_h}" stroke="{grid_col}" stroke-width="0.6" stroke-dasharray="3,3"/>')
            parts.append(f'<text x="{tx:.1f}" y="{top_pad + plot_h + 14:.1f}" font-size="9.5" text-anchor="middle" fill="{muted_col}">{tv:.0f}</text>')
        parts.append(f'<line x1="{lbl_pad:.1f}" y1="{top_pad}" x2="{lbl_pad:.1f}" y2="{top_pad + plot_h}" stroke="{muted_col}" stroke-width="0.9"/>')
        nb = max(1, len(series))
        for ci, cat in enumerate(cats):
            cy_mid = top_pad + (ci + 0.5) * slot_h
            is_hl_cat = bool(hl_cats) and cat in hl_cats
            fw_attr = ' font-weight="700"' if is_hl_cat else ''
            parts.append(f'<text x="{lbl_pad - 8:.1f}" y="{cy_mid + 3.5:.1f}" font-size="10.5"{fw_attr} text-anchor="end" fill="{text_col if is_hl_cat else muted_col}">{html_lib.escape(cat)}</text>')
        for s_idx, s in enumerate(series):
            s_enc = s.get("encode") or {}
            vi = col_idx.get(s_enc.get(val_key) or s_enc.get(cat_key), default_vi)
            col = _hex_to_css(s.get("fill") or palette[s_idx % len(palette)], tc, palette[s_idx % len(palette)])
            hl_css = _hex_to_css(hl_color_ref, tc, col) if hl_color_ref else col
            gh = slot_h * 0.64
            bh_i = gh / nb
            for ci, r in enumerate(rows):
                val = _safe_float(r[vi]) if vi < len(r) else 0.0
                cat_name = cats[ci] if ci < len(cats) else ""
                y0 = top_pad + ci * slot_h + (slot_h - gh) / 2.0 + s_idx * bh_i
                bar_w = max(2.0, (max(0.0, val) / vmax_h) * h_plot_w)
                bar_fill = (hl_css if cat_name in hl_cats else dim_css) if hl_cats else col
                parts.append(f'<rect x="{lbl_pad:.1f}" y="{y0:.1f}" width="{bar_w:.1f}" height="{max(4.0, bh_i - 2):.1f}" rx="3" fill="{bar_fill}"/>')
                parts.append(f'<text x="{lbl_pad + bar_w + 5:.1f}" y="{y0 + bh_i/2 + 2.5:.1f}" font-size="9.5" font-weight="600" fill="{text_col}">{val:g}</text>')
    elif first_type == "pie":
        s = series[0]
        enc = s.get("encode") or {}
        ci, vi = col_idx.get(enc.get("category"), 0), col_idx.get(enc.get("value"), 1)
        vals = [(str(r[ci]), float(r[vi] or 0)) for r in rows]
        total = sum(max(0.0, v) for _, v in vals) or 1.0
        cx, cy = bw * 0.42, top_pad + plot_h * 0.5
        r_out = min(plot_w * 0.36, plot_h * 0.44)
        r_in = r_out * chart_hole_percent(s) / 100
        ang = -math.pi / 2.0
        fills = s.get("fill")
        for idx, (lbl, val) in enumerate(vals):
            frac = max(0.0, val) / total
            da = frac * 2 * math.pi
            a1, a2 = ang, ang + da
            col = _hex_to_css(fills[idx % len(fills)], tc) if isinstance(fills, list) and fills else palette[idx % len(palette)]
            x1, y1 = cx + r_out * math.cos(a1), cy + r_out * math.sin(a1)
            x2, y2 = cx + r_out * math.cos(a2), cy + r_out * math.sin(a2)
            large = 1 if da > math.pi else 0
            if r_in > 1:
                ix1, iy1 = cx + r_in * math.cos(a2), cy + r_in * math.sin(a2)
                ix2, iy2 = cx + r_in * math.cos(a1), cy + r_in * math.sin(a1)
                d = f"M {x1:.1f},{y1:.1f} A {r_out:.1f},{r_out:.1f} 0 {large} 1 {x2:.1f},{y2:.1f} L {ix1:.1f},{iy1:.1f} A {r_in:.1f},{r_in:.1f} 0 {large} 0 {ix2:.1f},{iy2:.1f} Z"
            else:
                d = f"M {cx:.1f},{cy:.1f} L {x1:.1f},{y1:.1f} A {r_out:.1f},{r_out:.1f} 0 {large} 1 {x2:.1f},{y2:.1f} Z"
            parts.append(f'<path d="{d}" fill="{col}" stroke="#FFFFFF" stroke-width="1.2"/>')
            # Right side legend
            ly = top_pad + 20 + idx * 24
            lx = bw * 0.72
            parts.append(f'<rect x="{lx:.1f}" y="{ly-9:.1f}" width="10" height="10" rx="2" fill="{col}"/>')
            parts.append(f'<text x="{lx+16:.1f}" y="{ly:.1f}" font-size="11" fill="{text_col}">{html_lib.escape(lbl)} ({frac*100:.0f}%)</text>')
            ang = a2
    else:
        # Cartesian bar / line / area / waterfall
        enc0 = series[0].get("encode") or {}
        xi = col_idx.get(enc0.get("x"), 0)
        cats = [str(r[xi]) for r in rows]
        ncat = max(1, len(cats))

        def _is_sec(s_item: dict[str, Any]) -> bool:
            return secondary_series(s_item, mixed)

        pri_vals = [0.0]
        sec_vals: list[float] = []
        is_stacked_bar = stack_mode in ("value", "percent", "true", "1") and all(s.get("type", "bar") == "bar" for s in series if not _is_sec(s))
        stack_totals: list[float] = [0.0] * len(rows)
        if is_stacked_bar:
            for ci, r in enumerate(rows):
                tot = 0.0
                for s in series:
                    if not _is_sec(s):
                        yi = col_idx.get((s.get("encode") or {}).get("y"), 1)
                        if yi < len(r) and r[yi] is not None:
                            try:
                                tot += max(0.0, float(r[yi]))
                            except (ValueError, TypeError):
                                pass
                stack_totals[ci] = tot
            pri_vals = [0.0, 100.0] if stack_mode == "percent" else ([0.0] + stack_totals)
        else:
            for s in series:
                yi = col_idx.get((s.get("encode") or {}).get("y"), 1)
                target_list = sec_vals if _is_sec(s) else pri_vals
                for r in rows:
                    if yi < len(r) and r[yi] is not None:
                        try:
                            target_list.append(float(r[yi]))
                        except (ValueError, TypeError):
                            pass
        tl_pre = el.get("target_line") or el.get("targetLine")
        if isinstance(tl_pre, dict) and tl_pre.get("value") is not None:
            try:
                pri_vals.append(float(tl_pre["value"]))
            except (ValueError, TypeError):
                pass
        vmin, vmax = (0.0, 100.0) if stack_mode == "percent" else chart_range(pri_vals)
        axis = secondary_scale(el) if sec_vals else None
        svmin, svmax = (axis.low, axis.high) if axis else (vmin, vmax)

        def _y_pos(v: float) -> float:
            return top_pad + plot_h - ((v - vmin) / (vmax - vmin)) * plot_h

        def _y_pos_sec(v: float) -> float:
            return top_pad + plot_h - ((v - svmin) / (svmax - svmin)) * plot_h

        # Subtle horizontal gridlines (4 ticks, Kimi de-defaulted style)
        for ti in range(5):
            tv = vmin + (vmax - vmin) * ti / 4.0
            ty = _y_pos(tv)
            parts.append(f'<line x1="{left_pad}" y1="{ty:.1f}" x2="{left_pad + plot_w}" y2="{ty:.1f}" stroke="{grid_col}" stroke-width="0.6" stroke-dasharray="3,3"/>')
            parts.append(f'<text x="{left_pad - 6}" y="{ty + 3:.1f}" font-size="10" text-anchor="end" fill="{muted_col}">{tv:.0f}</text>')
            if axis:
                stv = svmin + (svmax - svmin) * ti / 4.0
                parts.append(f'<text x="{left_pad + plot_w + 6}" y="{ty + 3:.1f}" font-size="10" text-anchor="start" fill="{muted_col}">{axis.label(stv)}</text>')

        # Baseline
        base_y = _y_pos(0.0 if vmin <= 0 else vmin)
        parts.append(f'<line x1="{left_pad}" y1="{base_y:.1f}" x2="{left_pad + plot_w}" y2="{base_y:.1f}" stroke="{muted_col}" stroke-width="0.9"/>')

        slot_w = plot_w / ncat
        bar_series = [s for s in series if s.get("type") in ("bar", "waterfall")]
        nbars = max(1, len(bar_series))

        # Category labels
        for ci, cat in enumerate(cats):
            cx = left_pad + (ci + 0.5) * slot_w
            is_hl_cat = bool(hl_cats) and cat in hl_cats
            cat_fill = text_col if is_hl_cat else muted_col
            cat_fw = ' font-weight="700"' if is_hl_cat else ""
            parts.append(f'<text x="{cx:.1f}" y="{top_pad + plot_h + 16:.1f}" font-size="10.5"{cat_fw} text-anchor="middle" fill="{cat_fill}">{html_lib.escape(cat)}</text>')

        lower_labels = lower_line_labels(el)
        # Draw bar series
        bar_idx = 0
        dim_css = _hex_to_css(dim_color_ref, tc, "#CBD5E1")
        stack_cum: list[float] = [0.0] * len(rows)
        for s_idx, s in enumerate(series):
            stype = s.get("type", "bar")
            yi = col_idx.get((s.get("encode") or {}).get("y"), 1)
            col = _hex_to_css(chart_series_color(s, palette[s_idx % len(palette)]), tc, palette[s_idx % len(palette)])
            hl_css = _hex_to_css(hl_color_ref, tc, col) if hl_color_ref else col
            if stype == "bar" and is_stacked_bar:
                group_w = slot_w * 0.58
                for ci, r in enumerate(rows):
                    raw_v = max(0.0, float(r[yi] or 0))
                    val = (raw_v / max(1e-6, stack_totals[ci]) * 100.0) if stack_mode == "percent" else raw_v
                    lo_v = stack_cum[ci]
                    hi_v = lo_v + val
                    stack_cum[ci] = hi_v
                    x0 = left_pad + ci * slot_w + (slot_w - group_w) / 2.0
                    y_top = _y_pos(hi_v)
                    y_bot = _y_pos(lo_v)
                    bar_h = max(2.0, y_bot - y_top)
                    parts.append(f'<rect x="{x0:.1f}" y="{y_top:.1f}" width="{group_w:.1f}" height="{bar_h:.1f}" rx="2" fill="{col}"/>')
                    if bar_h >= 16:
                        lbl_s = f"{val:.0f}%" if stack_mode == "percent" else f"{raw_v:g}"
                        parts.append(f'<text x="{x0 + group_w/2:.1f}" y="{y_top + bar_h/2 + 3.5:.1f}" font-size="9" font-weight="700" text-anchor="middle" fill="#FFFFFF">{lbl_s}</text>')
                bar_idx += 1
            elif stype == "bar":
                group_w = slot_w * 0.64
                bw_i = group_w / nbars
                show_values = not mixed or show_combo_values([str(float(row[yi] or 0)) for row in rows])
                for ci, r in enumerate(rows):
                    val = float(r[yi] or 0)
                    cat_name = cats[ci] if ci < len(cats) else ""
                    x0 = left_pad + ci * slot_w + (slot_w - group_w) / 2.0 + bar_idx * bw_i
                    y_top = min(_y_pos(val), base_y)
                    bar_h = max(2.0, abs(_y_pos(val) - base_y))
                    if hl_cats:
                        is_hl = cat_name in hl_cats
                        bar_fill = hl_css if is_hl else dim_css
                        lbl_fill = hl_css if is_hl else muted_col
                        lbl_fw = "700" if is_hl else "500"
                    else:
                        is_hl = False
                        bar_fill = col
                        lbl_fill = text_col
                        lbl_fw = "600"
                    parts.append(f'<rect x="{x0:.1f}" y="{y_top:.1f}" width="{max(4, bw_i - 2):.1f}" height="{bar_h:.1f}" rx="3" fill="{bar_fill}"/>')
                    if not show_values:
                        continue
                    if has_dual_axis and bar_h >= 22:
                        ink = bar_label_color(bar_fill)
                        parts.append(f'<text x="{x0 + bw_i/2 - 1:.1f}" y="{base_y - 8:.1f}" font-size="9.5" font-weight="700" text-anchor="middle" fill="{ink}">{val:g}</text>')
                    else:
                        parts.append(f'<text x="{x0 + bw_i/2 - 1:.1f}" y="{y_top - 4:.1f}" font-size="9.5" font-weight="{lbl_fw}" text-anchor="middle" fill="{lbl_fill}">{val:g}</text>')
                    # Focus callout pill + downward pointer arrow above highlighted bar
                    if bar_idx == 0 and cat_name in hl_callouts:
                        ctext = hl_callouts[cat_name]
                        cx_bar = x0 + max(4, bw_i - 2) / 2.0
                        cw = max(56.0, min(140.0, len(ctext) * 8.5 + 18.0))
                        ch = 18.0
                        px_c = max(4.0, min(bw - cw - 4.0, cx_bar - cw / 2.0))
                        py_c = max(24.0 if title_txt else 4.0, y_top - 44.0)
                        parts.append(f'<rect x="{px_c:.1f}" y="{py_c:.1f}" width="{cw:.1f}" height="{ch:.1f}" rx="9" fill="{hl_css}"/>')
                        parts.append(f'<text x="{px_c + cw/2:.1f}" y="{py_c + 12.5:.1f}" font-size="9" font-weight="700" text-anchor="middle" fill="#FFFFFF">{html_lib.escape(ctext)}</text>')
                        if y_top - 15 > py_c + ch + 3:
                            parts.append(f'<line x1="{cx_bar:.1f}" y1="{py_c + ch + 1:.1f}" x2="{cx_bar:.1f}" y2="{y_top - 16:.1f}" stroke="{hl_css}" stroke-width="1.2"/>')
                            parts.append(f'<polygon points="{cx_bar-3:.1f},{y_top-19:.1f} {cx_bar+3:.1f},{y_top-19:.1f} {cx_bar:.1f},{y_top-14:.1f}" fill="{hl_css}"/>')
                bar_idx += 1
            elif stype == "waterfall":
                # 1:1 mirror of chart_builder._add_native_waterfall (cumulative floating bars)
                ti = col_idx.get((s.get("encode") or {}).get("isTotal")) if (s.get("encode") or {}).get("isTotal") else None
                inc_col = _hex_to_css((s.get("increaseBars") or {}).get("fill") or "$success", tc, "#1E6B52")
                dec_col = _hex_to_css((s.get("decreaseBars") or {}).get("fill") or "$danger", tc, "#B83B3B")
                tot_col = _hex_to_css((s.get("totalBars") or {}).get("fill") or "$primary", tc, col)
                wf_bars = []
                running = 0.0
                for ci, r in enumerate(rows):
                    val = float(r[yi] or 0)
                    is_tot = bool(r[ti]) if ti is not None and r[ti] is not None else False
                    if is_tot:
                        lo, hi = min(0.0, val), max(0.0, val)
                        running = val
                        bcol = tot_col
                    else:
                        lo, hi = min(running, running + val), max(running, running + val)
                        running += val
                        bcol = inc_col if val >= 0 else dec_col
                    wf_bars.append((ci, val, lo, hi, bcol, is_tot))
                wf_min = min(0.0, min(b[2] for b in wf_bars)) if wf_bars else 0.0
                wf_max = max(b[3] for b in wf_bars) * 1.18 if wf_bars else 10.0
                if wf_max == wf_min:
                    wf_max = wf_min + 10.0
                for ci, val, lo, hi, bcol, is_tot in wf_bars:
                    x0 = left_pad + ci * slot_w + slot_w * 0.18
                    w0 = slot_w * 0.64
                    yt = top_pad + plot_h - ((hi - wf_min) / (wf_max - wf_min)) * plot_h
                    yb = top_pad + plot_h - ((lo - wf_min) / (wf_max - wf_min)) * plot_h
                    bh_i = max(3.0, yb - yt)
                    parts.append(f'<rect x="{x0:.1f}" y="{yt:.1f}" width="{w0:.1f}" height="{bh_i:.1f}" rx="3" fill="{bcol}"/>')
                    lbl_v = f"{val:g}" if is_tot else f"{val:+g}"
                    parts.append(f'<text x="{x0 + w0/2:.1f}" y="{yt - 4:.1f}" font-size="9.5" font-weight="700" text-anchor="middle" fill="{text_col}">{lbl_v}</text>')
                bar_idx += 1
            elif stype in ("line", "area"):
                y_fn = _y_pos_sec if _is_sec(s) else _y_pos
                line_axis = axis if _is_sec(s) else None
                point_ids = []
                pts = []
                for ci, r in enumerate(rows):
                    if r[yi] is None:
                        continue
                    cx = left_pad + (ci + 0.5) * slot_w
                    cy = y_fn(float(r[yi]))
                    point_ids.append(ci)
                    pts.append((cx, cy, float(r[yi])))
                if pts:
                    if stype == "area":
                        area_d = f"M {pts[0][0]:.1f},{base_y:.1f} " + " ".join(f"L {x:.1f},{y:.1f}" for x, y, _ in pts) + f" L {pts[-1][0]:.1f},{base_y:.1f} Z"
                        parts.append(f'<path d="{area_d}" fill="{col}" fill-opacity="0.16"/>')
                    d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts)
                    parts.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.2"/>')
                    for ci, (x, y, val) in zip(point_ids, pts):
                        label_y = y + 15 if (s_idx, ci) in lower_labels else y - 8
                        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.8" fill="#FFFFFF" stroke="{col}" stroke-width="2.2"/>')
                        parts.append(f'<text x="{x:.1f}" y="{label_y:.1f}" font-size="9.5" font-weight="700" text-anchor="middle" fill="{col}">{line_axis.label(val) if line_axis else format(val, "g")}</text>')

        # Optional target_line threshold overlay (dashed horizontal benchmark + collision-free top-right header pill)
        tl_cfg = el.get("target_line") or el.get("targetLine")
        if isinstance(tl_cfg, dict) and tl_cfg.get("value") is not None:
            try:
                tv = float(tl_cfg["value"])
                ty_tl = _y_pos(tv)
                tl_col = _hex_to_css(tl_cfg.get("color") or "$danger", tc, "#DC2626")
                tl_lbl = str(tl_cfg.get("label") or f"目标 {tv:g}").strip()
                parts.append(f'<line x1="{left_pad}" y1="{ty_tl:.1f}" x2="{left_pad + plot_w}" y2="{ty_tl:.1f}" stroke="{tl_col}" stroke-width="1.3" stroke-dasharray="5,3"/>')
                lw = max(56.0, min(156.0, len(tl_lbl) * 9.0 + 22.0))
                lx = left_pad + plot_w - lw
                ly = 4.0
                parts.append(f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="16" rx="8" fill="{tl_col}"/>')
                parts.append(f'<text x="{lx + lw/2:.1f}" y="{ly + 11.0:.1f}" font-size="8.5" font-weight="700" text-anchor="middle" fill="#FFFFFF">--- {html_lib.escape(tl_lbl)}</text>')
            except (ValueError, TypeError):
                pass

        # Optional collision-free top-corridor growth_bridge bracket
        gb_cfg = el.get("growth_bridge") or el.get("growthBridge")
        if isinstance(gb_cfg, dict) and len(cats) >= 2:
            f_cat = str(gb_cfg.get("from", cats[0]))
            t_cat = str(gb_cfg.get("to", cats[-1]))
            if f_cat in cats and t_cat in cats:
                i1, i2 = cats.index(f_cat), cats.index(t_cat)
                x1_b = left_pad + (i1 + 0.5) * slot_w
                x2_b = left_pad + (i2 + 0.5) * slot_w
                gb_col = _hex_to_css(gb_cfg.get("color") or "$accent", tc, palette[0])
                gb_lbl = str(gb_cfg.get("label") or "").strip()
                if not gb_lbl:
                    yi0 = col_idx.get((series[0].get("encode") or {}).get("y"), 1)
                    try:
                        v1, v2 = float(rows[i1][yi0]), float(rows[i2][yi0])
                        if v1 != 0:
                            pct = (v2 - v1) / abs(v1) * 100.0
                            gb_lbl = f"{pct:+.1f}%"
                    except (ValueError, TypeError, IndexError):
                        gb_lbl = "增长"
                by_top = max(24.0 if title_txt else 6.0, top_pad - 18.0)
                by_leg = top_pad - 4.0
                parts.append(f'<path d="M {x1_b:.1f},{by_leg:.1f} L {x1_b:.1f},{by_top:.1f} L {x2_b:.1f},{by_top:.1f} L {x2_b:.1f},{by_leg:.1f}" fill="none" stroke="{gb_col}" stroke-width="1.3"/>')
                parts.append(f'<polygon points="{x2_b-3:.1f},{by_leg-3:.1f} {x2_b+3:.1f},{by_leg-3:.1f} {x2_b:.1f},{by_leg+2:.1f}" fill="{gb_col}"/>')
                gw = max(48.0, min(140.0, len(gb_lbl) * 8.5 + 16.0))
                gx = (x1_b + x2_b) / 2.0 - gw / 2.0
                parts.append(f'<rect x="{gx:.1f}" y="{by_top - 8.5:.1f}" width="{gw:.1f}" height="17" rx="8.5" fill="{gb_col}"/>')
                parts.append(f'<text x="{gx + gw/2:.1f}" y="{by_top + 3.0:.1f}" font-size="9" font-weight="700" text-anchor="middle" fill="#FFFFFF">{html_lib.escape(gb_lbl)}</text>')

        # Bottom horizontal legend
        if show_legend and len(series) >= 1:
            lx = left_pad
            ly = bh - 8
            for s_idx, s in enumerate(series):
                col = _hex_to_css(chart_series_color(s, palette[s_idx % len(palette)]), tc, palette[s_idx % len(palette)])
                name = str(s.get("name") or (s.get("encode") or {}).get("y") or f"S{s_idx+1}")
                parts.append(f'<rect x="{lx}" y="{ly - 8}" width="10" height="8" rx="1.5" fill="{col}"/>')
                parts.append(f'<text x="{lx + 14}" y="{ly}" font-size="10.5" fill="{muted_col}">{html_lib.escape(name)}</text>')
                lx += 26 + len(name) * 9

    return (
        f'<div class="ppt-el ppt-chart" data-id="{el_id}" data-type="chart" '
        f'style="left:{bx}px;top:{by}px;width:{bw}px;height:{bh}px;">'
        f'<svg width="{bw}" height="{bh}" viewBox="0 0 {bw} {bh}">{"".join(parts)}</svg></div>'
    )


def build_page_html(pptd: dict[str, Any], page_data: dict[str, Any], deck_root: Path) -> str:
    w, h = pptd.get("size") or [960, 540]
    theme = pptd.get("theme") or {}
    tc = theme.get("colors") or {}
    bg_css = _fill_to_css(page_data.get("background") or {"type": "solid", "color": "#FFFFFF"}, tc, deck_root)

    # Collect used font names
    used_fonts: set[str] = set()
    for ts in (theme.get("textStyles") or {}).values():
        ff = ts.get("fontFamily")
        if isinstance(ff, dict):
            used_fonts.update(str(v) for v in ff.values() if v)
        elif isinstance(ff, str):
            used_fonts.add(ff)

    font_css = build_offline_font_css(used_fonts)
    el_htmls: list[str] = []
    for el in page_data.get("elements") or []:
        et = el.get("elementType")
        if et == "text":
            el_htmls.append(_render_text_el(el, theme))
        elif et == "shape":
            el_htmls.append(_render_shape_el(el, theme, deck_root))
        elif et == "line":
            el_htmls.append(_render_line_el(el, theme))
        elif et == "image":
            el_htmls.append(_render_image_el(el, theme, deck_root))
        elif et == "icon":
            el_htmls.append(_render_icon_el(el, theme))
        elif et == "table":
            el_htmls.append(_render_table_el(el, theme, deck_root))
        elif et == "chart":
            el_htmls.append(_render_chart_svg(el, theme))

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><style>
{font_css}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {w}px; height: {h}px; overflow: hidden; background: transparent; }}
.slide-canvas {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; background: {bg_css}; font-variant-ligatures: none; font-variant-numeric: lining-nums tabular-nums; }}
.ppt-el {{ position: absolute; }}
.ppt-text-inner p {{ margin: 0 0 0.25em 0; }}
.ppt-text-inner p:last-child {{ margin-bottom: 0; }}
.ppt-text-inner ul, .ppt-text-inner ol {{ padding-left: 1.25em; margin: 0; }}
.ppt-text-inner li {{ margin-bottom: 0.2em; }}
</style></head>
<body><div class="slide-canvas">{"".join(el_htmls)}</div></body></html>"""


def build_contact_sheet(image_paths: list[Path], out_path: Path, cols: int = 3, start_index: int = 1) -> Path:
    """Stitch slide screenshots into a crisp numbered contact sheet for rapid VLM & user visual review."""
    if not image_paths:
        return out_path
    thumb_w, thumb_h = 640, 360
    hdr_h = 28
    pad = 24
    rows = math.ceil(len(image_paths) / cols)
    sheet_w = cols * thumb_w + (cols + 1) * pad
    sheet_h = rows * (thumb_h + hdr_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (sheet_w, sheet_h), (235, 237, 240))
    draw = ImageDraw.Draw(canvas)

    font = None
    for fc in (r"C:\Windows\Fonts\arialbd.ttf", str(FONTS_DIR / "13-Noto-Sans-SC.ttf"), str(FONTS_DIR / "12-MiSans.ttf")):
        if Path(fc).exists():
            try:
                font = ImageFont.truetype(fc, 18)
                break
            except Exception:
                pass
    if font is None:
        font = ImageFont.load_default()

    for idx, p in enumerate(image_paths):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + hdr_h + pad)
        # Clean header badge ABOVE the thumbnail so zero slide pixels are occluded
        draw.rectangle([x, y, x + 64, y + 24], fill=(20, 24, 31))
        actual = re.fullmatch(r"page-(\d+)", p.stem)
        number = int(actual.group(1)) if actual else start_index + idx
        draw.text((x + 12, y + 2), f"P{number:02d}", fill=(255, 255, 255), font=font)
        with Image.open(p) as im:
            im_r = im.convert("RGB").resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
            canvas.paste(im_r, (x, y + hdr_h))
        draw.rectangle([x, y + hdr_h, x + thumb_w, y + hdr_h + thumb_h], outline=(180, 185, 195), width=2)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)
    return out_path


def _preview_key(html, scale, engine, files, deck_root):
    """Hash actual HTML and local asset bytes once per invocation, including bundled fonts."""
    digest = hashlib.sha256(str((scale, engine)).encode())
    digest.update(html.encode("utf8"))
    for uri in sorted(set(re.findall(r"""file:///[^'"\\)\s]+""", html))):
        if uri not in files:
            try:
                path = resolve_deck_media_path(deck_root, url2pathname(urlsplit(uri).path))
                if path is None:
                    return None
                files[uri] = hashlib.sha256(path.read_bytes()).digest()
            except (OSError, ValueError):
                return None
        digest.update(files[uri])
    return digest.hexdigest()


def _compute_overview_metrics(
    all_pages: list[tuple[int, str, dict[str, Any]]], styles: dict | None = None,
) -> dict[str, Any]:
    """Compute zero-cost cross-page rhythm & title-stability signals for whole-deck overview."""
    from statistics import median

    headings, page_types, chapters, strips = [], [], [], []
    for pnum, _rel, page in all_pages:
        kind = str(page.get("pageType") or "content").lower()
        page_types.append(kind)
        if kind in ("chapter", "section"):
            chapters.append(pnum)
        if kind not in ("content", "bento"):
            continue
        if any(e.get("elementId") in ("so_what_text", "takeaway_body")
               for e in page.get("elements") or [] if isinstance(e, dict)):
            strips.append(pnum)
        title, basis = page_heading(page)
        if title:
            c = title["content"]
            style = (styles or {}).get(str(c.get("style") or "").lstrip("$"), {})
            fs = float(c.get("fontSize") or style.get("fontSize") or 0)
            headings.append(dict(page=pnum, id=title.get("elementId"), basis=basis,
                                 y=round(title["bounds"][1], 1), font=fs))

    baseline_y = median(x["y"] for x in headings) if len(headings) >= 2 else None
    sizes = [x["font"] for x in headings if x["font"]]
    size = median(sizes) if sizes else None
    title_jump_pages = []
    for x in headings:
        if baseline_y is not None and abs(x["y"] - baseline_y) > 8:
            title_jump_pages.append(dict(**x, baseline_y=baseline_y, delta_y=round(x["y"] - baseline_y, 1)))
    small = [x["page"] for x in headings if size and 0 < x["font"] < size * .7]
    rhythm = {}
    if len(chapters) > 1:
        rhythm["chapter_pages"] = chapters
    if strips:
        rhythm["takeaway_count"] = len(strips)
    if small:
        rhythm.update(title_font_median=size, small_title_pages=small)
    return {
        "total_pages": len(all_pages),
        "page_types": page_types,
        "title_baseline_y": baseline_y,
        "title_jump_pages": title_jump_pages,
        **rhythm,
    }


def _preview_cache(out_base):
    try:
        cached = json.loads((Path(out_base) / ".preview-cache.json").read_text("utf-8"))
        return cached if isinstance(cached, dict) else {}
    except (OSError, ValueError):
        return {}


def _cached_image(record, key, path):
    return (key and isinstance(record, dict) and record.get("key") == key and path.is_file()
            and record.get("sha") == hashlib.sha256(path.read_bytes()).hexdigest())


def _engine_stamp(launch):
    engine = launch.get("executable_path")
    return (str(engine), Path(engine).stat().st_mtime_ns) if engine else None


class CheckedFrames:
    """Stage HiDPI renders privately during inspection. Publish only after the whole check passes."""
    scale = 2.0

    def __init__(self, out, temp, root):
        self.out, self.temp, self.root = Path(out), Path(temp), root
        self.cached = _preview_cache(out)
        self.files, self.frames = {}, {}
        self.engine = _engine_stamp(get_browser_launch_args())

    def capture(self, page, number, html):
        key = _preview_key(html, self.scale, self.engine, self.files, self.root)
        if not key or _cached_image(self.cached.get(str(number)), key, self.out / "pages" / f"page-{number}.png"):
            return
        if not page.evaluate("() => [...document.images].every(i => i.naturalWidth > 0)"):
            return
        staged = self.temp / f"frame-{number}.png"
        page.screenshot(path=str(staged), full_page=False, timeout=5000)
        self.frames[number] = (key, staged)


def render_deck_screenshots(
    deck_dir: Path,
    out_dir: Path | None = None,
    page_spec: str | None = None,
    scale: float = 2.0,
    make_sheet: bool = True,
    refresh: bool = False,
    update_sheet: bool = False,
    *, browser=None, checked_frames=None,
) -> dict[str, Any]:
    """Render selected pages of a .pptd deck to PNGs and optional contact_sheet.png."""
    pptd, loaded_pages, _ = validate_deck_static(deck_dir, page_spec=page_spec)
    if pptd is None:
        raise RuntimeError(f"Cannot load .pptd in {deck_dir}")
    all_pages_for_overview = loaded_pages
    if page_spec is not None:
        _, all_pages_for_overview, _ = validate_deck_static(deck_dir, page_spec=None)
    entry = find_pptd_entry(deck_dir)
    deck_root = entry.parent if entry else deck_dir
    out_base = out_dir or (deck_root.parent / f"{deck_root.name}-screenshots")
    pages_out = out_base / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)

    w, h = [int(x) for x in (pptd.get("size") or [960, 540])]
    blocked_urls: list[str] = []
    saved_paths: list[Path] = []

    cache_file = out_base / ".preview-cache.json"
    cached = _preview_cache(out_base)
    reused, rendered, files = [], [], {}
    launch = get_browser_launch_args()
    engine = _engine_stamp(launch)
    with ExitStack() as stack:
        page = None
        for pnum, _rel, pdata in loaded_pages:
            html_str = build_page_html(pptd, pdata, deck_root)
            key = _preview_key(html_str, scale, engine, files, deck_root)
            png_path = pages_out / f"page-{pnum}.png"
            saved_paths.append(png_path)
            record = cached.get(str(pnum))
            if not refresh and _cached_image(record, key, png_path):
                reused.append(pnum)
                continue
            frame = checked_frames.frames.get(pnum) if checked_frames else None
            if frame and frame[0] == key:
                data = frame[1].read_bytes()
                png_path.write_bytes(data)
                cached[str(pnum)] = {"key": key, "sha": hashlib.sha256(data).hexdigest()}
                rendered.append(pnum)
                continue
            if page is None:
                temp = stack.enter_context(TemporaryDirectory(dir=pages_out))
                if browser is None:
                    pw = stack.enter_context(sync_playwright())
                    browser = pw.chromium.launch(**launch)
                    stack.callback(browser.close)
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale)
                stack.callback(ctx.close)
                page = ctx.new_page()
                page.route("**/*", make_intranet_route_blocker(blocked_urls))
                # Warm up compositor frames so HiDPI device_scale_factor=2 never tiles the first screenshot on macOS
                page.set_content("<!doctype html><html><body style='margin:0;background:#fff'></body></html>")
                page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            tmp_html = Path(temp) / f"page_{pnum}.html"
            tmp_html.write_text(html_str, encoding="utf-8")
            blocked_before = len(blocked_urls)
            page.goto(tmp_html.as_uri(), wait_until="load", timeout=10000)
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            try:
                data = page.screenshot(path=str(png_path), full_page=False)
            except Exception:
                page.wait_for_timeout(120)
                data = page.screenshot(path=str(png_path), full_page=False)
            rendered.append(pnum)
            cached.pop(str(pnum), None)
            if key and len(blocked_urls) == blocked_before and page.evaluate("() => [...document.images].every(i => i.naturalWidth > 0)"):
                cached[str(pnum)] = {"key": key, "sha": hashlib.sha256(data).hexdigest()}
    sheet_paths: list[Path] = []
    rebuilt_sheets = []
    # Partial `-p` renders inspect selected pages without clobbering full contact sheet(s) unless --update-sheet is set.
    effective_make_sheet = make_sheet and (page_spec is None or update_sheet)
    if effective_make_sheet:
        if page_spec is not None and update_sheet:
            sheet_source_pages = [
                (n, pages_out / f"page-{n}.png")
                for n, _, _ in all_pages_for_overview
                if (pages_out / f"page-{n}.png").is_file()
            ]
        else:
            sheet_source_pages = [(n, pages_out / f"page-{n}.png") for n, _, _ in loaded_pages]
        for start in range(0, len(sheet_source_pages), 9):
            chunk_pairs = sheet_source_pages[start:start + 9]
            chunk = [p for _, p in chunk_pairs]
            suffix = "" if len(sheet_source_pages) <= 9 else f"_{start // 9 + 1}"
            sheet = out_base / f"contact_sheet{suffix}.png"
            sheet_paths.append(sheet)
            pages = [str(n) for n, _ in chunk_pairs]
            keys = [(n, cached.get(n, {}).get("sha") or hashlib.sha256(p.read_bytes()).hexdigest()) for n, p in zip(pages, chunk)]
            signature = hashlib.sha256(json.dumps(keys).encode()).hexdigest()
            old = cached.get(sheet.name)
            if (not refresh and all(sha for _, sha in keys) and isinstance(old, dict)
                    and old.get("key") == signature and sheet.is_file()
                    and old.get("sha") == hashlib.sha256(sheet.read_bytes()).hexdigest()):
                continue
            build_contact_sheet(chunk, sheet, start_index=start + 1)
            rebuilt_sheets.append(sheet.name)
            cached[sheet.name] = {"key": signature, "sha": hashlib.sha256(sheet.read_bytes()).hexdigest()}
    # A shorter edition must not leave pages of a different edition in its preview.
    # Only retire outputs we generated and whose bytes are still intact.
    retired = set()
    if page_spec is None:
        valid = {str(n) for n, _, _ in loaded_pages} | {p.name for p in sheet_paths}
        for name in cached.keys() - valid:
            if re.fullmatch(r"[1-9][0-9]*", name) and not pages_out.is_symlink():
                stale = pages_out / f"page-{name}.png"
            elif effective_make_sheet and re.fullmatch(r"contact_sheet(?:_[0-9]+)?\.png", name):
                stale = out_base / name
            else:
                continue
            record = cached[name]
            try:
                if (isinstance(record, dict) and not stale.is_symlink()
                        and _cached_image(record, record.get("key"), stale)):
                    stale.unlink()
                retired.add(name)
            except OSError:
                pass
        for name in retired:
            cached.pop(name)
    if rendered or rebuilt_sheets or retired:
        cache_file.write_text(json.dumps(cached), encoding="utf-8")

    return {
        "pages": [str(p) for p in saved_paths],
        "rendered_pages": rendered,
        "reused_pages": reused,
        "rebuilt_sheets": rebuilt_sheets,
        "cache_summary": {
            "rendered": len(rendered),
            "reused": len(reused),
            "sheets_rebuilt": len(rebuilt_sheets),
        },
        "overview_metrics": _compute_overview_metrics(all_pages_for_overview, (pptd.get("theme") or {}).get("textStyles")),
        "contact_sheet": str(sheet_paths[0]) if sheet_paths else None,
        "contact_sheets": [str(p) for p in sheet_paths],
        "external_urls_blocked": blocked_urls,
    }
