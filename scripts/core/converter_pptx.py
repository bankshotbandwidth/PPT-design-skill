#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reverse Converter: Existing .pptx -> Editable .pptd v2 Directory (byd_ppt.py convert).
Enables employees to upload existing corporate PPTX templates or decks, extract
embedded images into media/, convert slides into clean .page YAML files, edit
surgically, and re-export native .pptx.
"""
from __future__ import annotations

import colorsys
import hashlib
import html as html_lib
import math
from collections import Counter
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

from .deck_writer import staged_deck
from .schema import atomic_write_text, contrast_ratio, dump_yaml_clean

EMU_PER_PT = 12700.0

REV_H_ALIGN = {
    PP_ALIGN.LEFT: "left",
    PP_ALIGN.CENTER: "center",
    PP_ALIGN.RIGHT: "right",
    PP_ALIGN.JUSTIFY: "justify",
    PP_ALIGN.DISTRIBUTE: "distributed",
}
REV_V_ALIGN = {
    MSO_ANCHOR.TOP: "top",
    MSO_ANCHOR.MIDDLE: "middle",
    MSO_ANCHOR.BOTTOM: "bottom",
}
REV_ARROW_MAP = {
    "triangle": "arrow",
    "arrow": "arrow",
    "stealth": "stealth",
    "diamond": "diamond",
    "oval": "oval",
}
SYMMETRIC_SHAPES = {
    "rect", "roundRect", "ellipse", "diamond", "flowChartDecision",
    "plus", "hexagon", "octagon", "donut", "flowChartTerminator",
}


def _emu_to_pt(v: int | float | None) -> float:
    return round((v or 0) / EMU_PER_PT, 1)


def _slide_scheme(slide) -> dict[str, str]:
    master = slide.slide_layout.slide_master
    try:
        theme = parse_xml(master.part.part_related_by(RT.THEME).blob)
    except (KeyError, ValueError):
        return {}
    colors = {}
    for slot in theme.iter(qn("a:clrScheme")):
        for item in slot:
            if len(item):
                colors[item.tag.split("}")[-1]] = item[0].get("lastClr") or item[0].get("val")
    base = colors.copy()
    for source in (master, slide.slide_layout, slide):
        for mapping in source._element.xpath(".//p:clrMap | .//a:overrideClrMapping"):
            colors.update({k: base.get(v) for k, v in mapping.attrib.items()})
    return colors


def _solid(node, scheme: dict[str, str]) -> dict[str, Any] | None:
    """Read direct RGB and theme references without requesting .rgb on a scheme color."""
    if node is None:
        return None
    ref_tags = {qn("p:bgRef"), qn("a:fillRef"), qn("a:lnRef"), qn("a:fontRef")}
    if node.tag in ref_tags or node.tag == qn("a:gs"):
        if node.tag in (qn("a:fillRef"), qn("a:lnRef")) and int(node.get("idx", "0") or 0) <= 0:
            return None
        fill = node
    else:
        fill = node.find(qn("a:solidFill"))
    if fill is None or not len(fill):
        return None
    color = fill[0]
    if color.tag == qn("a:scrgbClr"):
        try:
            rgb = tuple(max(0.0, min(1.0, int(color.get(ch, "0")) / 100000.0)) for ch in ("r", "g", "b"))
        except ValueError:
            return None
    else:
        raw = color.get("val")
        if color.tag == qn("a:schemeClr"):
            raw = scheme.get(raw)
        elif color.tag != qn("a:srgbClr"):
            raw = color.get("lastClr")
        if not raw or len(raw) != 6:
            return None
        try:
            rgb = tuple(x / 255.0 for x in bytes.fromhex(raw))
        except ValueError:
            return None
    result: dict[str, Any] = {"type": "solid"}
    for op in color:
        kind = op.tag.split("}")[-1]
        raw_v = op.get("val")
        if raw_v is None:
            continue
        val = int(raw_v) / 100000.0
        if kind == "alpha":
            result["alpha"] = round(max(0.0, min(1.0, val)), 5)
        elif kind in ("lumMod", "lumOff", "satMod", "satOff"):
            h, light, sat = colorsys.rgb_to_hls(*rgb)
            if kind == "lumMod":
                light *= val
            elif kind == "lumOff":
                light += val
            elif kind == "satMod":
                sat *= val
            else:
                sat += val
            rgb = colorsys.hls_to_rgb(h, min(1.0, max(0.0, light)), min(1.0, max(0.0, sat)))
        elif kind == "shade":
            rgb = tuple(min(1.0, max(0.0, c * val)) for c in rgb)
        elif kind == "tint":
            rgb = tuple(min(1.0, max(0.0, 1.0 - (1.0 - c) * val)) for c in rgb)
    result["color"] = "#" + "".join(f"{round(v * 255):02X}" for v in rgb)
    return result


def _gradient(node, scheme):
    grad = node.find(qn("a:gradFill")) if node is not None else None
    if grad is None:
        return None
    stops = []
    for stop in grad.iter(qn("a:gs")):
        fill = _solid(stop, scheme)
        if not fill:
            return None
        fill.pop("type")
        stops.append({"position": float(stop.get("pos", 0)) / 100000, **fill})
    if len(stops) < 2:
        return None
    line = grad.find(qn("a:lin"))
    return {"type": "gradient", "gradientType": "linear" if line is not None else "radial",
            "angle": float(line.get("ang", 0)) / 60000 if line is not None else 0, "stops": stops}


def _extract_line_border(ln_node, style_node, scheme: dict[str, str]) -> dict[str, Any] | None:
    if ln_node is not None and ln_node.find(qn("a:noFill")) is not None:
        return None
    stroke = _solid(ln_node, scheme)
    if stroke is None and style_node is not None:
        if ln_node is None or ln_node.find(qn("a:gradFill")) is None:
            stroke = _solid(style_node.find(qn("a:lnRef")), scheme)
    if not stroke:
        return None
    w_pt = _emu_to_pt(int(ln_node.get("w", "12700"))) if ln_node is not None else 1.0
    dash_el = ln_node.find(qn("a:prstDash")) if ln_node is not None else None
    dval = (dash_el.get("val") or "solid").lower() if dash_el is not None else "solid"
    lstyle = "dot" if "dot" in dval else ("dash" if "dash" in dval else "solid")
    return {"style": lstyle, "color": stroke["color"], "width": max(0.5, w_pt)}


def _extract_arrows(ln_node) -> list[str | None] | None:
    if ln_node is None:
        return None
    head_el = ln_node.find(qn("a:headEnd"))
    tail_el = ln_node.find(qn("a:tailEnd"))
    h_t = REV_ARROW_MAP.get((head_el.get("type") or "").lower()) if head_el is not None else None
    t_t = REV_ARROW_MAP.get((tail_el.get("type") or "").lower()) if tail_el is not None else None
    return [h_t, t_t] if (h_t or t_t) else None


def _geometry(sp, bounds: list[float]) -> dict[str, Any]:
    """Translate preset shapes or literal DrawingML custom paths into editable PPTD geometry."""
    if sp is None:
        return {"shapeName": "rect"}
    geom = sp.find(qn("a:prstGeom"))
    if geom is not None:
        out: dict[str, Any] = {"shapeName": geom.get("prst", "rect")}
        guides = list(geom.iter(qn("a:gd")))
        if guides:
            out["adjustments"] = [int(g.get("fmla", "").removeprefix("val ")) for g in guides]
        return out
    cust = sp.find(qn("a:custGeom"))
    if cust is None:
        return {"shapeName": "rect"}
    paths = list(cust.iter(qn("a:path")))
    if not paths:
        raise ValueError("empty custGeom")
    commands = {"moveTo": "M", "lnTo": "L", "quadBezTo": "Q", "cubicBezTo": "C", "close": "Z"}
    parts: list[str] = []
    base_view: list[int] | None = None
    for path in paths:
        pw = int(path.get("w") or round(bounds[2] * EMU_PER_PT))
        ph = int(path.get("h") or round(bounds[3] * EMU_PER_PT))
        if min(pw, ph) <= 0 or path.get("fill", "norm") == "none":
            raise ValueError("unsupported path coordinates or fill")
        if base_view is None:
            base_view = [pw, ph]
        sx = base_view[0] / pw
        sy = base_view[1] / ph
        for cmd in path:
            cname = cmd.tag.split("}")[-1]
            if cname not in commands:
                raise ValueError(f"unsupported path command {cname}")
            parts.append(commands[cname])
            for pt in cmd:
                px = round(int(pt.get("x")) * sx)
                py = round(int(pt.get("y")) * sy)
                parts.append(f"{px},{py}")
    if not parts or base_view is None:
        raise ValueError("empty path")
    return {"shapeName": "custom", "viewBox": base_view, "path": " ".join(parts)}


def _extract_text_content(
    tf,
    scheme: dict[str, str],
    default_color: str = "#18211E",
    default_v_align: str = "top",
) -> dict[str, Any]:
    opacity = 1.0
    first_fs = 14.0
    first_col = default_color
    first_bold = False
    first_italic = False
    first_font = "微软雅黑"
    first_align = "left"
    found_run = False
    styled_paras: list[list[dict[str, Any]]] = []

    for pi, p in enumerate(tf.paragraphs):
        if pi == 0 and p.alignment in REV_H_ALIGN:
            first_align = REV_H_ALIGN[p.alignment]
        pPr = p._p.find(qn("a:pPr"))
        def_rPr = pPr.find(qn("a:defRPr")) if pPr is not None else None
        def_col_d = _solid(def_rPr, scheme) if def_rPr is not None else None
        def_fs = round(int(def_rPr.get("sz")) / 100.0, 1) if (def_rPr is not None and def_rPr.get("sz")) else None
        def_bold = (def_rPr.get("b") in ("1", "true")) if (def_rPr is not None and def_rPr.get("b") is not None) else None

        p_runs: list[dict[str, Any]] = []
        raw_runs = list(p.runs)
        if not raw_runs and p.text:
            raw_runs = []
            p_runs.append({
                "text": p.text,
                "fs": def_fs,
                "col": def_col_d["color"] if def_col_d else None,
                "alpha": def_col_d.get("alpha", 1.0) if def_col_d else 1.0,
                "bold": bool(def_bold),
                "italic": False,
                "underline": False,
            })
        run_iter = iter(raw_runs)
        for child in p._p if raw_runs else ():
            if child.tag == qn("a:br"):
                p_runs.append({"text": "\n", "fs": None, "col": None, "alpha": 1.,
                               "bold": False, "italic": False, "underline": False})
                continue
            if child.tag != qn("a:r"):
                continue
            r = next(run_iter)
            txt = r.text or ""
            r_fs = round(r.font.size.pt, 1) if r.font.size else def_fs
            r_col_d = _solid(r._r.find(qn("a:rPr")), scheme) or def_col_d
            r_col = r_col_d["color"] if r_col_d else None
            r_alpha = r_col_d.get("alpha", 1.0) if r_col_d else 1.0
            r_bold = bool(r.font.bold) if r.font.bold is not None else bool(def_bold)
            r_italic = bool(r.font.italic)
            r_under = bool(r.font.underline)
            if not found_run and txt.strip():
                found_run = True
                if r_fs:
                    first_fs = r_fs
                if r_col:
                    first_col = r_col
                    opacity = r_alpha
                first_bold = r_bold
                first_italic = r_italic
                ea = r._r.find(qn("a:rPr") + "/" + qn("a:ea"))
                if ea is not None and ea.get("typeface"):
                    first_font = {"latin": r.font.name or "Arial", "ea": ea.get("typeface")}
                elif r.font.name:
                    first_font = r.font.name
            p_runs.append({
                "text": txt,
                "fs": r_fs,
                "col": r_col,
                "alpha": r_alpha,
                "bold": r_bold,
                "italic": r_italic,
                "underline": r_under,
            })
        if not found_run and p_runs and p_runs[0]["text"].strip():
            found_run = True
            if p_runs[0]["fs"]:
                first_fs = p_runs[0]["fs"]
            if p_runs[0]["col"]:
                first_col = p_runs[0]["col"]
                opacity = p_runs[0]["alpha"]
            first_bold = p_runs[0]["bold"]
        styled_paras.append(p_runs)

    has_mixed_runs = False
    for p_runs in styled_paras:
        for ri_d in p_runs:
            if not ri_d["text"].strip():
                continue
            r_fs_eff = ri_d["fs"] or first_fs
            r_col_eff = ri_d["col"] or first_col
            if (
                abs(r_fs_eff - first_fs) >= 0.5
                or r_col_eff.upper() != first_col.upper()
                or ri_d["bold"] != first_bold
                or ri_d["italic"] != first_italic
                or ri_d["underline"]
            ):
                has_mixed_runs = True
                break
        if has_mixed_runs:
            break

    if not has_mixed_runs:
        text_out = "\n".join("".join(r["text"] for r in pr) for pr in styled_paras)
    else:
        html_paras: list[str] = []
        for p_runs in styled_paras:
            segs: list[str] = []
            for ri_d in p_runs:
                raw_t = ri_d["text"]
                if not raw_t:
                    continue
                frag = html_lib.escape(raw_t).replace("\n", "<br/>")
                if not raw_t.strip():
                    segs.append(frag)
                    continue
                r_fs_eff = ri_d["fs"] or first_fs
                r_col_eff = ri_d["col"] or first_col
                css_parts: list[str] = []
                if r_col_eff.upper() != first_col.upper():
                    css_parts.append(f"color:{r_col_eff}")
                if abs(r_fs_eff - first_fs) >= 0.5:
                    css_parts.append(f"font-size:{r_fs_eff:g}px")
                if css_parts:
                    frag = f'<span style="{";".join(css_parts)}">{frag}</span>'
                if ri_d["bold"] and not first_bold:
                    frag = f"<strong>{frag}</strong>"
                if ri_d["italic"] and not first_italic:
                    frag = f"<em>{frag}</em>"
                if ri_d["underline"]:
                    frag = f"<u>{frag}</u>"
                segs.append(frag)
            html_paras.append(f"<p>{''.join(segs)}</p>")
        text_out = "".join(html_paras)

    spacing = tf.paragraphs[0].line_spacing if tf.paragraphs else None
    leading: dict[str, Any] = {}
    if isinstance(spacing, float) and spacing > 0:
        leading["lineHeight"] = spacing
    elif spacing and spacing > 0:
        leading["lineHeightPx"] = spacing.pt
    v_al = REV_V_ALIGN.get(tf.vertical_anchor, default_v_align)
    out_content: dict[str, Any] = {
        **leading,
        "wrap": tf.word_wrap is not False,
        "opacity": opacity,
        "fontSize": first_fs,
        "color": first_col,
        "bold": first_bold,
        "fontFamily": first_font,
        "align": [first_align, v_al],
        "text": text_out,
    }
    if first_italic:
        out_content["italic"] = True
    return out_content


def _iter_flattened_shapes(
    shapes,
    parent_tf: tuple[float, float, float, float, float, float, float, float, float, bool, bool] | None = None,
):
    """
    Recursively flatten nested group shapes (<p:grpSp>) into slide-space coordinates.
    Yields (shp, [bx_pt, by_pt, bw_pt, bh_pt], rot_deg, flip_h, flip_v).
    """
    for shp in shapes:
        if shp._element.xpath("./*/p:cNvPr[@hidden='1' or @hidden='true']"):
            continue
        is_grp = shp.shape_type == MSO_SHAPE_TYPE.GROUP
        xfrm_list = shp._element.xpath("./p:grpSpPr/a:xfrm" if is_grp else "./p:spPr/a:xfrm | ./p:xfrm")
        xfrm = xfrm_list[0] if xfrm_list else None

        lx = float(shp.left or 0)
        ly = float(shp.top or 0)
        lw = float(shp.width or 0)
        lh = float(shp.height or 0)
        l_rot = float(shp.rotation or 0.0)
        l_fh = bool(xfrm is not None and xfrm.get("flipH") in ("1", "true"))
        l_fv = bool(xfrm is not None and xfrm.get("flipV") in ("1", "true"))

        if parent_tf is not None:
            off_x, off_y, ext_x, ext_y, ch_x, ch_y, ch_w, ch_h, p_rot, p_fh, p_fv = parent_tf
            sx = (ext_x / ch_w) if ch_w else 1.0
            sy = (ext_y / ch_h) if ch_h else 1.0
            dx = ((lx + lw / 2.0) - (ch_x + ch_w / 2.0)) * sx
            dy = ((ly + lh / 2.0) - (ch_y + ch_h / 2.0)) * sy
            if p_fh:
                dx = -dx
                l_rot = (-l_rot) % 360.0
            if p_fv:
                dy = -dy
                l_rot = (-l_rot) % 360.0
            if p_rot:
                rad = math.radians(p_rot)
                c_r, s_r = math.cos(rad), math.sin(rad)
                dx, dy = dx * c_r - dy * s_r, dx * s_r + dy * c_r
            w_w = lw * sx
            w_h = lh * sy
            w_x = (off_x + ext_x / 2.0) + dx - w_w / 2.0
            w_y = (off_y + ext_y / 2.0) + dy - w_h / 2.0
            w_fh = p_fh ^ l_fh
            w_fv = p_fv ^ l_fv
            w_rot = (p_rot + l_rot) % 360.0
        else:
            w_x, w_y, w_w, w_h = lx, ly, lw, lh
            w_rot, w_fh, w_fv = l_rot, l_fh, l_fv

        if w_fh and w_fv:
            w_rot = (w_rot + 180.0) % 360.0
            w_fh = False
            w_fv = False

        if is_grp:
            ch_off = xfrm.find(qn("a:chOff")) if xfrm is not None else None
            ch_ext = xfrm.find(qn("a:chExt")) if xfrm is not None else None
            ch_ox = float(ch_off.get("x", 0)) if ch_off is not None else w_x
            ch_oy = float(ch_off.get("y", 0)) if ch_off is not None else w_y
            ch_ex = float(ch_ext.get("cx", 0)) if ch_ext is not None else w_w
            ch_ey = float(ch_ext.get("cy", 0)) if ch_ext is not None else w_h
            grp_tf = (w_x, w_y, w_w, w_h, ch_ox, ch_oy, ch_ex, ch_ey, w_rot, w_fh, w_fv)
            yield from _iter_flattened_shapes(shp.shapes, grp_tf)
        else:
            bounds = [_emu_to_pt(w_x), _emu_to_pt(w_y), max(1.0, _emu_to_pt(w_w)), max(1.0, _emu_to_pt(w_h))]
            yield shp, bounds, round(w_rot, 2), w_fh, w_fv


def visible_shapes(slide, *, content_only: bool = False):
    """Enumerate drawing layers in paint order without sample placeholders."""
    layout = slide.slide_layout
    layers = []
    if not content_only and slide._element.get("showMasterSp", "1") not in ("0", "false"):
        if layout._element.get("showMasterSp", "1") not in ("0", "false"):
            layers.append(("master", layout.slide_master))
        layers.append(("layout", layout))
    layers.append(("slide", slide))
    for layer, source in layers:
        shapes = (s for s in source.shapes if layer == "slide" or not s.is_placeholder)
        for record in _iter_flattened_shapes(shapes):
            yield layer, record


def slide_background(slide):
    for layer, source in (("slide", slide), ("layout", slide.slide_layout),
                          ("master", slide.slide_layout.slide_master)):
        bg = source._element.xpath("./p:cSld/p:bg")
        if bg:
            return layer, source, bg[0]
    return None, None, None


def picture_bytes(owner, node):
    """Resolve a picture or background on its own part, never download external links."""
    blip = node.find(".//" + qn("a:blip"))
    rid = blip.get(qn("r:embed")) if blip is not None else None
    if not rid:
        linked = blip is not None and blip.get(qn("r:link"))
        raise ValueError("linked image" if linked else "no embedded image")
    return owner.part.related_part(rid).blob


def _build_media_contact_sheet(media_dir: Path, media_index: list[dict[str, Any]], out_file: Path) -> Path | None:
    """Create a labeled contact sheet of extracted media so agents can identify images without guessing (E2)."""
    valid = [m for m in media_index if (media_dir / m["file"]).is_file()]
    if len(valid) < 2:
        return None
    from PIL import ImageDraw
    cols = min(4, len(valid))
    rows = (len(valid) + cols - 1) // cols
    tw, th, pad, hdr = 260, 160, 14, 24
    W = cols * tw + (cols + 1) * pad
    H = rows * (th + hdr) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (244, 246, 250))
    draw = ImageDraw.Draw(canvas)
    for idx, item in enumerate(valid[:32]):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + hdr + pad)
        draw.rectangle([x, y, x + tw, y + hdr], fill=(30, 41, 59))
        pg_txt = ",".join(str(p) for p in item.get("pages", [])[:3])
        label = f"P{pg_txt} | {item['file']} ({item['width']}x{item['height']})"
        draw.text((x + 6, y + 6), label[:36], fill=(255, 255, 255))
        try:
            with Image.open(media_dir / item["file"]) as im:
                im_rgb = im.convert("RGB")
                im_rgb.thumbnail((tw, th), Image.Resampling.LANCZOS)
                ox = x + (tw - im_rgb.width) // 2
                oy = y + hdr + (th - im_rgb.height) // 2
                draw.rectangle([x, y + hdr, x + tw, y + hdr + th], fill=(255, 255, 255))
                canvas.paste(im_rgb, (ox, oy))
        except Exception:
            pass
        draw.rectangle([x, y, x + tw, y + hdr + th], outline=(185, 194, 208), width=1)
    canvas.save(out_file, quality=88)
    return out_file


def _value_axis_formats(chart):
    """Map the value axes by XML identity, independent of the order of the plots."""
    axes = {}
    for axis in chart._element.iter(qn("c:valAx")):
        ident, pos = axis.find(qn("c:axId")), axis.find(qn("c:axPos"))
        if ident is None or pos is None:
            continue
        fmt = axis.find(qn("c:numFmt"))
        code = fmt.get("formatCode", "") if fmt is not None else ""
        unit = "percent" if '"%"' in code or r"\%" in code else "ratio" if "%" in code else "number"
        axes[ident.get("val")] = (int(pos.get("val") == "r"), unit)
    return axes


def _chart_groups(chart):
    axes = _value_axis_formats(chart)
    for plot in chart.plots:
        kind = plot._element.tag.split("}")[-1]
        axis = next((axes[k.get("val")] for k in plot._element.findall(qn("c:axId"))
                     if k.get("val") in axes), (0, "number"))
        yield plot, kind, axis


def _xy_data(plot, kind):
    bubble = kind == "bubbleChart"
    names, vectors, series = [], [], []
    for i, item in enumerate(plot.series, 1):
        enc = {}
        for channel, field in (("x", "xVal"), ("y", "yVal"), ("size", "bubbleSize")):
            if channel == "size" and not bubble:
                continue
            source = item._element.find(qn("c:" + field))
            if source is None:
                raise ValueError("Missing XY channel")
            values = {int(pt.get("idx")): float(pt.findtext(qn("c:v"))) for pt in source.iter(qn("c:pt"))}
            if not values or set(values) != set(range(len(values))):
                raise ValueError("Missing or sparse XY values")
            vectors.append([values[k] for k in range(len(values))])
            enc[channel] = f"{channel}_{i}"
            names.append(enc[channel])
        series.append({"name": str(item.name or f"Series{i}"), "type": "bubble" if bubble else "scatter", "encode": enc})
    if len({len(v) for v in vectors}) != 1:
        raise ValueError("Unequal XY channel lengths")
    return {"cols": names, "rows": [list(r) for r in zip(*vectors)]}, series


def convert_pptx_to_pptd(
    pptx_path: Path,
    out_dir: Path | None = None,
    *,
    report: dict | None = None,
    content_only: bool = False,
    force: bool = False,
) -> Path:
    """Convert an existing .pptx file into a self-contained .pptd v2 directory."""
    if not pptx_path.exists():
        raise FileNotFoundError(f"PPTX not found: {pptx_path}")
    target_dir = out_dir or (pptx_path.parent / pptx_path.stem)
    summary = report if report is not None else {}
    with staged_deck(target_dir, summary, force=force) as stage:
        entry = _convert_to_stage(pptx_path, stage, summary, content_only)
    if summary.get("media_contact_sheet"):
        summary["media_contact_sheet"] = str(target_dir / "media_contact_sheet.png")
    return target_dir / entry.name


def _convert_to_stage(pptx_path: Path, target_dir: Path, report: dict, content_only: bool) -> Path:
    pages_dir = target_dir / "pages"
    media_dir = target_dir / "media"
    pages_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    prs = Presentation(str(pptx_path))
    if not len(prs.slides):
        raise ValueError("Cannot convert a PPTX with no slides")
    w_pt = _emu_to_pt(prs.slide_width)
    h_pt = _emu_to_pt(prs.slide_height)

    page_refs: list[str] = []
    backgrounds, fills, texts = Counter(), Counter(), Counter()
    charts, losses = [], []
    image_issues, empty_images, off_canvas_skipped = [], 0, 0
    inherited = Counter()
    media_names: dict[str, str] = {}
    media_meta: dict[str, dict[str, Any]] = {}
    palette = []

    def local_picture(owner, node, layer, shape_id, bounds):
        try:
            blob = picture_bytes(owner, node)
            digest = hashlib.sha256(blob).hexdigest()
            if digest in media_names:
                fname_existing = media_names[digest]
                if fname_existing in media_meta and s_idx not in media_meta[fname_existing]["pages"]:
                    media_meta[fname_existing]["pages"].append(s_idx)
                return fname_existing
            with Image.open(BytesIO(blob)) as image:
                image.load()
                iw, ih = image.size
                ext = "jpg" if image.format == "JPEG" else image.format.lower()
        except Exception as exc:
            reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            image_issues.append({"page": s_idx, "layer": layer, "shape": shape_id,
                                 "bounds": bounds, "reason": reason[:140]})
            losses.append([s_idx, el_counter, "image", reason[:140]])
            return None
        fname = f"{digest[:12]}.{ext}"
        (media_dir / fname).write_bytes(blob)
        media_names[digest] = fname
        media_meta[fname] = {
            "file": fname,
            "pages": [s_idx],
            "width": iw,
            "height": ih,
            "aspect_ratio": round(iw / max(1, ih), 2),
        }
        return fname

    for s_idx, slide in enumerate(prs.slides, start=1):
        scheme = _slide_scheme(slide)
        el_counter = 0
        bg_fill = None
        layer, owner, bg = slide_background(slide)
        if bg is not None:
            blip_fill = bg.find(qn("p:bgPr") + "/" + qn("a:blipFill"))
            if blip_fill is not None:
                fname = local_picture(owner, blip_fill, layer, "background", [0, 0, w_pt, h_pt])
                if fname:
                    bg_fill = {"type": "image", "src": f"media/{fname}", "fit": {"mode": "fill"}}
                    if blip_fill.find(qn("a:tile")) is not None or blip_fill.find(qn("a:srcRect")) is not None:
                        losses.append([s_idx, 0, "background crop or tile"])
            else:
                bg_fill = (_gradient(bg.find(qn("p:bgPr")), scheme)
                           or _solid(bg.find(qn("p:bgPr")), scheme)
                           or _solid(bg.find(qn("p:bgRef")), scheme))
                if not bg_fill:
                    losses.append([s_idx, "background"])
        bg_fill = bg_fill or {"type": "solid", "color": "#FFFFFF"}
        if bg_fill.get("color"):
            backgrounds[bg_fill["color"]] += 1
        elements: list[dict[str, Any]] = []

        for layer, (shp, bounds, rot_deg, flip_h, flip_v) in visible_shapes(slide, content_only=content_only):
            if layer != "slide":
                inherited[layer] += 1
            bx, by, bw, bh = bounds
            # Drop completely off-canvas ghost shapes outside slide area (E1)
            if bx >= w_pt - 0.5 or by >= h_pt - 0.5 or (bx + bw) <= 0.5 or (by + bh) <= 0.5:
                off_canvas_skipped += 1
                continue
            el_counter += 1
            start = len(elements)
            sp = shp._element.find(qn("p:spPr"))
            style_el = shp._element.find(qn("p:style"))
            prst_el = sp.find(qn("a:prstGeom")) if sp is not None else None
            prst_name = (prst_el.get("prst") or "") if prst_el is not None else ""

            if shp._element.tag == qn("p:pic"):
                # Flattening clamps geometry for lines. Use the original picture size here.
                if not shp.width or not shp.height:
                    empty_images += 1
                    continue
                fname = local_picture(shp, shp._element, layer, shp.shape_id, bounds)
                if not fname:
                    continue
                img_el: dict[str, Any] = {
                    "elementId": f"img_{el_counter}",
                    "elementType": "image",
                    "bounds": bounds,
                    "src": f"media/{fname}",
                    "fit": {"mode": "fill"},
                }
                blip_fill = shp._element.find(qn("p:blipFill"))
                src_rect = blip_fill.find(qn("a:srcRect")) if blip_fill is not None else None
                if src_rect is not None:
                    crop_vals = {
                        side: round(max(0.0, int(src_rect.get(attr, "0")) / 100000.0), 4)
                        for side, attr in (("left", "l"), ("top", "t"), ("right", "r"), ("bottom", "b"))
                    }
                    if any(v > 0.0005 for v in crop_vals.values()) and (
                        crop_vals["left"] + crop_vals["right"] < 0.98
                        and crop_vals["top"] + crop_vals["bottom"] < 0.98
                    ):
                        img_el["crop"] = crop_vals
                        img_el["fit"] = {"mode": "fill"}
                alpha_mod = blip_fill.find(".//" + qn("a:alphaModFix")) if blip_fill is not None else None
                if alpha_mod is not None and alpha_mod.get("amt") is not None:
                    amt = round(max(0.0, min(1.0, int(alpha_mod.get("amt")) / 100000.0)), 5)
                    if amt < 0.999:
                        img_el["opacity"] = amt
                if prst_name in ("ellipse", "roundRect"):
                    cs_d: dict[str, Any] = {"shapeName": prst_name}
                    guides = list(prst_el.iter(qn("a:gd"))) if prst_el is not None else []
                    if guides:
                        try:
                            cs_d["adjustments"] = [int(g.get("fmla", "").removeprefix("val ")) for g in guides]
                        except ValueError:
                            pass
                    img_el["cropShape"] = cs_d
                pic_ln = sp.find(qn("a:ln")) if sp is not None else None
                pic_border = _extract_line_border(pic_ln, style_el, scheme)
                if pic_border:
                    img_el["border"] = pic_border
                if flip_h or flip_v:
                    losses.append([s_idx, el_counter, "flip"])
                elements.append(img_el)

            elif shp.has_table:
                tbl = shp.table
                nrows, ncols = len(tbl.rows), len(tbl.columns)
                tot_w = sum(c.width for c in tbl.columns) or 1
                tot_h = sum(r.height for r in tbl.rows) or 1
                cw = [round(c.width / tot_w, 4) for c in tbl.columns]
                rh = [round(r.height / tot_h, 4) for r in tbl.rows]
                rows_out = []
                for ri in range(nrows):
                    r_out = []
                    for ci in range(ncols):
                        cell = tbl.cell(ri, ci)
                        if getattr(cell, "is_spanned", False):
                            continue
                        c_obj: dict[str, Any] = {"text": cell.text}
                        if getattr(cell, "is_merge_origin", False):
                            if cell.span_height > 1:
                                c_obj["rowSpan"] = int(cell.span_height)
                            if cell.span_width > 1:
                                c_obj["colSpan"] = int(cell.span_width)
                        tc_pr = cell._tc.find(qn("a:tcPr"))
                        cf = _solid(tc_pr, scheme)
                        if cf:
                            c_obj["fill"] = cf
                            fills[cf["color"]] += 1
                        v_anch = REV_V_ALIGN.get(cell.vertical_anchor, "middle")
                        if cell.text and cell.text.strip():
                            def_cell_col = "#18211E"
                            if cf and contrast_ratio("#FFFFFF", cf["color"]) > contrast_ratio("#18211E", cf["color"]):
                                def_cell_col = "#FFFFFF"
                            t_info = _extract_text_content(
                                cell.text_frame, scheme, default_color=def_cell_col, default_v_align=v_anch
                            )
                            c_obj["text"] = t_info["text"]
                            c_obj["color"] = t_info["color"]
                            c_obj["fontSize"] = t_info["fontSize"]
                            c_obj["bold"] = t_info["bold"]
                            c_obj["fontFamily"] = t_info["fontFamily"]
                            c_obj["align"] = t_info["align"]
                            if t_info.get("italic"):
                                c_obj["italic"] = True
                            texts[t_info["color"]] += 1
                        sides = [
                            _extract_line_border(tc_pr.find(qn(tag)), None, scheme) if tc_pr is not None else None
                            for tag in ("a:lnT", "a:lnR", "a:lnB", "a:lnL")
                        ]
                        c_obj["border"] = sides
                        r_out.append(c_obj)
                    rows_out.append(r_out)
                elements.append({
                    "elementId": f"table_{el_counter}",
                    "elementType": "table",
                    "bounds": bounds,
                    "columnWidths": cw,
                    "rowHeights": rh,
                    "rows": rows_out,
                })

            elif shp.has_chart:
                try:
                    chart = shp.chart
                    groups = list(_chart_groups(chart))
                    kind = chart.chart_type.name
                    charts.append([s_idx, kind])
                    kinds = {k for _, k, _ in groups}
                    title = ({"title": str(chart.chart_title.text_frame.text)}
                             if chart.has_title and chart.chart_title.has_text_frame else {})
                    if len(groups) == 1 and kinds <= {"scatterChart", "bubbleChart"}:
                        data, series = _xy_data(groups[0][0], groups[0][1])
                        elements.append({"elementId": f"chart_{el_counter}", "elementType": "chart",
                                         "bounds": bounds, "data": data, "series": series, "legend": chart.has_legend, **title})
                        continue
                    supported = {"barChart": "bar", "lineChart": "line", "areaChart": "area",
                                 "pieChart": "pie", "doughnutChart": "pie", "radarChart": "radar"}
                    if not kinds <= supported.keys() or (len(groups) > 1 and not kinds <= {"barChart", "lineChart"}):
                        losses.append([s_idx, el_counter, "Unsupported chart plots", sorted(kinds)])
                        continue
                    cats = [str(c) for c in groups[0][0].categories]
                    cols = ["category"]
                    s_defs, s_vals = [], []
                    for plot, plot_kind, (axis_index, unit) in groups:
                        labels = [str(c) for c in plot.categories]
                        if labels and labels != cats:
                            raise ValueError("Different category axes")
                        if len(groups) > 1 and plot_kind == "barChart" and axis_index:
                            raise ValueError("Secondary column group")
                        for ser in plot.series:
                            si = len(s_defs)
                            sname = str(ser.name or f"Series{si+1}")
                            column = sname if sname not in cols else f"{sname}_{si+1}"
                            while column in cols:
                                column += "_"
                            cols.append(column)
                            s_vals.append([v for v in ser.values])
                            st = supported[plot_kind]
                            definition = {"type": st, "name": sname, "encode": {"x": "category", "y": column}}
                            if st == "line":
                                definition["yAxisIndex"] = axis_index
                                if axis_index:
                                    definition["valueFormat"] = unit
                            if "STACKED" in kind and st in ("bar", "area"):
                                definition["stack"] = "percent" if "100" in kind else "value"
                            style = ser._element.find(qn("c:spPr"))
                            line = style.find(qn("a:ln")) if style is not None else None
                            fill = _solid(line, scheme) if st in ("line", "radar") else _solid(style, scheme)
                            if st == "pie":
                                definition["encode"] = {"category": "category", "value": column}
                                if kind.startswith("DOUGHNUT"):
                                    holes = chart._element.xpath(".//c:holeSize/@val")
                                    definition["innerRadius"] = int(holes[0]) / 100 if holes else 0.5
                                colors = [fill["color"] if fill else None] * len(cats)
                                for point in ser._element.findall(qn("c:dPt")):
                                    idx = int(point.find(qn("c:idx")).get("val"))
                                    color = _solid(point.find(qn("c:spPr")), scheme)
                                    if color and 0 <= idx < len(colors):
                                        colors[idx] = color["color"]
                                if any(colors) and not all(colors):
                                    losses.append([s_idx, el_counter, "partial chart colors"])
                                if colors and all(colors):
                                    definition["fill"] = colors
                                    palette.extend(colors)
                            elif fill:
                                definition["fill"] = fill["color"]
                                palette.append(fill["color"])
                            s_defs.append(definition)
                    if not cats or any(len(v) != len(cats) for v in s_vals):
                        raise ValueError("Incomplete series cache")
                    rows_c = []
                    for ci, cat in enumerate(cats):
                        row = [cat] + [sv[ci] if ci < len(sv) else None for sv in s_vals]
                        rows_c.append(row)
                    elements.append({
                        "elementId": f"chart_{el_counter}",
                        "elementType": "chart",
                        "bounds": bounds,
                        "data": {"cols": cols, "rows": rows_c},
                        "series": s_defs,
                        "legend": chart.has_legend,
                        **title,
                        **({"yAxis": {"type": "category"}} if kind.startswith("BAR") else {}),
                    })
                except Exception as exc:
                    losses.append([s_idx, el_counter, "chart", type(exc).__name__, str(exc)[:100]])

            elif shp.shape_type == MSO_SHAPE_TYPE.LINE or prst_name in ("line", "straightConnector1"):
                ln_node = sp.find(qn("a:ln")) if sp is not None else None
                ln_border = _extract_line_border(ln_node, style_el, scheme) or {
                    "style": "solid", "width": 1.0, "color": "#94A3B8"
                }
                arrows = _extract_arrows(ln_node)
                x0, x1 = (bw, 0.0) if flip_h else (0.0, bw)
                y0, y1 = (bh, 0.0) if flip_v else (0.0, bh)
                line_el: dict[str, Any] = {
                    "elementId": f"line_{el_counter}",
                    "elementType": "line",
                    "bounds": bounds,
                    "viewBox": [max(1.0, bw), max(1.0, bh)],
                    "points": f"{x0:g},{y0:g} {x1:g},{y1:g}",
                    "border": ln_border,
                }
                if arrows:
                    line_el["arrow"] = arrows
                elements.append(line_el)
                rot_deg = 0.0  # Endpoints already mapped if unrotated; keep connector clean unless rotated
                if shp.rotation:
                    rot_deg = round(float(shp.rotation), 2)

            else:
                # AutoShape / TextBox: decouple visual shape + text per pptd.md spec
                has_no_fill = sp is not None and sp.find(qn("a:noFill")) is not None
                picture = sp.find(qn("a:blipFill")) if sp is not None else None
                fill_d = None
                fill_opacity = 1.0
                if picture is not None:
                    fname = local_picture(shp, picture, layer, shp.shape_id, bounds)
                    if fname:
                        fill_d = {"type": "image", "src": f"media/{fname}", "fit": {"mode": "fill"}}
                        alpha = picture.find(".//" + qn("a:alphaModFix"))
                        if alpha is not None:
                            fill_opacity = int(alpha.get("amt", "100000")) / 100000
                        if (picture.find(qn("a:tile")) is not None or picture.find(qn("a:srcRect")) is not None
                                or any(n.attrib for n in picture.iter(qn("a:fillRect")))):
                            losses.append([s_idx, el_counter, "picture fill crop/tile"])
                elif sp is not None and sp.find(qn("a:gradFill")) is not None:
                    fill_d = _gradient(sp, scheme)
                    if not fill_d:
                        losses.append([s_idx, el_counter, "non-solid fill"])
                elif not has_no_fill:
                    fill_d = _solid(sp, scheme)
                    if fill_d is None and style_el is not None:
                        fill_d = _solid(style_el.find(qn("a:fillRef")), scheme)
                line = sp.find(qn("a:ln")) if sp is not None else None
                b_dict = _extract_line_border(line, style_el, scheme)
                border = {"border": b_dict} if b_dict else {}
                if fill_d or border:
                    is_cust = sp is not None and sp.find(qn("a:custGeom")) is not None
                    try:
                        geometry: dict[str, Any] | None = _geometry(sp, bounds)
                    except (KeyError, TypeError, ValueError):
                        losses.append([s_idx, el_counter, "customGeometry" if is_cust else "geometry"])
                        geometry = None if is_cust else {"shapeName": "rect"}
                    if geometry is not None:
                        if (flip_h or flip_v) and geometry.get("shapeName") not in SYMMETRIC_SHAPES:
                            losses.append([s_idx, el_counter, "flip"])
                        if fill_d and fill_d.get("color"):
                            fills[fill_d["color"]] += 1
                        elements.append({
                            "elementId": f"shape_{el_counter}", "elementType": "shape",
                            "bounds": bounds, **geometry, **border,
                            **({"fill": fill_d} if fill_d else {}),
                            **({"opacity": fill_opacity} if fill_opacity != 1 else {}),
                        })
                if shp.has_text_frame and shp.text_frame.text.strip():
                    font_ref = _solid(style_el.find(qn("a:fontRef")), scheme) if style_el is not None else None
                    def_txt_col = font_ref["color"] if font_ref else "#18211E"
                    content = _extract_text_content(shp.text_frame, scheme, default_color=def_txt_col)
                    opacity = content.pop("opacity")
                    texts[content["color"]] += 1
                    elements.append({
                        "elementId": f"text_{el_counter}", "elementType": "text",
                        "bounds": bounds, "content": content,
                        **({"opacity": opacity} if opacity != 1 else {}),
                    })
                if len(elements) == start and not (shp.has_text_frame and not shp.text_frame.text.strip()):
                    losses.append([s_idx, el_counter, "unrepresented object"])
            if rot_deg:
                for el in elements[start:]:
                    if el["elementType"] != "line":
                        el["rotation"] = rot_deg

        page_obj: dict[str, Any] = {
            "pageType": "cover" if s_idx == 1 else "content",
            "background": bg_fill,
            "elements": elements,
        }
        try:
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip():
                page_obj["notes"] = slide.notes_slide.notes_text_frame.text.strip()
        except Exception:
            pass

        pfile = f"page-{s_idx}.page"
        (pages_dir / pfile).write_text(dump_yaml_clean(page_obj), encoding="utf-8")
        page_refs.append(f"pages/{pfile}")

    # Keep observed colors separate from inferred design roles.
    colors = {role: counter.most_common(1)[0][0] for role, counter in
              (("bg", backgrounds), ("text", texts)) if counter}
    palette = list(dict.fromkeys(palette))
    media_index = list(media_meta.values())
    media_sheet = _build_media_contact_sheet(media_dir, media_index, target_dir / "media_contact_sheet.png")
    if report is not None:
        report.update(pages=len(page_refs), size=[w_pt, h_pt],
                      content_only=content_only,
                      backgrounds=dict(backgrounds.most_common(8)),
                      fills=dict(fills.most_common(8)), text_colors=dict(texts.most_common(8)),
                      charts=charts[:20], loss_count=len(losses), losses=losses[:20],
                      inherited_shapes=dict(inherited), empty_images=empty_images,
                      off_canvas_skipped=off_canvas_skipped,
                      media_index=media_index[:32],
                      media_contact_sheet=str(media_sheet) if media_sheet else None,
                      unresolved_images=len(image_issues), image_issues=image_issues[:20],
                      unresolved_pages=sorted({issue["page"] for issue in image_issues}))
    pptd_obj = {
        "version": "v2",
        "title": pptx_path.stem,
        "size": [w_pt, h_pt],
        "theme": {"colors": colors, **({"chartPalette": palette} if palette else {})},
        "pages": page_refs,
    }
    entry_path = target_dir / f"{pptx_path.stem}.pptd"
    atomic_write_text(entry_path, dump_yaml_clean(pptd_obj))
    return entry_path
