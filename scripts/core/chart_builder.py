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

from copy import deepcopy
from typing import Any

from lxml import etree
from pptx.chart.data import BubbleChartData, CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Pt

from .schema import DEFAULT_CHART_PALETTE as DEFAULT_PALETTE, chart_hole_percent, parse_hex_rgba, resolve_color
from .schema import chart_order, waterfall_geometry, bar_label_color, chart_series_color, lower_line_labels, secondary_series, secondary_scale, show_combo_values
from .shape_ooxml import apply_border_ooxml, apply_fill_ooxml, clear_default_effects_ooxml, set_preset_geometry

def _parse_chart_highlight(el: dict[str, Any], scfg: dict[str, Any]) -> tuple[set[str], str | None, str, dict[str, str]]:
    """Parse Economist/Apple-style focus highlight config from chart or series dict."""
    hl_cats: set[str] = set()
    hl_color: str | None = el.get("highlight_color") or scfg.get("highlight_color")
    dim_color: str = str(el.get("dim_color") or scfg.get("dim_color") or "#CBD5E1")
    callouts: dict[str, str] = {}

    raw_cats = el.get("highlight_categories") or scfg.get("highlight_categories")
    if isinstance(raw_cats, list):
        hl_cats.update(str(c) for c in raw_cats if c is not None)
    elif isinstance(raw_cats, str) and raw_cats.strip():
        hl_cats.add(raw_cats.strip())

    hl_obj = el.get("highlight") or scfg.get("highlight")
    if isinstance(hl_obj, list):
        hl_cats.update(str(c) for c in hl_obj if c is not None)
    elif isinstance(hl_obj, str) and hl_obj.strip():
        hl_cats.add(hl_obj.strip())
    elif isinstance(hl_obj, dict):
        cats_v = hl_obj.get("categories") or hl_obj.get("category")
        if isinstance(cats_v, list):
            hl_cats.update(str(c) for c in cats_v if c is not None)
        elif isinstance(cats_v, str) and cats_v.strip():
            hl_cats.add(cats_v.strip())
        if hl_obj.get("color"):
            hl_color = str(hl_obj["color"])
        if hl_obj.get("dimColor") or hl_obj.get("dim_color"):
            dim_color = str(hl_obj.get("dimColor") or hl_obj.get("dim_color"))
        if isinstance(hl_obj.get("callouts"), dict):
            callouts.update({str(k): str(v) for k, v in hl_obj["callouts"].items()})
        if hl_obj.get("callout") and hl_cats:
            target_c = str(cats_v[-1]) if isinstance(cats_v, list) and cats_v else sorted(hl_cats)[-1]
            callouts.setdefault(target_c, str(hl_obj["callout"]))

    if isinstance(el.get("highlight_callouts"), dict):
        callouts.update({str(k): str(v) for k, v in el["highlight_callouts"].items()})
    if el.get("highlight_callout") and hl_cats:
        last_cat = str(raw_cats[-1]) if isinstance(raw_cats, list) and raw_cats else sorted(hl_cats)[-1]
        callouts.setdefault(last_cat, str(el["highlight_callout"]))

    return hl_cats, hl_color, dim_color, callouts


def _add_chart_callout_badge(
    slide,
    bx: float,
    by: float,
    bw: float,
    bh: float,
    cat_idx: int,
    total_cats: int,
    val: float,
    max_val: float,
    text: str,
    color_ref: str,
    tc: dict[str, str],
) -> None:
    """Add a 100% native editable pill callout badge + leader arrow above a highlighted bar."""
    left_p, right_p, top_p, bot_p = 44.0, 16.0, 34.0, 42.0
    plot_w = max(40.0, bw - left_p - right_p)
    plot_h = max(40.0, bh - top_p - bot_p)
    cx = bx + left_p + (cat_idx + 0.5) * (plot_w / max(1, total_cats))
    bar_top_y = by + top_p + plot_h * (1.0 - max(0.0, min(1.0, val / max(1e-6, max_val * 1.18))))

    est_w = max(62.0, min(148.0, len(text) * 9.0 + 20.0))
    pill_h = 20.0
    px = max(bx + 6.0, min(bx + bw - est_w - 6.0, cx - est_w / 2.0))
    py = max(by + 20.0, bar_top_y - 38.0)

    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(px), Pt(py), Pt(est_w), Pt(pill_h))
    clear_default_effects_ooxml(shp._element)
    set_preset_geometry(shp._element.spPr, "roundRect", [50000])
    apply_fill_ooxml(shp._element.spPr, {"type": "solid", "color": color_ref}, tc)
    apply_border_ooxml(shp._element.spPr, None, tc)

    tb = slide.shapes.add_textbox(Pt(px + 4), Pt(py), Pt(est_w - 8), Pt(pill_h))
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    run.font.size = Pt(9)
    run.font.bold = True
    run.font.color.rgb = RGBColor(255, 255, 255)

    # Short leader line down toward bar top
    if bar_top_y > py + pill_h + 6:
        conn = slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT,
            Pt(cx),
            Pt(py + pill_h + 1),
            Pt(cx),
            Pt(bar_top_y - 4),
        )
        clear_default_effects_ooxml(conn._element)
        apply_border_ooxml(conn._element.spPr, {"style": "solid", "width": 1.0, "color": color_ref}, tc, arrow=[None, "stealth"])


def _add_chart_target_line(
    slide,
    bx: float,
    by: float,
    bw: float,
    bh: float,
    target_val: float,
    y_min: float,
    y_max: float,
    label: str,
    color_ref: str,
    tc: dict[str, str],
    has_title: bool,
    has_legend: bool,
) -> None:
    """Add a 100% native editable dashed horizontal threshold line + right pill label."""
    left_p = 44.0
    right_p = 16.0
    top_p = 32.0 if has_title else 14.0
    bot_p = 46.0 if has_legend else 30.0
    plot_w = max(40.0, bw - left_p - right_p)
    plot_h = max(40.0, bh - top_p - bot_p)
    frac = max(0.0, min(1.0, (target_val - y_min) / max(1e-6, y_max - y_min)))
    ty = by + top_p + plot_h * (1.0 - frac)

    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT,
        Pt(bx + left_p),
        Pt(ty),
        Pt(bx + left_p + plot_w),
        Pt(ty),
    )
    clear_default_effects_ooxml(conn._element)
    apply_border_ooxml(conn._element.spPr, {"style": "dash", "width": 1.3, "color": color_ref}, tc)

    if label:
        lw = max(56.0, min(156.0, len(label) * 9.0 + 22.0))
        lh = 16.0
        lx = bx + left_p + plot_w - lw
        # Place target_line pill cleanly in the chart top-right header corridor so it NEVER collides with tall bar data labels
        ly = by + 4.0
        shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(lx), Pt(ly), Pt(lw), Pt(lh))
        clear_default_effects_ooxml(shp._element)
        set_preset_geometry(shp._element.spPr, "roundRect", [50000])
        apply_fill_ooxml(shp._element.spPr, {"type": "solid", "color": color_ref}, tc)
        apply_border_ooxml(shp._element.spPr, None, tc)
        tb = slide.shapes.add_textbox(Pt(lx + 4), Pt(ly), Pt(lw - 8), Pt(lh))
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = f"--- {label}"
        run.font.size = Pt(8.5)
        run.font.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)


def _add_chart_growth_bridge(
    slide,
    bx: float,
    by: float,
    bw: float,
    i1: int,
    i2: int,
    total_cats: int,
    label: str,
    color_ref: str,
    tc: dict[str, str],
) -> None:
    """Add a collision-free top-corridor native OOXML growth bracket + pill badge above the chart."""
    from .shape_ooxml import set_custom_svg_geometry

    left_p = 44.0
    right_p = 16.0
    plot_w = max(40.0, bw - left_p - right_p)
    x1 = bx + left_p + (i1 + 0.5) * (plot_w / max(1, total_cats))
    x2 = bx + left_p + (i2 + 0.5) * (plot_w / max(1, total_cats))
    lx_min, lx_max = min(x1, x2), max(x1, x2)
    span_w = max(4.0, lx_max - lx_min)
    top_y = by + 9.0
    leg_y = by + 23.0
    span_h = max(4.0, leg_y - top_y)

    # Native open <a:custGeom> bracket from (x1, leg_y) -> (x1, top_y) -> (x2, top_y) -> (x2, leg_y)
    shp_br = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(lx_min), Pt(top_y), Pt(span_w), Pt(span_h))
    clear_default_effects_ooxml(shp_br._element)
    p1x, p2x = x1 - lx_min, x2 - lx_min
    d_path = f"M {p1x:.2f} {span_h:.2f} L {p1x:.2f} 0 L {p2x:.2f} 0 L {p2x:.2f} {span_h:.2f}"
    set_custom_svg_geometry(shp_br._element.spPr, [span_w, span_h], d_path)
    apply_fill_ooxml(shp_br._element.spPr, None, tc)
    apply_border_ooxml(
        shp_br._element.spPr,
        {"style": "solid", "width": 1.3, "color": color_ref, "cap": "rnd", "join": "round"},
        tc,
        arrow=[None, "stealth"],
    )

    if label:
        gw = max(50.0, min(144.0, len(label) * 8.5 + 18.0))
        gh = 17.0
        gx = (x1 + x2) / 2.0 - gw / 2.0
        gy = max(by + 0.5, top_y - gh / 2.0)
        shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Pt(gx), Pt(gy), Pt(gw), Pt(gh))
        clear_default_effects_ooxml(shp._element)
        set_preset_geometry(shp._element.spPr, "roundRect", [50000])
        apply_fill_ooxml(shp._element.spPr, {"type": "solid", "color": color_ref}, tc)
        apply_border_ooxml(shp._element.spPr, None, tc)
        tb = slide.shapes.add_textbox(Pt(gx + 4), Pt(gy), Pt(gw - 8), Pt(gh))
        tf = tb.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = label
        run.font.size = Pt(9)
        run.font.bold = True
        run.font.color.rgb = RGBColor(255, 255, 255)


def _contrast_bar_labels(ser):
    """Override the white in-base labels only where the actual bar fill is light."""
    def color(node):
        rgb = node.find("/".join(map(qn, ("c:spPr", "a:solidFill", "a:srgbClr"))))
        return "#" + rgb.get("val") if rgb is not None else "#000000"

    base = color(ser)
    overrides = {int(pt.find(qn("c:idx")).get("val")): color(pt) for pt in ser.findall(qn("c:dPt"))}
    labels = etree.Element(qn("c:dLbls"))
    for pt in ser.find(qn("c:val")).iter(qn("c:pt")):
        idx = pt.get("idx")
        ink = bar_label_color(overrides.get(int(idx), base))
        if ink == "#FFFFFF":
            continue
        label = etree.SubElement(labels, qn("c:dLbl"))
        etree.SubElement(label, qn("c:idx"), val=idx)
        tx = etree.SubElement(label, qn("c:txPr"))
        etree.SubElement(tx, qn("a:bodyPr"))
        etree.SubElement(tx, qn("a:lstStyle"))
        para = etree.SubElement(etree.SubElement(tx, qn("a:p")), qn("a:pPr"))
        style = etree.SubElement(para, qn("a:defRPr"), sz="850", b="1")
        etree.SubElement(etree.SubElement(style, qn("a:solidFill")), qn("a:srgbClr"), val=ink[1:])
        etree.SubElement(label, qn("c:dLblPos"), val="inBase")
        etree.SubElement(label, qn("c:showVal"), val="1")
    if len(labels):
        ser.find(qn("c:cat")).addprevious(labels)


def _upgrade_to_dual_axis_combo_ooxml(
    chart,
    series: list[dict[str, Any]],
    lower_labels: set[tuple[int, int]],
    palette: list[str],
    tc: dict[str, str],
) -> None:
    """Convert a COLUMN_CLUSTERED OOXML chart with mixed bar+line series into a genuine native dual-axis combo chart."""
    c_ns = "http://schemas.openxmlformats.org/drawingml/2006/chart"
    a_ns = "http://schemas.openxmlformats.org/drawingml/2006/main"

    def _cq(tag: str) -> str:
        return f"{{{c_ns}}}{tag}"

    def _aq(tag: str) -> str:
        return f"{{{a_ns}}}{tag}"

    plotArea = chart._chartSpace.chart.plotArea
    barChart = plotArea.find(_cq("barChart"))
    if barChart is None:
        raise ValueError("组合图缺少柱形图组")
    all_sers = list(barChart.findall(_cq("ser")))
    line_indices = [i for i, s in enumerate(series) if s["type"] == "line"]
    if len(all_sers) != len(series) or not 0 < len(line_indices) < len(series):
        raise ValueError("组合图系列数量与源数据不一致")
    ax_ids = [el.get("val") for el in barChart.findall(_cq("axId"))]
    if len(ax_ids) < 2:
        raise ValueError("组合图缺少坐标轴")
    cat_ax_id, sec_val_ax_id = ax_ids[:2]
    right = {i for i in line_indices if secondary_series(series[i], True)}
    if len(right) == len(line_indices):
        sec_val_ax_id = "209900001"

    # Create <c:lineChart> right after <c:barChart>
    lineChart = etree.Element(_cq("lineChart"))
    etree.SubElement(lineChart, _cq("grouping"), val="standard")
    etree.SubElement(lineChart, _cq("varyColors"), val="0")

    for idx in line_indices:
        ser_el = all_sers[idx]
        barChart.remove(ser_el)
        # Apply crisp line stroke + circle marker styling
        scfg = series[idx]
        rgb_c = _rgb(chart_series_color(scfg, palette[idx % len(palette)]), tc)
        hex_v = f"{rgb_c[0]:02X}{rgb_c[1]:02X}{rgb_c[2]:02X}"

        for old_inv in list(ser_el.findall(_cq("invertIfNegative"))):
            ser_el.remove(old_inv)
        for old_dpt in list(ser_el.findall(_cq("dPt"))):
            ser_el.remove(old_dpt)
        for old_sp in list(ser_el.findall(_cq("spPr"))):
            ser_el.remove(old_sp)
        for old_mk in list(ser_el.findall(_cq("marker"))):
            ser_el.remove(old_mk)

        spPr = etree.Element(_cq("spPr"))
        ln = etree.SubElement(spPr, _aq("ln"), w="28575")  # 2.25pt
        sf = etree.SubElement(ln, _aq("solidFill"))
        etree.SubElement(sf, _aq("srgbClr"), val=hex_v)

        # Clean circle marker
        mk = etree.Element(_cq("marker"))
        etree.SubElement(mk, _cq("symbol"), val="circle")
        etree.SubElement(mk, _cq("size"), val="6")
        msp = etree.SubElement(mk, _cq("spPr"))
        msf = etree.SubElement(msp, _aq("solidFill"))
        etree.SubElement(msf, _aq("srgbClr"), val="FFFFFF")
        mln = etree.SubElement(msp, _aq("ln"), w="19050")
        mlsf = etree.SubElement(mln, _aq("solidFill"))
        etree.SubElement(mlsf, _aq("srgbClr"), val=hex_v)

        # OOXML CT_LineSer requires <c:spPr> and <c:marker> BEFORE <c:cat>/<c:val> so WPS/PowerPoint renders the connecting stroke!
        insert_pos = len(ser_el)
        for ci, child in enumerate(list(ser_el)):
            if child.tag in (_cq("dPt"), _cq("dLbls"), _cq("trendline"), _cq("errBars"), _cq("cat"), _cq("val"), _cq("smooth")):
                insert_pos = ci
                break
        ser_el.insert(insert_pos, spPr)
        ser_el.insert(insert_pos + 1, mk)
        below = sorted(point for i, point in lower_labels if i == idx)
        if below:
            labels = etree.Element(_cq("dLbls"))
            for point in below:
                label = etree.SubElement(labels, _cq("dLbl"))
                etree.SubElement(label, _cq("idx"), val=str(point))
                etree.SubElement(label, _cq("dLblPos"), val="b")
                etree.SubElement(label, _cq("showVal"), val="1")
            etree.SubElement(labels, _cq("dLblPos"), val="t")
            etree.SubElement(labels, _cq("showVal"), val="1")
            ser_el.insert(insert_pos + 2, labels)

        # Smooth line = 0 (crisp analytical segments, placed after <c:val> per CT_LineSer)
        for old_sm in list(ser_el.findall(_cq("smooth"))):
            ser_el.remove(old_sm)
        etree.SubElement(ser_el, _cq("smooth"), val="0")

        lineChart.append(ser_el)

    # Data labels on lineChart: positioned ABOVE points in crisp 9.5pt bold line accent color
    line_col_hex = "C0563E"
    if line_indices:
        scfg_first = series[line_indices[0]]
        l_rgb = _rgb(chart_series_color(scfg_first, palette[line_indices[0] % len(palette)]), tc)
        line_col_hex = f"{l_rgb[0]:02X}{l_rgb[1]:02X}{l_rgb[2]:02X}"

    dlbls = etree.SubElement(lineChart, _cq("dLbls"))
    tx_dl = etree.SubElement(dlbls, _cq("txPr"))
    etree.SubElement(tx_dl, _aq("bodyPr"))
    etree.SubElement(tx_dl, _aq("lstStyle"))
    p_dl = etree.SubElement(tx_dl, _aq("p"))
    pPr_dl = etree.SubElement(p_dl, _aq("pPr"))
    rPr_dl = etree.SubElement(pPr_dl, _aq("defRPr"), sz="950", b="1")
    sf_dl = etree.SubElement(rPr_dl, _aq("solidFill"))
    etree.SubElement(sf_dl, _aq("srgbClr"), val=line_col_hex)
    etree.SubElement(dlbls, _cq("dLblPos"), val="t")
    etree.SubElement(dlbls, _cq("showLegendKey"), val="0")
    etree.SubElement(dlbls, _cq("showVal"), val="1")
    etree.SubElement(dlbls, _cq("showCatName"), val="0")
    etree.SubElement(dlbls, _cq("showSerName"), val="0")
    etree.SubElement(dlbls, _cq("showPercent"), val="0")

    # Bar data labels: hide when dense (>=7 bars or >=5 bars with >=5-digit values) so values NEVER collide on x-axis;
    # otherwise place cleanly inside bar base (inBase) in crisp 8.5pt bold.
    bar_sers = list(barChart.findall(_cq("ser")))
    bar_val_texts: list[str] = []
    if bar_sers:
        for v_node in bar_sers[0].findall(f".//{_cq('val')}//{_cq('v')}"):
            if v_node.text:
                bar_val_texts.append(v_node.text.strip())
    show_bar_vals = "1" if show_combo_values(bar_val_texts) else "0"
    if show_bar_vals == "1":
        for ser in bar_sers:
            _contrast_bar_labels(ser)

    bar_dlbls = barChart.find(_cq("dLbls"))
    if bar_dlbls is not None:
        barChart.remove(bar_dlbls)
    bar_dlbls = etree.Element(_cq("dLbls"))
    b_tx = etree.SubElement(bar_dlbls, _cq("txPr"))
    etree.SubElement(b_tx, _aq("bodyPr"))
    etree.SubElement(b_tx, _aq("lstStyle"))
    b_p = etree.SubElement(b_tx, _aq("p"))
    b_pPr = etree.SubElement(b_p, _aq("pPr"))
    b_rPr = etree.SubElement(b_pPr, _aq("defRPr"), sz="850", b="1")
    b_sf = etree.SubElement(b_rPr, _aq("solidFill"))
    etree.SubElement(b_sf, _aq("srgbClr"), val="FFFFFF")
    etree.SubElement(bar_dlbls, _cq("dLblPos"), val="inBase")
    etree.SubElement(bar_dlbls, _cq("showLegendKey"), val="0")
    etree.SubElement(bar_dlbls, _cq("showVal"), val=show_bar_vals)
    etree.SubElement(bar_dlbls, _cq("showCatName"), val="0")
    etree.SubElement(bar_dlbls, _cq("showSerName"), val="0")
    etree.SubElement(bar_dlbls, _cq("showPercent"), val="0")
    # Insert bar_dlbls right before <c:gapWidth> or <c:axId>
    ins_idx = len(barChart)
    for k, ch in enumerate(list(barChart)):
        if ch.tag in (_cq("gapWidth"), _cq("overlap"), _cq("axId")):
            ins_idx = k
            break
    barChart.insert(ins_idx, bar_dlbls)

    etree.SubElement(lineChart, _cq("marker"), val="1")
    etree.SubElement(lineChart, _cq("smooth"), val="0")
    etree.SubElement(lineChart, _cq("axId"), val=cat_ax_id)
    etree.SubElement(lineChart, _cq("axId"), val=sec_val_ax_id)

    bar_pos = list(plotArea).index(barChart)
    plotArea.insert(bar_pos + 1, lineChart)

    if right and len(right) == len(line_indices):
        _right_axis(plotArea, cat_ax_id, sec_val_ax_id, tc)
    elif right:
        _split_line_axes(chart, series, tc, set(), right=right)


def _split_line_axes(chart, series, tc, lower_labels, *, right=None):
    """Keep native series, formulas and formatting, splitting only the axis groups."""
    if right is None:
        right = {i for i, item in enumerate(series) if secondary_series(item, False)}
    if not right or len(right) == len(series):
        return
    plot = chart._chartSpace.chart.plotArea
    left_group = plot.find(qn("c:lineChart"))
    right_group = deepcopy(left_group)
    axis_id = "209900001"
    for group, is_right in ((left_group, False), (right_group, True)):
        for i, item in enumerate(group.findall(qn("c:ser"))):
            index = int(item.find(qn("c:idx")).get("val"))
            if (index in right) != is_right:
                group.remove(item)
        labels = group.find(qn("c:dLbls"))
        if labels is not None:
            for index, point in sorted(lower_labels):
                if (index in right) == is_right:
                    label = etree.Element(qn("c:dLbl"))
                    etree.SubElement(label, qn("c:idx"), val=str(point))
                    etree.SubElement(label, qn("c:dLblPos"), val="b")
                    etree.SubElement(label, qn("c:showVal"), val="1")
                    labels.insert_element_before(label, "c:numFmt", "c:spPr", "c:txPr", "c:showVal")
            labels.insert_element_before(etree.Element(qn("c:dLblPos"), val="t"),
                                         "c:showLegendKey", "c:showVal")
    cat, value = right_group.findall(qn("c:axId"))
    value.set("val", axis_id)
    left_group.addnext(right_group)
    _right_axis(plot, cat.get("val"), axis_id, tc)


def _apply_secondary_scale(chart, scale):
    plot = chart._chartSpace.chart.plotArea
    axis = next((a for a in plot.findall(qn("c:valAx")) if a.find(qn("c:axPos")).get("val") == "r"), None)
    if axis is None:
        raise ValueError("Missing native secondary value axis")
    scaling = axis.find(qn("c:scaling"))
    etree.SubElement(scaling, qn("c:max"), val=f"{scale.high:.15g}")
    etree.SubElement(scaling, qn("c:min"), val=f"{scale.low:.15g}")
    axis.find(qn("c:axPos")).addnext(etree.Element(
        qn("c:numFmt"), formatCode=scale.format_code(ticks=True), sourceLinked="0"))
    etree.SubElement(axis, qn("c:majorUnit"), val=f"{(scale.high - scale.low) / 4:.15g}")
    axis_id = axis.find(qn("c:axId")).get("val")
    for group in plot.findall(qn("c:lineChart")):
        if axis_id not in {x.get("val") for x in group.findall(qn("c:axId"))}:
            continue
        for labels in group.iter(qn("c:dLbls")):
            for old in labels.findall(qn("c:numFmt")):
                labels.remove(old)
            fmt = etree.Element(qn("c:numFmt"), formatCode=scale.format_code(), sourceLinked="0")
            index = sum(node.tag in (qn("c:dLbl"), qn("c:delete")) for node in labels)
            labels.insert(index, fmt)


def _right_axis(plotArea, cat_ax_id, sec_val_ax_id, tc):
    def _cq(tag):
        return qn("c:" + tag)

    def _aq(tag):
        return qn("a:" + tag)

    muted_rgb = _rgb("$muted", tc, "#5C6863")
    muted_hex = f"{muted_rgb[0]:02X}{muted_rgb[1]:02X}{muted_rgb[2]:02X}"
    secAx = etree.Element(_cq("valAx"))
    etree.SubElement(secAx, _cq("axId"), val=sec_val_ax_id)
    scaling = etree.SubElement(secAx, _cq("scaling"))
    etree.SubElement(scaling, _cq("orientation"), val="minMax")
    etree.SubElement(secAx, _cq("delete"), val="0")
    etree.SubElement(secAx, _cq("axPos"), val="r")
    etree.SubElement(secAx, _cq("majorTickMark"), val="none")
    etree.SubElement(secAx, _cq("minorTickMark"), val="none")
    etree.SubElement(secAx, _cq("tickLblPos"), val="nextTo")
    sp_ax = etree.SubElement(secAx, _cq("spPr"))
    ln_ax = etree.SubElement(sp_ax, _aq("ln"))
    etree.SubElement(ln_ax, _aq("noFill"))
    txPr = etree.SubElement(secAx, _cq("txPr"))
    etree.SubElement(txPr, _aq("bodyPr"))
    etree.SubElement(txPr, _aq("lstStyle"))
    p_el = etree.SubElement(txPr, _aq("p"))
    pPr = etree.SubElement(p_el, _aq("pPr"))
    defRPr = etree.SubElement(pPr, _aq("defRPr"), sz="900")
    tsf = etree.SubElement(defRPr, _aq("solidFill"))
    etree.SubElement(tsf, _aq("srgbClr"), val=muted_hex)
    etree.SubElement(secAx, _cq("crossAx"), val=cat_ax_id)
    etree.SubElement(secAx, _cq("crosses"), val="max")
    etree.SubElement(secAx, _cq("crossBetween"), val="between")
    plotArea.find(qn("c:valAx")).addnext(secAx)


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
    inc_col = (s.get("increaseBars") or {}).get("fill") or "$success"
    dec_col = (s.get("decreaseBars") or {}).get("fill") or "$danger"
    tot_col = (s.get("totalBars") or {}).get("fill") or "$primary"

    bars, vmin, vmax = waterfall_geometry(el)
    top_p, bot_p, left_p = 28.0, 32.0, 12.0
    plot_h = max(40.0, bh - top_p - bot_p)
    plot_w = max(60.0, bw - left_p * 2)
    slot_w = plot_w / len(bars)

    def _ypos(v: float) -> float:
        return by + top_p + plot_h - ((v - vmin) / (vmax - vmin)) * plot_h

    for i, val, lo, hi, is_total in bars:
        lbl = str(rows[i][xi])
        col = tot_col if is_total else inc_col if val >= 0 else dec_col
        x0 = bx + left_p + i * slot_w + slot_w * 0.18
        w0 = slot_w * 0.64
        yt = _ypos(hi)
        yb = _ypos(lo)
        bh_i = max(3.0, yb - yt)
        shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x0), Pt(yt), Pt(w0), Pt(bh_i))
        clear_default_effects_ooxml(shp._element)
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
    el = chart_order(el)
    series = el["series"]
    first_type = str(series[0].get("type", "bar"))

    # Track 2: Advanced charts compiled to native editable shapes
    if first_type == "waterfall":
        _add_native_waterfall(slide, el, theme)
        return

    # Track 1: Native editable Excel-backed OOXML Charts
    def _safe_float(v: Any, default: float = 0.0) -> float:
        try:
            return float(v) if v is not None and str(v).strip() != "" else default
        except (ValueError, TypeError):
            return default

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

    if first_type in ("scatter", "bubble"):
        if first_type == "bubble":
            cdata = BubbleChartData()
            for s_i, s in enumerate(series):
                enc = s.get("encode") or {}
                xi = cidx.get(enc.get("x"), 0)
                yi = cidx.get(enc.get("y"), 1)
                si = cidx.get(enc.get("size"), 2)
                s_obj = cdata.add_series(str(s.get("name") or enc.get("y") or f"Series {s_i+1}"))
                for r in rows:
                    if xi < len(r) and yi < len(r):
                        sv = _safe_float(r[si], 1.0) if si < len(r) else 1.0
                        s_obj.add_data_point(_safe_float(r[xi], 0.0), _safe_float(r[yi], 0.0), sv)
            ctype = XL_CHART_TYPE.BUBBLE
        else:
            cdata = XyChartData()
            for s_i, s in enumerate(series):
                enc = s.get("encode") or {}
                xi = cidx.get(enc.get("x"), 0)
                yi = cidx.get(enc.get("y"), 1)
                s_obj = cdata.add_series(str(s.get("name") or enc.get("y") or f"Series {s_i+1}"))
                for r in rows:
                    if xi < len(r) and yi < len(r):
                        s_obj.add_data_point(_safe_float(r[xi], 0.0), _safe_float(r[yi], 0.0))
            ctype = XL_CHART_TYPE.XY_SCATTER
        gb_raw = el.get("growth_bridge") or el.get("growthBridge")
        gb_cfg = gb_raw if isinstance(gb_raw, dict) else None
        chart_by = by + 24.0 if gb_cfg else by
        chart_bh = max(80.0, bh - 24.0) if gb_cfg else bh
        graphic_frame = slide.shapes.add_chart(ctype, Pt(bx), Pt(chart_by), Pt(bw), Pt(chart_bh), cdata)
        chart = graphic_frame.chart
    else:
        cdata = CategoryChartData()
        enc0 = series[0].get("encode") or {}
        y_axis = el.get("yAxis")
        is_horiz = (first_type == "bar") and isinstance(y_axis, dict) and y_axis.get("type") == "category"
        if first_type in ("pie", "radar"):
            cat_col = enc0.get("category")
            ci = cidx.get(cat_col, 0)
            val_key = "value" if first_type == "pie" else "y"
        elif is_horiz:
            x_idx0 = cidx.get(enc0.get("x"), 0)
            y_idx0 = cidx.get(enc0.get("y"), 1)
            if _col_is_numeric(x_idx0) and not _col_is_numeric(y_idx0):
                ci = y_idx0
                val_key = "x"
            else:
                ci = cidx.get(enc0.get("x") or enc0.get("y"), 0)
                val_key = "y"
        else:
            cat_col = enc0.get("x")
            ci = cidx.get(cat_col, 0)
            val_key = "y"
        default_vi = 1 if ci == 0 else 0
        cdata.categories = [str(r[ci]) if ci < len(r) else "" for r in rows]

        for s_i, s in enumerate(series):
            enc = s.get("encode") or {}
            val_col = enc.get(val_key)
            vi = cidx.get(val_col, default_vi)
            sname = str(s.get("name") or val_col or f"Series {s_i+1}")
            vals = [float(r[vi]) if vi < len(r) and r[vi] is not None else None for r in rows]
            cdata.add_series(sname, vals)

        stack = series[0].get("stack")
        if first_type == "pie":
            ctype = XL_CHART_TYPE.DOUGHNUT if chart_hole_percent(series[0]) > 0 else XL_CHART_TYPE.PIE
        elif first_type == "line":
            ctype = XL_CHART_TYPE.LINE_MARKERS
        elif first_type == "area":
            ctype = {"percent": XL_CHART_TYPE.AREA_STACKED_100, "value": XL_CHART_TYPE.AREA_STACKED}.get(stack, XL_CHART_TYPE.AREA)
        elif first_type == "radar":
            ctype = XL_CHART_TYPE.RADAR_MARKERS
        else:
            # Bar / Column
            if is_horiz:
                ctype = {"percent": XL_CHART_TYPE.BAR_STACKED_100, "value": XL_CHART_TYPE.BAR_STACKED}.get(stack, XL_CHART_TYPE.BAR_CLUSTERED)
            else:
                if stack == "percent":
                    ctype = XL_CHART_TYPE.COLUMN_STACKED_100
                elif stack == "value":
                    ctype = XL_CHART_TYPE.COLUMN_STACKED
                else:
                    ctype = XL_CHART_TYPE.COLUMN_CLUSTERED

        gb_raw = el.get("growth_bridge") or el.get("growthBridge")
        gb_cfg = gb_raw if isinstance(gb_raw, dict) else None
        chart_by = by + 24.0 if gb_cfg else by
        chart_bh = max(80.0, bh - 24.0) if gb_cfg else bh
        graphic_frame = slide.shapes.add_chart(ctype, Pt(bx), Pt(chart_by), Pt(bw), Pt(chart_bh), cdata)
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

    if first_type == "pie" and chart_hole_percent(series[0]):
        hole = chart._element.xpath(".//c:doughnutChart/c:holeSize")[0]
        hole.set("val", str(chart_hole_percent(series[0])))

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
            enc0 = series[0].get("encode") or {}
            cat_col = enc0.get("category") if first_type in ("pie", "radar") else enc0.get("x")
            ci_cat = cidx.get(cat_col, 0)
            cat_labels = [str(r[ci_cat]) for r in rows]
            hl_cats, hl_col_ref, dim_col_ref, hl_callouts = _parse_chart_highlight(el, series[0])

            for si, ser in enumerate(plot.series):
                scfg = series[si] if si < len(series) else {}
                col = scfg.get("fill") or scfg.get("lineColor") or palette[si % len(palette)]
                base_col_ref = col if isinstance(col, str) else palette[si % len(palette)]
                rgb_c = _rgb(base_col_ref, tc)
                if first_type in ("line", "radar"):
                    ser.format.fill.background()
                    ser.format.line.color.rgb = rgb_c
                    ser.format.line.width = Pt(2.0)
                    # Strip Office 2007 3D beveled diamond/red-square default markers in WPS:
                    # explicitly inject crisp flat circle marker with matching stroke & zero effects
                    ser_el = ser._element
                    hex_v = f"{rgb_c[0]:02X}{rgb_c[1]:02X}{rgb_c[2]:02X}"
                    for old_mk in list(ser_el.findall(qn("c:marker"))):
                        ser_el.remove(old_mk)
                    mk = etree.Element(qn("c:marker"))
                    etree.SubElement(mk, qn("c:symbol"), val="circle")
                    etree.SubElement(mk, qn("c:size"), val="5" if first_type == "radar" else "6")
                    msp = etree.SubElement(mk, qn("c:spPr"))
                    msf = etree.SubElement(msp, qn("a:solidFill"))
                    etree.SubElement(msf, qn("a:srgbClr"), val="FFFFFF")
                    mln = etree.SubElement(msp, qn("a:ln"), w="19050")
                    mlsf = etree.SubElement(mln, qn("a:solidFill"))
                    etree.SubElement(mlsf, qn("a:srgbClr"), val=hex_v)
                    etree.SubElement(msp, qn("a:effectLst"))
                    # Insert <c:marker> after <c:spPr> and before <c:cat>/<c:val>
                    ins_idx = len(ser_el)
                    for ci, ch in enumerate(list(ser_el)):
                        if ch.tag in (qn("c:dPt"), qn("c:dLbls"), qn("c:trendline"), qn("c:errBars"), qn("c:cat"), qn("c:val"), qn("c:smooth")):
                            ins_idx = ci
                            break
                    ser_el.insert(ins_idx, mk)
                    # Ensure series spPr has empty <a:effectLst/> to kill implicit 3D shadow in WPS
                    sp_pr = ser_el.find(qn("c:spPr"))
                    if sp_pr is not None and sp_pr.find(qn("a:effectLst")) is None:
                        etree.SubElement(sp_pr, qn("a:effectLst"))
                elif first_type == "bar" and hl_cats:
                    hl_rgb = _rgb(hl_col_ref or base_col_ref, tc)
                    dim_rgb = _rgb(dim_col_ref, tc, "#CBD5E1")
                    ser.format.fill.solid()
                    ser.format.fill.fore_color.rgb = dim_rgb
                    ser.format.line.fill.background()
                    for pi, pt_obj in enumerate(ser.points):
                        is_hl = pi < len(cat_labels) and cat_labels[pi] in hl_cats
                        pt_obj.format.fill.solid()
                        pt_obj.format.fill.fore_color.rgb = hl_rgb if is_hl else dim_rgb
                        pt_obj.format.line.fill.background()
                else:
                    ser.format.fill.solid()
                    ser.format.fill.fore_color.rgb = rgb_c
                    ser.format.line.fill.background()
            # Clean data labels (disabled on radar charts so vertex numbers never collide with 5-axis category labels)
            if first_type == "radar":
                plot.has_data_labels = False
            elif first_type not in ("scatter", "bubble"):
                plot.has_data_labels = True
                plot.data_labels.font.size = Pt(9)
                plot.data_labels.font.color.rgb = _rgb("$text", tc, "#18211E")

        # Strip Office 2007 beveled 3D chart style (c14:style val="118" / c:style val="18") for crisp flat WPS rendering
        cs_el = chart._chartSpace
        for ac in list(cs_el.findall("{http://schemas.openxmlformats.org/markup-compatibility/2006}AlternateContent")):
            if ac.find(".//{http://schemas.microsoft.com/office/drawing/2007/8/2/chart}style") is not None or ac.find(".//" + qn("c:style")) is not None:
                cs_el.remove(ac)
        for old_st in list(cs_el.findall(qn("c:style"))):
            cs_el.remove(old_st)
        st_el = etree.Element(qn("c:style"), val="2")
        chart_node = cs_el.find(qn("c:chart"))
        if chart_node is not None:
            cs_el.insert(list(cs_el).index(chart_node), st_el)

        # Soften axes & gridlines
        is_horiz_c = isinstance(el.get("yAxis"), dict) and el["yAxis"].get("type") == "category"
        if first_type != "pie" and hasattr(chart, "value_axis"):
            va = chart.value_axis
            va.tick_labels.font.size = Pt(9)
            va.tick_labels.font.color.rgb = _rgb("$muted", tc, "#5C6863")
            va.has_major_gridlines = True
            va.major_gridlines.format.line.color.rgb = _rgb("$line", tc, "#D6D0C0")
            va.major_gridlines.format.line.width = Pt(0.5)
            va.format.line.fill.background()
            if first_type == "radar":
                # Hide cluttered radial 0/20/40/60/80/100 numeric labels that collide with top axis category label in WPS
                va.tick_label_position = XL_TICK_LABEL_POSITION.NONE
            else:
                # Honor explicit axis bounds if provided; enforce honest zero baseline on non-negative bar/area charts
                # so Office/WPS/LibreOffice never auto-crops narrow ranges (e.g. 92~99 -> 86~100).
                val_axis_cfg = el.get("xAxis") if is_horiz_c else el.get("yAxis")
                exp_min = val_axis_cfg.get("min") if isinstance(val_axis_cfg, dict) else None
                exp_max = val_axis_cfg.get("max") if isinstance(val_axis_cfg, dict) else None
                if exp_min is not None:
                    try:
                        va.minimum_scale = float(exp_min)
                    except (ValueError, TypeError):
                        pass
                elif first_type in ("bar", "area"):
                    prim_vals: list[float] = []
                    for scfg in series:
                        st_t = str(scfg.get("type", first_type))
                        if st_t not in ("bar", "area"):
                            continue
                        enc = scfg.get("encode") or {}
                        vk = enc.get("x") if is_horiz_c else enc.get("y")
                        vi = cidx.get(vk, 1)
                        for r in rows:
                            if vi < len(r) and r[vi] is not None:
                                try:
                                    prim_vals.append(float(r[vi]))
                                except (ValueError, TypeError):
                                    pass
                    if prim_vals and min(prim_vals) >= 0.0:
                        va.minimum_scale = 0.0
                if exp_max is not None:
                    try:
                        va.maximum_scale = float(exp_max)
                    except (ValueError, TypeError):
                        pass
        if first_type not in ("pie", "scatter", "bubble") and hasattr(chart, "category_axis"):
            ca = chart.category_axis
            ca.tick_labels.font.size = Pt(9.5)
            ca.tick_labels.font.color.rgb = _rgb("$muted", tc, "#5C6863")
            ca.format.line.color.rgb = _rgb("$line", tc, "#D6D0C0")
            if first_type == "radar":
                ca.has_major_gridlines = True
                ca.major_gridlines.format.line.color.rgb = _rgb("$line", tc, "#D6D0C0")
                ca.major_gridlines.format.line.width = Pt(0.5)

        # Upgrade mixed bar + line series into genuine native dual-axis combo chart
        series_types = {str(s.get("type", "bar")) for s in series}
        if "bar" in series_types and "line" in series_types:
            _upgrade_to_dual_axis_combo_ooxml(chart, series, lower_line_labels(el), palette, tc)

        elif series_types == {"line"}:
            _split_line_axes(chart, series, tc, lower_line_labels(el))

        # Optional native target_line dashed benchmark + growth_bridge top-corridor bracket
        if first_type in ("bar", "line", "area") and not is_horiz_c:
            tl_cfg = el.get("target_line") or el.get("targetLine")
            gb_cfg2 = el.get("growth_bridge") or el.get("growthBridge")
            if isinstance(tl_cfg, dict) and tl_cfg.get("value") is not None:
                try:
                    t_val = float(tl_cfg["value"])
                    yi0 = cidx.get((series[0].get("encode") or {}).get("y"), 1)
                    vals_p = [float(r[yi0]) for r in rows if yi0 < len(r) and r[yi0] is not None]
                    y_min = min(0.0, min(vals_p) if vals_p else 0.0)
                    y_max = max(max(vals_p) if vals_p else 10.0, t_val) * 1.15
                    if first_type != "pie" and hasattr(chart, "value_axis"):
                        chart.value_axis.minimum_scale = y_min
                        chart.value_axis.maximum_scale = y_max
                    _add_chart_target_line(
                        slide,
                        bx,
                        by + (24.0 if isinstance(gb_cfg2, dict) else 0.0),
                        bw,
                        max(80.0, bh - (24.0 if isinstance(gb_cfg2, dict) else 0.0)),
                        t_val,
                        y_min,
                        y_max,
                        str(tl_cfg.get("label") or f"目标 {t_val:g}"),
                        str(tl_cfg.get("color") or "$danger"),
                        tc,
                        has_title=bool(title_txt),
                        has_legend=bool(show_leg),
                    )
                except (ValueError, TypeError):
                    pass

            if isinstance(gb_cfg2, dict) and len(cat_labels) >= 2:
                f_cat = str(gb_cfg2.get("from", cat_labels[0]))
                t_cat = str(gb_cfg2.get("to", cat_labels[-1]))
                if f_cat in cat_labels and t_cat in cat_labels:
                    i1, i2 = cat_labels.index(f_cat), cat_labels.index(t_cat)
                    gb_lbl = str(gb_cfg2.get("label") or "").strip()
                    if not gb_lbl:
                        yi0 = cidx.get((series[0].get("encode") or {}).get("y"), 1)
                        try:
                            v1, v2 = float(rows[i1][yi0]), float(rows[i2][yi0])
                            if v1 != 0:
                                gb_lbl = f"{(v2 - v1) / abs(v1) * 100.0:+.1f}%"
                        except (ValueError, TypeError, IndexError):
                            gb_lbl = "增长"
                    _add_chart_growth_bridge(
                        slide,
                        bx,
                        by,
                        bw,
                        i1,
                        i2,
                        len(cat_labels),
                        gb_lbl,
                        str(gb_cfg2.get("color") or "$accent"),
                        tc,
                    )
    except (KeyError, AttributeError, TypeError, ValueError, IndexError) as exc:
        raise ValueError(f"Chart {el.get('elementId', '')} ({first_type}) could not be formatted: {exc}") from exc

    for name in ("a:rPr", "a:defRPr", "a:endParaRPr"):
        for node in chart._element.iter(qn(name)):
            for tag in ("a:latin", "a:ea"):
                for child in node.findall(qn(tag)):
                    node.remove(child)
            etree.SubElement(node, qn("a:latin"), typeface="Arial")
            etree.SubElement(node, qn("a:ea"), typeface="微软雅黑")

    # Axis fidelity is data, not optional styling. Fail before publishing a misleading chart.
    if first_type in ("bar", "line") and any(s.get("type") == "line" for s in series):
        scale = secondary_scale(el)
        if scale:
            _apply_secondary_scale(chart, scale)
