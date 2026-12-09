#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Low-level OOXML helpers for 100% Native Editable Shapes, Gradients, Lines,
Arrowheads, Custom SVG Paths (<a:custGeom>), and Per-Side Table Borders.
"""
from __future__ import annotations

import re
from typing import Any

from lxml import etree
from pptx.dml.color import RGBColor
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Emu, Pt

from .schema import parse_hex_rgba, resolve_color

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"

# PPTD arrow type -> OOXML line end type
ARROW_MAP = {
    "arrow": "triangle",
    "stealth": "stealth",
    "diamond": "diamond",
    "oval": "oval",
}

DASH_MAP = {
    "solid": "solid",
    "dash": "dash",
    "dot": "sysDot",
}


def pt_to_emu(pt_val: float) -> int:
    return int(round(float(pt_val) * 12700))


def _clear_children(parent: etree._Element, tags: tuple[str, ...]) -> None:
    for t in tags:
        for ch in parent.findall(qn(t)):
            parent.remove(ch)


def make_srgb_clr(
    hex_color: str,
    theme_colors: dict[str, str],
    default: str = "#000000",
    alpha_override: float | None = None,
) -> etree._Element:
    resolved = resolve_color(hex_color, theme_colors, default)
    r, g, b, a = parse_hex_rgba(resolved)
    if alpha_override is not None:
        a = max(0.0, min(1.0, a * float(alpha_override)))
    el = etree.Element(qn("a:srgbClr"), val=f"{r:02X}{g:02X}{b:02X}")
    if a < 0.999:
        alpha = etree.SubElement(el, qn("a:alpha"), val=str(int(round(a * 100000))))
        _ = alpha
    return el


def apply_fill_ooxml(spPr: etree._Element, fill: Any, theme_colors: dict[str, str]) -> None:
    _clear_children(spPr, ("a:noFill", "a:solidFill", "a:gradFill", "a:blipFill", "a:pattFill"))
    if not isinstance(fill, dict):
        etree.SubElement(spPr, qn("a:noFill"))
        return
    ftype = fill.get("type", "solid")
    if ftype == "solid":
        sf = etree.SubElement(spPr, qn("a:solidFill"))
        sf.append(make_srgb_clr(fill.get("color", "#FFFFFF"), theme_colors, "#FFFFFF", alpha_override=fill.get("alpha")))
    elif ftype == "gradient":
        gf = etree.SubElement(spPr, qn("a:gradFill"))
        gsLst = etree.SubElement(gf, qn("a:gsLst"))
        for stop in fill.get("stops") or []:
            pos = int(round(max(0.0, min(1.0, float(stop.get("position", 0)))) * 100000))
            gs = etree.SubElement(gsLst, qn("a:gs"), pos=str(pos))
            gs.append(make_srgb_clr(stop.get("color", "#000000"), theme_colors))
        if fill.get("gradientType") == "radial":
            path = etree.SubElement(gf, qn("a:path"), path="circle")
            etree.SubElement(path, qn("a:fillToRect"), l="50000", t="50000", r="50000", b="50000")
        else:
            ang = int(round((float(fill.get("angle", 0)) % 360) * 60000))
            etree.SubElement(gf, qn("a:lin"), ang=str(ang), scaled="1")
    else:
        etree.SubElement(spPr, qn("a:noFill"))


def apply_border_ooxml(
    spPr: etree._Element,
    border: Any,
    theme_colors: dict[str, str],
    arrow: list[str | None] | None = None,
) -> None:
    _clear_children(spPr, ("a:ln",))
    if not isinstance(border, dict):
        ln = etree.SubElement(spPr, qn("a:ln"))
        etree.SubElement(ln, qn("a:noFill"))
        return
    w_emu = pt_to_emu(float(border.get("width", 1.0)))
    ln = etree.SubElement(spPr, qn("a:ln"), w=str(max(1270, w_emu)))
    sf = etree.SubElement(ln, qn("a:solidFill"))
    sf.append(make_srgb_clr(border.get("color", "#000000"), theme_colors))
    dash = DASH_MAP.get(str(border.get("style", "solid")), "solid")
    etree.SubElement(ln, qn("a:prstDash"), val=dash)
    if arrow and len(arrow) == 2:
        if arrow[0] and arrow[0] in ARROW_MAP:
            etree.SubElement(ln, qn("a:headEnd"), type=ARROW_MAP[arrow[0]], w="med", len="med")
        if arrow[1] and arrow[1] in ARROW_MAP:
            etree.SubElement(ln, qn("a:tailEnd"), type=ARROW_MAP[arrow[1]], w="med", len="med")


def clear_default_effects_ooxml(shape_element: etree._Element) -> None:
    """Zero out Office/WPS implicit <p:style><a:effectRef idx='2'> drop shadow on shapes & connectors."""
    style = shape_element.find(qn("p:style"))
    if style is not None:
        eff_ref = style.find(qn("a:effectRef"))
        if eff_ref is not None:
            eff_ref.set("idx", "0")
    spPr = shape_element.find(qn("p:spPr"))
    if spPr is not None and spPr.find(qn("a:effectLst")) is None:
        etree.SubElement(spPr, qn("a:effectLst"))


def apply_shadow_ooxml(spPr: etree._Element, shadow: Any, theme_colors: dict[str, str]) -> None:
    _clear_children(spPr, ("a:effectLst",))
    eff = etree.SubElement(spPr, qn("a:effectLst"))
    if not isinstance(shadow, dict):
        # Explicit empty <a:effectLst/> prevents WPS/PowerPoint from applying default theme shadows
        return
    ox, oy = shadow.get("offset") or [0, 2]
    dist = int(round(((ox ** 2 + oy ** 2) ** 0.5) * 12700))
    import math
    deg = (math.degrees(math.atan2(oy, ox)) + 360) % 360
    blur = pt_to_emu(float(shadow.get("blur", 6)))
    sh = etree.SubElement(
        eff,
        qn("a:outerShdw"),
        blurRad=str(blur),
        dist=str(dist),
        dir=str(int(round(deg * 60000))),
        algn="tl",
        rotWithShape="0",
    )
    sh.append(make_srgb_clr(shadow.get("color", "#00000033"), theme_colors, "#00000033"))


def set_preset_geometry(spPr: etree._Element, shape_name: str, adjustments: list[float] | None = None) -> None:
    """Set any of the 177 OOXML prstGeom shapes + exact adjustment handle values."""
    _clear_children(spPr, ("a:prstGeom", "a:custGeom"))
    prst = etree.SubElement(spPr, qn("a:prstGeom"), prst=shape_name or "rect")
    avLst = etree.SubElement(prst, qn("a:avLst"))
    if adjustments:
        for i, val in enumerate(adjustments):
            name = "adj" if len(adjustments) == 1 else f"adj{i + 1}"
            etree.SubElement(avLst, qn("a:gd"), name=name, fmla=f"val {int(round(float(val)))}")


def set_custom_svg_geometry(spPr: etree._Element, view_box: list[float], svg_path: str) -> None:
    """Translate basic SVG path commands (M/L/H/V/C/Q/Z) into native OOXML <a:custGeom>."""
    _clear_children(spPr, ("a:prstGeom", "a:custGeom"))
    vw = int(round(max(1, float(view_box[0]))))
    vh = int(round(max(1, float(view_box[1]))))
    cust = etree.SubElement(spPr, qn("a:custGeom"))
    etree.SubElement(cust, qn("a:avLst"))
    etree.SubElement(cust, qn("a:gdLst"))
    etree.SubElement(cust, qn("a:ahLst"))
    etree.SubElement(cust, qn("a:cxnLst"))
    etree.SubElement(cust, qn("a:rect"), l="l", t="t", r="r", b="b")
    pathLst = etree.SubElement(cust, qn("a:pathLst"))
    path_el = etree.SubElement(pathLst, qn("a:path"), w=str(vw), h=str(vh))

    tokens = re.findall(r"[MmLlHhVvCcQqZz]|-?\d*\.?\d+", svg_path or "")
    idx = 0
    cx, cy = 0.0, 0.0
    cmd = ""
    while idx < len(tokens):
        tk = tokens[idx]
        if re.match(r"^[MmLlHhVvCcQqZz]$", tk):
            cmd = tk
            idx += 1
            if cmd in ("Z", "z"):
                etree.SubElement(path_el, qn("a:close"))
                continue
        if cmd in ("M", "m") and idx + 1 < len(tokens):
            x, y = float(tokens[idx]), float(tokens[idx + 1])
            idx += 2
            cx, cy = (cx + x, cy + y) if cmd == "m" else (x, y)
            mt = etree.SubElement(path_el, qn("a:moveTo"))
            etree.SubElement(mt, qn("a:pt"), x=str(int(round(cx))), y=str(int(round(cy))))
            cmd = "l" if cmd == "m" else "L"
        elif cmd in ("L", "l") and idx + 1 < len(tokens):
            x, y = float(tokens[idx]), float(tokens[idx + 1])
            idx += 2
            cx, cy = (cx + x, cy + y) if cmd == "l" else (x, y)
            lt = etree.SubElement(path_el, qn("a:lnTo"))
            etree.SubElement(lt, qn("a:pt"), x=str(int(round(cx))), y=str(int(round(cy))))
        elif cmd in ("H", "h") and idx < len(tokens):
            x = float(tokens[idx])
            idx += 1
            cx = cx + x if cmd == "h" else x
            lt = etree.SubElement(path_el, qn("a:lnTo"))
            etree.SubElement(lt, qn("a:pt"), x=str(int(round(cx))), y=str(int(round(cy))))
        elif cmd in ("V", "v") and idx < len(tokens):
            y = float(tokens[idx])
            idx += 1
            cy = cy + y if cmd == "v" else y
            lt = etree.SubElement(path_el, qn("a:lnTo"))
            etree.SubElement(lt, qn("a:pt"), x=str(int(round(cx))), y=str(int(round(cy))))
        elif cmd in ("C", "c") and idx + 5 < len(tokens):
            vals = [float(tokens[idx + k]) for k in range(6)]
            idx += 6
            if cmd == "c":
                pts = [(cx + vals[0], cy + vals[1]), (cx + vals[2], cy + vals[3]), (cx + vals[4], cy + vals[5])]
            else:
                pts = [(vals[0], vals[1]), (vals[2], vals[3]), (vals[4], vals[5])]
            cx, cy = pts[2]
            cb = etree.SubElement(path_el, qn("a:cubicBezTo"))
            for px, py in pts:
                etree.SubElement(cb, qn("a:pt"), x=str(int(round(px))), y=str(int(round(py))))
        elif cmd in ("Q", "q") and idx + 3 < len(tokens):
            vals = [float(tokens[idx + k]) for k in range(4)]
            idx += 4
            if cmd == "q":
                pts = [(cx + vals[0], cy + vals[1]), (cx + vals[2], cy + vals[3])]
            else:
                pts = [(vals[0], vals[1]), (vals[2], vals[3])]
            cx, cy = pts[1]
            qb = etree.SubElement(path_el, qn("a:quadBezTo"))
            for px, py in pts:
                etree.SubElement(qb, qn("a:pt"), x=str(int(round(px))), y=str(int(round(py))))
        else:
            idx += 1


def apply_cell_borders_ooxml(tc_el: etree._Element, border_spec: Any, theme_colors: dict[str, str]) -> None:
    """Apply per-side OOXML cell borders (lnL, lnR, lnT, lnB) for minimalist three-line tables."""
    tcPr = tc_el.find(qn("a:tcPr"))
    if tcPr is None:
        tcPr = etree.SubElement(tc_el, qn("a:tcPr"))

    # Normalize spec to [top, right, bottom, left]
    if border_spec is None:
        sides = [None, None, None, None]
    elif isinstance(border_spec, dict):
        sides = [border_spec, border_spec, border_spec, border_spec]
    elif isinstance(border_spec, list) and len(border_spec) == 2:
        sides = [border_spec[0], border_spec[1], border_spec[0], border_spec[1]]
    elif isinstance(border_spec, list) and len(border_spec) == 4:
        sides = list(border_spec)
    else:
        return

    tag_map = [("a:lnL", sides[3]), ("a:lnR", sides[1]), ("a:lnT", sides[0]), ("a:lnB", sides[2])]
    for tag, bcfg in tag_map:
        for old in tcPr.findall(qn(tag)):
            tcPr.remove(old)
        if not isinstance(bcfg, dict):
            ln = etree.SubElement(tcPr, qn(tag), w="0")
            etree.SubElement(ln, qn("a:noFill"))
        else:
            w_emu = pt_to_emu(float(bcfg.get("width", 0.75)))
            ln = etree.SubElement(tcPr, qn(tag), w=str(max(1270, w_emu)), cap="flat", cmpd="sng", algn="ctr")
            sf = etree.SubElement(ln, qn("a:solidFill"))
            sf.append(make_srgb_clr(bcfg.get("color", "#D6D0C0"), theme_colors))
            dash = DASH_MAP.get(str(bcfg.get("style", "solid")), "solid")
            etree.SubElement(ln, qn("a:prstDash"), val=dash)
