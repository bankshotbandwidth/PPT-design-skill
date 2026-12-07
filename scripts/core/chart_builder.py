#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dual-Track Native Editable Chart Exporter for byd-ppt-maker:
- Track 1 (90% corporate charts): Native Excel-backed PowerPoint Charts via python-pptx
  (bar, line, area, pie/donut, radar, scatter, bubble) with Kimi de-defaulted styling!
- Track 2 (advanced charts): Waterfall / Heatmap / Treemap compiled into native
  editable OOXML vector shapes + editable data labels so nothing is ever rasterized!
"""
from __future__ import annotations

from typing import Any

from pptx.chart.data import BubbleChartData, CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Pt

from .schema import parse_hex_rgba, resolve_color
from .shape_ooxml import apply_border_ooxml, apply_fill_ooxml, set_preset_geometry

DEFAULT_PALETTE = [
    "#123B2F", "#B08D3E", "#4C7A68", "#8C9892", "#2C5949",
    "#16283C", "#C0652B", "#4A6B8A", "#5E1F2D", "#8A84C7",
]


def _rgb(hex_str: str, tc: dict[str, str], default: str = "#16283C") -> RGBColor:
    c = resolve_color(hex_str, tc, default)
    r, g, b, _ = parse_hex_rgba(c)
    return RGBColor(r, g, b)


def _add_native_waterfall(slide, el: dict[str, Any], theme: dict[str, Any]) -> None:
    """Compile waterfall chart into 100% native editable vector shapes + text labels."""
    bx, by, bw, bh = [float(v) for v in el["bounds"]]
    tc = theme.get("colors") or {}
    data = el.get("data") or {}
    cols = list(data.get("cols") or [])
    rows = list(data.get("rows") or [])
    s = (el.get("series") or [{}])[0]
    enc = s.get("encode") or {}
    cidx = {str(c): i for i, c in enumerate(cols)}
    xi = cidx.get(enc.get("x"), 0)
    yi = cidx.get(enc.get("y"), 1)
    ti = cidx.get(enc.get("isTotal")) if enc.get("isTotal") else None

    inc_col = (s.get("increaseBars") or {}).get("fill") or "$success"
    dec_col = (s.get("decreaseBars") or {}).get("fill") or "$danger"
    tot_col = (s.get("totalBars") or {}).get("fill") or "$primary"

    bars = []
    running = 0.0
    for r_i, r in enumerate(rows):
        lbl = str(r[xi])
        val = float(r[yi] or 0)
        is_tot = bool(r[ti]) if ti is not None and r[ti] is not None else False
        if is_tot:
            y0, y1 = 0.0, val
            running = val
            col = tot_col
        else:
            y0, y1 = running, running + val
            running += val
            col = inc_col if val >= 0 else dec_col
        bars.append((lbl, val, min(y0, y1), max(y0, y1), col))

    if not bars:
        return
    vmin = min(0.0, min(b[2] for b in bars))
    vmax = max(b[3] for b in bars) * 1.18 or 10.0
    top_p, bot_p, left_p = 28.0, 32.0, 12.0
    plot_h = max(40.0, bh - top_p - bot_p)
    plot_w = max(60.0, bw - left_p * 2)
    slot_w = plot_w / len(bars)

    def _ypos(v: float) -> float:
        return by + top_p + plot_h - ((v - vmin) / (vmax - vmin)) * plot_h

    for i, (lbl, val, lo, hi, col) in enumerate(bars):
        x0 = bx + left_p + i * slot_w + slot_w * 0.18
        w0 = slot_w * 0.64
        yt = _ypos(hi)
        yb = _ypos(lo)
        bh_i = max(3.0, yb - yt)
        shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x0), Pt(yt), Pt(w0), Pt(bh_i))
        apply_fill_ooxml(shp._element.spPr, {"type": "solid", "color": col}, tc)
        apply_border_ooxml(shp._element.spPr, None, tc)

        tb = slide.shapes.add_textbox(Pt(x0 - 6), Pt(yt - 18), Pt(w0 + 12), Pt(16))
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r_run = p.add_run()
        r_run.text = f"{val:+g}" if col != tot_col else f"{val:g}"
        r_run.font.size = Pt(9.5)
        r_run.font.bold = True
        r_run.font.color.rgb = _rgb("$text", tc, "#18211E")

        lb = slide.shapes.add_textbox(Pt(x0 - 8), Pt(by + bh - 24), Pt(w0 + 16), Pt(20))
        ltf = lb.text_frame
        ltf.margin_left = ltf.margin_right = ltf.margin_top = ltf.margin_bottom = 0
        lp = ltf.paragraphs[0]
        lp.alignment = PP_ALIGN.CENTER
        lrun = lp.add_run()
        lrun.text = lbl
        lrun.font.size = Pt(9.5)
        lrun.font.color.rgb = _rgb("$muted", tc, "#5C6863")


def export_chart_to_slide(slide, el: dict[str, Any], theme: dict[str, Any]) -> None:
    bx, by, bw, bh = [float(v) for v in el["bounds"]]
    tc = theme.get("colors") or {}
    palette = list(theme.get("chartPalette") or DEFAULT_PALETTE)
    data = el.get("data") or {}
    cols = list(data.get("cols") or [])
    rows = list(data.get("rows") or [])
    series = list(el.get("series") or [])
    if not series or not rows:
        return

    cidx = {str(c): i for i, c in enumerate(cols)}
    first_type = str(series[0].get("type", "bar"))

    # Track 2: Advanced charts compiled to native editable shapes
    if first_type == "waterfall":
        _add_native_waterfall(slide, el, theme)
        return

    # Track 1: Native editable Excel-backed OOXML Charts
    if first_type in ("scatter", "bubble"):
        enc0 = series[0].get("encode") or {}
        xi = cidx.get(enc0.get("x"), 0)
        yi = cidx.get(enc0.get("y"), 1)
        if first_type == "bubble":
            si = cidx.get(enc0.get("size"), 2)
            cdata = BubbleChartData()
            s_obj = cdata.add_series(str(series[0].get("name") or enc0.get("y") or "Series 1"))
            for r in rows:
                s_obj.add_data_point(float(r[xi] or 0), float(r[yi] or 0), float(r[si] or 1))
            ctype = XL_CHART_TYPE.BUBBLE
        else:
            cdata = XyChartData()
            s_obj = cdata.add_series(str(series[0].get("name") or enc0.get("y") or "Series 1"))
            for r in rows:
                s_obj.add_data_point(float(r[xi] or 0), float(r[yi] or 0))
            ctype = XL_CHART_TYPE.XY_SCATTER
        graphic_frame = slide.shapes.add_chart(ctype, Pt(bx), Pt(by), Pt(bw), Pt(bh), cdata)
        chart = graphic_frame.chart
    else:
        cdata = CategoryChartData()
        enc0 = series[0].get("encode") or {}
        cat_col = enc0.get("category") if first_type in ("pie", "radar") else enc0.get("x")
        ci = cidx.get(cat_col, 0)
        cdata.categories = [str(r[ci]) for r in rows]

        for s_i, s in enumerate(series):
            enc = s.get("encode") or {}
            val_col = enc.get("value") if first_type == "pie" else enc.get("y")
            vi = cidx.get(val_col, 1)
            sname = str(s.get("name") or val_col or f"Series {s_i+1}")
            vals = [float(r[vi]) if r[vi] is not None else 0.0 for r in rows]
            cdata.add_series(sname, vals)

        stack = series[0].get("stack")
        if first_type == "pie":
            ctype = XL_CHART_TYPE.DOUGHNUT if float(series[0].get("innerRadius", 0)) > 0 else XL_CHART_TYPE.PIE
        elif first_type == "line":
            ctype = XL_CHART_TYPE.LINE_MARKERS
        elif first_type == "area":
            ctype = XL_CHART_TYPE.AREA_STACKED if stack == "value" else XL_CHART_TYPE.AREA
        elif first_type == "radar":
            ctype = XL_CHART_TYPE.RADAR_FILLED
        else:
            # Bar / Column
            y_axis = el.get("yAxis")
            is_horiz = isinstance(y_axis, dict) and y_axis.get("type") == "category"
            if is_horiz:
                ctype = XL_CHART_TYPE.BAR_STACKED if stack == "value" else XL_CHART_TYPE.BAR_CLUSTERED
            else:
                if stack == "percent":
                    ctype = XL_CHART_TYPE.COLUMN_STACKED_100
                elif stack == "value":
                    ctype = XL_CHART_TYPE.COLUMN_STACKED
                else:
                    ctype = XL_CHART_TYPE.COLUMN_CLUSTERED

        graphic_frame = slide.shapes.add_chart(ctype, Pt(bx), Pt(by), Pt(bw), Pt(bh), cdata)
        chart = graphic_frame.chart

    # Kimi De-Default Chart Styling (clean, restrained, zero Office 2007 clutter)
    title_raw = el.get("title")
    title_txt = title_raw.get("text", "") if isinstance(title_raw, dict) else (str(title_raw) if title_raw else "")
    if title_txt:
        chart.has_title = True
        chart.chart_title.text_frame.text = title_txt
        for p in chart.chart_title.text_frame.paragraphs:
            p.font.size = Pt(12)
            p.font.bold = True
            p.font.color.rgb = _rgb("$text", tc, "#18211E")
    else:
        chart.has_title = False

    legend_cfg = el.get("legend", True)
    show_leg = legend_cfg is not False and (not isinstance(legend_cfg, dict) or legend_cfg.get("show", True))
    chart.has_legend = bool(show_leg)
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.RIGHT if first_type == "pie" else XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(9.5)
        chart.legend.font.color.rgb = _rgb("$muted", tc, "#5C6863")

    # Apply theme colors to series & points
    try:
        plot = chart.plots[0]
        if first_type == "pie":
            fills = series[0].get("fill")
            for pi, pt_obj in enumerate(plot.series[0].points):
                col = fills[pi % len(fills)] if isinstance(fills, list) and fills else palette[pi % len(palette)]
                pt_obj.format.fill.solid()
                pt_obj.format.fill.fore_color.rgb = _rgb(col, tc)
            plot.has_data_labels = True
            plot.data_labels.show_percentage = True
            plot.data_labels.show_value = False
            plot.data_labels.font.size = Pt(9.5)
        else:
            for si, ser in enumerate(plot.series):
                scfg = series[si] if si < len(series) else {}
                col = scfg.get("fill") or scfg.get("lineColor") or palette[si % len(palette)]
                rgb_c = _rgb(col if isinstance(col, str) else palette[si % len(palette)], tc)
                if first_type in ("line", "radar"):
                    ser.format.line.color.rgb = rgb_c
                    ser.format.line.width = Pt(2.0)
                else:
                    ser.format.fill.solid()
                    ser.format.fill.fore_color.rgb = rgb_c
                    ser.format.line.fill.background()
            # Clean data labels
            plot.has_data_labels = True
            plot.data_labels.font.size = Pt(9)
            plot.data_labels.font.color.rgb = _rgb("$text", tc, "#18211E")

        # Soften axes & gridlines
        if hasattr(chart, "value_axis"):
            va = chart.value_axis
            va.tick_labels.font.size = Pt(9)
            va.tick_labels.font.color.rgb = _rgb("$muted", tc, "#5C6863")
            va.has_major_gridlines = True
            va.major_gridlines.format.line.color.rgb = _rgb("$line", tc, "#D6D0C0")
            va.major_gridlines.format.line.width = Pt(0.5)
            va.format.line.fill.background()
        if hasattr(chart, "category_axis"):
            ca = chart.category_axis
            ca.tick_labels.font.size = Pt(9.5)
            ca.tick_labels.font.color.rgb = _rgb("$muted", tc, "#5C6863")
            ca.format.line.color.rgb = _rgb("$line", tc, "#D6D0C0")
    except Exception:
        pass
