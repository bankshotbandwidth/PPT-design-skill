#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reverse Converter: Existing .pptx -> Editable .pptd v2 Directory (byd_ppt.py convert).
Enables employees to upload existing corporate PPTX templates or decks, extract
embedded images into media/, convert slides into clean .page YAML files, edit
surgically, and re-export native .pptx.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn

from .schema import dump_yaml_clean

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


def _emu_to_pt(v: int | None) -> float:
    return round((v or 0) / EMU_PER_PT, 1)


def _rgb_to_hex(rgb_obj) -> str | None:
    if rgb_obj is None:
        return None
    try:
        return f"#{str(rgb_obj).upper()}"
    except Exception:
        return None


def _extract_fill(fill) -> dict[str, Any] | None:
    try:
        ft = fill.type
        if ft is None:
            return None
        if str(ft).endswith("SOLID (1)") or int(ft) == 1:
            col = _rgb_to_hex(fill.fore_color.rgb)
            if col:
                return {"type": "solid", "color": col}
    except Exception:
        pass
    return None


def _extract_text_content(tf) -> dict[str, Any]:
    paras_html: list[str] = []
    first_fs = 14.0
    first_col = "#18211E"
    first_bold = False
    first_font = "微软雅黑"
    first_align = "left"
    found_run = False

    for pi, p in enumerate(tf.paragraphs):
        if pi == 0 and p.alignment in REV_H_ALIGN:
            first_align = REV_H_ALIGN[p.alignment]
        runs_str = []
        for r in p.runs:
            txt = r.text or ""
            if not found_run and txt.strip():
                found_run = True
                if r.font.size:
                    first_fs = round(r.font.size.pt, 1)
                c = _rgb_to_hex(getattr(r.font.color, "rgb", None))
                if c:
                    first_col = c
                if r.font.bold:
                    first_bold = True
                if r.font.name:
                    first_font = r.font.name
            runs_str.append(txt)
        paras_html.append("".join(runs_str))

    v_al = REV_V_ALIGN.get(tf.vertical_anchor, "top")
    return {
        "fontSize": first_fs,
        "color": first_col,
        "bold": first_bold,
        "fontFamily": first_font,
        "align": [first_align, v_al],
        "text": "\n".join(paras_html),
    }


def _extract_prst_name(shape) -> str:
    try:
        prst = shape._element.spPr.find(qn("a:prstGeom"))
        if prst is not None and prst.get("prst"):
            return prst.get("prst")
    except Exception:
        pass
    return "rect"


def convert_pptx_to_pptd(pptx_path: Path, out_dir: Path | None = None) -> Path:
    """Convert an existing .pptx file into a self-contained .pptd v2 directory."""
    if not pptx_path.exists():
        raise FileNotFoundError(f"PPTX not found: {pptx_path}")
    target_dir = out_dir or (pptx_path.parent / pptx_path.stem)
    pages_dir = target_dir / "pages"
    media_dir = target_dir / "media"
    pages_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    prs = Presentation(str(pptx_path))
    w_pt = _emu_to_pt(prs.slide_width)
    h_pt = _emu_to_pt(prs.slide_height)

    page_refs: list[str] = []
    discovered_colors: dict[str, str] = {
        "bg": "#FFFFFF",
        "primary": "#16283C",
        "accent": "#C0652B",
        "text": "#18211E",
        "muted": "#5C6863",
        "line": "#D6D0C0",
    }

    for s_idx, slide in enumerate(prs.slides, start=1):
        bg_fill = _extract_fill(slide.background.fill) or {"type": "solid", "color": "#FFFFFF"}
        elements: list[dict[str, Any]] = []
        el_counter = 0

        for shp in slide.shapes:
            el_counter += 1
            bx = _emu_to_pt(shp.left)
            by = _emu_to_pt(shp.top)
            bw = max(1.0, _emu_to_pt(shp.width))
            bh = max(1.0, _emu_to_pt(shp.height))
            bounds = [bx, by, bw, bh]

            if shp.shape_type == MSO_SHAPE_TYPE.PICTURE:
                blob = shp.image.blob
                ext = shp.image.ext or "png"
                hsh = hashlib.sha256(blob).hexdigest()[:12]
                fname = f"{hsh}.{ext}"
                (media_dir / fname).write_bytes(blob)
                elements.append({
                    "elementId": f"img_{el_counter}",
                    "elementType": "image",
                    "bounds": bounds,
                    "src": f"media/{fname}",
                    "fit": {"mode": "cover"},
                })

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
                        c_obj: dict[str, Any] = {"text": cell.text}
                        cf = _extract_fill(cell.fill)
                        if cf:
                            c_obj["fill"] = cf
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
                    plot = chart.plots[0]
                    cats = [str(c) for c in plot.categories]
                    cols = ["category"]
                    s_defs = []
                    s_vals = []
                    for si, ser in enumerate(plot.series):
                        sname = str(ser.name or f"Series{si+1}")
                        cols.append(sname)
                        s_vals.append([v for v in ser.values])
                        ctype_str = str(chart.chart_type).lower()
                        st = "pie" if ("pie" in ctype_str or "doughnut" in ctype_str) else ("line" if "line" in ctype_str else "bar")
                        if st == "pie":
                            s_defs.append({"type": "pie", "encode": {"category": "category", "value": sname}})
                        else:
                            s_defs.append({"type": st, "name": sname, "encode": {"x": "category", "y": sname}})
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
                    })
                except Exception:
                    pass

            elif shp.shape_type == MSO_SHAPE_TYPE.LINE:
                elements.append({
                    "elementId": f"line_{el_counter}",
                    "elementType": "line",
                    "bounds": bounds,
                    "viewBox": [max(1.0, bw), max(1.0, bh)],
                    "points": f"0,0 {bw},{bh}",
                    "border": {"style": "solid", "width": 1.0, "color": "#94A3B8"},
                })

            else:
                # AutoShape / TextBox: decouple visual shape + text per pptd.md spec
                fill_d = _extract_fill(shp.fill) if hasattr(shp, "fill") else None
                if fill_d:
                    elements.append({
                        "elementId": f"shape_{el_counter}",
                        "elementType": "shape",
                        "bounds": bounds,
                        "shapeName": _extract_prst_name(shp),
                        "fill": fill_d,
                    })
                if shp.has_text_frame and shp.text_frame.text.strip():
                    elements.append({
                        "elementId": f"text_{el_counter}",
                        "elementType": "text",
                        "bounds": bounds,
                        "content": _extract_text_content(shp.text_frame),
                    })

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

    pptd_obj = {
        "version": "v2",
        "title": pptx_path.stem,
        "size": [w_pt, h_pt],
        "theme": {"colors": discovered_colors},
        "pages": page_refs,
    }
    entry_path = target_dir / f"{pptx_path.stem}.pptd"
    entry_path.write_text(dump_yaml_clean(pptd_obj), encoding="utf-8")
    return entry_path
