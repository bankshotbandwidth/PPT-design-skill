#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
100% Native Editable OOXML (.pptx) Exporter for byd-ppt-maker.
Bridges the gap in kimi-slides CLI by compiling .pptd v2 directories into clean,
WPS & MS PowerPoint native editable .pptx deliverables with zero flattened text
or distorted images.
"""
from __future__ import annotations

import io
import os
import posixpath
import re
import sys
import time
from tempfile import TemporaryDirectory
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from lxml import etree
from PIL import Image, ImageChops, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt

from ..shared.browser_engine import SKILL_ROOT, get_browser_launch_args, make_intranet_route_blocker
from ..shared.icons import get_icon_vector_path
from .chart_builder import export_chart_to_slide
from .schema import (
    _sha256_file,
    compute_deck_fingerprint,
    check_blueprint_version,
    deck_write_lock,
    format_css_object_position,
    image_fill_fit,
    find_pptd_entry, RICH_TEXT, text_attributes, cell_attributes, table_display_rows,
    parse_fit_position,
    parse_hex_rgba,
    record_deck_export,
    resolve_color,
    is_local_image_ref,
    local_raster,
    resolve_deck_media_path,
    validate_deck_static,
)
from .shape_ooxml import (
    apply_border_ooxml,
    apply_cell_borders_ooxml,
    apply_fill_ooxml,
    apply_shadow_ooxml,
    clear_default_effects_ooxml,
    pt_to_emu,
    set_custom_svg_geometry,
    set_preset_geometry,
)

H_ALIGN_MAP = {
    "left": PP_ALIGN.LEFT,
    "center": PP_ALIGN.CENTER,
    "right": PP_ALIGN.RIGHT,
    "justify": PP_ALIGN.JUSTIFY,
    "distributed": PP_ALIGN.DISTRIBUTE,
}
V_ALIGN_MAP = {
    "top": MSO_ANCHOR.TOP,
    "middle": MSO_ANCHOR.MIDDLE,
    "bottom": MSO_ANCHOR.BOTTOM,
}


def _rgb(hex_str: str, tc: dict[str, str], default: str = "#000000") -> RGBColor:
    r, g, b, _ = parse_hex_rgba(resolve_color(hex_str, tc, default))
    return RGBColor(r, g, b)


SAFE_EA_FONTS = {"微软雅黑", "思源黑体", "黑体", "宋体"}
SAFE_LATIN_FONTS = {"Arial", "Calibri", "Segoe UI", "Helvetica", "Times New Roman", "Consolas"}


def _split_font_family(ff: Any, safe_office_fonts: bool = True) -> tuple[str, str]:
    """Return (latin_font, east_asian_font) using an enterprise whitelist for WPS/PowerPoint parity."""
    if isinstance(ff, dict):
        lat = str(ff.get("latin") or "Arial").strip()
        ea = str(ff.get("ea") or "微软雅黑").strip()
    elif isinstance(ff, str) and ff.strip():
        lat = ff.strip()
        ea = ff.strip()
    else:
        lat, ea = "Arial", "微软雅黑"
    if safe_office_fonts:
        if ea in ("Noto Sans SC", "思源黑体"):
            ea = "思源黑体"
        elif ea not in SAFE_EA_FONTS:
            ea = "微软雅黑"
        if lat not in SAFE_LATIN_FONTS:
            lat = "Arial"
    return lat, ea


def _set_run_fonts(run, latin_font: str, ea_font: str, letter_spacing_pt: float = 0.0) -> None:
    run.font.name = latin_font
    rPr = run._r.get_or_add_rPr()
    for old in rPr.findall(qn("a:ea")):
        rPr.remove(old)
    rPr.find(qn("a:latin")).addnext(etree.Element(qn("a:ea"), typeface=ea_font))
    if letter_spacing_pt:
        rPr.set("spc", str(int(round(letter_spacing_pt * 100))))


class _RichTextParser(HTMLParser):
    """Parse PPTD rich text HTML subset into structured paragraphs and styled runs."""
    def __init__(self, theme_colors: dict[str, str]):
        super().__init__()
        self.tc = theme_colors
        self.paragraphs: list[dict[str, Any]] = []
        self._cur_p: dict[str, Any] | None = None
        self._style_stack: list[dict[str, Any]] = []
        self._list_stack: list[str] = []
        self._list_counts: list[int] = []

    def _ensure_p(self, p_style: dict[str, Any] | None = None, is_li: bool = False) -> None:
        if self._cur_p is None:
            self._cur_p = {
                "runs": [],
                "align": (p_style or {}).get("text-align"),
                "line_height": (p_style or {}).get("line-height"),
                "margin_top": (p_style or {}).get("margin-top"),
                "list_marker": self._list_stack[-1] if is_li and self._list_stack else None,
            }
            self.paragraphs.append(self._cur_p)

    @staticmethod
    def _parse_style_attr(s: str) -> dict[str, str]:
        out: dict[str, str] = {}
        for part in (s or "").split(";"):
            if ":" in part:
                k, v = part.split(":", 1)
                out[k.strip().lower()] = v.strip()
        return out

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        st = self._parse_style_attr(ad.get("style", ""))
        if t in ("ul", "ol"):
            self._list_stack.append(t)
            self._list_counts.append(0)
        elif t in ("p", "li", "div", "h1", "h2", "h3", "h4", "h5", "h6"):
            self._cur_p = None
            self._ensure_p(st, is_li=(t == "li"))
            if t == "li" and self._list_counts:
                self._list_counts[-1] += 1
                self._cur_p["number"] = self._list_counts[-1]
        elif t == "br":
            self._ensure_p()
            self._cur_p["runs"].append({"text": "\n", "style": self._merged_style()})
        else:
            frame: dict[str, Any] = {}
            if t in ("strong", "b"):
                frame["bold"] = True
            elif t in ("em", "i"):
                frame["italic"] = True
            elif t == "u":
                frame["underline"] = True
            elif t == "a":
                frame["href"] = ad.get("href", "")
            elif t == "sup":
                frame["baseline"] = "30000"
            elif t == "sub":
                frame["baseline"] = "-25000"
            if "color" in st:
                frame["color"] = st["color"]
            if "font-size" in st:
                m = re.match(r"(\d+(?:\.\d+)?)", st["font-size"])
                if m:
                    frame["fontSize"] = float(m.group(1))
            self._style_stack.append(frame)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("ul", "ol") and self._list_stack:
            self._list_stack.pop()
            self._list_counts.pop()
        elif t in ("p", "li", "div", "h1", "h2", "h3", "h4", "h5", "h6"):
            self._cur_p = None
        elif t not in ("br",) and self._style_stack:
            self._style_stack.pop()

    def handle_data(self, data: str) -> None:
        if not data:
            return
        if self._cur_p is None and not data.strip():
            return
        self._ensure_p()
        self._cur_p["runs"].append({"text": data, "style": self._merged_style()})

    def _merged_style(self) -> dict[str, Any]:
        m: dict[str, Any] = {}
        for f in self._style_stack:
            m.update(f)
        return m


def _apply_morph_transition_ooxml(slide, transition_cfg: Any) -> None:
    """Inject native PowerPoint 2019+/365 & WPS Morph Transition XML (<mc:AlternateContent><p159:morph>)."""
    if not transition_cfg:
        return
    if transition_cfg is True or transition_cfg == "morph":
        t_type, dur_ms = "morph", 700
    elif isinstance(transition_cfg, dict):
        t_type = str(transition_cfg.get("type", "morph")).lower()
        dur_ms = int(transition_cfg.get("duration", 700))
    else:
        return
    if t_type != "morph":
        return

    mc_ns = "http://schemas.openxmlformats.org/markup-compatibility/2006"
    p_ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
    p14_ns = "http://schemas.microsoft.com/office/powerpoint/2010/main"
    p159_ns = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"

    sld = slide._element
    # Remove any existing transition / AlternateContent transition blocks
    for old in list(sld.findall(f"{{{p_ns}}}transition")):
        sld.remove(old)

    nsmap = {"mc": mc_ns, "p": p_ns, "p14": p14_ns, "p159": p159_ns}
    alt = etree.Element(f"{{{mc_ns}}}AlternateContent", nsmap=nsmap)
    choice = etree.SubElement(alt, f"{{{mc_ns}}}Choice", Requires="p159")
    tr = etree.SubElement(choice, f"{{{p_ns}}}transition", spd="med")
    tr.set(f"{{{p14_ns}}}dur", str(max(200, min(3000, dur_ms))))
    etree.SubElement(tr, f"{{{p159_ns}}}morph", option="byObject")

    fb = etree.SubElement(alt, f"{{{mc_ns}}}Fallback")
    tr_fb = etree.SubElement(fb, f"{{{p_ns}}}transition", spd="med")
    etree.SubElement(tr_fb, f"{{{p_ns}}}fade")

    # Insert right after <p:clrMapOvr> or <p:cSld> per OOXML schema order
    insert_pos = len(sld)
    for idx, ch in enumerate(list(sld)):
        if ch.tag in (f"{{{p_ns}}}timing", f"{{{p_ns}}}extLst"):
            insert_pos = idx
            break
    sld.insert(insert_pos, alt)


def _apply_morph_anchor_name(shape_obj, el: dict[str, Any]) -> None:
    """Set PowerPoint !!morphId anchor name on shape cNvPr for cross-slide Morph matching."""
    mid = el.get("morphId") or el.get("morph_id")
    if not mid:
        return
    name = str(mid).strip()
    if not name.startswith("!!"):
        name = f"!!{name}"
    try:
        shape_obj.name = name
    except Exception:
        pass


def _write_rich_text_frame(
    tf,
    raw_text: str,
    base_style: dict[str, Any],
    align: list[str],
    wrap: bool,
    theme_colors: dict[str, str],
    safe_office_fonts: bool = True,
    opacity: float = 1.0,
) -> None:
    tf.word_wrap = bool(wrap)
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = V_ALIGN_MAP.get(align[1], MSO_ANCHOR.TOP)

    s = str(raw_text or "")
    plain = not RICH_TEXT.search(s)
    if plain:
        lines = s.split("\n")
        parsed_paras = [{"runs": [{"text": ln, "style": {}}], "align": None, "line_height": None, "list_marker": None} for ln in lines]
    else:
        parser = _RichTextParser(theme_colors)
        parser.feed(s)
        parsed_paras = parser.paragraphs or [{"runs": [{"text": "", "style": {}}], "align": None, "line_height": None, "list_marker": None}]

    lat_font, ea_font = _split_font_family(base_style.get("fontFamily"), safe_office_fonts=safe_office_fonts)
    base_fs = float(base_style.get("fontSize", 14))
    base_col = base_style.get("color", "#000000")
    base_bold = bool(base_style.get("bold", False))
    base_italic = bool(base_style.get("italic", False))
    base_lh = base_style.get("lineHeight", 1.35)
    base_ls = float(base_style.get("letterSpacing", 0))

    for pi, pinfo in enumerate(parsed_paras):
        p = tf.paragraphs[0] if pi == 0 else tf.add_paragraph()
        al_key = pinfo.get("align") or align[0]
        p.alignment = H_ALIGN_MAP.get(al_key, PP_ALIGN.LEFT)
        # Office percentage spacing (spcPct) scales CJK font metrics (~1.32x em for Microsoft YaHei),
        # pushing titles & body text 4-6pt downward vs CSS line-height (which scales the em directly).
        # Use exact spcPts for plain text; preserve percentage spacing for rich HTML runs.
        exact = plain and base_style.get("lineHeightPx")
        if exact:
            p.line_spacing = Pt(float(exact))
        elif plain and base_lh:
            p.line_spacing = Pt(round(base_fs * max(1.12, float(base_lh)), 2))
        elif base_lh:
            p.line_spacing = float(base_lh)
        if pi > 0:
            p.space_before = Pt(base_fs * .25 if exact else 3)

        prefix = "•  " if pinfo.get("list_marker") == "ul" else (f"{pinfo['number']}.  " if pinfo.get("list_marker") == "ol" else "")
        runs = pinfo["runs"] or [{"text": "", "style": {}}]
        for ri, rinfo in enumerate(runs):
            if rinfo["text"] == "\n":
                p.add_line_break()
                continue
            run = p.add_run()
            run.text = (prefix if ri == 0 else "") + rinfo["text"]
            rst = rinfo["style"]
            run.font.size = Pt(float(rst.get("fontSize", base_fs)))
            run.font.bold = bool(rst.get("bold", base_bold))
            run.font.italic = bool(rst.get("italic", base_italic))
            if rst.get("underline"):
                run.font.underline = True
            run.font.color.rgb = _rgb(rst.get("color", base_col), theme_colors)
            if opacity < 0.999:
                rPr = run._r.get_or_add_rPr()
                sfill = rPr.find(qn("a:solidFill"))
                if sfill is not None:
                    srgb = sfill.find(qn("a:srgbClr"))
                    if srgb is not None:
                        for old_a in srgb.findall(qn("a:alpha")):
                            srgb.remove(old_a)
                        etree.SubElement(srgb, qn("a:alpha"), val=str(int(round(max(0.0, min(1.0, opacity)) * 100000))))
            _set_run_fonts(run, lat_font, ea_font, letter_spacing_pt=base_ls)
            if rst.get("href"):
                run.hyperlink.address = rst["href"]
            if rst.get("baseline"):
                run._r.get_or_add_rPr().set("baseline", rst["baseline"])


def _resolve_safe_image_path(deck_root: Path, src: str) -> Path | None:
    """Resolve an image path and ensure it stays within deck_root or SKILL_ROOT/assets."""
    if not src or not is_local_image_ref(src):
        return None
    resolved = resolve_deck_media_path(deck_root, src)
    if resolved is not None:
        return resolved
    cand = (deck_root / src).resolve()
    allowed_roots = (deck_root.resolve(), (SKILL_ROOT / "assets").resolve())
    if not any(cand.is_relative_to(root) for root in allowed_roots):
        print(f"[byd-ppt-maker] Warning: skipped image outside allowed directories: {src}", file=sys.stderr)
    return None


def _png_picture_bytes(path):
    """Remove text chunks without resampling the pixels or changing colour management."""
    raw = path.read_bytes()
    cursor, start, keep = 8, 0, []
    while cursor + 12 <= len(raw):
        end = cursor + 12 + int.from_bytes(raw[cursor:cursor+4], "big")
        if end > len(raw):
            raise ValueError("Incomplete PNG chunk")
        kind = raw[cursor+4:cursor+8]
        if kind in (b"tEXt", b"iTXt", b"zTXt"):
            keep.append(raw[start:cursor])
            start = end
        if kind == b"IEND":
            return b"".join([*keep, raw[start:end]])
        cursor = end
    raise ValueError("Missing PNG end chunk")


def _curated_vector_group(slide, source: Path, bounds, mode, position):
    """Keep flat SVG illustrations editable, including unmodified deck-local copies."""
    if source.match("vec_*.svg"):
        folder = "insets_4x3"
    elif source.match("mark_*.svg"):
        folder = "marks"
    else:
        return None
    master = SKILL_ROOT / "assets" / "curated_media" / folder / source.name
    if not master.is_file() or master.is_symlink() or source.stat().st_size != master.stat().st_size:
        return None
    raw = master.read_bytes()
    if source != master and source.read_bytes() != raw:
        return None
    svg = etree.fromstring(raw, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    if not len(svg) or set(svg.attrib) != {"width", "height", "viewBox"}:
        return None
    # Only our shipped SVG dialect reaches this point. Do not interpret external SVG.
    ns = "{http://www.w3.org/2000/svg}"
    fills = {}
    layers = []
    for child in svg:
        if child.tag == ns + "defs":
            for gradient in child.findall(ns + "radialGradient"):
                fills["url(#" + gradient.get("id") + ")"] = {
                    "type": "gradient", "gradientType": "radial",
                    "stops": [{"color": s.get("stop-color"), "alpha": float(s.get("stop-opacity", 1)),
                               "position": float(s.get("offset"))} for s in gradient.findall(ns + "stop")],
                }
        elif child.tag == ns + "text" and child.text:
            layers.append((child, None))
        elif child.tag == ns + "path" and child.get("d") and set(child.attrib) <= {"d", "fill", "fill-opacity"}:
            color = child.get("fill", "")
            fill = fills.get(color)
            if re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                fill = {"type": "solid", "color": color, "alpha": float(child.get("fill-opacity", 1))}
            if not fill:
                return None
            layers.append((child, fill))
        else:
            return None
    if not layers:
        return None
    left, top, vw, vh = map(float, svg.get("viewBox").split())
    x, y, w, h = bounds
    if left or top or vw <= 0 or vh <= 0 or (mode == "cover" and abs(w * vh - h * vw) > .01):
        return None
    if mode == "contain":
        scale = min(w / vw, h / vh)
        fx, fy = parse_fit_position(position)
        x, y = x + (w - vw * scale) * fx, y + (h - vh * scale) * fy
        w, h = vw * scale, vh * scale
    group = slide.shapes.add_group_shape()
    group.name = source.stem
    for layer, fill in layers:
        if fill is None:
            # Keep short labels editable. The center is in SVG viewBox coordinates.
            cx, cy = float(layer.get("x")) / vw, float(layer.get("y")) / vh
            size = float(layer.get("font-size")) * min(w / vw, h / vh)
            half = min(cx, 1 - cx) * w
            box = group.shapes.add_textbox(Pt(x + cx*w - half), Pt(y + cy*h - .65*size),
                                           Pt(2*half), Pt(1.3*size))
            clear_default_effects_ooxml(box._element)
            _write_rich_text_frame(box.text_frame, layer.text,
                                   {"fontSize": size, "color": layer.get("fill"), "bold": True,
                                    "lineHeightPx": size * 1.18}, ["center", "middle"], False, {})
            continue
        shape = group.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(y), Pt(w), Pt(h))
        clear_default_effects_ooxml(shape._element)
        props = shape._element.spPr
        set_custom_svg_geometry(props, [vw, vh], layer.get("d"))
        apply_fill_ooxml(props, fill, {})
        apply_border_ooxml(props, None, {})
    return group


def _native_png_placement(path, bounds, position, mask=None):
    """Return the painted rectangle and optional native mask, or None for raster clipping."""
    if path.suffix.lower() != ".png":
        return None
    with local_raster(path) as im:
        # Keep the existing raster path for animation, non-text metadata and uncommon color modes.
        if (im.format != "PNG" or im.mode not in ("RGB", "RGBA") or im.is_animated
                or set(im.info) - set(im.text) - {"dpi", "srgb", "gamma", "chromaticity"}):
            return None
        iw, ih = im.size
    x, y, w, h = bounds
    scale = min(w / iw, h / ih)
    fx, fy = parse_fit_position(position)
    if mask:
        # Only use a native mask when its coordinate space matches the picture itself.
        if (mask.get("shapeName") in ("roundRect", "ellipse")
                and abs(w - iw * scale) < .01 and abs(h - ih * scale) < .01):
            return bounds, mask
        # Letterboxing can put every rounded corner outside the painted image.
        # Leave a full point for raster rounding. An actual clip still uses the mask.
        if mask.get("shapeName") != "roundRect":
            return None
        adj = float((mask.get("adjustments") or [15000])[0])
        radius = min(w, h) * adj / 100000
        margin_x = (w - iw * scale) * min(fx, 1 - fx)
        margin_y = (h - ih * scale) * min(fy, 1 - fy)
        if radius < 0 or max(margin_x, margin_y) < radius + 1:
            return None
    return (x + (w - iw * scale) * fx, y + (h - ih * scale) * fy, iw * scale, ih * scale), None


def _prepare_image_bytes(
    image_file: Path,
    target_w_pt: float,
    target_h_pt: float,
    fit_mode: str = "cover",
    fit_position: Any = None,
    crop_cfg: dict[str, float] | None = None,
    crop_shape: dict[str, Any] | None = None,
    scale: int = 2,
    svg_pool: "_SvgRasterizerPool | None" = None,
) -> io.BytesIO:
    """
    Pre-process raster/SVG images with Pillow so cover/contain/crop/roundRect/arch/pill
    render with 100% pixel-perfect proportions in both WPS & MS PowerPoint.
    """
    tw = max(8, int(round(target_w_pt * scale)))
    th = max(8, int(round(target_h_pt * scale)))

    if image_file.suffix.lower() == ".svg":
        pool = svg_pool or _SvgRasterizerPool()
        try:
            return pool.rasterize_file(image_file, tw, th, fit_mode, fit_position)
        finally:
            if svg_pool is None:
                pool.close()

    with Image.open(image_file) as im:
        keep_png = im.format == "PNG" and fit_mode == "contain"
        im = im.convert("RGBA")
        iw, ih = im.size

        # Optional proportional crop
        if isinstance(crop_cfg, dict):
            l = max(0.0, float(crop_cfg.get("left", 0))) * iw
            t = max(0.0, float(crop_cfg.get("top", 0))) * ih
            r = iw * (1.0 - max(0.0, float(crop_cfg.get("right", 0))))
            b = ih * (1.0 - max(0.0, float(crop_cfg.get("bottom", 0))))
            if r > l + 2 and b > t + 2:
                im = im.crop((int(l), int(t), int(r), int(b)))
                iw, ih = im.size

        fx, fy = parse_fit_position(fit_position)
        if fit_mode == "cover":
            src_ratio = iw / max(1, ih)
            dst_ratio = tw / max(1, th)
            if src_ratio > dst_ratio:
                new_w = max(1, int(round(ih * dst_ratio)))
                left = max(0, min(iw - new_w, int(round((iw - new_w) * fx))))
                im = im.crop((left, 0, left + new_w, ih))
            else:
                new_h = max(1, int(round(iw / dst_ratio)))
                top = max(0, min(ih - new_h, int(round((ih - new_h) * fy))))
                im = im.crop((0, top, iw, top + new_h))
            im = im.resize((tw, th), Image.Resampling.LANCZOS)
        elif fit_mode == "contain":
            # Browser object-fit also enlarges small sources. Keep native pixels
            # for a matching aspect ratio and let Office scale the whole picture.
            if iw < tw and ih < th:
                if iw * th == ih * tw and not crop_shape:
                    tw, th = iw, ih
                else:
                    ratio = min(tw / iw, th / ih)
                    im = im.resize((max(1, round(iw * ratio)), max(1, round(ih * ratio))),
                                   Image.Resampling.LANCZOS)
            else:
                im.thumbnail((tw, th), Image.Resampling.LANCZOS)
            bg = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            px = max(0, min(tw - im.size[0], int(round((tw - im.size[0]) * fx))))
            py = max(0, min(th - im.size[1], int(round((th - im.size[1]) * fy))))
            # Copy RGBA directly. Using the source as a mask applies alpha twice.
            bg.paste(im, (px, py))
            im = bg
        else:
            im = im.resize((tw, th), Image.Resampling.LANCZOS)

        # Optional cropShape alpha mask (roundRect / ellipse / arch / pill)
        if isinstance(crop_shape, dict):
            sname = crop_shape.get("shapeName")
            if sname in ("roundRect", "ellipse", "arch", "pill"):
                mask = Image.new("L", (tw, th), 0)
                draw = ImageDraw.Draw(mask)
                if sname == "ellipse":
                    draw.ellipse([0, 0, tw - 1, th - 1], fill=255)
                elif sname == "pill":
                    rad = min(tw, th) // 2
                    draw.rounded_rectangle([0, 0, tw - 1, th - 1], radius=rad, fill=255)
                elif sname == "arch":
                    rad = int(round(min(tw / 2.0, th * 0.72)))
                    draw.rounded_rectangle([0, 0, tw - 1, th - 1], radius=rad, fill=255)
                    draw.rectangle([0, rad, tw - 1, th - 1], fill=255)
                else:
                    adj = (crop_shape.get("adjustments") or [15000])[0]
                    rad = int(min(tw, th) * float(adj) / 100000.0)
                    draw.rounded_rectangle([0, 0, tw - 1, th - 1], radius=rad, fill=255)
                existing_a = im.split()[3]
                im.putalpha(ImageChops.multiply(existing_a, mask))

        out = io.BytesIO()
        # Exact-fit PNGs deserve the same lossless encoding as padded PNGs.
        if keep_png or im.getextrema()[3][0] < 255:
            im.save(out, format="PNG")
        else:
            im.convert("RGB").save(out, format="JPEG", quality=92)
        out.seek(0)
        return out


class _SvgRasterizerPool:
    """Lazy single-browser SVG rasterizer with in-memory cache (up to 40x faster on icon/logo-heavy decks)."""

    def __init__(self) -> None:
        self._pw = None
        self._browser = None
        self._page = None
        self._cache: dict[tuple[str, int, int], bytes] = {}

    def _ensure_page(self):
        if self._page is None:
            from playwright.sync_api import sync_playwright
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(**get_browser_launch_args())
            ctx = self._browser.new_context(viewport={"width": 256, "height": 256})
            self._page = ctx.new_page()
            self._page.route("**/*", make_intranet_route_blocker([]))
        return self._page

    def rasterize_file(self, path: Path, w: int, h: int, mode: str, position: Any) -> io.BytesIO:
        # Load a local image just as in the preview. Do not inline SVG markup.
        size = mode if mode in ("cover", "contain") else "100% 100%"
        css = f"url('{path.resolve().as_uri()}') {format_css_object_position(position)} / {size} no-repeat"
        key = (css, w, h)
        if key not in self._cache:
            page = self._ensure_page()
            page.set_viewport_size({"width": w, "height": h})
            with TemporaryDirectory() as tmp:
                doc = Path(tmp) / "image.html"
                doc.write_text(f'<!doctype html><body style="margin:0;height:100vh;background:{css}">')
                page.goto(doc.as_uri(), wait_until="load")
                page.evaluate("async src => { const img = new Image(); img.src = src; await img.decode() }",
                              path.resolve().as_uri())
            page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            try:
                self._cache[key] = page.screenshot(omit_background=True)
            except Exception:
                page.wait_for_timeout(120)
                self._cache[key] = page.screenshot(omit_background=True)
        return io.BytesIO(self._cache[key])

    def close(self) -> None:
        try:
            if self._browser:
                self._browser.close()
        finally:
            self._browser = None
            self._page = None
            if self._pw:
                self._pw.stop()
                self._pw = None


def export_pptd_to_pptx(
    deck_dir: Path,
    out_pptx: Path,
    safe_office_fonts: bool = True,
    report: dict[str, Any] | None = None,
) -> Path:
    """Compile a validated .pptd v2 directory into a 100% native editable .pptx file."""
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise ValueError("Expected a .pptd file or deck directory")
    with deck_write_lock(entry.parent, action="export"):
        return export_locked(entry, out_pptx, safe_office_fonts, report)


def _layout_status(report, pages, verification):
    """Group actionable geometry warnings without treating whitespace as a defect."""
    actionable = {"TextOverlap", "TextOcclusion", "ShapePiercingText", "LowContrast",
                  "ImageOcclusion", "PanelSpill", "TableOverflow", "TextOverflow"}
    numbers = {rel: page for page, rel, _ in pages}
    concerns = [i for i in report.get("issues", []) if i.get("type") in actionable and not i.get("fixed")]
    review = sorted({numbers[i["file"]] for i in concerns if i.get("file") in numbers})
    status = verification if verification != "verified" else ("review" if concerns else "ready")
    return {"layout_status": status, **({"review_pages": review} if review else {})}


def export_locked(entry: Path, out_pptx: Path, safe_office_fonts: bool, report: dict | None,
                  *, checked_version: str | None = None, snapshot: tuple | None = None) -> Path:
    """Caller owns the deck lock for the entire verification/export sequence."""
    deck_root = entry.parent
    source_status = check_blueprint_version(deck_root)
    if report is not None:
        report["blueprint_status"] = source_status
    pptd, loaded_pages, issues = snapshot if checked_version and snapshot else validate_deck_static(entry)
    # Plain export skips the browser, never the structural integrity checks.
    for issue in issues:
        if issue.severity == "Error" and issue.issue_type in {
            "FileReadError", "PageNotFound", "YamlParseError", "MissingField", "InvalidType",
            "UnsupportedChart", "SeriesMixError", "AxisUnitError", "UnknownColumnError", "NonNumericValueError",
            "TableGridError", "TargetAxisError", "SrcNotFound", "ExternalUrlBlocked",
            "DuplicateTextSlot", "ChromeCollision", "LayoutOverflow",
        }:
            raise ValueError(issue.format_line())
    if not pptd or not loaded_pages or len(loaded_pages) != len(pptd["pages"]):
        raise ValueError("No complete slide list to export")

    truncated = pptd.get("truncatedPages") or []
    if report is not None and truncated:
        report["truncated_pages"] = truncated

    w_pt, h_pt = [float(x) for x in (pptd.get("size") or [960, 540])]
    theme = pptd.get("theme") or {}
    tc = theme.get("colors") or {}
    tstyles = theme.get("textStyles") or {}
    tab_styles = theme.get("tableStyles") or {}

    prs = Presentation()
    prs.slide_width = Pt(w_pt)
    prs.slide_height = Pt(h_pt)
    blank_layout = prs.slide_layouts[6]
    svg_pool = _SvgRasterizerPool()
    media_count = 0
    vector_count = 0
    skipped_images: list[str] = []
    used_fonts: set[str] = set()

    try:
      for _pnum, _rel, pdata in loaded_pages:
        slide = prs.slides.add_slide(blank_layout)

        # Slide background
        bg = pdata.get("background") or {"type": "solid", "color": "#FFFFFF"}
        bg_type = bg.get("type", "solid")
        if bg_type == "solid":
            fill = slide.background.fill
            fill.solid()
            fill.fore_color.rgb = _rgb(bg.get("color", "#FFFFFF"), tc, "#FFFFFF")
        elif bg_type in ("gradient", "image"):
            image_rid = None
            if bg_type == "image":
                img_p = _resolve_safe_image_path(deck_root, str(bg.get("src") or ""))
                if img_p is None:
                    raise ValueError("Missing slide background image")
                bg_fit, bg_pos = image_fill_fit(bg)
                stream = _prepare_image_bytes(img_p, w_pt, h_pt, fit_mode=bg_fit, fit_position=bg_pos,
                                              scale=2, svg_pool=svg_pool)
                _, image_rid = slide.part.get_or_add_image_part(stream)
                media_count += 1
            bg_el = slide.background._element.get_or_add_bg()
            for child in list(bg_el):
                bg_el.remove(child)
            bg_pr = etree.SubElement(bg_el, qn("p:bgPr"))
            apply_fill_ooxml(bg_pr, bg, tc, image_rid=image_rid)
            etree.SubElement(bg_pr, qn("a:effectLst"))

        # Speaker notes (preserve paragraph breaks cleanly for WPS & PowerPoint presenter view)
        raw_notes = str(pdata.get("notes") or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if raw_notes:
            ntf = slide.notes_slide.notes_text_frame
            ntf.clear()
            for li, line in enumerate(raw_notes.split("\n")):
                np = ntf.paragraphs[0] if li == 0 else ntf.add_paragraph()
                np.text = line
                if np.runs:
                    np.runs[0].font.name = "微软雅黑"
                    np.runs[0].font.size = Pt(12)

        # Optional OOXML native Morph transition (page-level or deck-level morph: true)
        tr_cfg = pdata.get("transition")
        if tr_cfg is None and pptd.get("morph"):
            tr_cfg = "morph"
        if tr_cfg:
            _apply_morph_transition_ooxml(slide, tr_cfg)

        # Elements in z-order
        for el in pdata.get("elements") or []:
            et = el.get("elementType")
            bx, by, bw, bh = [float(v) for v in el["bounds"]]

            if et == "text":
                content = el.get("content") or {}
                base = text_attributes(content, tstyles)
                st_ref = content.get("style")
                if st_ref == "$body" and content.get("wrap", True) and float(base.get("lineHeight") or 0) >= 1.3:
                    base.setdefault("lineHeightPx", float(base.get("fontSize", 14)) * float(base["lineHeight"]))
                tb = slide.shapes.add_textbox(Pt(bx), Pt(by), Pt(bw), Pt(bh))
                _apply_morph_anchor_name(tb, el)
                if el.get("rotation"):
                    tb.rotation = float(el["rotation"])
                if base.get("backgroundColor"):
                    tb.fill.solid()
                    tb.fill.fore_color.rgb = _rgb(base["backgroundColor"], tc)
                if base.get("textDirection") == "vertical":
                    tb.text_frame._txBody.bodyPr.set("vert", "eaVert")
                lat_f, ea_f = _split_font_family(base.get("fontFamily"), safe_office_fonts=safe_office_fonts)
                used_fonts.update(f for f in (lat_f, ea_f) if f)
                _write_rich_text_frame(
                    tb.text_frame,
                    content.get("text", ""),
                    base,
                    content.get("align") or ["left", "top"],
                    content.get("wrap", True),
                    tc,
                    safe_office_fonts=safe_office_fonts,
                    opacity=float(el.get("opacity", 1.0)),
                )

            elif et == "shape":
                shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(bx), Pt(by), Pt(bw), Pt(bh))
                clear_default_effects_ooxml(shp._element)
                _apply_morph_anchor_name(shp, el)
                spPr = shp._element.spPr
                sname = str(el.get("shapeName", "rect"))
                if sname == "custom" and el.get("path"):
                    set_custom_svg_geometry(spPr, el.get("viewBox") or [bw, bh], str(el["path"]))
                else:
                    set_preset_geometry(spPr, sname, el.get("adjustments"))
                fill = el.get("fill")
                image_rid = None
                if isinstance(fill, dict) and fill.get("type") == "image":
                    src = str(fill.get("src") or "")
                    path = _resolve_safe_image_path(deck_root, src)
                    if path is None:
                        raise ValueError(f"Missing shape fill image: {src}")
                    mode, position = image_fill_fit(fill)
                    stream = _prepare_image_bytes(path, bw, bh, fit_mode=mode, fit_position=position,
                                                  svg_pool=svg_pool)
                    _, image_rid = slide.part.get_or_add_image_part(stream)
                    media_count += 1
                apply_fill_ooxml(spPr, fill, tc, image_rid=image_rid, opacity=float(el.get("opacity", 1)))
                apply_border_ooxml(spPr, el.get("border"), tc, opacity=float(el.get("opacity", 1)))
                apply_shadow_ooxml(spPr, el.get("shadow"), tc)
                if el.get("rotation"):
                    shp.rotation = float(el["rotation"])

            elif et == "line":
                vw, vh = el.get("viewBox") or [max(1.0, bw), max(1.0, bh)]
                pts_raw = str(el.get("points") or f"0,0 {vw},{vh}").strip().split()
                coords = []
                for p_s in pts_raw:
                    if "," in p_s:
                        xs, ys = p_s.split(",", 1)
                        coords.append((float(xs), float(ys)))
                if len(coords) < 2:
                    coords = [(0.0, 0.0), (float(vw), float(vh))]
                sx = (bw / vw) if vw else 1.0
                sy = (bh / vh) if vh else 1.0
                pts_pt = [(bx + x * sx, by + y * sy) for x, y in coords]
                curve_mode = str(el.get("curve") or "sharp").strip().lower()
                if len(pts_pt) == 2 and curve_mode != "smooth":
                    x1, y1 = pts_pt[0]
                    x2, y2 = pts_pt[1]
                    conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2))
                    clear_default_effects_ooxml(conn._element)
                    _apply_morph_anchor_name(conn, el)
                    apply_border_ooxml(conn._element.spPr, el.get("border") or {"width": 1, "color": "$line"}, tc, arrow=el.get("arrow"))
                    apply_shadow_ooxml(conn._element.spPr, None, tc)
                else:
                    # Multi-segment orthogonal polyline or cubic Bezier smooth curve -> 100% native OOXML open <a:custGeom>
                    min_px = min(p[0] for p in pts_pt)
                    min_py = min(p[1] for p in pts_pt)
                    span_w = max(1.0, max(p[0] for p in pts_pt) - min_px)
                    span_h = max(1.0, max(p[1] for p in pts_pt) - min_py)
                    loc = [(p[0] - min_px, p[1] - min_py) for p in pts_pt]
                    if curve_mode == "smooth" and len(loc) == 4:
                        line_d = (
                            f"M {loc[0][0]:.2f},{loc[0][1]:.2f} "
                            f"C {loc[1][0]:.2f},{loc[1][1]:.2f} {loc[2][0]:.2f},{loc[2][1]:.2f} {loc[3][0]:.2f},{loc[3][1]:.2f}"
                        )
                    else:
                        line_d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in loc)
                    shp_ln = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(min_px), Pt(min_py), Pt(span_w), Pt(span_h))
                    clear_default_effects_ooxml(shp_ln._element)
                    _apply_morph_anchor_name(shp_ln, el)
                    sp_ln = shp_ln._element.spPr
                    set_custom_svg_geometry(sp_ln, [span_w, span_h], line_d)
                    apply_fill_ooxml(sp_ln, None, tc)
                    b_cfg = dict(el.get("border") or {"width": 1, "color": "$line"})
                    if curve_mode in ("round", "smooth"):
                        b_cfg.setdefault("join", "round")
                        b_cfg.setdefault("cap", "rnd")
                    apply_border_ooxml(sp_ln, b_cfg, tc, arrow=el.get("arrow"))
                    apply_shadow_ooxml(sp_ln, None, tc)

            elif et == "image":
                src = str(el.get("src") or "")
                img_p = _resolve_safe_image_path(deck_root, src)
                if img_p is not None:
                    fit_mode, fit_pos = image_fill_fit(el)
                    crop = el.get("crop")
                    if (img_p.suffix.lower() == ".svg" and not crop and not el.get("cropShape")
                            and not el.get("rotation") and not el.get("border")
                            and not el.get("shadow") and float(el.get("opacity", 1)) == 1):
                        group = _curated_vector_group(slide, img_p, (bx, by, bw, bh), fit_mode, fit_pos)
                        if group is not None:
                            _apply_morph_anchor_name(group, el)
                            vector_count += 1
                            continue
                    placement = None
                    if (fit_mode == "contain" and not crop
                            and not el.get("rotation") and not el.get("border")):
                        placement = _native_png_placement(img_p, (bx, by, bw, bh), fit_pos, el.get("cropShape"))
                    # Exact viewports already have the source aspect ratio. Keep one editable
                    # original and an Office source rectangle per window instead of baking pixels.
                    if placement:
                        painted, mask = placement
                        pic = slide.shapes.add_picture(io.BytesIO(_png_picture_bytes(img_p)), *map(Pt, painted))
                        if mask:
                            adj = [(mask.get("adjustments") or [15000])[0]] if mask["shapeName"] == "roundRect" else None
                            set_preset_geometry(pic._element.spPr, mask["shapeName"], adj)
                    elif (fit_mode == "fill" and crop and not el.get("cropShape")
                            and img_p.suffix.lower() in (".jpg", ".jpeg", ".png")
                            and isinstance(el.get("fit"), dict) and el["fit"].get("nativeCrop")):
                        pic = slide.shapes.add_picture(str(img_p), Pt(bx), Pt(by), Pt(bw), Pt(bh))
                        for edge in ("left", "top", "right", "bottom"):
                            setattr(pic, "crop_" + edge, crop[edge])
                    else:
                        stream = _prepare_image_bytes(
                            img_p, bw, bh, fit_mode=fit_mode, fit_position=fit_pos, crop_cfg=crop, crop_shape=el.get("cropShape"), scale=2, svg_pool=svg_pool
                        )
                        pic = slide.shapes.add_picture(stream, Pt(bx), Pt(by), Pt(bw), Pt(bh))
                    _apply_morph_anchor_name(pic, el)
                    opacity = float(el.get("opacity", 1))
                    if opacity < 1:
                        blip = pic._element.find(".//" + qn("a:blip"))
                        etree.SubElement(blip, qn("a:alphaModFix"), amt=str(round(max(0, opacity) * 100000)))
                    if el.get("shadow"):
                        apply_shadow_ooxml(pic._element.spPr, el["shadow"], tc)
                    if isinstance(el.get("border"), dict):
                        clear_default_effects_ooxml(pic._element)
                        apply_border_ooxml(pic._element.spPr, el["border"], tc, opacity=opacity)
                    if el.get("rotation"):
                        pic.rotation = float(el["rotation"])
                    media_count += 1
                elif src:
                    skipped_images.append(src)

            elif et == "icon":
                fill_col = resolve_color((el.get("fill") or {}).get("color", "$primary"), tc, "#111827")
                icon_d = get_icon_vector_path(str(el.get("iconName", "fas:circle-check")))
                sz_ref = max(8.0, min(bw, bh))
                stroke_pt = round(max(0.95, sz_ref * (1.9 / 24.0)), 2)
                ix = bx + (bw - sz_ref) / 2.0
                iy = by + (bh - sz_ref) / 2.0
                shp_ic = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(ix), Pt(iy), Pt(sz_ref), Pt(sz_ref))
                clear_default_effects_ooxml(shp_ic._element)
                _apply_morph_anchor_name(shp_ic, el)
                sp_ic = shp_ic._element.spPr
                set_custom_svg_geometry(sp_ic, [24.0, 24.0], icon_d)
                apply_fill_ooxml(sp_ic, None, tc)
                apply_border_ooxml(
                    sp_ic,
                    {"style": "solid", "width": stroke_pt, "color": fill_col, "cap": "rnd", "join": "round"},
                    tc,
                )
                apply_shadow_ooxml(sp_ic, None, tc)
                if el.get("rotation"):
                    shp_ic.rotation = float(el["rotation"])

            elif et == "table":
                rows_data = table_display_rows(el, tc)
                if not rows_data:
                    continue
                cwidths = list(el.get("columnWidths") or [])
                rheights = list(el.get("rowHeights") or [])
                nrows = len(rows_data)
                ncols = len(cwidths) or max(len(r) for r in rows_data)
                t_shape = slide.shapes.add_table(nrows, ncols, Pt(bx), Pt(by), Pt(bw), Pt(bh))
                table = t_shape.table
                # Strip PowerPoint default banded table style so our editorial three-line borders shine
                tblPr = table._tbl.tblPr
                for attr in ("bandRow", "firstRow", "bandCol", "firstCol"):
                    tblPr.set(attr, "0")
                for st_id in tblPr.findall(qn("a:tableStyleId")):
                    tblPr.remove(st_id)

                for ci in range(ncols):
                    frac = cwidths[ci] if ci < len(cwidths) else (1.0 / ncols)
                    table.columns[ci].width = Pt(bw * frac)
                for ri in range(nrows):
                    frac = rheights[ri] if ri < len(rheights) else (1.0 / nrows)
                    table.rows[ri].height = Pt(bh * frac)

                tstyle_cfg: dict[str, Any] = {}
                st = el.get("style")
                if isinstance(st, str) and st.startswith("$"):
                    tstyle_cfg = tab_styles.get(st[1:], {})
                elif isinstance(st, dict):
                    tstyle_cfg = st

                occupied: set[tuple[int, int]] = set()
                for ri, row in enumerate(rows_data):
                    ci = 0
                    for cell_spec in row:
                        while (ri, ci) in occupied and ci < ncols:
                            ci += 1
                        if ci >= ncols:
                            raise ValueError(f"{_rel}: table row {ri + 1} exceeds {ncols} columns")
                        if not isinstance(cell_spec, dict):
                            cell_spec = {"text": str(cell_spec)}
                        rspan = int(cell_spec.get("rowSpan", 1))
                        cspan = int(cell_spec.get("colSpan", 1))
                        cell = table.cell(ri, ci)
                        if rspan > 1 or cspan > 1:
                            end_r = min(nrows - 1, ri + rspan - 1)
                            end_c = min(ncols - 1, ci + cspan - 1)
                            cell.merge(table.cell(end_r, end_c))
                            for rr in range(ri, end_r + 1):
                                for cc in range(ci, end_c + 1):
                                    occupied.add((rr, cc))
                        else:
                            occupied.add((ri, ci))

                        merged = cell_attributes(cell_spec, tstyle_cfg, tstyles, ri, ci, nrows)
                        if merged.get("fill") and isinstance(merged["fill"], dict) and merged["fill"].get("type") == "solid":
                            cell.fill.solid()
                            cell.fill.fore_color.rgb = _rgb(merged["fill"].get("color", "#FFFFFF"), tc)
                        else:
                            cell.fill.background()

                        cell_align = merged.get("align") or ["left", "middle"]
                        cell.margin_left = Pt(6)
                        cell.margin_right = Pt(6)
                        cell.margin_top = Pt(4)
                        cell.margin_bottom = Pt(4)
                        # In OOXML tables, vertical alignment lives on <a:tcPr anchor="ctr"/> (cell.vertical_anchor),
                        # NOT on <a:txBody><a:bodyPr/>; set it explicitly so Office/WPS matches HTML vertical-align.
                        cell.vertical_anchor = V_ALIGN_MAP.get(cell_align[1] if len(cell_align) > 1 else "middle", MSO_ANCHOR.MIDDLE)
                        apply_cell_borders_ooxml(cell._tc, merged.get("border"), tc)
                        lat_f, ea_f = _split_font_family(merged.get("fontFamily"), safe_office_fonts=safe_office_fonts)
                        used_fonts.update(f for f in (lat_f, ea_f) if f)
                        _write_rich_text_frame(
                            cell.text_frame,
                            cell_spec.get("text", ""),
                            merged,
                            cell_align,
                            True,
                            tc,
                            safe_office_fonts=safe_office_fonts,
                        )
                        # Re-apply cell padding & vertical anchor after _write_rich_text_frame zeros margins
                        cell.text_frame.margin_left = Pt(6)
                        cell.text_frame.margin_right = Pt(6)
                        cell.text_frame.margin_top = Pt(3)
                        cell.text_frame.margin_bottom = Pt(3)
                        cell.vertical_anchor = V_ALIGN_MAP.get(cell_align[1] if len(cell_align) > 1 else "middle", MSO_ANCHOR.MIDDLE)
                        ci += 1

            elif et == "chart":
                export_chart_to_slide(slide, el, theme)

        # CT_ShapeProperties places effects after geometry, fill and stroke. Chart
        # annotations and outlined pictures can add a stroke after clearing effects.
        for props in slide._element.iter(qn("p:spPr")):
            effects = props.find(qn("a:effectLst"))
            if effects is not None and effects.getnext() is not None:
                props.append(effects)
    finally:
        svg_pool.close()

    if skipped_images:
        raise ValueError("Images unavailable during export: " + ", ".join(skipped_images))
    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    tmp_pptx = out_pptx.parent / f".{out_pptx.name}.{os.getpid()}.{time.time_ns()}.tmp.pptx"
    try:
        prs.save(str(tmp_pptx))
        with zipfile.ZipFile(tmp_pptx) as package:
            parts = package.namelist()
            slides = [n for n in parts if re.fullmatch(r"ppt/slides/slide[0-9]+[.]xml", n)]
            ids = etree.fromstring(package.read("ppt/presentation.xml")).find(qn("p:sldIdLst"))
            if ids is None or len(ids) != len(loaded_pages) or len(slides) != len(loaded_pages):
                raise ValueError("Saved PPTX slide count does not match the deck")
            # Count references, not distinct files. Multiple shapes can share one picture.
            counts = {"native_charts": 0, "native_tables": 0}
            embedded = 0
            vectors = 0
            for slide_part in slides:
                xml = etree.fromstring(package.read(slide_part))
                counts["native_charts"] += sum(1 for _ in xml.iter(qn("c:chart")))
                counts["native_tables"] += sum(1 for _ in xml.iter(qn("a:tbl")))
                vectors += sum(1 for g in xml.iter(qn("p:grpSp")) if g.find(".//" + qn("a:custGeom")) is not None)
                refs = [blip.get(qn("r:embed")) for blip in xml.iter(qn("a:blip"))]
                if refs:
                    folder, filename = posixpath.split(slide_part)
                    rels = etree.fromstring(package.read(f"{folder}/_rels/{filename}.rels"))
                    targets = {rel.get("Id"): rel.get("Target") for rel in rels
                               if rel.get("Type", "").endswith("/image") and rel.get("TargetMode") != "External"}
                    for rid in refs:
                        target = posixpath.normpath(posixpath.join(folder, targets.get(rid) or ""))
                        if target not in package.NameToInfo or not package.getinfo(target).file_size:
                            raise ValueError(f"Missing embedded image in {slide_part}: {rid}")
                    embedded += len(refs)
            if vectors != vector_count:
                raise ValueError("Saved PPTX vector count does not match the deck")
            if vectors:
                counts["native_illustrations"] = vectors
            if embedded != media_count:
                raise ValueError("Saved PPTX image count does not match the deck")
            if report is not None:
                # Read actual plot groups and axis positions. Two line groups may use distinct axes.
                chart_parts = [n for n in parts if re.fullmatch(r"ppt/charts/chart[0-9]+[.]xml", n)]
                if chart_parts:
                    report["chart_parts"] = []
                    for part in chart_parts[:16]:
                        plot = etree.fromstring(package.read(part)).find(".//" + qn("c:plotArea"))
                        if plot is None:
                            continue
                        axes = {}
                        for ax in plot.findall(qn("c:valAx")):
                            key, pos = ax.find(qn("c:axId")), ax.find(qn("c:axPos"))
                            if key is not None and pos is not None:
                                axes[key.get("val")] = pos.get("val")
                        groups = [{"type": etree.QName(g).localname, "series": len(g.findall(qn("c:ser"))),
                                   "value_axes": [axes[a.get("val")] for a in g.findall(qn("c:axId")) if a.get("val") in axes]}
                                  for g in plot if g.find(qn("c:ser")) is not None]
                        report["chart_parts"].append({"part": Path(part).name, "groups": groups})
                counts["embedded_workbooks"] = sum(
                    n.startswith("ppt/embeddings/") and n.endswith(".xlsx") for n in parts)
        check_blueprint_version(deck_root)  # The blueprint can change during rendering.
        digest = _sha256_file(tmp_pptx)
        fingerprint = compute_deck_fingerprint(deck_root)
        if checked_version is not None and fingerprint != checked_version:
            raise ValueError("图纸或媒体在核验期间发生变化。请重新核验导出。")
        os.replace(tmp_pptx, out_pptx)
    finally:
        if tmp_pptx.exists():
            try:
                tmp_pptx.unlink()
            except OSError:
                pass
    preview = (report or {}).get("preview", {})
    dom = (report or {}).get("dom", {})
    pages = set(range(1, len(loaded_pages) + 1))
    images = preview.get("rendered_pages", []) + preview.get("reused_pages", [])
    verified = bool(checked_version and dom.get("status") == "complete"
                    and set(dom["checked"]) == pages and set(images) == pages
                    and not preview.get("external_urls_blocked") and not skipped_images
                    and not report.get("error_count"))
    receipt = dict(pptx_sha256=digest, layout_verified=verified,
                   verification="verified" if verified else "partial" if checked_version else "unchecked")
    record_deck_export(deck_root, out_pptx, report=report, fingerprint=fingerprint, receipt=receipt)
    if report is not None:
        report.update(receipt)
        report.update(_layout_status(report, loaded_pages, receipt["verification"]))
        if fingerprint:
            report["deck_fingerprint"] = fingerprint
        for st_def in (theme.get("textStyles") or {}).values():
            if isinstance(st_def, dict) and st_def.get("fontFamily"):
                lat, ea = _split_font_family(st_def["fontFamily"], safe_office_fonts=safe_office_fonts)
                used_fonts.update(f for f in (lat, ea) if f)
        report.update({
            "pages": len(loaded_pages),
            **counts,
            "media_count": media_count + vector_count,
            "skipped_images": skipped_images,
            "fonts": sorted(used_fonts),
        })
    return out_pptx
