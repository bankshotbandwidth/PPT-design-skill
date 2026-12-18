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


def apply_fill_ooxml(spPr: etree._Element, fill: Any, theme_colors: dict[str, str], *,
                     image_rid: str | None = None, opacity: float = 1.0) -> None:
    _clear_children(spPr, ("a:noFill", "a:solidFill", "a:gradFill", "a:blipFill", "a:pattFill"))
    if not isinstance(fill, dict):
        etree.SubElement(spPr, qn("a:noFill"))
        return
    ftype = fill.get("type", "solid")
    if ftype == "image":
        if not image_rid:
            raise ValueError("Image fill requires an embedded picture")
        picture = etree.SubElement(spPr, qn("a:blipFill"), rotWithShape="1")
        blip = etree.SubElement(picture, qn("a:blip"), {qn("r:embed"): image_rid})
        if opacity < 1:
            etree.SubElement(blip, qn("a:alphaModFix"), amt=str(round(max(0, opacity) * 100000)))
        etree.SubElement(etree.SubElement(picture, qn("a:stretch")), qn("a:fillRect"))
    elif ftype == "solid":
        sf = etree.SubElement(spPr, qn("a:solidFill"))
        sf.append(make_srgb_clr(fill.get("color", "#FFFFFF"), theme_colors, "#FFFFFF", alpha_override=opacity if fill.get("alpha") is None else float(fill["alpha"]) * opacity))
    elif ftype == "gradient":
        gf = etree.SubElement(spPr, qn("a:gradFill"))
        gsLst = etree.SubElement(gf, qn("a:gsLst"))
        for stop in fill.get("stops") or []:
            pos = int(round(max(0.0, min(1.0, float(stop.get("position", 0)))) * 100000))
            gs = etree.SubElement(gsLst, qn("a:gs"), pos=str(pos))
            gs.append(make_srgb_clr(stop.get("color", "#000000"), theme_colors, alpha_override=opacity if stop.get("alpha") is None else float(stop["alpha"]) * opacity))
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
    opacity: float = 1.0,
) -> None:
    _clear_children(spPr, ("a:ln",))
    if not isinstance(border, dict):
        ln = etree.SubElement(spPr, qn("a:ln"))
        etree.SubElement(ln, qn("a:noFill"))
        return
    w_emu = pt_to_emu(float(border.get("width", 1.0)))
    ln_attrs: dict[str, str] = {"w": str(max(1270, w_emu))}
    cap_val = str(border.get("cap") or "").strip().lower()
    if cap_val in ("rnd", "round"):
        ln_attrs["cap"] = "rnd"
    elif cap_val in ("flat", "sq"):
        ln_attrs["cap"] = cap_val
    ln = etree.SubElement(spPr, qn("a:ln"), **ln_attrs)
    sf = etree.SubElement(ln, qn("a:solidFill"))
    sf.append(make_srgb_clr(border.get("color", "#000000"), theme_colors, alpha_override=opacity))
    dash = DASH_MAP.get(str(border.get("style", "solid")), "solid")
    etree.SubElement(ln, qn("a:prstDash"), val=dash)
    join_val = str(border.get("join") or "").strip().lower()
    if join_val in ("round", "rnd"):
        etree.SubElement(ln, qn("a:round"))
    elif join_val == "bevel":
        etree.SubElement(ln, qn("a:bevel"))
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


def _svg_arc_to_cubics(
    x1: float,
    y1: float,
    rx: float,
    ry: float,
    phi_deg: float,
    large_arc: int,
    sweep: int,
    x2: float,
    y2: float,
) -> list[tuple[float, float, float, float, float, float]]:
    """Convert an SVG elliptical arc (W3C F.6.5) into exact cubic Bezier segments."""
    import math

    if abs(x1 - x2) < 1e-7 and abs(y1 - y2) < 1e-7:
        return []
    rx = abs(rx)
    ry = abs(ry)
    if rx < 1e-7 or ry < 1e-7:
        return [(x1, y1, x2, y2, x2, y2)]

    phi = math.radians(phi_deg % 360.0)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    dx2, dy2 = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = cos_p * dx2 + sin_p * dy2
    y1p = -sin_p * dx2 + cos_p * dy2

    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1.0:
        s_lam = math.sqrt(lam)
        rx *= s_lam
        ry *= s_lam

    rx2, ry2 = rx * rx, ry * ry
    x1p2, y1p2 = x1p * x1p, y1p * y1p
    num = max(0.0, rx2 * ry2 - rx2 * y1p2 - ry2 * x1p2)
    den = rx2 * y1p2 + ry2 * x1p2
    rad = math.sqrt(num / den) if den > 1e-12 else 0.0
    if bool(large_arc) == bool(sweep):
        rad = -rad
    cxp = rad * (rx * y1p / ry)
    cyp = rad * (-ry * x1p / rx)

    cx = cos_p * cxp - sin_p * cyp + (x1 + x2) / 2.0
    cy = sin_p * cxp + cos_p * cyp + (y1 + y2) / 2.0

    def _vec_angle(ux: float, uy: float, vx: float, vy: float) -> float:
        dot = ux * vx + uy * vy
        mag = math.hypot(ux, uy) * math.hypot(vx, vy)
        if mag < 1e-12:
            return 0.0
        ang = math.acos(max(-1.0, min(1.0, dot / mag)))
        return -ang if (ux * vy - uy * vx) < 0 else ang

    ux, uy = (x1p - cxp) / rx, (y1p - cyp) / ry
    vx, vy = (-x1p - cxp) / rx, (-y1p - cyp) / ry
    theta1 = _vec_angle(1.0, 0.0, ux, uy)
    dtheta = _vec_angle(ux, uy, vx, vy)
    if not sweep and dtheta > 0:
        dtheta -= 2.0 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2.0 * math.pi

    n_segs = max(1, int(math.ceil(abs(dtheta) / (math.pi / 2.0))))
    dt = dtheta / n_segs
    alpha = (4.0 / 3.0) * math.tan(dt / 4.0)
    cubics: list[tuple[float, float, float, float, float, float]] = []

    def _pt_deriv(t: float) -> tuple[float, float, float, float]:
        ct, st = math.cos(t), math.sin(t)
        px = cx + rx * cos_p * ct - ry * sin_p * st
        py = cy + rx * sin_p * ct + ry * cos_p * st
        dx = -rx * cos_p * st - ry * sin_p * ct
        dy = -rx * sin_p * st + ry * cos_p * ct
        return px, py, dx, dy

    for k in range(n_segs):
        t0 = theta1 + k * dt
        t1 = t0 + dt
        p0x, p0y, d0x, d0y = _pt_deriv(t0)
        p3x, p3y, d1x, d1y = _pt_deriv(t1)
        cubics.append((
            p0x + alpha * d0x,
            p0y + alpha * d0y,
            p3x - alpha * d1x,
            p3y - alpha * d1y,
            p3x,
            p3y,
        ))
    return cubics


def set_custom_svg_geometry(spPr: etree._Element, view_box: list[float], svg_path: str) -> None:
    """Translate full SVG path commands (M/L/H/V/C/S/Q/T/A/Z) into sub-pixel native OOXML <a:custGeom>."""
    _clear_children(spPr, ("a:prstGeom", "a:custGeom"))
    SCALE = 100.0
    vw = int(round(max(1.0, float(view_box[0])) * SCALE))
    vh = int(round(max(1.0, float(view_box[1])) * SCALE))
    cust = etree.SubElement(spPr, qn("a:custGeom"))
    etree.SubElement(cust, qn("a:avLst"))
    etree.SubElement(cust, qn("a:gdLst"))
    etree.SubElement(cust, qn("a:ahLst"))
    etree.SubElement(cust, qn("a:cxnLst"))
    etree.SubElement(cust, qn("a:rect"), l="l", t="t", r="r", b="b")
    pathLst = etree.SubElement(cust, qn("a:pathLst"))
    path_el = etree.SubElement(pathLst, qn("a:path"), w=str(vw), h=str(vh))

    def _sc(val: float) -> str:
        return str(int(round(val * SCALE)))

    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", svg_path or "")
    idx = 0
    cx, cy = 0.0, 0.0
    sub_x, sub_y = 0.0, 0.0
    last_c2x, last_c2y = 0.0, 0.0
    last_qx, last_qy = 0.0, 0.0
    prev_cmd = ""
    cmd = ""
    CMD_RE = re.compile(r"^[MmLlHhVvCcSsQqTtAaZz]$")

    while idx < len(tokens):
        tk = tokens[idx]
        if CMD_RE.match(tk):
            cmd = tk
            idx += 1
            if cmd in ("Z", "z"):
                etree.SubElement(path_el, qn("a:close"))
                cx, cy = sub_x, sub_y
                prev_cmd = cmd
                continue
        if cmd in ("M", "m") and idx + 1 < len(tokens):
            x, y = float(tokens[idx]), float(tokens[idx + 1])
            idx += 2
            cx, cy = (cx + x, cy + y) if cmd == "m" else (x, y)
            sub_x, sub_y = cx, cy
            mt = etree.SubElement(path_el, qn("a:moveTo"))
            etree.SubElement(mt, qn("a:pt"), x=_sc(cx), y=_sc(cy))
            prev_cmd = cmd
            cmd = "l" if cmd == "m" else "L"
        elif cmd in ("L", "l") and idx + 1 < len(tokens):
            x, y = float(tokens[idx]), float(tokens[idx + 1])
            idx += 2
            cx, cy = (cx + x, cy + y) if cmd == "l" else (x, y)
            lt = etree.SubElement(path_el, qn("a:lnTo"))
            etree.SubElement(lt, qn("a:pt"), x=_sc(cx), y=_sc(cy))
            prev_cmd = cmd
        elif cmd in ("H", "h") and idx < len(tokens):
            x = float(tokens[idx])
            idx += 1
            cx = cx + x if cmd == "h" else x
            lt = etree.SubElement(path_el, qn("a:lnTo"))
            etree.SubElement(lt, qn("a:pt"), x=_sc(cx), y=_sc(cy))
            prev_cmd = cmd
        elif cmd in ("V", "v") and idx < len(tokens):
            y = float(tokens[idx])
            idx += 1
            cy = cy + y if cmd == "v" else y
            lt = etree.SubElement(path_el, qn("a:lnTo"))
            etree.SubElement(lt, qn("a:pt"), x=_sc(cx), y=_sc(cy))
            prev_cmd = cmd
        elif cmd in ("C", "c") and idx + 5 < len(tokens):
            vals = [float(tokens[idx + k]) for k in range(6)]
            idx += 6
            if cmd == "c":
                pts = [(cx + vals[0], cy + vals[1]), (cx + vals[2], cy + vals[3]), (cx + vals[4], cy + vals[5])]
            else:
                pts = [(vals[0], vals[1]), (vals[2], vals[3]), (vals[4], vals[5])]
            last_c2x, last_c2y = pts[1]
            cx, cy = pts[2]
            cb = etree.SubElement(path_el, qn("a:cubicBezTo"))
            for px, py in pts:
                etree.SubElement(cb, qn("a:pt"), x=_sc(px), y=_sc(py))
            prev_cmd = cmd
        elif cmd in ("S", "s") and idx + 3 < len(tokens):
            vals = [float(tokens[idx + k]) for k in range(4)]
            idx += 4
            c1x = (2.0 * cx - last_c2x) if prev_cmd in ("C", "c", "S", "s") else cx
            c1y = (2.0 * cy - last_c2y) if prev_cmd in ("C", "c", "S", "s") else cy
            if cmd == "s":
                pts = [(c1x, c1y), (cx + vals[0], cy + vals[1]), (cx + vals[2], cy + vals[3])]
            else:
                pts = [(c1x, c1y), (vals[0], vals[1]), (vals[2], vals[3])]
            last_c2x, last_c2y = pts[1]
            cx, cy = pts[2]
            cb = etree.SubElement(path_el, qn("a:cubicBezTo"))
            for px, py in pts:
                etree.SubElement(cb, qn("a:pt"), x=_sc(px), y=_sc(py))
            prev_cmd = cmd
        elif cmd in ("Q", "q") and idx + 3 < len(tokens):
            vals = [float(tokens[idx + k]) for k in range(4)]
            idx += 4
            if cmd == "q":
                pts = [(cx + vals[0], cy + vals[1]), (cx + vals[2], cy + vals[3])]
            else:
                pts = [(vals[0], vals[1]), (vals[2], vals[3])]
            last_qx, last_qy = pts[0]
            cx, cy = pts[1]
            qb = etree.SubElement(path_el, qn("a:quadBezTo"))
            for px, py in pts:
                etree.SubElement(qb, qn("a:pt"), x=_sc(px), y=_sc(py))
            prev_cmd = cmd
        elif cmd in ("T", "t") and idx + 1 < len(tokens):
            vals = [float(tokens[idx]), float(tokens[idx + 1])]
            idx += 2
            qx = (2.0 * cx - last_qx) if prev_cmd in ("Q", "q", "T", "t") else cx
            qy = (2.0 * cy - last_qy) if prev_cmd in ("Q", "q", "T", "t") else cy
            ex, ey = (cx + vals[0], cy + vals[1]) if cmd == "t" else (vals[0], vals[1])
            last_qx, last_qy = qx, qy
            cx, cy = ex, ey
            qb = etree.SubElement(path_el, qn("a:quadBezTo"))
            for px, py in ((qx, qy), (ex, ey)):
                etree.SubElement(qb, qn("a:pt"), x=_sc(px), y=_sc(py))
            prev_cmd = cmd
        elif cmd in ("A", "a") and idx + 6 < len(tokens):
            rx, ry, phi_deg = float(tokens[idx]), float(tokens[idx + 1]), float(tokens[idx + 2])
            large_f = int(float(tokens[idx + 3]))
            sweep_f = int(float(tokens[idx + 4]))
            ex_raw, ey_raw = float(tokens[idx + 5]), float(tokens[idx + 6])
            idx += 7
            ex, ey = (cx + ex_raw, cy + ey_raw) if cmd == "a" else (ex_raw, ey_raw)
            for c1x, c1y, c2x, c2y, p3x, p3y in _svg_arc_to_cubics(cx, cy, rx, ry, phi_deg, large_f, sweep_f, ex, ey):
                cb = etree.SubElement(path_el, qn("a:cubicBezTo"))
                for px, py in ((c1x, c1y), (c2x, c2y), (p3x, p3y)):
                    etree.SubElement(cb, qn("a:pt"), x=_sc(px), y=_sc(py))
            cx, cy = ex, ey
            prev_cmd = cmd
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
    for index, (tag, bcfg) in enumerate(tag_map):
        for old in tcPr.findall(qn(tag)):
            tcPr.remove(old)
        if not isinstance(bcfg, dict):
            ln = etree.Element(qn(tag), w="0")
            etree.SubElement(ln, qn("a:noFill"))
        else:
            w_emu = pt_to_emu(float(bcfg.get("width", 0.75)))
            ln = etree.Element(qn(tag), w=str(max(1270, w_emu)), cap="flat", cmpd="sng", algn="ctr")
            sf = etree.SubElement(ln, qn("a:solidFill"))
            sf.append(make_srgb_clr(bcfg.get("color", "#D6D0C0"), theme_colors))
            dash = DASH_MAP.get(str(bcfg.get("style", "solid")), "solid")
            etree.SubElement(ln, qn("a:prstDash"), val=dash)
        tcPr.insert(index, ln)
