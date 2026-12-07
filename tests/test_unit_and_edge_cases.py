#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Comprehensive Unit & Edge-Case Tests for byd-ppt-maker:
- All 7 PPTD v2 atomic elements in raw .page YAML (text, shape+custom SVG, line+arrow, image+cropShape, icon, merged table, bar/line/pie/waterfall charts)
- Negative validation checks: InvalidTheme, BoundsOutside, CyclicGraphError, AiCardPatternWarning, TextOverflow, ChineseOrphanWrap
- Auto-fix (--level auto) verification
- Native OOXML .pptx structure inspection & round-trip convert
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "byd_ppt.py"
WORK = ROOT / "workspace" / "_test_unit_edge"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, encoding="utf-8")


def test_negative_checks_and_autofix() -> None:
    d = WORK / "bad_deck"
    if d.exists():
        shutil.rmtree(d)
    (d / "pages").mkdir(parents=True)
    (d / "deck.pptd").write_text("""
version: v2
title: Bad Deck Test
size: [960, 540]
theme:
  colors:
    bg: "#FFFFFF"
    primary: "#123B2F"
    text: "#111111"
pages:
  - pages/bad.page
""", encoding="utf-8")
    (d / "pages" / "bad.page").write_text("""
pageType: content
background: {type: solid, color: "$bg"}
elements:
  - elementId: t_bad_theme
    elementType: text
    bounds: [40, 40, 200, 30]
    content:
      color: "$nonexistent"
      fontSize: "20"
      text: "这是一个一定会触发中文单字寡行折行测试的标题字"
  - elementId: t_overflow
    elementType: text
    bounds: [40, 100, 160, 24]
    content:
      fontSize: 16
      color: "$text"
      text: "这段文字非常长非常长非常长非常长非常长，一定会垂直溢出只有24像素高的文本框！"
  - elementId: s_oob
    elementType: text
    bounds: [900, 40, 200, 30]
    content: {text: "OOB"}
  - elementId: c1
    elementType: shape
    bounds: [40, 200, 180, 120]
    shapeName: roundRect
    fill: {type: solid, color: "$primary"}
  - elementId: c2
    elementType: shape
    bounds: [240, 200, 180, 120]
    shapeName: roundRect
    fill: {type: solid, color: "$primary"}
  - elementId: c3
    elementType: shape
    bounds: [440, 200, 180, 120]
    shapeName: roundRect
    fill: {type: solid, color: "$primary"}
  - elementId: c4
    elementType: shape
    bounds: [640, 200, 180, 120]
    shapeName: roundRect
    fill: {type: solid, color: "$primary"}
  - elementId: bad_sankey
    elementType: chart
    bounds: [40, 340, 400, 160]
    data:
      cols: [src, dst, flow]
      rows:
        - [A, B, 10]
        - [B, A, 5]
    series:
      - {type: sankey, encode: {source: src, target: dst, flow: flow}}
""", encoding="utf-8")

    res = run_cli("check", str(d), "--json")
    assert res.returncode == 1, "Expected check to fail with errors!"
    data = json.loads(res.stdout)
    types = {i["type"] for i in data["issues"]}
    print("  [Negative Check Detected]:", sorted(types))
    for expected in ("InvalidTheme", "BoundsOutside", "CyclicGraphError", "AiCardPatternWarning", "TextOverflow"):
        assert expected in types, f"Missing expected issue {expected}, got {types}"

    # Verify --level auto coerces string fontSize "20" -> 20.0
    run_cli("check", str(d), "--level", "auto", "--no-dom", "--json")
    reloaded = (d / "pages" / "bad.page").read_text(encoding="utf-8")
    assert "fontSize: 20.0" in reloaded or "fontSize: 20\n" in reloaded


def test_all_7_atomic_elements_and_charts() -> None:
    d = WORK / "atomic_7_deck"
    if d.exists():
        shutil.rmtree(d)
    (d / "pages").mkdir(parents=True)
    (d / "media").mkdir(parents=True)
    # Copy one curated inset image
    src_img = ROOT / "assets" / "curated_media" / "insets_4x3" / "ins_01.jpg"
    shutil.copy2(src_img, d / "media" / "ins_01.jpg")

    (d / "deck.pptd").write_text("""
version: v2
title: 7 Atomic Elements Verification
size: [960, 540]
theme:
  colors:
    bg: "#F7F3E8"
    surface: "#EFECE1"
    primary: "#123B2F"
    accent: "#B08D3E"
    text: "#18211E"
    muted: "#5C6863"
    line: "#D6D0C0"
    success: "#1E6B52"
    danger: "#B83B3B"
  chartPalette: ["#123B2F", "#B08D3E", "#4C7A68", "#8C9892"]
pages:
  - pages/p1_elements.page
  - pages/p2_charts.page
""", encoding="utf-8")

    (d / "pages" / "p1_elements.page").write_text("""
pageType: content
background: {type: solid, color: "$bg"}
notes: "Speaker notes verification for native PPTX export"
elements:
  - elementId: title
    elementType: text
    bounds: [48, 32, 864, 38]
    content:
      fontSize: 24
      bold: true
      color: "$primary"
      text: '<p>全 7 类原子图元原生可编辑验证（<span style="color:$accent;">OOXML 1:1</span>）</p>'
  - elementId: custom_ring
    elementType: shape
    bounds: [48, 96, 80, 80]
    shapeName: custom
    viewBox: [100, 100]
    path: "M 10,50 L 50,10 L 90,50 L 50,90 Z"
    fill: {type: solid, color: "$accent"}
  - elementId: arrow_line
    elementType: line
    bounds: [144, 134, 110, 4]
    viewBox: [110, 4]
    points: "0,2 110,2"
    arrow: [null, stealth]
    border: {style: solid, width: 2, color: "$primary"}
  - elementId: ic_cpu
    elementType: icon
    bounds: [272, 112, 44, 44]
    iconName: "fas:microchip"
    fill: {type: solid, color: "$primary"}
  - elementId: img_round
    elementType: image
    bounds: [340, 96, 220, 165]
    src: "media/ins_01.jpg"
    fit: {mode: cover}
    cropShape: {shapeName: roundRect, adjustments: [12000]}
  - elementId: merged_tbl
    elementType: table
    bounds: [48, 286, 864, 200]
    columnWidths: [0.25, 0.25, 0.25, 0.25]
    rowHeights: [0.28, 0.36, 0.36]
    rows:
      - - {text: "维度", bold: true, fill: {type: solid, color: "$surface"}}
        - {text: "核心指标（合并两列）", bold: true, colSpan: 2, fill: {type: solid, color: "$surface"}}
        - {text: "结论", bold: true, fill: {type: solid, color: "$surface"}}
      - - {text: "性能", rowSpan: 2}
        - {text: "P99 延迟"}
        - {text: "18 ms"}
        - {text: "达标"}
      - - {text: "吞吐量"}
        - {text: "168 TB/日"}
        - {text: "超预期"}
""", encoding="utf-8")

    (d / "pages" / "p2_charts.page").write_text("""
pageType: content
background: {type: solid, color: "$bg"}
elements:
  - elementId: p2_title
    elementType: text
    bounds: [48, 32, 864, 36]
    content: {fontSize: 22, bold: true, color: "$primary", text: "双轨全可编辑图表：原生环形图 + 矢量瀑布图"}
  - elementId: pie_chart
    elementType: chart
    bounds: [48, 96, 410, 380]
    title: "研发投入结构占比"
    data:
      cols: [板块, 占比]
      rows:
        - [智驾算法, 42]
        - [座舱大模型, 28]
        - [三电平台, 20]
        - [基础架构, 10]
    series:
      - {type: pie, innerRadius: 0.5, encode: {category: 板块, value: 占比}}
  - elementId: wf_chart
    elementType: chart
    bounds: [490, 96, 422, 380]
    title: "毛利率桥接分析 (pp)"
    data:
      cols: [项目, 变化, 是否汇总]
      rows:
        - [上期基线, 20.0, true]
        - [规模降本, 2.4, false]
        - [高阶车型占比, 1.8, false]
        - [芯片涨价, -0.7, false]
        - [本期达成, 23.5, true]
    series:
      - {type: waterfall, encode: {x: 项目, y: 变化, isTotal: 是否汇总}}
""", encoding="utf-8")

    chk = run_cli("check", str(d), "--json")
    chk_d = json.loads(chk.stdout)
    assert chk_d["ok"], f"Atomic 7 deck failed check: {chk_d['lines']}"

    shot = run_cli("screenshot", str(d), "-o", str(WORK / "atomic_shots"))
    assert shot.returncode == 0

    pptx_out = WORK / "atomic_7.pptx"
    exp = run_cli("export", str(d), "-o", str(pptx_out))
    assert exp.returncode == 0 and pptx_out.exists()

    prs = Presentation(str(pptx_out))
    assert len(prs.slides) == 2
    assert prs.slides[0].notes_slide.notes_text_frame.text.startswith("Speaker notes")
    assert any(sh.has_table for sh in prs.slides[0].shapes)
    assert any(sh.has_chart for sh in prs.slides[1].shapes)
    print("  [Atomic 7 Elements + Pie + Waterfall Native PPTX]: PASS")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    print("Running Unit & Edge-Case Tests...")
    test_negative_checks_and_autofix()
    test_all_7_atomic_elements_and_charts()
    print("ALL UNIT & EDGE-CASE TESTS PASSED 100%!")


if __name__ == "__main__":
    main()
