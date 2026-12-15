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
import os
import shutil
import subprocess
import sys
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "byd_ppt.py"
_DEFAULT_WORK = ROOT / "workspace" / "_test_unit_edge"
WORK = (
    ROOT / "workspace" / f"_test_unit_edge_run_{os.getpid()}"
    if (_DEFAULT_WORK.exists() and any(_DEFAULT_WORK.glob("~$*.pptx")))
    else _DEFAULT_WORK
)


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


def test_p0_visual_upgrade_features() -> None:
    """Verify P0 features: 4 vibrant themes, pastel pills, highlighter bar, bento_asymmetric, chart highlight."""
    # 1. Verify all 4 new vibrant themes exist in themes.json (total >= 16)
    themes_data = json.loads((ROOT / "assets" / "themes" / "themes.json").read_text(encoding="utf-8"))["themes"]
    theme_keys = list(themes_data.keys())
    assert theme_keys[0] == "cleanroom_optical_silver", f"Expected #01 flagship theme to be cleanroom_optical_silver, got {theme_keys[0]}"
    for tid, tcfg in themes_data.items():
        if tcfg.get("mode") == "light":
            bg_hex = tcfg["colors"]["bg"].lstrip("#")
            r_v, _g_v, b_v = int(bg_hex[0:2], 16), int(bg_hex[2:4], 16), int(bg_hex[4:6], 16)
            assert b_v >= r_v, f"Light theme {tid} has yellowish background #{bg_hex} (R={r_v} > B={b_v})"
    for tid in ("vibrant_cobalt_coral", "fresh_mint_amber", "byd_vibrant_white_red", "sunrise_peach_indigo"):
        assert tid in themes_data, f"Missing P0 vibrant theme: {tid}"
    assert len(themes_data) >= 16
    assert (ROOT / "assets" / "themes" / "themes_picker.png").exists()

    # 2. Compile a multi-slide P0 showcase deck using vibrant_cobalt_coral + pills + highlighter + bento + chart highlight
    d = WORK / "p0_showcase_deck"
    if d.exists():
        shutil.rmtree(d)
    bp_path = WORK / "p0_showcase_blueprint.yaml"
    bp_path.write_text("""
title: "P0 视觉上限跃迁演示样板"
theme_id: vibrant_cobalt_coral
footer_text: "内部技术分享 · P0 视觉能力验证"
slides:
  - macro: cover_split_image
    slug: cover
    image: "covers_16x9/cov_warm_01.jpg"
    kicker: "2026 PRODUCT REVIEW"
    title: "高明度活力视觉与非对称信息表达"
    subtitle: "Apple Bento 拼图 · 柔彩胶囊 · 荧光笔高亮 · 聚焦高亮图表"
    org: "智能平台演进专项组"
    date: "2026.12"
  - macro: bento_asymmetric
    slug: bento
    section: "01 · 核心突破"
    title: "四大核心能力驱动研效全面跃迁"
    title_highlight: "研效全面跃迁"
    tags: ["Apple Bento", "Q4 重点"]
    hero:
      tag: "核心引擎"
      icon: "fas:bolt"
      value: "3.8×"
      delta: "+64% ↗"
      title: "端到端智能编译底座"
      body: "新一代结构化编译与真实字形校验链路全面上线，端到端出图稳定率提升至 99.6%。"
      tone: "primary"
    top_right:
      tag: "成本优化"
      value: "24.8%"
      delta: "+3.4pp ↗"
      title: "综合算力成本显著下降"
      body: "离线资产预烘焙与双轨渲染架构协同，单次生成耗时与算力开销同步压降。"
      tone: "accent"
    bottom_left:
      tag: "交付质量"
      icon: "fas:shield-halved"
      value: "0 错位"
      title: "双层机器硬检门禁"
      body: "自动拦截溢出、遮挡与中文末行单字寡行，交付即终稿。"
    bottom_right:
      tag: "原生编辑"
      icon: "fas:layer-group"
      value: "100%"
      title: "原生 OOXML 可编辑"
      body: "WPS 与 PowerPoint 中全部文字、胶囊与图表数据均可二次修改。"
  - macro: chart_left_insights
    slug: focus_chart
    section: "02 · 增长拐点"
    title: "Q4 活跃度实现跨越式增长并突破新高"
    title_highlight: "跨越式增长"
    highlight_color: "#FCA5A566"
    tags: ["聚焦图表", "已闭环"]
    callout_number: "+38.2%"
    callout_label: "Q4 单季环比增速拐点"
    chart:
      title: "各季度活跃用户数（万人）"
      highlight_categories: ["Q4"]
      highlight_color: "$accent"
      dim_color: "#CBD5E1"
      highlight_callout: "拐点 +38%"
      legend: false
      data:
        cols: [季度, 活跃数]
        rows:
          - [Q1, 120]
          - [Q2, 138]
          - [Q3, 152]
          - [Q4, 210]
      series:
        - {type: bar, name: 活跃数, encode: {x: 季度, y: 活跃数}}
    insights:
      - heading: "非重点柱体自动退灰"
        body: "Q1~Q3 自动柔和退灰为 #CBD5E1，将观众视线 100% 锁定在 Q4 核心增长拐点。"
      - heading: "原生 Excel 图表 + 注释浮标"
        body: "导出后仍为可编辑原生柱状图，单柱颜色与顶部注释胶囊均可直接在 PPT 内调整。"
  - macro: kpi_editorial_row
    slug: kpi_pills
    section: "03 · 关键指标"
    title: "全链路核心运行指标均超额达成目标"
    title_highlight: "超额达成目标"
    pill_deltas: true
    metrics:
      - {label: "端到端可用率", value: "99.95%", delta: "+0.18pp ↗", note: "连续 90 天零 P0 故障"}
      - {label: "平均出图耗时", value: "1.4s", delta: "-42% ↘", note: "局部 Patch 秒级无损重出"}
      - {label: "原生编辑覆盖", value: "100%", delta: "全达标", note: "7 类原子图元零拍扁"}
    takeaway: "高明度活力主题与柔彩胶囊标签让经营与技术汇报兼具专业克制与现代视觉张力。"
  - macro: quote_manifesto
    slug: quote
    dark: false
    quote: "让每一页内网演示文稿都兼具清晰叙事与呼吸美感"
    quote_highlight: "清晰叙事与呼吸美感"
    attribution: "BYD PPT Maker · P0 视觉升级"
""", encoding="utf-8")

    comp = run_cli("compile", str(bp_path), "-o", str(d))
    assert comp.returncode == 0, f"P0 compile failed: {comp.stderr}"

    chk = run_cli("check", str(d), "--json")
    chk_d = json.loads(chk.stdout)
    assert chk_d["ok"], f"P0 showcase failed check: {chk_d['lines']}"
    # Ensure asymmetric Bento did NOT trigger AiCardPatternWarning and no TextOcclusion/TextOverflow occurred
    issue_types = {i["type"] for i in chk_d["issues"]}
    assert "AiCardPatternWarning" not in issue_types, f"Bento should not trigger AiCardPatternWarning: {chk_d['lines']}"
    assert "TextOcclusion" not in issue_types, f"Highlighter/pills should not trigger TextOcclusion: {chk_d['lines']}"
    assert "TextOverflow" not in issue_types, f"P0 showcase should have 0 TextOverflow: {chk_d['lines']}"

    shot = run_cli("screenshot", str(d), "-o", str(WORK / "p0_shots"), "--scale", "2")
    assert shot.returncode == 0, f"P0 screenshot failed: {shot.stderr}"

    pptx_out = WORK / "p0_showcase.pptx"
    exp = run_cli("export", str(d), "-o", str(pptx_out))
    assert exp.returncode == 0 and pptx_out.exists(), f"P0 export failed: {exp.stderr}"

    prs = Presentation(str(pptx_out))
    assert len(prs.slides) == 5
    # Verify slide 3 has native chart with per-point highlight colors
    chart_shapes = [sh for sh in prs.slides[2].shapes if sh.has_chart]
    assert len(chart_shapes) == 1
    pts = list(chart_shapes[0].chart.plots[0].series[0].points)
    assert len(pts) == 4
    # Point 0 (Q1) should be dimmed #CBD5E1, Point 3 (Q4) should match vibrant_cobalt_coral $accent
    expected_acc = themes_data["vibrant_cobalt_coral"]["colors"]["accent"].lstrip("#").upper()
    assert str(pts[0].format.fill.fore_color.rgb) == "CBD5E1"
    assert str(pts[3].format.fill.fore_color.rgb) == expected_acc

    # Verify theme patching to another vibrant theme (byd_vibrant_white_red) works cleanly
    pat = run_cli("patch", "theme", str(d), "--theme", "byd_vibrant_white_red")
    assert pat.returncode == 0
    chk2 = run_cli("check", str(d), "--no-dom", "--json")
    assert json.loads(chk2.stdout)["ok"]
    print("  [P0 Vibrant Themes + Pills + Highlighter + Bento + Chart Highlight]: PASS")


def test_p1_visual_upgrade_features() -> None:
    """Verify P1 features: 24 transparent cutouts, 5 native vector infographic macros, arch/cutout/badge & auto_palette."""
    manifest = json.loads((ROOT / "assets" / "curated_media" / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest.get("cutouts_png", [])) == 48, "Expected 48 transparent PNG cutouts"
    assert manifest.get("total") == 154, f"Expected total=154, got {manifest.get('total')}"
    assert (ROOT / "assets" / "curated_media" / "cutouts_sheet.jpg").exists()

    d = WORK / "p1_showcase_deck"
    if d.exists():
        shutil.rmtree(d)
    bp_path = WORK / "p1_showcase_blueprint.yaml"
    bp_path.write_text("""
title: "P1 视觉代差跃迁全能力样板"
theme_id: vibrant_cobalt_coral
auto_palette_from_cover: true
footer_text: "BYD PPT Maker · P1 矢量信息图与破框美学验证"
slides:
  - macro: cover_split_image
    slug: cover_chameleon
    image: "covers_16x9/cov_illus_04.jpg"
    kicker: "P1 VISUAL LEAP · CHAMELEON PALETTE"
    title: "原生矢量信息图与图像破框美学"
    subtitle: "24款透明底3D主体 · 5大原生信息图宏 · 拱门裁切 · 图色共生自动取色"
    org: "企业级演示设计引擎"
    date: "2026.12"
  - macro: flywheel_cycle
    slug: flywheel
    section: "01 · 闭环生态"
    title: "数据与算法双轮驱动智驾能力持续正向迭代"
    title_highlight: "持续正向迭代"
    tags: ["原生矢量飞轮"]
    center_title: "智驾数据飞轮"
    center_sub: "月度自进化闭环"
    stages:
      - {title: "实车众包回传", desc: "百万级量产车队自动触发高价值长尾场景脱敏回流。"}
      - {title: "自动化真值标注", desc: "4D 标注大模型将单帧标注成本压降 82%，吞吐提升 6 倍。"}
      - {title: "端到端云端训练", desc: "万卡智算集群周级迭代世界模型，规划拟人度显著跃升。"}
      - {title: "车端影子验证", desc: "百万公里仿真与影子模式双门禁校验后 OTA 推送全量车主。"}
  - macro: funnel_pyramid
    slug: funnel
    section: "02 · 转化漏斗"
    title: "全域线索精细化运营推动试驾到下定转化提升"
    title_highlight: "试驾到下定"
    tags: ["原生漏斗图"]
    variant: funnel
    layers:
      - {label: "全域曝光触达", value: "1,280万", desc: "线上短视频与线下商超展厅联合触达潜在增换购人群"}
      - {label: "高意向留资线索", value: "42.6万", desc: "AI 意向评分过滤低质线索，有效线索率提升至 33.4%"}
      - {label: "到店深度试驾", value: "14.8万", desc: "一键预约智驾体验路线，到店试驾转化率达到 34.7%"}
      - {label: "大定锁单交付", value: "4.9万", desc: "金融权益与交付周期透明化，锁单转化率环比提升 4.2pp"}
  - macro: progress_bars_board
    slug: progress
    section: "03 · 目标达成"
    title: "年度五大核心工程专项整体进度超前于基线"
    title_highlight: "整体进度超前"
    items:
      - {label: "端到端智驾全国无图开城", note: "覆盖 300+ 地级市", percent: 94, value: "94%", status: "超额推进", highlight: true}
      - {label: "新一代刀片电池量产爬坡", note: "良率达 99.4%", percent: 88, value: "88%", status: "按期达标"}
      - {label: "海外欧洲产线本地化投产", note: "冲压与总装联调中", percent: 76, value: "76%", status: "重点跟进"}
      - {label: "产线 AI 视觉质检覆盖率", note: "哑铃对比：年初 42% → 当前 92%", before: 42, after: 92, value: "42%→92%", status: "已闭环"}
  - macro: pictogram_stats
    slug: pictogram
    section: "04 · 渗透率洞察"
    title: "每 10 台交付新车中已有 7 台选装高阶智驾包"
    title_highlight: "7 台选装高阶智驾"
    tag: "象形图标阵"
    icon: "fas:car"
    total: 10
    active: 7
    value: "7 / 10"
    headline: "高阶智驾渗透率突破 70% 关键拐点"
    body: "20 万以上主力车型高阶智驾选装率同比提升 28 个百分点，成为拉动单车毛利与品牌溢价的核心引擎。"
    active_label: "选装高阶智驾 (70%)"
    inactive_label: "基础辅助驾驶 (30%)"
  - macro: matrix_2x2
    slug: matrix
    section: "05 · 战略排期"
    title: "四象限评估锁定高价值且高可行性核心专项"
    title_highlight: "核心专项"
    x_label: "落地可行性 / 投入效率 →"
    y_label: "↑ 战略价值"
    items:
      - {name: "端到端NOA", x: 78, y: 86, size: 5}
      - {name: "兆瓦闪充", x: 68, y: 74, size: 4}
      - {name: "座舱Agent", x: 84, y: 64, size: 3.5}
      - {name: "全固态电池", x: 28, y: 82, size: 4.5}
      - {name: "智能底盘", x: 62, y: 36, size: 3}
      - {name: "渠道数字化", x: 78, y: 28, size: 2.5}
  - macro: image_left_points
    slug: cutout_breakout
    section: "06 · 破框主体"
    title: "新一代刀片动力电池实现能量密度与安全双跃迁"
    title_highlight: "能量密度与安全双跃迁"
    image: "cutouts_png/cut_02_battery.png"
    image_shape: cutout
    floating_badge:
      value: "99.94%"
      label: "针刺与热失控零起火"
    points:
      - {heading: "透明底 3D 主体破框悬浮", body: "预烘焙无背景透明 PNG 直接悬浮于柔彩底板之上，立体纵深感远超传统矩形贴图。"}
      - {heading: "超快充倍率升级至 5C", body: "10%~80% SOC 补能时间缩短至 12 分钟，显著缓解长途出行里程焦虑。"}
      - {heading: "CTB 车身一体化结构", body: "整车扭转刚度提升 32%，电池包体积利用率突破 68%。"}
  - macro: image_left_points
    slug: arch_crop
    section: "07 · 异形画框"
    title: "光储充一体化绿色园区构建零碳智造标杆"
    title_highlight: "零碳智造标杆"
    image: "insets_4x3/ins_28.jpg"
    image_shape: arch
    floating_badge:
      value: "-42%"
      label: "单车制造碳排放"
    points:
      - {heading: "杂志级拱门形异形裁切", body: "上圆下直的 Arch 画框打破呆板直角相框，兼具画册级呼吸感与原生无损导出。"}
      - {heading: "绿电自给率达 65%", body: "屋顶分布式光伏与储能微网协同削峰填谷，年节约电费超 4,200 万元。"}
""", encoding="utf-8")

    comp = run_cli("compile", str(bp_path), "-o", str(d))
    assert comp.returncode == 0, f"P1 compile failed: {comp.stderr}"

    # Verify auto_palette_from_cover adapted primary color from cover image (different from default #2563EB)
    pptd_txt = (d / "deck.pptd").read_text(encoding="utf-8")
    assert "primary:" in pptd_txt and "#2563EB" not in pptd_txt, "auto_palette_from_cover should adapt primary color from cover!"

    chk = run_cli("check", str(d), "--json")
    chk_d = json.loads(chk.stdout)
    assert chk_d["ok"], f"P1 showcase failed check: {chk_d['lines']}"
    issue_types = {i["type"] for i in chk_d["issues"]}
    assert "AiCardPatternWarning" not in issue_types, f"Unexpected AiCardPatternWarning: {chk_d['lines']}"
    assert "TextOcclusion" not in issue_types, f"Unexpected TextOcclusion: {chk_d['lines']}"
    assert "TextOverflow" not in issue_types, f"Unexpected TextOverflow: {chk_d['lines']}"

    shot = run_cli("screenshot", str(d), "-o", str(WORK / "p1_shots"), "--scale", "2")
    assert shot.returncode == 0, f"P1 screenshot failed: {shot.stderr}"

    pptx_out = WORK / "p1_showcase.pptx"
    exp = run_cli("export", str(d), "-o", str(pptx_out))
    assert exp.returncode == 0 and pptx_out.exists(), f"P1 export failed: {exp.stderr}"

    prs = Presentation(str(pptx_out))
    assert len(prs.slides) == 8
    print("  [P1 24 Cutouts + 5 Native Infographic Macros + Arch/Badge + Auto-Palette]: PASS")


def test_p2_tier3_visual_upgrade_features() -> None:
    """Verify P2 (Tier 3) features: dual-axis combo chart (bar+line), bleed watermark, OOXML Morph + !!morphId, style-dna CLI."""
    # 1. Test style-dna CLI
    ref_img = ROOT / "assets" / "curated_media" / "covers_16x9" / "cov_04_biz_01.jpg"
    dna_res = run_cli("style-dna", str(ref_img))
    assert dna_res.returncode == 0, f"style-dna failed: {dna_res.stderr}"
    dna = json.loads(dna_res.stdout)
    assert dna["ok"] and dna["recommended_theme_id"] and len(dna["chartPalette"]) == 6

    # 2. Compile Tier-3 showcase deck with morph: true, style_reference, dual-axis combo chart & bleed watermark
    d = WORK / "p2_showcase_deck"
    if d.exists():
        shutil.rmtree(d)
    bp_path = WORK / "p2_showcase_blueprint.yaml"
    bp_path.write_text("""
title: "P2 王炸级视觉与动效验证样板"
theme_id: vibrant_cobalt_coral
style_reference: "covers_16x9/cov_04_biz_01.jpg"
morph: true
footer_text: "BYD PPT Maker · P2 双轴组合图 / 出血水印 / Morph 平滑切换"
slides:
  - macro: chapter_divider
    slug: ch_watermark
    number: "01"
    title: "营收规模与同比增速双轮驱动"
    subtitle: "复合双轴原生图表 · 出血巨型水印 · OOXML Morph 平滑切换"
    watermark: "01"
    transition:
      type: morph
      duration: 800
  - macro: chart_left_insights
    slug: combo_dual_axis
    section: "01 · 经营增长"
    title: "营收稳步扩张同时同比增速持续维持高位"
    title_highlight: "同比增速持续维持高位"
    tags: ["复合双轴图", "原生可编辑"]
    watermark: "Q4"
    callout_number: "218亿"
    callout_label: "Q4 单季营收创历史新高"
    chart:
      title: "季度营收规模（亿元）与同比增速（%）"
      data:
        cols: [季度, 营收, 增速]
        rows:
          - [Q1, 142, 18.5]
          - [Q2, 168, 24.2]
          - [Q3, 191, 29.8]
          - [Q4, 218, 34.6]
      series:
        - {type: bar, name: "营收(亿)", encode: {x: 季度, y: 营收}}
        - {type: line, name: "同比增速(%)", yAxisIndex: 1, encode: {x: 季度, y: 增速}}
    insights:
      - heading: "原生 Excel 复合双轴图表"
        body: "左侧主轴展示营收柱状量，右侧次轴展示同比增速折线，导出后仍支持直接双击改数。"
      - heading: "Coda 几何数字与出血水印"
        body: "超大指标数字采用几何展示字，页面角落叠加 6.5% 透明出血水印打破纯色空洞感。"
  - macro: quote_manifesto
    slug: quote_wm
    dark: false
    watermark: "2026"
    quote: "从静态清晰排版跃迁至发布会级流畅演示体验"
    quote_highlight: "发布会级流畅演示体验"
    attribution: "BYD PPT Maker · P2 视觉上限跃迁"
  - slug: morph_anchor
    pageType: content
    background: {type: solid, color: "$bg"}
    transition: morph
    elements:
      - elementId: morph_orb
        elementType: shape
        morphId: "hero_orb"
        bounds: [380, 170, 200, 200]
        shapeName: ellipse
        fill: {type: solid, color: "$primary", alpha: 0.16}
      - elementId: morph_txt
        elementType: text
        bounds: [280, 248, 400, 44]
        content: {style: "$pageTitle", color: "$primary", text: "Morph 平滑切换锚点演示", align: ["center", "middle"]}
""", encoding="utf-8")

    comp = run_cli("compile", str(bp_path), "-o", str(d))
    assert comp.returncode == 0, f"P2 compile failed: {comp.stderr}"

    chk = run_cli("check", str(d), "--json")
    chk_d = json.loads(chk.stdout)
    assert chk_d["ok"], f"P2 showcase failed check: {chk_d['lines']}"
    assert chk_d["warning_count"] == 0, f"Expected 0 warnings on P2 showcase, got: {chk_d['lines']}"

    shot = run_cli("screenshot", str(d), "-o", str(WORK / "p2_shots"), "--scale", "2")
    assert shot.returncode == 0, f"P2 screenshot failed: {shot.stderr}"

    pptx_out = WORK / "p2_showcase.pptx"
    exp = run_cli("export", str(d), "-o", str(pptx_out))
    assert exp.returncode == 0 and pptx_out.exists(), f"P2 export failed: {exp.stderr}"

    prs = Presentation(str(pptx_out))
    assert len(prs.slides) == 4
    # 1) Verify Morph XML on slide 1
    sld0_xml = prs.slides[0]._element.xml
    assert "morph" in sld0_xml and "p159" in sld0_xml, "Expected native OOXML p159:morph transition!"
    # 2) Verify dual-axis combo chart XML on slide 2 (both barChart and lineChart + secondary valAx on right)
    chart_shps = [sh for sh in prs.slides[1].shapes if sh.has_chart]
    assert len(chart_shps) == 1
    chart_xml = chart_shps[0].chart._chartSpace.xml
    assert "barChart" in chart_xml and "lineChart" in chart_xml and 'axPos val="r"' in chart_xml, "Expected native dual-axis bar+line combo chart XML!"
    # 3) Verify !!hero_orb morph anchor name on slide 4
    assert any(sh.name == "!!hero_orb" for sh in prs.slides[3].shapes), "Expected !!hero_orb morph anchor shape name!"
    print("  [P2 Dual-Axis Combo Chart + Bleed Watermark + OOXML Morph + Style DNA]: PASS")


def test_p0_harness_balance_contrast_and_collision() -> None:
    """Verify P0 physical sensors: .ppt-text-inner TextOverlap (H+V), PageUnderfilled, BalanceWarning, LowContrast."""
    d = WORK / "p0_harness_sensor_deck"
    if d.exists():
        shutil.rmtree(d)
    (d / "pages").mkdir(parents=True)
    (d / "deck.pptd").write_text("""
version: v2
title: P0 Harness Sensor Verification
size: [960, 540]
theme:
  colors:
    bg: "#F2F5FA"
    surface: "#FFFFFF"
    primary: "#163560"
    accent: "#0066CC"
    text: "#0F172A"
    muted: "#5B6B82"
    line: "#D5DFEC"
  textStyles:
    pageTitle: {fontSize: 24, bold: true, color: "$text"}
pages:
  - pages/p_defects.page
  - pages/p_clean.page
""", encoding="utf-8")

    # Page 1 intentionally triggers:
    # - Horizontal nowrap overflow collision (tag_a colliding into head_b)
    # - LowContrast (dark #0F172A text on dark #163560 box)
    # - PageUnderfilled (all body elements end at y=220 < 295)
    # - BalanceWarning (all body elements stay in left half x <= 440)
    (d / "pages" / "p_defects.page").write_text("""
pageType: content
background: {type: solid, color: "$bg"}
elements:
  - elementId: action_title
    elementType: text
    bounds: [48, 47, 864, 34]
    content: {style: "$pageTitle", text: "物理感官异常拦截专项测试页"}
  - elementId: tag_a
    elementType: text
    bounds: [48, 130, 36, 24]
    content: {fontSize: 15, bold: true, color: "$primary", text: "超长不换行标签撞车测试", wrap: false}
  - elementId: head_b
    elementType: text
    bounds: [92, 130, 260, 24]
    content: {fontSize: 15, bold: true, color: "$text", text: "右侧紧邻小标题被左侧标签穿透"}
  - elementId: dark_card
    elementType: shape
    bounds: [48, 170, 360, 46]
    shapeName: rect
    fill: {type: solid, color: "$primary"}
  - elementId: dark_on_dark_txt
    elementType: text
    bounds: [60, 180, 320, 26]
    content: {fontSize: 14, color: "#0F172A", text: "深蓝底块上误写深黑字触发低对比度"}
""", encoding="utf-8")

    # Page 2 is balanced, full-height, high-contrast -> 0 errors, 0 warnings
    (d / "pages" / "p_clean.page").write_text("""
pageType: content
background: {type: solid, color: "$bg"}
elements:
  - elementId: action_title
    elementType: text
    bounds: [48, 47, 864, 34]
    content: {style: "$pageTitle", text: "均衡饱满且高对比度的标准洁净室页面"}
  - elementId: left_zone
    elementType: shape
    bounds: [48, 120, 416, 330]
    shapeName: roundRect
    fill: {type: solid, color: "$primary"}
  - elementId: left_txt
    elementType: text
    bounds: [72, 148, 368, 80]
    content: {fontSize: 18, bold: true, color: "#FFFFFF", text: "深海晶圆蓝底配纯白字（对比度 > 11:1）"}
  - elementId: right_zone
    elementType: shape
    bounds: [488, 120, 424, 330]
    shapeName: roundRect
    fill: {type: solid, color: "$surface"}
  - elementId: right_txt
    elementType: text
    bounds: [512, 148, 376, 80]
    content: {fontSize: 16, bold: true, color: "$text", text: "纯白晶透模块配墨钢深色字（左右均衡且上下饱满）"}
""", encoding="utf-8")

    chk1 = run_cli("check", str(d), "-p", "1", "--json")
    d1 = json.loads(chk1.stdout)
    t1 = {i["type"] for i in d1["issues"]}
    for expected in ("TextOverlap", "LowContrast", "PageUnderfilled", "BalanceWarning"):
        assert expected in t1, f"Expected {expected} on defective page, got {t1} ({d1['lines']})"

    chk2 = run_cli("check", str(d), "-p", "2", "--json")
    d2 = json.loads(chk2.stdout)
    assert d2["ok"] and d2["warning_count"] == 0, f"Expected 0 issues on clean page, got: {d2['lines']}"
    print("  [P0 Harness Sensors: TextOverlap(.ppt-text-inner) + LowContrast + PageUnderfilled + BalanceWarning]: PASS")


def test_p1a_3d_cutouts_icons_and_media_recommender() -> None:
    """Verify P1-A: semantic synonym search, zero-empty fallback, --recommend-deck, and 6 macros with 3D cutouts & icons."""
    # 1. Synonym search: "储能 动力" -> must hit cut_02_battery
    m_syn = run_cli("media", "--category", "cutout", "--query", "储能 动力", "--top", "4")
    assert m_syn.returncode == 0
    syn_items = json.loads(m_syn.stdout)["items"]
    assert any(it["id"] == "cut_02_battery" for it in syn_items), f"Synonym search failed to hit cut_02_battery: {syn_items}"

    # 2. Zero-empty fallback on nonsense query
    m_fb = run_cli("media", "--category", "cutout", "--query", "火星未知词汇xyz999", "--scenario", "02-tech", "--top", "3")
    assert m_fb.returncode == 0
    fb_items = json.loads(m_fb.stdout)["items"]
    assert len(fb_items) == 3 and all(it.get("fallback") for it in fb_items), f"Zero-empty fallback failed: {fb_items}"

    # 3. One-shot --recommend-deck visual kit
    m_kit = run_cli("media", "--recommend-deck", "--scenario", "02-tech", "--query", "数据中台 算力 芯片")
    assert m_kit.returncode == 0
    kit = json.loads(m_kit.stdout)
    assert len(kit["covers"]) >= 1 and len(kit["chapters"]) >= 1 and len(kit["cutouts"]) == 4 and len(kit["icons"]) == 8

    # 4. Compile & verify all 6 upgraded macros (cover_editorial, chapter_divider, bento_asymmetric, asymmetric_3_7, kpi_editorial_row, two_col_compare)
    d = WORK / "p1a_3d_icons_deck"
    if d.exists():
        shutil.rmtree(d)
    bp_path = WORK / "p1a_3d_icons_bp.yaml"
    bp_path.write_text("""
title: "P1-A 3D 悬浮主体与矢量图标全面唤醒验证"
theme_id: cleanroom_optical_silver
footer_text: "P1-A 视觉资产唤醒专项验证"
slides:
  - macro: cover_editorial
    slug: cover_3d
    kicker: "CLEANROOM OPTICAL SILVER"
    title: "新一代数据中台与异构智算架构升级"
    subtitle: "透明 3D 悬浮主体展台 · 100% 离线原生可编辑"
    cutout: "cutouts_png/cut_03_ai_chip.png"
    status_line: "核心集群吞吐提升 3.4 倍 · 推理成本下降 38%"
    org: "平台架构专项组"
    date: "2026.12"
  - macro: chapter_divider
    slug: chapter_3d
    number: "01"
    title: "电池与算力底座协同突破"
    subtitle: "章节页右侧 3D 透明主体与微光环自然融合"
    cutout: "cutouts_png/cut_02_battery.png"
  - macro: bento_asymmetric
    slug: bento_3d
    section: "核心突破"
    title: "算力池化与存储分层驱动全链路效能跃迁"
    hero:
      tag: "异构算力底座"
      icon: "fas:microchip"
      value: "3.4×"
      delta: "+64% ↗"
      title: "统一调度消除碎片损耗"
      body: "跨集群张量并行与智能队列调度，将有效利用率稳定拉升至 92%。"
      cutout: "cutouts_png/cut_34_database.png"
    top_right:
      tag: "低时延引擎"
      value: "18ms"
      title: "P99 实时检索响应"
      body: "冷热分层索引与向量加速协同，端到端查询耗时压降 52%。"
    bottom_left:
      tag: "高可用"
      icon: "fas:shield-halved"
      value: "99.99%"
      title: "多活容灾"
      body: "跨机房秒级切换。"
    bottom_right:
      tag: "降本"
      icon: "fas:bolt"
      value: "-38%"
      title: "单位算力成本"
      body: "全周期 TCO 显著优化。"
  - macro: asymmetric_3_7
    slug: asym_3d
    section: "架构演进"
    title: "三大工程支柱保障平台长周期平滑演进"
    left_metric: "100%"
    left_heading: "全域核心资产血缘可追溯"
    left_body: "覆盖 38 个业务域与万级数据表。"
    cutout: "cutouts_png/cut_06_cloud_server.png"
    points:
      - tag: "01"
        heading: "批流一体实时计算引擎"
        body: "统一 SQL 与状态管理层，消除离线与实时双链路口径偏差。"
      - tag: "02"
        heading: "自动化数据质量拦截门禁"
        body: "上线前自动执行血缘影响评估与异常波动熔断，故障率下降 71%。"
      - tag: "03"
        heading: "多租户细粒度安全隔离"
        body: "行级权限控制与敏感字段动态脱敏，满足全集团内网合规要求。"
  - macro: kpi_editorial_row
    slug: kpi_icons
    section: "量化成效"
    title: "Q4 核心效能指标全面兑现业务价值"
    pill_deltas: true
    metrics:
      - label: "集群综合利用率"
        value: "92.4%"
        delta: "+18.5pp ↗"
        note: "闲置 GPU 碎片回收率大幅提升"
        icon: "fas:microchip"
      - label: "存储单位成本"
        value: "-38.5%"
        delta: "超预期"
        note: "冷热分层自动归档零感知迁移"
        icon: "fas:database"
      - label: "线上零事故运行"
        value: "365天"
        delta: "99.99% SLA"
        note: "全链路自动化容灾演练常态化"
        icon: "fas:shield-halved"
    takeaway: "不新增硬件预算前提下，新底座可平滑承载未来 18 个月全业务域算力翻倍需求。"
  - macro: two_col_compare
    slug: cmp_icons
    section: "方案对比"
    title: "新旧数据底座架构能力代际跃迁对比"
    left:
      title: "传统烟囱式数仓架构"
      icon: "fas:triangle-exclamation"
      items:
        - heading: "算力孤岛严重"
          body: "各业务线独立采购集群，高峰排队与低谷闲置并存。"
        - heading: "批流口径割裂"
          body: "离线 T+1 与实时链路重复开发，核对运维人力成本高。"
    right:
      title: "新一代洁净室智算湖仓"
      icon: "fas:circle-check"
      items:
        - heading: "全局弹性池化调度"
          body: "分钟级扩缩容与异构混部，算力利用率跃升至 92%。"
        - heading: "湖仓一体统一语义"
          body: "一份数据服务批流与 AI 推理，研发交付周期缩短一半。"
""", encoding="utf-8")

    comp = run_cli("compile", str(bp_path), "-o", str(d))
    assert comp.returncode == 0, f"P1-A compile failed: {comp.stderr}"
    comp_d = json.loads(comp.stdout)
    assert comp_d["missing_media"] == [], f"Unexpected missing_media: {comp_d['missing_media']}"
    assert comp_d["copied_media"] >= 4, f"Expected >=4 3D cutouts copied, got {comp_d['copied_media']}"

    chk = run_cli("check", str(d), "--json")
    chk_d = json.loads(chk.stdout)
    assert chk_d["ok"] and chk_d["warning_count"] == 0, f"P1-A check issues: {chk_d['lines']}"

    shot = run_cli("screenshot", str(d), "-o", str(WORK / "p1a_shots"), "--scale", "2")
    assert shot.returncode == 0, f"P1-A screenshot failed: {shot.stderr}"

    pptx_out = WORK / "p1a_3d_icons.pptx"
    exp = run_cli("export", str(d), "-o", str(pptx_out))
    assert exp.returncode == 0 and pptx_out.exists()
    exp_d = json.loads(exp.stdout)
    assert exp_d["skipped_images"] == [] and exp_d["pages"] == 6
    print("  [P1-A Semantic Media Recommender + 3D Cutouts & Vector Icons in 6 Core Macros]: PASS")


def test_p1b_tonal_fields_so_what_window_frame_and_rhythm() -> None:
    """Verify P1-B: borderless tonal surface fields, universal so_what synthesis strip, window mockup frame & RhythmWarning."""
    # 1. Showcase deck exercising tonal fields, so_what strip across 5 macros, and window mockup frame
    d = WORK / "p1b_showcase_deck"
    if d.exists():
        shutil.rmtree(d)
    bp_path = WORK / "p1b_showcase_blueprint.yaml"
    bp_path.write_text("""
title: "P1-B 微色差场域、底部结论条与样机框验收"
theme_id: cleanroom_optical_silver
footer_text: "企业级汇报样例 · P1-B 排版均衡与视觉节奏"
slides:
  - macro: asymmetric_3_7
    slug: asym_sowhat
    section: "01 · 战略锚点"
    title: "左场域托底与底部结论条彻底消除头重脚轻感"
    left_metric: "99.9%"
    left_heading: "核心数据资产全链路可观测"
    left_body: "洁净室亮白场域自然承托核心判断，视觉层级一目了然。"
    cutout: "cutouts_png/cut_03_ai_chip.png"
    points:
      - tag: "01"
        heading: "微色差场域替代生硬黑框"
        body: "在光学银灰底面上叠加纯白无边框场域，实现 3%~5% 柔和明度跃迁。"
      - tag: "02"
        heading: "主体高度动态让位零重叠"
        body: "启用底部结论条后，正文区底边自动收束至 y=446，确保零碰撞。"
      - tag: "03"
        heading: "100% 原生可编辑导出"
        body: "所有场域块与色条均为标准 OOXML 矢量图形，WPS 打开零失真。"
    so_what: "微色差场域 + 底部一句话结论条，让每一页汇报都具备咨询级视觉收束力。"
  - macro: two_col_compare
    slug: cmp_sowhat
    section: "02 · 方案演进"
    title: "新旧平台架构能力对比呈现清晰主次关系"
    left:
      title: "旧版分散式方案"
      icon: "fas:triangle-exclamation"
      items:
        - heading: "运维割裂"
          body: "各业务域独立部署，版本碎片化严重。"
        - heading: "扩容缓慢"
          body: "人工申请资源，交付周期长达 2 周。"
    right:
      title: "新一代统一底座"
      icon: "fas:circle-check"
      items:
        - heading: "统一纳管"
          body: "全域标准协议接入，零侵入平滑升级。"
        - heading: "秒级弹性"
          body: "基于负载自动扩缩容，资源利用率提升 45%。"
    so_what_label: "决策建议"
    so_what: "建议 Q1 完成核心交易域灰度切换，Q2 全面推广至集团 12 个事业部。"
  - macro: image_left_points
    slug: win_mockup
    section: "03 · 系统实景"
    title: "极简窗口样机框让代码与界面截图瞬间体面"
    image: "insets_4x3/ins_28.jpg"
    image_frame: window
    frame_title: "Smart Grid Control Console · v2.4"
    image_caption: "图：系统监控主界面实时运行态势"
    points:
      - heading: "原生矢量极简顶栏"
        body: "自带微圆角外框、三色圆点与可选窗口标题，彻底告别生硬裸贴截图。"
      - heading: "默认 contain 零裁切"
        body: "样机框内图默认完整展示，不切掉截图边缘的关键菜单与指标数字。"
      - heading: "底部结论收束要点"
        body: "配合底部 so_what 条一句话交代截图背后的业务价值。"
    so_what: "所有产品原型、代码与架构截图均可一键套用 window 样机框实现零失真展示。"
  - macro: architecture_layers
    slug: arch_sowhat
    section: "04 · 分层架构"
    title: "四层解耦架构支撑高并发企业级实时推理"
    layers:
      - name: "应用接入层"
        modules: ["桌面智能体", "研发助手", "BI 洞察"]
      - name: "编排调度层"
        highlight: true
        modules: ["意图路由", "工具沙箱", "质量门禁"]
      - name: "模型与资产层"
        modules: ["离线视觉库", "矢量图元库", "原生导出引擎"]
    so_what: "编排调度层与物理检查引擎完全解耦，未来底层模型升级可直接享受能力红利。"
  - macro: bento_asymmetric
    slug: bento_sowhat
    section: "05 · 全景成果"
    title: "Bento 非对称拼图兼容底部结论条动态收束"
    hero:
      tag: "效率跃迁"
      icon: "fas:rocket"
      value: "4.2×"
      delta: "+320%"
      title: "端到端交付提速"
      body: "物理底座快检通过直出，减少无效等待。"
      cutout: "cutouts_png/cut_02_battery.png"
    top_right:
      tag: "视觉一致"
      value: "100%"
      title: "WPS 所见即所得"
      body: "零隐式投影、标准企业字体白名单全面落地。"
    bottom_left:
      tag: "资产唤醒"
      value: "48款"
      title: "3D 透明主体"
      body: "按需一键成套推荐。"
    bottom_right:
      tag: "离线图标"
      value: "67款"
      title: "矢量办公图标"
      body: "纯内网零外链。"
    so_what: "五类高频宏全面支持底部一句话结论条，彻底杜绝下半屏空洞与元素碰撞。"
""", encoding="utf-8")

    comp = run_cli("compile", str(bp_path), "-o", str(d))
    assert comp.returncode == 0, f"P1-B compile failed: {comp.stderr}"
    chk = run_cli("check", str(d), "--json")
    chk_d = json.loads(chk.stdout)
    assert chk_d["ok"] and chk_d["warning_count"] == 0, f"P1-B showcase check issues: {chk_d['lines']}"

    shot = run_cli("screenshot", str(d), "-o", str(WORK / "p1b_shots"), "--scale", "2")
    assert shot.returncode == 0, f"P1-B screenshot failed: {shot.stderr}"

    pptx_out = WORK / "p1b_showcase.pptx"
    exp = run_cli("export", str(d), "-o", str(pptx_out))
    assert exp.returncode == 0 and pptx_out.exists()

    # 2. Negative test for RhythmWarning (3 consecutive identical macros + 2 consecutive tables)
    dr = WORK / "p1b_rhythm_neg"
    if dr.exists():
        shutil.rmtree(dr)
    r_bp = WORK / "p1b_rhythm_neg.yaml"
    r_bp.write_text("""
title: "节奏同构检测负向用例"
theme_id: cleanroom_optical_silver
slides:
  - macro: two_col_compare
    slug: cmp_1
    title: "对比页一"
    left: {title: "A1", items: ["条目一", "条目二"]}
    right: {title: "B1", items: ["条目一", "条目二"]}
  - macro: two_col_compare
    slug: cmp_2
    title: "对比页二"
    left: {title: "A2", items: ["条目一", "条目二"]}
    right: {title: "B2", items: ["条目一", "条目二"]}
  - macro: two_col_compare
    slug: cmp_3
    title: "对比页三"
    left: {title: "A3", items: ["条目一", "条目二"]}
    right: {title: "B3", items: ["条目一", "条目二"]}
  - macro: table_three_line
    slug: tbl_1
    title: "表格页一"
    headers: ["维度", "指标"]
    rows: [["项1", "98%"], ["项2", "95%"]]
  - macro: table_three_line
    slug: tbl_2
    title: "表格页二"
    headers: ["维度", "指标"]
    rows: [["项1", "99%"], ["项2", "96%"]]
""", encoding="utf-8")
    assert run_cli("compile", str(r_bp), "-o", str(dr)).returncode == 0
    r_chk = json.loads(run_cli("check", str(dr), "--json").stdout)
    rhythm_warns = [i for i in r_chk["issues"] if i["type"] == "RhythmWarning"]
    assert len(rhythm_warns) == 2, f"Expected 2 RhythmWarnings (3x compare + 2x table), got: {r_chk['lines']}"
    assert r_chk["ok"], "RhythmWarning must be Warning severity and never block export!"
    print("  [P1-B Tonal Fields + Universal so_what Strip + Window Mockup + RhythmWarning]: PASS")


def test_route_a_phase1_vector_optical_typography_and_checker() -> None:
    """Verify Route A (Phase 1): multi-segment/curve OOXML lines, native vector icons (0 PNG), 135-deg dark gradient bg,
    0.6pt projector-safe hairlines, 3D cutout style tiers (pure floating, zero halo discs), dual-scale KPI units, balanced titles,
    and checker ShapePiercingText + TableOverflow + 2-char display widow."""
    import zipfile
    from xml.etree import ElementTree as ET

    # 1. Media style-tier test: hardcore 02-tech AI query must prioritize precision hardware over cute chibi mascot
    rec_tech = json.loads(run_cli("media", "--recommend-deck", "--scenario", "02", "--query", "AI Agent 大模型 架构").stdout)
    tech_cut_ids = [c["id"] for c in rec_tech["cutouts"]]
    assert tech_cut_ids[0] != "cut_31_ai_agent", f"Hardcore tech scenario should not rank chibi mascot #1: {tech_cut_ids}"
    assert "cut_03_ai_chip" in tech_cut_ids, f"Expected precision AI chip in tech cutouts: {tech_cut_ids}"
    assert all(c.get("style_tier") in ("precision", "editorial", "friendly") for c in rec_tech["cutouts"])

    # Training scenario (06) with AI assistant query welcomes friendly 3D mascot
    rec_edu = json.loads(run_cli("media", "--recommend-deck", "--scenario", "06", "--query", "AI 智能体 小机器人 培训").stdout)
    edu_cut_ids = [c["id"] for c in rec_edu["cutouts"]]
    assert "cut_31_ai_agent" in edu_cut_ids, f"Training scenario should surface friendly AI mascot: {edu_cut_ids}"

    # 2. Positive showcase deck exercising all Route A visual & vector upgrades
    d = WORK / "route_a_showcase_deck"
    if d.exists():
        shutil.rmtree(d)
    bp = WORK / "route_a_showcase.yaml"
    bp.write_text("""
title: "Route A 物理底座消缺与光学微质感验收"
theme_id: cleanroom_optical_silver
footer_text: "企业级汇报样例 · Route A 光学微质感与原生矢量底座"
slides:
  - macro: cover_editorial
    slug: cover_light_grounded
    kicker: "CLEANROOM OPTICAL SILVER · PHASE 1"
    title: "2026年制造基地经营效能复盘"
    subtitle: "多段正交矢量连线、零位图原生矢量图标、光学微描边与排印微工艺全面落地"
    status_line: "核心突破：66 款离线图标 100% 原生 OOXML 矢量可改色 | 导出零隐式阴影"
    cutout: "cutouts_png/cut_03_ai_chip.png"
    org: "智能制造工程中心"
    date: "2026.12"
  - macro: kpi_editorial_row
    slug: kpi_dual_scale
    section: "01 · 排印与光学微描边"
    title: "核心指标实现数字与量词单位双字阶排印，白卡微描边抗投影吞没"
    pill_deltas: true
    metrics:
      - label: "端到端首字响应"
        value: "380ms"
        delta: "-66.1% 提速"
        note: "数字 34pt 与单位 ms 自动分阶，保留完整可检索纯文本。"
        icon: "fas:bolt"
      - label: "年度综合降本"
        value: "1,450万"
        delta: "+42.5% 超额"
        note: "告别巨大汉字单位喧宾夺主，阅读重心一眼锁定核心数值。"
        icon: "fas:coins"
      - label: "核心网关可用率"
        value: "99.98%"
        delta: "+0.18pp"
        note: "0.6pt 光学冰灰微描边确保会议室强光投影仪下边界依然分明。"
        icon: "fas:shield-halved"
      - label: "日均吞吐峰值"
        value: "800M TPM"
        delta: "历史新高"
        note: "右上角图标均为纯原生 OOXML 矢量路径，WPS 内可直接一键换色。"
        icon: "fas:chart-pie"
    takeaway: "双字阶数字排印在缩减 25% 横向拥挤度的同时，100% 保持单一原生文本框可编辑性。"
  - macro: chapter_divider
    slug: chapter_dark_gradient
    number: "02"
    title: "端到端世界模型智驾架构跃迁"
    subtitle: "135° 原生微光舞台渐变背景 + 3D 悬浮主体纯净无圆圈干扰"
    cutout: "cutouts_png/cut_32_neural_net.png"
  - slug: orthogonal_connectors_canvas
    pageType: content
    background: {type: solid, color: "$bg"}
    elements:
      - elementId: motif_bar
        elementType: shape
        bounds: [48, 28, 3, 12]
        shapeName: rect
        fill: {type: solid, color: "$primary"}
      - elementId: kicker
        elementType: text
        bounds: [58, 26, 420, 18]
        content: {style: "$kicker", color: "$primary", text: "02 · NATIVE ORTHOGONAL & BEZIER VECTORS", align: [left, middle], wrap: false}
      - elementId: action_title
        elementType: text
        bounds: [48, 47, 864, 36]
        content: {style: "$pageTitle", text: "多段正交折线与平滑贝塞尔回传闭环 100% 原生矢量保真导出", align: [left, top]}
      - elementId: header_rule
        elementType: line
        bounds: [48, 91, 864, 1]
        viewBox: [864, 1]
        points: "0,0 864,0"
        border: {style: solid, width: 0.75, color: "$line"}
      - elementId: node_a
        elementType: shape
        bounds: [64, 168, 210, 96]
        shapeName: rect
        fill: {type: solid, color: "#FFFFFF"}
        border: {style: solid, width: 1.0, color: "$primary"}
      - elementId: node_a_ic
        elementType: icon
        bounds: [82, 198, 28, 28]
        iconName: "fas:building"
        fill: {type: solid, color: "$primary"}
      - elementId: node_a_txt
        elementType: text
        bounds: [120, 188, 140, 56]
        content: {style: "$heading", fontSize: 15, text: "车端多源采集\\n边缘网关", align: [left, middle]}
      - elementId: node_b
        elementType: shape
        bounds: [375, 168, 210, 96]
        shapeName: rect
        fill: {type: solid, color: "#FFFFFF"}
        border: {style: solid, width: 1.2, color: "$accent"}
      - elementId: node_b_ic
        elementType: icon
        bounds: [393, 198, 28, 28]
        iconName: "fas:server"
        fill: {type: solid, color: "$accent"}
      - elementId: node_b_txt
        elementType: text
        bounds: [431, 188, 140, 56]
        content: {style: "$heading", fontSize: 15, color: "$primary", text: "云端特征湖仓\\n实时训练集群", align: [left, middle]}
      - elementId: node_c
        elementType: shape
        bounds: [686, 286, 210, 96]
        shapeName: rect
        fill: {type: solid, color: "#FFFFFF"}
        border: {style: solid, width: 1.0, color: "$primary"}
      - elementId: node_c_ic
        elementType: icon
        bounds: [704, 316, 28, 28]
        iconName: "fas:microchip"
        fill: {type: solid, color: "$primary"}
      - elementId: node_c_txt
        elementType: text
        bounds: [742, 306, 140, 56]
        content: {style: "$heading", fontSize: 15, text: "端侧量化模型\\nOTA 灰度下发", align: [left, middle]}
      - elementId: link_ab_straight
        elementType: line
        bounds: [274, 215, 101, 2]
        viewBox: [101, 2]
        points: "0,1 101,1"
        arrow: [null, stealth]
        border: {style: solid, width: 1.5, color: "$primary"}
      - elementId: link_bc_elbow_z
        elementType: line
        bounds: [585, 216, 101, 118]
        viewBox: [101, 118]
        points: "0,0 50,0 50,118 101,118"
        curve: round
        arrow: [null, stealth]
        border: {style: solid, width: 1.6, color: "$accent"}
      - elementId: link_ca_feedback_loop
        elementType: line
        bounds: [169, 264, 622, 168]
        viewBox: [622, 168]
        points: "622,118 622,168 0,168 0,0"
        arrow: [null, stealth]
        border: {style: dash, width: 1.4, color: "$primary"}
      - elementId: link_smooth_arc
        elementType: line
        bounds: [169, 120, 311, 48]
        viewBox: [311, 48]
        points: "0,48 80,0 230,0 311,48"
        curve: smooth
        arrow: [null, arrow]
        border: {style: solid, width: 1.3, color: "$accent"}
      - elementId: loop_caption
        elementType: text
        bounds: [340, 404, 280, 22]
        content: {style: "$caption", fontSize: 11, bold: true, color: "$primary", text: "↑ 影子模式 Badcase 自动回传闭环（正交 U 型折线）", align: [center, middle], wrap: false}
      - elementId: footer_rule
        elementType: line
        bounds: [48, 504, 864, 1]
        viewBox: [864, 1]
        points: "0,0 864,0"
        border: {style: solid, width: 0.5, color: "$line"}
      - elementId: footer_page
        elementType: text
        bounds: [812, 510, 100, 18]
        content: {style: "$caption", bold: true, color: "$primary", text: "04 / 04", align: [right, middle], wrap: false}
""", encoding="utf-8")

    assert run_cli("compile", str(bp), "-o", str(d)).returncode == 0
    # Verify display title semantic balance & zero redundant cutout halo/pedestal circles on slide 1 & slide 3
    p1_txt = (d / "pages" / "01_cover_light_grounded.page").read_text(encoding="utf-8")
    assert "2026年制造基地" in p1_txt and "经营效能复盘" in p1_txt
    assert "cover_cutout_halo" not in p1_txt and "cover_cutout_pedestal" not in p1_txt

    chk = json.loads(run_cli("check", str(d), "--json").stdout)
    assert chk["ok"] and chk["warning_count"] == 0, f"Route A showcase check issues: {chk['lines']}"

    shots_dir = WORK / "route_a_shots"
    assert run_cli("screenshot", str(d), "-o", str(shots_dir), "--scale", "2").returncode == 0
    pptx_out = WORK / "route_a_showcase.pptx"
    exp_res = json.loads(run_cli("export", str(d), "-o", str(pptx_out)).stdout)
    assert exp_res["ok"] and pptx_out.exists()
    # Slide 2 has 4 icons and Slide 4 has 3 icons, ONLY Slide 1 & Slide 3 have 1 PNG cutout each -> media_count MUST be 2 (0 rasterized icons!)
    assert exp_res["media_count"] == 2, f"Icons must export as pure OOXML vectors, not raster images! Got media_count={exp_res['media_count']}"

    # Inspect raw OOXML inside exported .pptx
    import zipfile
    with zipfile.ZipFile(pptx_out, "r") as zf:
        s2_xml = zf.read("ppt/slides/slide2.xml").decode("utf-8")
        s3_xml = zf.read("ppt/slides/slide3.xml").decode("utf-8")
        s4_xml = zf.read("ppt/slides/slide4.xml").decode("utf-8")
        # Slide 2: dual-scale KPI text keeps exact concatenated characters + icons are <a:custGeom> + 0 implicit shadows
        s2_plain = "".join(el.text for el in ET.fromstring(s2_xml).iter() if el.tag.endswith("}t") and el.text)
        for anchor in ("380ms", "1,450万", "99.98%", "800M TPM"):
            assert anchor in s2_plain, f"Missing dual-scale KPI plain text {anchor} in {s2_plain}"
        assert "<a:custGeom>" in s2_xml and "<p:pic>" not in s2_xml, "Slide 2 icons must be 100% vector shapes with 0 <p:pic>!"
        # Slide 3: native 135-deg linear gradient slide background strictly inside <p:cSld><p:bg><p:bgPr><a:gradFill> BEFORE <p:spTree>
        s3_root = ET.fromstring(s3_xml)
        ns_p = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main", "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
        cSld = s3_root.find("p:cSld", ns_p)
        assert cSld is not None and len(cSld) >= 2
        assert cSld[0].tag == f"{{{ns_p['p']}}}bg", f"First child of <p:cSld> must be <p:bg> for WPS/PPT rendering, got {cSld[0].tag}"
        assert cSld[0].find("p:bgPr/a:gradFill", ns_p) is not None, "Slide 3 dark chapter must use native OOXML <p:bg><p:bgPr><a:gradFill>!"
        # Slide 4: multi-segment elbow & feedback polylines + smooth curve exported as <a:custGeom> with <a:lnTo> & <a:cubicBezTo> + <a:tailEnd>
        assert "<a:lnTo>" in s4_xml and "<a:cubicBezTo>" in s4_xml and "<a:tailEnd" in s4_xml
        for sx_name, s_xml in (("slide2", s2_xml), ("slide3", s3_xml), ("slide4", s4_xml)):
            assert 'effectRef idx="2"' not in s_xml and 'effectRef idx="1"' not in s_xml, f"Implicit shadow leaked in {sx_name}!"

    # 2b. Verify ALL 66 built-in vector icons compile cleanly within 24x24 OOXML bounds (catches relative 'm' path offset bugs like circle-check / list-check)
    sys.path.insert(0, str(ROOT / "scripts"))
    from lxml import etree as _let
    from shared.icons import ICON_PATHS as _ICONS, get_icon_vector_path as _get_ic_path
    from core.shape_ooxml import set_custom_svg_geometry as _set_svg_geom
    for ic_k in sorted(_ICONS):
        _sp = _let.Element("spPr")
        _set_svg_geom(_sp, [24, 24], _get_ic_path(ic_k))
        _xs = [int(p.get("x")) for p in _sp.iter() if p.tag.endswith("}pt")]
        _ys = [int(p.get("y")) for p in _sp.iter() if p.tag.endswith("}pt")]
        assert _xs and min(_xs) >= -200 and max(_xs) <= 2600 and min(_ys) >= -200 and max(_ys) <= 2600, (
            f"Vector icon '{ic_k}' escaped 24x24 OOXML bounds: x=[{min(_xs)},{max(_xs)}], y=[{min(_ys)},{max(_ys)}]"
        )

    # 3. Negative perceptual tests: ShapePiercingText (bar BEFORE text), TableOverflow, and 2-char display widow
    dn = WORK / "route_a_neg_deck"
    if dn.exists():
        shutil.rmtree(dn)
    (dn / "pages").mkdir(parents=True)
    (dn / "deck.pptd").write_text("""
version: v2
title: "Route A Negative Perceptual Checks"
size: [960, 540]
theme:
  colors: {bg: "#F2F5FA", surface: "#E6ECF5", primary: "#163560", accent: "#0066CC", text: "#0F172A", muted: "#5B6B82", line: "#D5DFEC"}
  textStyles:
    pageTitle: {fontSize: 24, bold: true, color: "$text"}
    body: {fontSize: 13, color: "$text"}
  tableStyles:
    threeLine:
      cellStyle: {fontSize: 13, color: "$text"}
pages:
  - pages/01_neg.page
""", encoding="utf-8")
    over_rows = ",\n      ".join(f'[{{"text": "模块 {k}"}}, {{"text": "这是一段非常长的数据治理与产线质量排查说明文字用于测试表格垂直高度撑爆检测机制"}}]' for k in range(1, 11))
    (dn / "pages" / "01_neg.page").write_text(f"""
pageType: content
background: {{type: solid, color: "$bg"}}
elements:
  - elementId: piercing_bar_under_title
    elementType: shape
    bounds: [48, 63, 240, 5]
    shapeName: rect
    fill: {{type: solid, color: "$accent"}}
  - elementId: action_title
    elementType: text
    bounds: [48, 44, 430, 96]
    content: {{fontSize: 36, bold: true, color: "$text", text: "2026年度智能制造效能复盘"}}
  - elementId: overstuffed_table
    elementType: table
    bounds: [48, 220, 864, 180]
    style: "$threeLine"
    columnWidths: [0.25, 0.75]
    rowHeights: [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1]
    rows:
      [{over_rows}]
""", encoding="utf-8")
    neg_chk = json.loads(run_cli("check", str(dn), "--json").stdout)
    neg_types = {i["type"] for i in neg_chk["issues"]}
    assert "ShapePiercingText" in neg_types, f"Expected ShapePiercingText when bar slices through title, got: {neg_chk['lines']}"
    assert "TableOverflow" in neg_types, f"Expected TableOverflow on overstuffed table, got: {neg_chk['lines']}"
    assert "ChineseOrphanWrap" in neg_types, f"Expected ChineseOrphanWrap on 2-char display title widow '复盘', got: {neg_chk['lines']}"
    print("  [Route A Phase 1: Native Vector Icons/Polylines + 135° Dark Gradient + Style Tiers + Dual-Scale KPI + Piercing/Table Sensors]: PASS")


def test_route_b_phase2_layout_connectors_and_storytelling() -> None:
    """Verify Route B Phase 2: chrome+layout solver, semantic connectors, 40+ shape/chart preview parity, target_line+growth_bridge, and numeric table right-alignment."""
    d = WORK / "route_b_showcase_deck"
    if d.exists():
        shutil.rmtree(d)
    bp = WORK / "route_b_showcase.yaml"
    bp.write_text("""
theme_id: cleanroom_optical_silver
title: "Route B Phase 2 自由画布与数据叙事 2.0 实测"
footer_text: "智能制造工程中心 · Route B Phase 2"
slides:
  - slug: complex_arch_swimlane
    chrome: true
    section: "01 · 复杂架构拓扑（自由画布）"
    title: "车云协同三层架构与实时遥测侧边栏闭环"
    subtitle: "零坐标手算：chrome 自动继承页眉页脚 + row/col 弹性求解 + 语义磁吸正交连线"
    tags: ["自由画布", "磁吸连线"]
    so_what: "左侧三层泳道与右侧实时风控竖栏通过语义锚点自动正交互联，改动任意模块全页自动对齐不崩盘。"
    layout:
      type: row
      gap: 24
      children:
        - id: left_layers
          type: col
          flex: 3.1
          gap: 14
          children:
            - id: layer_app
              type: row
              surface: surface
              title: "应用编排层 · 智能决策与调度"
              gap: 12
              children:
                - id: node_dispatch
                  surface: card
                  accent_bar: top
                  icon: "fas:microchip"
                  title: "产线实时排产引擎"
                  body: "毫秒级响应急单插单与设备切换"
                - id: node_twin
                  surface: card
                  accent_bar: top
                  icon: "fas:layer-group"
                  title: "数字孪生仿真沙盘"
                  body: "提前 48 小时预演瓶颈与能耗拐点"
            - id: layer_mid
              type: row
              surface: surface
              title: "数据中台层 · 湖仓一体与特征计算"
              gap: 12
              children:
                - id: node_lake
                  surface: card
                  shapeName: can
                  title: "实时时序湖仓"
                  align: center
                - id: node_feat
                  surface: card
                  icon: "fas:bolt"
                  title: "流批一体特征引擎"
                  body: "亚秒级指标聚合与异常漂移检测"
                - id: node_gov
                  surface: card
                  icon: "fas:shield-halved"
                  title: "血缘与质量治理"
                  body: "全链路数据稽核与零脏数入仓"
            - id: layer_edge
              type: row
              surface: surface
              title: "端侧感知层 · 工厂 IoT 与 PLC 网关"
              gap: 12
              children:
                - id: node_plc
                  surface: card
                  icon: "fas:industry"
                  title: "产线 PLC 集群"
                  body: "2000+ 工位高频采控"
                - id: node_vision
                  surface: card
                  icon: "fas:server"
                  title: "AOI 视觉质检节点"
                  body: "边缘推理 <15ms 延迟"
        - id: right_monitor
          type: col
          width: 210
          surface: card
          accent_bar: left
          title: "全链路监控与告警中心"
          gap: 10
          children:
            - id: mon_sla
              surface: surface
              metric: "99.98%"
              title: "核心链路可用性"
              badge: "SLA 达标"
            - id: mon_alert
              surface: surface
              icon: "fas:triangle-exclamation"
              title: "分钟级根因定位"
              items:
                - "异常指标自动下钻"
                - "工单闭环自动派发"
            - id: mon_audit
              surface: surface
              icon: "fas:circle-check"
              title: "合规审计留痕"
              body: "100% 离线内网可追溯"
    connectors:
      - from: "node_plc@top"
        to: "node_lake@bottom"
        route: orthogonal
        color: "$primary"
        label: "高频采集"
      - from: "node_feat@top"
        to: "node_dispatch@bottom"
        route: orthogonal
        color: "$accent"
        label: "特征赋能"
      - from: "layer_mid@right"
        to: "mon_alert@left"
        route: orthogonal
        color: "$accent"
        style: dash
        label: "实时遥测"
      - from: "mon_audit@bottom"
        to: "node_vision@bottom"
        route: loop_bottom
        clearance: 12
        color: "$primary"
        style: dash
        label: "策略回写闭环"

  - slug: composite_exec_dashboard
    chrome: true
    section: "02 · 复合经营看板（图表叙事 2.0）"
    title: "Q4 产线综合良率突破 98% 达标线并实现 +7.4pp 跃升"
    subtitle: "左原生柱图（目标虚线 + 防撞车顶部增长桥）+ 右侧 KPI 与雷达评估复合排布"
    so_what: "单页自然融合原生可编辑柱图、目标阈值虚线、顶部增长桥与右侧多维能力雷达，无需拼凑死图。"
    layout:
      type: row
      gap: 20
      children:
        - id: chart_yield
          elementType: chart
          flex: 1.55
          title: "2026 各季度综合良率趋势 (%)"
          legend: false
          highlight_categories: ["Q4"]
          highlight_color: "$accent"
          dim_color: "#CBD5E1"
          target_line:
            value: 98.0
            label: "年度达标线 98%"
            color: "$danger"
          growth_bridge:
            from: "Q1"
            to: "Q4"
            label: "+7.4pp 跃升"
            color: "$accent"
          data:
            cols: ["季度", "综合良率"]
            rows:
              - ["Q1", 91.2]
              - ["Q2", 93.8]
              - ["Q3", 96.1]
              - ["Q4", 98.6]
          series:
            - type: bar
              name: "综合良率"
              encode: {x: "季度", y: "综合良率"}
        - type: col
          flex: 1.0
          gap: 12
          children:
            - id: kpi_top
              type: row
              height: 92
              gap: 10
              children:
                - id: k1
                  surface: card
                  accent_bar: top
                  metric: "98.6%"
                  title: "Q4 终检良率"
                - id: k2
                  surface: card
                  accent_bar: top
                  metric: "-41%"
                  title: "返修单台成本"
            - id: chart_radar
              elementType: chart
              title: "产线五维成熟度评估"
              legend: true
              data:
                cols: ["维度", "本期", "基线"]
                rows:
                  - ["自动化", 92, 74]
                  - ["良率稳定", 96, 82]
                  - ["能耗效率", 88, 70]
                  - ["换线柔性", 85, 68]
                  - ["预测维护", 90, 62]
              series:
                - {type: radar, name: "本期", encode: {x: "维度", y: "本期"}, lineColor: "$accent"}
                - {type: radar, name: "基线", encode: {x: "维度", y: "基线"}, lineColor: "#94A3B8"}

  - macro: table_three_line
    slug: numeric_aligned_table
    section: "03 · 编辑级三线表自动对齐"
    title: "核心基地经营与效能指标对照（数值列自动右对齐）"
    headers: ["制造基地", "年产能 (万台)", "直通良率", "单台能耗下降", "状态评估"]
    columnWidths: [0.24, 0.18, 0.16, 0.20, 0.22]
    rows:
      - ["华南精密基地", "48.5万", "98.6%", "-18.4%", "标杆示范"]
      - ["华东智造基地", "36.2万", "97.9%", "-15.2%", "稳步达标"]
      - ["西北新能源基地", "29.8万", "98.1%", "-16.8%", "超额完成"]
      - ["西南电池基地", "22.4万", "97.4%", "-12.6%", "持续爬坡"]
    so_what: "数字、百分比与降幅列由底层自动识别并表头/正文同步右对齐，彻底告别参差不齐的左对齐数字列。"
""", encoding="utf-8")

    assert run_cli("compile", str(bp), "-o", str(d)).returncode == 0
    # Verify numeric column auto right-alignment in compiled table page
    p3_txt = (d / "pages" / "03_numeric_aligned_table.page").read_text(encoding="utf-8")
    assert "right" in p3_txt, "Numeric columns in table_three_line must auto right-align!"

    chk = json.loads(run_cli("check", str(d), "--json").stdout)
    assert chk["ok"], f"Route B showcase failed check: {chk['lines']}"

    shots_dir = WORK / "route_b_shots"
    assert run_cli("screenshot", str(d), "-o", str(shots_dir), "--scale", "2").returncode == 0
    assert (shots_dir / "contact_sheet.png").exists()

    pptx_out = WORK / "route_b_showcase.pptx"
    exp_res = json.loads(run_cli("export", str(d), "-o", str(pptx_out)).stdout)
    assert exp_res["ok"] and pptx_out.exists()
    assert exp_res["media_count"] == 0, f"Route B showcase should have 0 raster images (all native vector + charts), got {exp_res['media_count']}"

    import zipfile
    with zipfile.ZipFile(pptx_out, "r") as zf:
        s1_xml = zf.read("ppt/slides/slide1.xml").decode("utf-8")
        s2_xml = zf.read("ppt/slides/slide2.xml").decode("utf-8")
        # Slide 1: orthogonal/loop connectors exported as native <a:custGeom> + database cylinder <a:prstGeom prst="can"> + 0 implicit shadows
        assert "<a:lnTo>" in s1_xml and 'prst="can"' in s1_xml
        # Slide 2: native chart + dashed target_line + custGeom growth_bridge bracket + flat radar markers & hidden radial tick labels
        assert 'prstDash val="dash"' in s2_xml and "<a:custGeom>" in s2_xml
        c2_xml = zf.read("ppt/charts/chart2.xml").decode("utf-8")
        assert '<c:symbol val="circle"/>' in c2_xml, "Radar series must have explicit flat circle markers (no WPS 3D diamond/red square)!"
        assert '<c:tickLblPos val="none"/>' in c2_xml, "Radar value axis must hide radial 0..100 tick labels to avoid colliding with top category label!"
        assert 'val="118"' not in c2_xml and '<c:style val="18"/>' not in c2_xml, "Office 2007 3D chart style 18/118 must be stripped!"
        for sx_name, s_xml in (("slide1", s1_xml), ("slide2", s2_xml)):
            assert 'effectRef idx="2"' not in s_xml and 'effectRef idx="1"' not in s_xml, f"Implicit shadow leaked in {sx_name}!"

    print("  [Route B Phase 2: Chrome+Layout Solver + Semantic Connectors + 40+ Shapes/Radar Preview + TargetLine/GrowthBridge + Table Right-Align]: PASS")


def test_patch_theme_dark_gradient_sync_and_legacy_migration() -> None:
    """Verify P0 fix: V3 135-deg dark gradient backgrounds bind to $darkBgLight/$darkBg/$darkBgDeep and sync cleanly on patch theme (plus legacy static-hex migration & dark gradient cover logo selection)."""
    import zipfile

    d = WORK / "patch_theme_grad_deck"
    if d.exists():
        shutil.rmtree(d)
    bp = WORK / "patch_theme_grad_bp.yaml"
    bp.write_text("""
theme_id: editorial_ink_green
title: "主题切换渐变背景联动回归验证"
footer_text: "回归测试"
slides:
  - macro: cover_editorial
    slug: cover_dark
    dark: true
    title: "Q3 经营业绩复盘与 Q4 冲刺"
    subtitle: "深色渐变封面测试"
  - macro: chapter_divider
    slug: sec_dark
    number: "01"
    title: "核心经营指标复盘"
    subtitle: "深色渐变章节页测试"
  - macro: closing_loop
    slug: close_dark
    title: "提请拍板 850 万元预算"
    subtitle: "深色渐变封底测试"
""", encoding="utf-8")

    assert run_cli("compile", str(bp), "-o", str(d)).returncode == 0

    # 1. Freshly compiled V3 dark gradient pages must bind to dynamic theme tokens, never static green hex
    p1_txt = (d / "pages" / "01_cover_dark.page").read_text(encoding="utf-8")
    p3_txt = (d / "pages" / "03_close_dark.page").read_text(encoding="utf-8")
    for label, txt in (("cover", p1_txt), ("closing", p3_txt)):
        assert "$darkBgLight" in txt and "$darkBg" in txt and "$darkBgDeep" in txt, (
            f"Expected dynamic gradient tokens in {label} page, got:\n{txt[:400]}"
        )
        assert "#104838" not in txt and "#0C3026" not in txt, f"Static green hex leaked in {label} page!"

    # 2. Simulate a legacy V3 page (e.g. chapter slide) with hardcoded editorial_ink_green static hex stops
    p2_path = d / "pages" / "02_sec_dark.page"
    p2_legacy = (
        p2_path.read_text(encoding="utf-8")
        .replace("$darkBgLight", "'#104838'")
        .replace("$darkBgDeep", "'#09261E'")
        .replace("color: $darkBg\n", "color: '#0C3026'\n")
    )
    p2_path.write_text(p2_legacy, encoding="utf-8")

    # 3. Switch theme to denza_executive_navy with brand logo
    pt = run_cli("patch", "theme", str(d), "--theme", "denza_executive_navy", "--brand", "denza", "--brand-logo")
    assert pt.returncode == 0, f"patch theme failed: {pt.stderr}"

    # Legacy chapter page must be migrated back to dynamic tokens; dark gradient cover must pick dark-bg logo
    p2_after = p2_path.read_text(encoding="utf-8")
    assert "$darkBgLight" in p2_after and "$darkBgDeep" in p2_after and "#104838" not in p2_after
    p1_after = (d / "pages" / "01_cover_dark.page").read_text(encoding="utf-8")
    assert "cover_logo" in p1_after and "dark" in p1_after.lower(), (
        f"Dark gradient cover must select dark-bg brand logo, got:\n{p1_after[-400:]}"
    )

    chk = json.loads(run_cli("check", str(d), "--json").stdout)
    assert chk["ok"], f"Patched gradient deck failed check: {chk['lines']}"

    pptx_out = WORK / "patch_theme_grad_denza.pptx"
    exp = json.loads(run_cli("export", str(d), "-o", str(pptx_out)).stdout)
    assert exp["ok"] and pptx_out.exists()

    with zipfile.ZipFile(pptx_out, "r") as zf:
        for idx in (1, 2, 3):
            sxml = zf.read(f"ppt/slides/slide{idx}.xml").decode("utf-8").upper()
            assert "<A:GRADFILL>" in sxml, f"Slide {idx} lost native gradient background after patch theme!"
            for stale in ("104838", "0C3026", "09261E"):
                assert stale not in sxml, f"Slide {idx} still contains stale editorial_ink_green hex {stale}!"
    print("  [Patch Theme Dark Gradient Sync + Legacy Migration + Dark Cover Logo]: PASS")


def test_v3_template_reference_roundtrip_and_harness() -> None:
    """Verify V3 template reference capabilities: theme priority, scheme inheritance, full OOXML round-trip (geometry/group/crop/table/doughnut/rich-text), and polygon contrast hit-testing."""
    import io
    import zipfile
    from lxml import etree
    from PIL import Image
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
    from pptx.enum.text import PP_ALIGN
    from pptx.oxml.ns import qn
    from pptx.util import Pt

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.core.renderer_html import build_page_html
    from scripts.core.schema import load_yaml_safe

    tdir = WORK / "v3_template_ref_suite"
    if tdir.exists():
        shutil.rmtree(tdir)
    tdir.mkdir(parents=True, exist_ok=True)

    # 1. style_reference boundary & theme_override precedence (including list chartPalette)
    fake_pptx = tdir / "wrong_ref.pptx"
    Presentation().save(str(fake_pptx))
    bp_bad = tdir / "bp_bad_ref.yaml"
    bp_bad.write_text(
        f'title: "误传PPTX校验"\nstyle_reference: "{fake_pptx.as_posix()}"\nslides:\n  - macro: cover_editorial\n    title: "测试"\n',
        encoding="utf-8",
    )
    bad_res = run_cli("compile", str(bp_bad), "-o", str(tdir / "bad_out"))
    assert bad_res.returncode != 0 and "convert" in (bad_res.stderr + bad_res.stdout).lower(), (
        f"Expected clear error prompting convert when passing .pptx to style_reference, got: {bad_res.stderr}"
    )

    ref_img = tdir / "ref_teal.png"
    Image.new("RGB", (160, 90), (12, 110, 120)).save(ref_img)
    custom_palette = ["#6C5CE7", "#00B894", "#FFD93D", "#C9C2EE"]
    bp_pri = tdir / "bp_priority.yaml"
    bp_pri.write_text(f"""
title: "主题覆盖优先级验收"
style_reference: "{ref_img.as_posix()}"
theme_override:
  colors:
    primary: "#6C5CE7"
    accent: "#00B894"
  chartPalette:
    - "#6C5CE7"
    - "#00B894"
    - "#FFD93D"
    - "#C9C2EE"
slides:
  - macro: cover_editorial
    slug: pri_cover
    title: "显式色板优先于图片取色"
    subtitle: "验证 theme_override 覆盖图片推导配色与图表色板"
""", encoding="utf-8")
    pri_deck = tdir / "pri_deck"
    pri_comp = json.loads(run_cli("compile", str(bp_pri), "-o", str(pri_deck)).stdout)
    assert pri_comp["ok"] and pri_comp["style_warnings"] == []
    pptd_pri, _ = load_yaml_safe(pri_deck / "deck.pptd")
    assert pptd_pri["theme"]["colors"]["primary"].upper() == "#6C5CE7"
    assert [c.upper() for c in pptd_pri["theme"]["chartPalette"]] == custom_palette

    bp_miss = tdir / "bp_missing_ref.yaml"
    bp_miss.write_text("""
title: "缺失参考图告警回执"
style_reference: "non_existent_ref_image.png"
theme_override:
  colors:
    primary: "#6C5CE7"
slides:
  - macro: cover_editorial
    title: "缺失参考图回退显式主题"
""", encoding="utf-8")
    miss_comp = json.loads(run_cli("compile", str(bp_miss), "-o", str(tdir / "miss_deck")).stdout)
    assert miss_comp["ok"] and len(miss_comp["style_warnings"]) == 1

    # 2. Build synthetic source template PPTX exercising all round-trip physical attributes
    prs = Presentation()
    prs.slide_width = Pt(960)
    prs.slide_height = Pt(540)
    blank = prs.slide_layouts[6]

    # Slide 1: Bleed rotated right-triangle (adj=0), semi-transparent rotated triangle,
    # schemeClr vs explicit RGB parity, literal custGeom + broken formula custGeom, asymmetric flip, line flip+arrow, nested group, off-center image crop, rich text
    s1 = prs.slides.add_slide(blank)
    s1.background.fill.solid()
    s1.background.fill.fore_color.rgb = RGBColor(0xF7, 0xF7, 0xFB)

    # (a) Bleed right triangle: adj=0, rot=90, bounds=[-40, 180, 300, 300]
    tri_r = s1.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Pt(-40), Pt(180), Pt(300), Pt(300))
    tri_r.rotation = 90.0
    tri_r.fill.solid()
    tri_r.fill.fore_color.rgb = RGBColor(0x6C, 0x5C, 0xE7)
    av_lst = tri_r._element.spPr.find(qn("a:prstGeom")).find(qn("a:avLst"))
    for ch in list(av_lst):
        av_lst.remove(ch)
    etree.SubElement(av_lst, qn("a:gd"), name="adj", fmla="val 0")

    # (b) Semi-transparent rotated triangle: alpha=60000 (0.6), rot=180
    tri_a = s1.shapes.add_shape(MSO_SHAPE.ISOSCELES_TRIANGLE, Pt(640), Pt(160), Pt(180), Pt(150))
    tri_a.rotation = 180.0
    tri_a.fill.solid()
    tri_a.fill.fore_color.rgb = RGBColor(0x00, 0xB8, 0x94)
    srgb_a = tri_a._element.spPr.find(".//" + qn("a:srgbClr"))
    etree.SubElement(srgb_a, qn("a:alpha"), val="60000")

    # (c) Theme inheritance parity: shape using <p:style><a:fillRef idx="1"><a:schemeClr val="accent1"/></a:fillRef>
    # Default python-pptx theme accent1 is #4F81BD (or read from master clrScheme); compare with explicit srgbClr of same scheme slot
    inh_shp = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(60), Pt(50), Pt(90), Pt(36))
    sp_inh = inh_shp._element.spPr
    for tag in ("a:solidFill", "a:noFill"):
        for old in sp_inh.findall(qn(tag)):
            sp_inh.remove(old)
    st_inh = inh_shp._element.find(qn("p:style"))
    fill_ref = st_inh.find(qn("a:fillRef"))
    fill_ref.set("idx", "1")
    for ch in list(fill_ref):
        fill_ref.remove(ch)
    etree.SubElement(fill_ref, qn("a:schemeClr"), val="accent1")

    # (d) Literal custom geometry icon (quote/check silhouette) + unrepresentable formula custGeom
    cust_ok = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(60), Pt(110), Pt(28), Pt(28))
    cust_ok.fill.solid()
    cust_ok.fill.fore_color.rgb = RGBColor(0xFF, 0xD9, 0x3D)
    sp_cok = cust_ok._element.spPr
    sp_cok.remove(sp_cok.find(qn("a:prstGeom")))
    cg_ok = etree.fromstring(
        f'<a:custGeom xmlns:a="{qn("a:custGeom").split("}")[0][1:]}">'
        '<a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/><a:rect l="l" t="t" r="r" b="b"/>'
        '<a:pathLst><a:path w="100" h="100">'
        '<a:moveTo><a:pt x="10" y="50"/></a:moveTo>'
        '<a:lnTo><a:pt x="40" y="80"/></a:lnTo>'
        '<a:lnTo><a:pt x="90" y="20"/></a:lnTo>'
        '<a:close/>'
        '</a:path></a:pathLst></a:custGeom>'
    )
    sp_cok.append(cg_ok)

    cust_bad = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(110), Pt(110), Pt(28), Pt(28))
    cust_bad.fill.solid()
    cust_bad.fill.fore_color.rgb = RGBColor(0xE1, 0x1D, 0x48)
    sp_cbad = cust_bad._element.spPr
    sp_cbad.remove(sp_cbad.find(qn("a:prstGeom")))
    cg_bad = etree.fromstring(
        f'<a:custGeom xmlns:a="{qn("a:custGeom").split("}")[0][1:]}">'
        '<a:avLst/><a:gdLst><a:gd name="g1" fmla="+- 50 0 0"/></a:gdLst>'
        '<a:pathLst><a:path w="100" h="100"><a:moveTo><a:pt x="g1" y="0"/></a:moveTo><a:close/></a:path></a:pathLst></a:custGeom>'
    )
    sp_cbad.append(cg_bad)

    # (e) Asymmetrically flipped arrow (records 'flip' loss) + flipped connector line with arrowhead
    arr_flip = s1.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Pt(160), Pt(110), Pt(60), Pt(28))
    arr_flip.fill.solid()
    arr_flip.fill.fore_color.rgb = RGBColor(0x6C, 0x5C, 0xE7)
    arr_flip._element.spPr.find(qn("a:xfrm")).set("flipH", "1")

    conn = s1.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(60), Pt(200), Pt(220), Pt(160))
    conn.line.color.rgb = RGBColor(0x6C, 0x5C, 0xE7)
    conn.line.width = Pt(2)
    etree.SubElement(conn._element.spPr.find(qn("a:ln")), qn("a:tailEnd"), type="triangle")

    # (f) Scaled nested group (<p:grpSp>): chOff=(0,0), chExt=(100pt,50pt) mapped to off=(60pt,230pt), ext=(200pt,100pt) (2x scale)
    grp = s1.shapes.add_group_shape()
    g_box = grp.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(10), Pt(5), Pt(40), Pt(20))
    g_box.fill.solid()
    g_box.fill.fore_color.rgb = RGBColor(0x00, 0xB8, 0x94)
    g_tb = grp.shapes.add_textbox(Pt(10), Pt(5), Pt(40), Pt(20))
    g_tb.text_frame.text = "组内标签"
    g_xfrm = grp._element.grpSpPr.xfrm
    g_xfrm.off.x, g_xfrm.off.y = Pt(60), Pt(230)
    g_xfrm.ext.cx, g_xfrm.ext.cy = Pt(200), Pt(100)
    g_xfrm.chOff.x, g_xfrm.chOff.y = 0, 0
    g_xfrm.chExt.cx, g_xfrm.chExt.cy = Pt(100), Pt(50)

    # (g) Off-center cropped image (left half red, right half blue; srcRect l=50000 keeps only blue half)
    split_im = Image.new("RGB", (100, 60), (255, 0, 0))
    split_im.paste(Image.new("RGB", (50, 60), (0, 80, 220)), (50, 0))
    im_buf = io.BytesIO()
    split_im.save(im_buf, format="PNG")
    im_buf.seek(0)
    pic = s1.shapes.add_picture(im_buf, Pt(320), Pt(230), Pt(120), Pt(72))
    bf = pic._element.find(qn("p:blipFill"))
    for old_sr in bf.findall(qn("a:srcRect")):
        bf.remove(old_sr)
    bf.insert(1, etree.Element(qn("a:srcRect"), l="50000", t="0", r="0", b="0"))

    # (h) Multi-run rich text box
    rt_box = s1.shapes.add_textbox(Pt(60), Pt(360), Pt(460), Pt(60))
    p_rt = rt_box.text_frame.paragraphs[0]
    r1 = p_rt.add_run()
    r1.text = "核心增长达 "
    r1.font.size = Pt(14)
    r1.font.color.rgb = RGBColor(0x2D, 0x34, 0x36)
    r2 = p_rt.add_run()
    r2.text = "+42.8%"
    r2.font.size = Pt(22)
    r2.font.bold = True
    r2.font.color.rgb = RGBColor(0x6C, 0x5C, 0xE7)

    # Slide 2: Table (merged purple header with white bold text + custom border) & Doughnut 55% + Column Chart
    s2 = prs.slides.add_slide(blank)
    s2.background.fill.solid()
    s2.background.fill.fore_color.rgb = RGBColor(0xF7, 0xF7, 0xFB)

    t_shp = s2.shapes.add_table(3, 3, Pt(60), Pt(50), Pt(400), Pt(160))
    tbl = t_shp.table
    tbl.cell(0, 0).merge(tbl.cell(0, 1))
    headers_t = [(0, 0, "合并表头A"), (0, 2, "表头B")]
    for ri, ci, htxt in headers_t:
        c = tbl.cell(ri, ci)
        c.fill.solid()
        c.fill.fore_color.rgb = RGBColor(0x6C, 0x5C, 0xE7)
        p = c.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = htxt
        run.font.bold = True
        run.font.size = Pt(13)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for ri in (1, 2):
        for ci in range(3):
            c = tbl.cell(ri, ci)
            c.fill.solid()
            c.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            run = c.text_frame.paragraphs[0].add_run()
            run.text = f"R{ri}C{ci}"
            run.font.size = Pt(12)
            run.font.color.rgb = RGBColor(0x2D, 0x34, 0x36)

    # Doughnut chart with holeSize=55 and custom per-slice fills
    cd_d = CategoryChartData()
    cd_d.categories = ["类别一", "类别二", "类别三"]
    cd_d.add_series("占比", (50, 30, 20))
    ch_d = s2.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Pt(500), Pt(50), Pt(380), Pt(200), cd_d).chart
    ch_d._element.xpath(".//c:doughnutChart/c:holeSize")[0].set("val", "55")
    slice_rgbs = [RGBColor(0x6C, 0x5C, 0xE7), RGBColor(0x00, 0xB8, 0x94), RGBColor(0xFF, 0xD9, 0x3D)]
    for idx_s, pt_s in enumerate(ch_d.plots[0].series[0].points):
        pt_s.format.fill.solid()
        pt_s.format.fill.fore_color.rgb = slice_rgbs[idx_s]

    # Solid Pie chart (no hole) to verify solid vs doughnut distinction
    cd_p = CategoryChartData()
    cd_p.categories = ["甲", "乙"]
    cd_p.add_series("份额", (65, 35))
    ch_p = s2.shapes.add_chart(XL_CHART_TYPE.PIE, Pt(500), Pt(270), Pt(380), Pt(200), cd_p).chart
    for idx_s, pt_s in enumerate(ch_p.plots[0].series[0].points):
        pt_s.format.fill.solid()
        pt_s.format.fill.fore_color.rgb = slice_rgbs[idx_s]

    src_pptx = tdir / "synthetic_template.pptx"
    prs.save(str(src_pptx))

    # Execute convert -> check -> export round-trip
    conv_dir = tdir / "converted_deck"
    conv_res = json.loads(run_cli("convert", str(src_pptx), "-o", str(conv_dir)).stdout)
    assert conv_res["ok"] and "summary" in conv_res
    summary = conv_res["summary"]
    assert summary["pages"] == 2 and summary["size"] == [960.0, 540.0]
    assert "#F7F7FB" in summary["backgrounds"]
    loss_kinds = {item[2] for item in summary["losses"] if len(item) >= 3}
    assert "customGeometry" in loss_kinds and "flip" in loss_kinds, f"Expected customGeometry & flip in losses, got {summary['losses']}"

    pptd_conv, _ = load_yaml_safe(conv_dir / "synthetic_template.pptd")
    assert pptd_conv["theme"]["colors"].get("primary") != "#16283C", "Hardcoded discovered_colors leaked!"
    assert pptd_conv["theme"]["colors"]["bg"] == "#F7F7FB"

    p1_data, _ = load_yaml_safe(conv_dir / "pages" / "page-1.page")
    p1_els = p1_data["elements"]
    # Failed formula custGeom (#E11D48) must NOT become a fake solid rect square
    assert not any((e.get("fill") or {}).get("color", "").upper() == "#E11D48" for e in p1_els), (
        "Unrepresentable custGeom must not emit a fake solid rectangle!"
    )
    # Bleed right triangle adj=0, rot=90
    tri_el = next(e for e in p1_els if e.get("shapeName") == "triangle" and e.get("rotation") == 90.0)
    assert tri_el["bounds"] == [-40.0, 180.0, 300.0, 300.0] and tri_el["adjustments"] == [0]
    # Semi-transparent rotated triangle alpha=0.6, rot=180
    tri_al_el = next(e for e in p1_els if e.get("shapeName") == "triangle" and e.get("rotation") == 180.0)
    assert abs(tri_al_el["fill"]["alpha"] - 0.6) < 1e-3
    # Scheme-inherited accent1 shape resolved to concrete hex
    inh_el = next(e for e in p1_els if e["bounds"] == [60.0, 50.0, 90.0, 36.0])
    assert inh_el["fill"]["color"].startswith("#") and len(inh_el["fill"]["color"]) == 7
    # Literal custGeom preserved as custom path
    cust_el = next(e for e in p1_els if e.get("shapeName") == "custom")
    assert "M 10,50 L 40,80 L 90,20 Z" in cust_el["path"]
    # Flipped connector line points bottom-left -> top-right with tail arrow
    ln_el = next(e for e in p1_els if e["elementType"] == "line")
    assert ln_el["points"] == "0,40 160,0" and ln_el.get("arrow") == [None, "arrow"]
    # Nested group 2x coordinate mapping: off(60,230) + child(10,5)*2 = (80,240), size (40*2, 20*2) = (80,40)
    grp_shapes = [e for e in p1_els if e["bounds"] == [80.0, 240.0, 80.0, 40.0]]
    assert {e["elementType"] for e in grp_shapes} == {"shape", "text"}, f"Expected flattened group shape+text at [80,240,80,40], got {p1_els}"
    # Image crop preserved
    img_el = next(e for e in p1_els if e["elementType"] == "image")
    assert img_el["crop"]["left"] == 0.5 and img_el["fit"]["mode"] == "fill"
    # Rich text preserved
    rt_el = next(e for e in p1_els if e["elementType"] == "text" and "+42.8%" in e["content"]["text"])
    assert "<strong>" in rt_el["content"]["text"] and "#6C5CE7" in rt_el["content"]["text"].upper()

    # HTML preview parity: adj=0 triangle renders vertex at left x0 (0.5 with 1pt theme border, vs 90.0 centered on 2nd triangle)
    html_p1 = build_page_html(pptd_conv, p1_data, conv_dir)
    assert 'points="0.5,0.5 299.5,299.5 0.5,299.5"' in html_p1 and 'rgba(0,184,148,0.600)' in html_p1
    p2_data, _ = load_yaml_safe(conv_dir / "pages" / "page-2.page")
    html_p2 = build_page_html(pptd_conv, p2_data, conv_dir)
    assert "A " in html_p2 and "#6c5ce7" in html_p2.lower()

    # Re-export to native .pptx and verify OOXML fidelity
    rt_pptx = tdir / "roundtrip_out.pptx"
    exp_rt = json.loads(run_cli("export", str(conv_dir), "-o", str(rt_pptx)).stdout)
    assert exp_rt["ok"] and "微软雅黑" in exp_rt["fonts"]

    prs_rt = Presentation(str(rt_pptx))
    assert len(prs_rt.slides) == 2
    # Verify cropped image exported only blue right half (no red pixels from left half)
    pic_rt = next(sh for sh in prs_rt.slides[0].shapes if sh.shape_type == 13)
    with Image.open(io.BytesIO(pic_rt.image.blob)) as pim:
        px_mid = pim.convert("RGB").getpixel((pim.width // 4, pim.height // 2))
        assert px_mid[2] > 180 and px_mid[0] < 30, f"Expected cropped blue half in exported image, got RGB {px_mid}"
    # Verify multi-run rich text exported with 2 distinct run colors
    rt_shp_out = next(sh for sh in prs_rt.slides[0].shapes if sh.has_text_frame and "+42.8%" in sh.text)
    run_clrs = [str(r.font.color.rgb) for r in rt_shp_out.text_frame.paragraphs[0].runs if r.text.strip()]
    assert "2D3436" in run_clrs and "6C5CE7" in run_clrs, f"Rich text runs flattened on export: {run_clrs}"

    # Verify Slide 2 table merged header keeps #6C5CE7 fill and WHITE #FFFFFF bold text, plus doughnut holeSize=55 vs solid pie
    tbl_rt = next(sh.table for sh in prs_rt.slides[1].shapes if sh.has_table)
    assert tbl_rt.cell(0, 0).is_merge_origin and tbl_rt.cell(0, 0).span_width == 2
    hdr_run = tbl_rt.cell(0, 0).text_frame.paragraphs[0].runs[0]
    assert str(hdr_run.font.color.rgb) == "FFFFFF" and hdr_run.font.bold is True, (
        f"Expected white bold table header text, got color={hdr_run.font.color.rgb} bold={hdr_run.font.bold}"
    )
    charts_rt = [sh.chart for sh in prs_rt.slides[1].shapes if sh.has_chart]
    assert len(charts_rt) == 2
    assert charts_rt[0].chart_type == XL_CHART_TYPE.DOUGHNUT
    assert charts_rt[0]._element.xpath(".//c:doughnutChart/c:holeSize/@val") == ["55"]
    assert charts_rt[1].chart_type == XL_CHART_TYPE.PIE

    # 3. Checker polygon silhouette hit-testing (diamond center = OK, diamond bounding-box blank corner = LowContrast) & free-page rhythm
    chk_dir = tdir / "polygon_contrast_deck"
    (chk_dir / "pages").mkdir(parents=True, exist_ok=True)
    (chk_dir / "deck.pptd").write_text("""
version: v2
title: "多边形命中与自由页节奏测试"
size: [960, 540]
theme:
  colors:
    bg: "#F7F7FB"
    text: "#2D3436"
pages:
  - pages/page-1.page
  - pages/page-2.page
  - pages/page-3.page
  - pages/page-4.page
""", encoding="utf-8")
    # Page 1: purple diamond [100, 140, 120, 120]; text_inside centered at [140, 185, 40, 30]; text_corner outside polygon at [102, 142, 24, 20]
    (chk_dir / "pages" / "page-1.page").write_text("""
pageType: content
background: {type: solid, color: "#F7F7FB"}
elements:
  - {elementId: title_1, elementType: text, bounds: [48, 36, 500, 36], content: {text: "多边形背景对比度正反例", fontSize: 24, bold: true, color: "#2D3436"}}
  - {elementId: dia_bg, elementType: shape, shapeName: diamond, bounds: [100, 140, 120, 120], fill: {type: solid, color: "#6C5CE7"}}
  - {elementId: text_inside, elementType: text, bounds: [140, 185, 40, 30], content: {text: "01", fontSize: 18, bold: true, color: "#FFFFFF", align: [center, middle]}}
  - {elementId: text_corner, elementType: text, bounds: [100, 140, 22, 18], content: {text: "角", fontSize: 13, bold: true, color: "#FFFFFF", align: [left, top]}}
  - {elementId: filler_b, elementType: shape, shapeName: rect, bounds: [48, 310, 864, 160], fill: {type: solid, color: "#E9E5FB"}}
""", encoding="utf-8")
    for p_i in (2, 3, 4):
        (chk_dir / "pages" / f"page-{p_i}.page").write_text(f"""
pageType: content
background: {{type: solid, color: "#F7F7FB"}}
elements:
  - {{elementId: t_{p_i}, elementType: text, bounds: [48, 36, 500, 36], content: {{text: "自由画布页 {p_i}", fontSize: 24, bold: true, color: "#2D3436"}}}}
  - {{elementId: s_{p_i}, elementType: shape, shapeName: rect, bounds: [48, 120, 864, 340], fill: {{type: solid, color: "#E9E5FB"}}}}
""", encoding="utf-8")
    poly_chk = json.loads(run_cli("check", str(chk_dir), "--json").stdout)
    low_ids = {iss["elementId"] for iss in poly_chk["issues"] if iss["type"] == "LowContrast"}
    assert "text_inside" not in low_ids, f"False positive LowContrast inside dark diamond: {poly_chk['lines']}"
    assert "text_corner" in low_ids, f"Expected LowContrast on white text in diamond's empty corner: {poly_chk['lines']}"
    assert not any(iss["type"] == "RhythmWarning" for iss in poly_chk["issues"]), (
        f"Unknown free-canvas pages should not trigger false RhythmWarning: {poly_chk['lines']}"
    )

    # 4. Raw .page direct curated_media resolution (zero manual file copying) + path-traversal block
    direct_dir = tdir / "direct_curated_deck"
    (direct_dir / "pages").mkdir(parents=True, exist_ok=True)
    (direct_dir / "deck.pptd").write_text("""
version: v2
title: "参考模板页直引内置图库测试"
size: [960, 540]
theme:
  colors:
    bg: "#F7F7FB"
    text: "#2D3436"
    primary: "#6C5CE7"
pages:
  - pages/page-1.page
""", encoding="utf-8")
    (direct_dir / "pages" / "page-1.page").write_text("""
pageType: content
background: {type: image, src: "covers_16x9/cov_02_tech_01.jpg"}
elements:
  - {elementId: scrim, elementType: shape, shapeName: rect, bounds: [0, 0, 960, 540], fill: {type: solid, color: "#F7F7FB", alpha: 0.88}}
  - {elementId: hdr_ic, elementType: icon, iconName: "fas:microchip", bounds: [48, 40, 28, 28], fill: {color: "$primary"}}
  - {elementId: hdr_t, elementType: text, bounds: [86, 36, 620, 38], content: {text: "参考模板页零拷贝直引 3D 主体与实景配图", fontSize: 24, bold: true, color: "#2D3436"}}
  - {elementId: slot_inset, elementType: image, src: "insets_4x3/ins_04.jpg", bounds: [48, 120, 420, 320], fit: {mode: "cover"}}
  - {elementId: hero_3d, elementType: image, src: "cutouts_png/cut_03_ai_chip.png", bounds: [620, 140, 240, 240], fit: {mode: "contain"}}
  - {elementId: cap_t, elementType: text, bounds: [560, 400, 340, 36], content: {text: "内置 3D 透明主体与实景图直通校验与导出", fontSize: 14, color: "#2D3436", align: [center, middle]}}
""", encoding="utf-8")
    dir_chk = json.loads(run_cli("check", str(direct_dir), "--json").stdout)
    assert dir_chk["ok"] and not any(iss["type"] == "SrcNotFound" for iss in dir_chk["issues"]), (
        f"Direct curated_media reference failed check: {dir_chk['lines']}"
    )
    dir_pptx = tdir / "direct_curated.pptx"
    dir_exp = json.loads(run_cli("export", str(direct_dir), "-o", str(dir_pptx)).stdout)
    assert dir_exp["ok"] and dir_exp["media_count"] == 3 and dir_exp["skipped_images"] == [], (
        f"Expected 3 curated media images exported directly without manual copy, got: {dir_exp}"
    )

    # Path traversal outside deck_root and SKILL_ROOT/assets must still be blocked
    (direct_dir / "pages" / "page-1.page").write_text("""
pageType: content
background: {type: solid, color: "#F7F7FB"}
elements:
  - {elementId: hdr_t, elementType: text, bounds: [48, 36, 620, 38], content: {text: "越界路径安全拦截", fontSize: 24, bold: true, color: "#2D3436"}}
  - {elementId: bad_img, elementType: image, src: "../../SKILL.md", bounds: [48, 120, 300, 200]}
""", encoding="utf-8")
    bad_chk = json.loads(run_cli("check", str(direct_dir), "--no-dom", "--json").stdout)
    assert any(iss["type"] == "SrcNotFound" and iss["elementId"] == "bad_img" for iss in bad_chk["issues"]), (
        f"Traversal outside allowed roots must fail check: {bad_chk['lines']}"
    )
    bad_exp = json.loads(run_cli("export", str(direct_dir), "-o", str(tdir / "bad_trav.pptx")).stdout)
    assert "../../SKILL.md" in bad_exp["skipped_images"]

    print("  [V3 Template Reference: Theme Priority + Scheme Inheritance + Full OOXML Round-Trip + Polygon Contrast + Direct Curated Media]: PASS")


def test_iss029_audit_regressions() -> None:
    """Regression suite for ISS-029: horizontal bar encode roundtrip, multi-series scatter/bubble & area_100,
    transparent PNG contrast sampling, duplicate-basename image localization, darkBg gradient sync,
    patch el --fill on text/alpha-shape, and style-dna non-image graceful error."""
    import yaml
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.util import Pt
    from PIL import Image

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    tdir = WORK / "iss029_audit"
    if tdir.exists():
        shutil.rmtree(tdir)
    tdir.mkdir(parents=True, exist_ok=True)

    # 1. Horizontal bar chart round-trip (convert -> check/HTML -> export) + ECharts reversed encode ({y: cat, x: val})
    prs = Presentation()
    prs.slide_width = Pt(960)
    prs.slide_height = Pt(540)
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    cd = CategoryChartData()
    cd.categories = ["华东", "华南", "华北"]
    cd.add_series("销量", (120, 95, 80))
    sl.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Pt(80), Pt(100), Pt(760), Pt(340), cd)
    hbar_in = tdir / "hbar_in.pptx"
    prs.save(str(hbar_in))

    hbar_deck = tdir / "hbar_deck"
    conv_r = run_cli("convert", str(hbar_in), "-o", str(hbar_deck))
    assert conv_r.returncode == 0, f"convert horizontal bar failed: {conv_r.stderr}"
    chk_r = run_cli("check", str(hbar_deck), "--json")
    assert chk_r.returncode == 0, f"check horizontal bar crashed: {chk_r.stderr}\n{chk_r.stdout}"
    hbar_out = tdir / "hbar_out.pptx"
    exp_r = run_cli("export", str(hbar_deck), "-o", str(hbar_out))
    assert exp_r.returncode == 0 and hbar_out.exists(), f"export horizontal bar failed: {exp_r.stderr}"
    prs_back = Presentation(str(hbar_out))
    assert prs_back.slides[0].shapes[0].chart.chart_type == XL_CHART_TYPE.BAR_CLUSTERED

    # Reversed ECharts-style horizontal bar + multi-series scatter/bubble + 100% stacked area
    adv_dir = tdir / "adv_charts_deck"
    (adv_dir / "pages").mkdir(parents=True, exist_ok=True)
    (adv_dir / "deck.pptd").write_text("""
version: v2
title: "高级图表回归验证"
size: [960, 540]
theme:
  colors:
    bg: "#FFFFFF"
    text: "#0F172A"
    primary: "#1D4ED8"
    accent: "#DC2626"
pages:
  - pages/page-1.page
""", encoding="utf-8")
    (adv_dir / "pages" / "page-1.page").write_text("""
pageType: content
background: {type: solid, color: "#FFFFFF"}
elements:
  - {elementId: t0, elementType: text, bounds: [48, 24, 600, 32], content: {text: "横柱与多系列散点气泡及百分比面积图", fontSize: 20, bold: true, color: "#0F172A"}}
  - elementId: hbar_ec
    elementType: chart
    bounds: [48, 70, 420, 200]
    yAxis: {type: category}
    data:
      cols: [region, sales]
      rows: [["华东", 120], ["华南", 95], ["华北", 80]]
    series:
      - {type: bar, name: "销量", encode: {y: region, x: sales}}
  - elementId: scat_2s
    elementType: chart
    bounds: [492, 70, 420, 200]
    data:
      cols: [x1, y1, x2, y2]
      rows: [[10, 20, 15, 25], [30, 45, 35, 50]]
    series:
      - {type: scatter, name: "A组", encode: {x: x1, y: y1}}
      - {type: scatter, name: "B组", encode: {x: x2, y: y2}}
  - elementId: bub_2s
    elementType: chart
    bounds: [48, 290, 420, 210]
    data:
      cols: [x1, y1, s1, x2, y2, s2]
      rows: [[10, 20, 5, 12, 24, 8], [30, 45, 12, 28, 40, 10]]
    series:
      - {type: bubble, name: "Q1", encode: {x: x1, y: y1, size: s1}}
      - {type: bubble, name: "Q2", encode: {x: x2, y: y2, size: s2}}
  - elementId: area_pct
    elementType: chart
    bounds: [492, 290, 420, 210]
    data:
      cols: [q, a, b]
      rows: [["Q1", 40, 60], ["Q2", 55, 45], ["Q3", 70, 30]]
    series:
      - {type: area, name: "国内", stack: percent, encode: {x: q, y: a}}
      - {type: area, name: "海外", stack: percent, encode: {x: q, y: b}}
""", encoding="utf-8")
    adv_chk = json.loads(run_cli("check", str(adv_dir), "--json").stdout)
    assert adv_chk["ok"], f"adv charts check failed: {adv_chk['lines']}"
    adv_pptx = tdir / "adv_charts.pptx"
    adv_exp = json.loads(run_cli("export", str(adv_dir), "-o", str(adv_pptx)).stdout)
    assert adv_exp["ok"]
    prs_adv = Presentation(str(adv_pptx))
    charts_adv = [sh.chart for sh in prs_adv.slides[0].shapes if sh.has_chart]
    assert len(charts_adv) == 4
    assert charts_adv[0].chart_type == XL_CHART_TYPE.BAR_CLUSTERED
    assert len(charts_adv[1].series) == 2 and charts_adv[1].chart_type == XL_CHART_TYPE.XY_SCATTER
    assert len(charts_adv[2].series) == 2 and charts_adv[2].chart_type == XL_CHART_TYPE.BUBBLE
    assert charts_adv[3].chart_type == XL_CHART_TYPE.AREA_STACKED_100

    # 2. Transparent PNG cutout margin must NOT trigger false LowContrast as solid #000000
    tr_dir = tdir / "trans_png_deck"
    (tr_dir / "pages").mkdir(parents=True, exist_ok=True)
    (tr_dir / "media").mkdir(parents=True, exist_ok=True)
    rgba_cut = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    for px_x in range(120, 200):
        for px_y in range(120, 200):
            rgba_cut.putpixel((px_x, px_y), (30, 120, 220, 255))
    rgba_cut.save(tr_dir / "media" / "cutout.png")
    dark_bg_img = Image.new("RGB", (960, 540), (15, 23, 42))
    dark_bg_img.save(tr_dir / "media" / "dark_bg.png")

    (tr_dir / "deck.pptd").write_text("""
version: v2
title: "透明PNG对比度回归"
size: [960, 540]
theme:
  colors:
    bg: "#F8FAFC"
    text: "#0F172A"
pages:
  - pages/page-1.page
  - pages/page-2.page
""", encoding="utf-8")
    # Page 1: light solid bg + transparent cutout margin behind dark text -> MUST NOT flag LowContrast
    (tr_dir / "pages" / "page-1.page").write_text("""
pageType: content
background: {type: solid, color: "#F8FAFC"}
elements:
  - {elementId: t1, elementType: text, bounds: [48, 36, 520, 36], content: {text: "透明PNG边角不误报黑底对比度", fontSize: 22, bold: true, color: "#0F172A"}}
  - {elementId: cut1, elementType: image, src: "media/cutout.png", bounds: [100, 120, 320, 320]}
  - {elementId: over_transparent, elementType: text, bounds: [110, 130, 150, 40], content: {text: "透明边角上深色字", fontSize: 16, bold: true, color: "#0F172A"}}
  - {elementId: balance_box, elementType: shape, shapeName: rect, bounds: [500, 120, 412, 320], fill: {type: solid, color: "#E2E8F0"}}
""", encoding="utf-8")
    # Page 2: dark image bg + transparent cutout margin + dark text -> MUST fall through to dark_bg and flag LowContrast
    (tr_dir / "pages" / "page-2.page").write_text("""
pageType: content
background: {type: image, src: "media/dark_bg.png"}
elements:
  - {elementId: t2, elementType: text, bounds: [48, 36, 520, 36], content: {text: "穿透透明层仍检出深底暗字", fontSize: 22, bold: true, color: "#FFFFFF"}}
  - {elementId: cut2, elementType: image, src: "media/cutout.png", bounds: [100, 120, 320, 320]}
  - {elementId: dark_on_dark, elementType: text, bounds: [110, 130, 150, 40], content: {text: "暗底深字真缺陷", fontSize: 16, bold: true, color: "#0F172A"}}
""", encoding="utf-8")
    tr_p1 = json.loads(run_cli("check", str(tr_dir), "-p", "1", "--no-dom", "--json").stdout)
    assert not any(i["type"] == "LowContrast" and i["elementId"] == "over_transparent" for i in tr_p1["issues"]), (
        f"Transparent PNG corner falsely flagged LowContrast: {tr_p1['lines']}"
    )
    tr_p2 = json.loads(run_cli("check", str(tr_dir), "-p", "2", "--no-dom", "--json").stdout)
    assert any(i["type"] == "LowContrast" and i["elementId"] == "dark_on_dark" for i in tr_p2["issues"]), (
        f"Expected LowContrast falling through transparent PNG to dark_bg: {tr_p2['lines']}"
    )

    # 3. Duplicate-basename user images + stale cache refresh + darkBgLight/darkBgDeep sync
    dir_a = tdir / "src_a"
    dir_b = tdir / "src_b"
    dir_a.mkdir()
    dir_b.mkdir()
    Image.new("RGB", (120, 90), (220, 38, 38)).save(dir_a / "photo.png")
    Image.new("RGB", (120, 90), (37, 99, 235)).save(dir_b / "photo.png")
    dup_bp = tdir / "dup_bp.yaml"
    dup_bp.write_text(f"""
title: "同名图片去重与深色渐变同步"
theme_id: cleanroom_optical_silver
theme_override:
  colors:
    darkBg: "#1F0A14"
slides:
  - pageType: content
    elements:
      - {{elementId: t1, elementType: text, bounds: [48, 36, 400, 32], content: {{text: "图A", fontSize: 22, color: "$text"}}}}
      - {{elementId: im1, elementType: image, src: "{dir_a.as_posix()}/photo.png", bounds: [48, 100, 360, 260]}}
  - pageType: content
    elements:
      - {{elementId: t2, elementType: text, bounds: [48, 36, 400, 32], content: {{text: "图B", fontSize: 22, color: "$text"}}}}
      - {{elementId: im2, elementType: image, src: "{dir_b.as_posix()}/photo.png", bounds: [48, 100, 360, 260]}}
""", encoding="utf-8")
    dup_deck = tdir / "dup_deck"
    dup_comp = json.loads(run_cli("compile", str(dup_bp), "-o", str(dup_deck)).stdout)
    assert dup_comp["ok"] and dup_comp["copied_media"] == 2, f"Expected 2 distinct media files, got {dup_comp}"
    p1_src = yaml.safe_load((dup_deck / "pages" / "01_content.page").read_text(encoding="utf-8"))["elements"][1]["src"]
    p2_src = yaml.safe_load((dup_deck / "pages" / "02_content.page").read_text(encoding="utf-8"))["elements"][1]["src"]
    assert p1_src != p2_src, f"Duplicate basename images collided to same path: {p1_src}"
    assert (dup_deck / p1_src).read_bytes() != (dup_deck / p2_src).read_bytes()

    # Check darkBgLight/darkBgDeep synced to custom darkBg (#1F0A14)
    pptd_dup = yaml.safe_load((dup_deck / "deck.pptd").read_text(encoding="utf-8"))
    from scripts.core.skeleton_expander import derive_dark_gradient_stops
    exp_top, _exp_mid, exp_bot = derive_dark_gradient_stops("#1F0A14")
    assert pptd_dup["theme"]["colors"]["darkBgLight"] == exp_top
    assert pptd_dup["theme"]["colors"]["darkBgDeep"] == exp_bot

    # Modify dir_a/photo.png and recompile into same dup_deck -> must refresh bytes
    Image.new("RGB", (120, 90), (22, 163, 74)).save(dir_a / "photo.png")
    new_bytes = (dir_a / "photo.png").read_bytes()
    run_cli("compile", str(dup_bp), "-o", str(dup_deck))
    assert (dup_deck / "media" / "photo.png").read_bytes() == new_bytes, "Updated source image did not refresh media/photo.png"

    # 4. patch el --fill on text vs alpha shape
    patch_dir = tdir / "patch_fill_deck"
    (patch_dir / "pages").mkdir(parents=True, exist_ok=True)
    (patch_dir / "deck.pptd").write_text("version: v2\ntitle: t\nsize: [960, 540]\npages: [pages/p1.page]\n", encoding="utf-8")
    (patch_dir / "pages" / "p1.page").write_text("""
pageType: content
background: {type: solid, color: "#FFFFFF"}
elements:
  - {elementId: txt1, elementType: text, bounds: [48, 36, 400, 36], content: {text: "标题", fontSize: 22, color: "#111111"}}
  - {elementId: shp1, elementType: shape, shapeName: rect, bounds: [48, 120, 300, 120], fill: {type: solid, color: "#000000", alpha: 0.45}}
""", encoding="utf-8")
    r_pt = run_cli("patch", "el", str(patch_dir), "-p", "1", "--id", "txt1", "--fill", "#DC2626")
    assert r_pt.returncode == 0
    r_ps = run_cli("patch", "el", str(patch_dir), "-p", "1", "--id", "shp1", "--fill", "#1D4ED8")
    assert r_ps.returncode == 0
    p_after = yaml.safe_load((patch_dir / "pages" / "p1.page").read_text(encoding="utf-8"))
    el_txt = p_after["elements"][0]
    el_shp = p_after["elements"][1]
    assert el_txt["content"]["color"] == "#DC2626" and "fill" not in el_txt
    assert el_shp["fill"]["color"] == "#1D4ED8" and el_shp["fill"]["alpha"] == 0.45

    # 5. style-dna on .pptx or invalid image file returns clean JSON error (no traceback)
    r_sd1 = run_cli("style-dna", str(hbar_in))
    assert r_sd1.returncode != 0 and json.loads(r_sd1.stdout)["ok"] is False
    bad_file = tdir / "not_an_image.png"
    bad_file.write_text("not really a png", encoding="utf-8")
    r_sd2 = run_cli("style-dna", str(bad_file))
    assert r_sd2.returncode != 0 and json.loads(r_sd2.stdout)["ok"] is False

    print("  [ISS-029 Audit Regressions: HorizBar + MultiSeries/Area100 + TransparentPNG + DupMedia + DarkBgSync + PatchFill + StyleDNA]: PASS")


def test_iss032_desktop_regressions() -> None:
    """Verify ISS-032 fixes: zero-@ docs, dot-anchor connectors, <br/> HTML/PPTX parity, scrim alpha-blend & float --scale."""
    import sys
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.core.layout_solver import _parse_endpoint
    from scripts.core.renderer_html import _resolve_rich_text_html

    # 1. SKILL.md and references/*.md must contain zero '@' so enterprise DLP user:pass@host regex cannot redact docs
    for doc_p in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
        txt = doc_p.read_text(encoding="utf-8")
        assert "@" not in txt, f"Unexpected '@' in {doc_p.name} (triggers enterprise DLP redaction)"

    # 2. Connector endpoint parser supports both dot-anchor (.right) and legacy (@right) without breaking dotted IDs
    assert _parse_endpoint("nodeA.right") == ("nodeA", "right")
    assert _parse_endpoint("nodeB.left") == ("nodeB", "left")
    assert _parse_endpoint("nodeA@top") == ("nodeA", "top")
    assert _parse_endpoint("svc.v1.bottom") == ("svc.v1", "bottom")
    assert _parse_endpoint("svc.v1") == ("svc.v1", None)

    # 3. HTML renderer treats bare <br/> (and <u>/<a>/<sup>/<sub>) as rich text rather than escaping to literal &lt;br/&gt;
    br_html = _resolve_rich_text_html("第一行<br/>第二行", {})
    assert "&lt;br" not in br_html and "<br/>" in br_html, f"<br/> was escaped in HTML preview: {br_html}"
    u_html = _resolve_rich_text_html("强调<u>下划线</u>文本", {})
    assert "&lt;u&gt;" not in u_html and "<u>下划线</u>" in u_html

    # 4. End-to-end compile with dot-anchors + bare <br/> + semi-transparent scrim (alpha=0.35) + float --scale 1.5
    tdir = WORK / "iss032_regressions"
    if tdir.exists():
        shutil.rmtree(tdir)
    tdir.mkdir(parents=True, exist_ok=True)

    # Create a mid-bright background image (#B4B4B4): raw white text on #B4B4B4 is ~2.1:1 (< 2.6 LowContrast),
    # but with a dark scrim (#000000, alpha=0.35), composited bg is #757575 -> contrast with #FFFFFF is ~4.7:1 (PASS!)
    from PIL import Image
    bg_img = tdir / "mid_bright.png"
    Image.new("RGB", (320, 180), (180, 180, 180)).save(bg_img)

    bp_path = tdir / "blueprint.yaml"
    bp_path.write_text(f"""theme_id: minimal_ivory_navy
slides:
  - slug: dot_conn_br
    chrome: true
    section: "01 · 架构"
    title: "语义连线点语法与换行一致性"
    layout:
      type: row
      gap: 24
      children:
        - {{id: left_box, surface: card, title: "左侧节点", body: "第一行<br/>第二行"}}
        - {{id: right_box, surface: card, title: "右侧节点", body: "正常展示"}}
    connectors:
      - {{from: "left_box.right", to: "right_box.left", route: orthogonal, label: "数据流"}}
  - slug: scrim_blend_check
    chrome: false
    background: {{type: image, src: "{bg_img.as_posix()}"}}
    elements:
      - elementId: mild_scrim
        elementType: shape
        bounds: [0, 0, 960, 540]
        shapeName: rect
        fill: {{type: solid, color: "#000000", alpha: 0.35}}
      - elementId: title_on_scrim
        elementType: text
        bounds: [60, 180, 600, 90]
        content:
          text: "半透明遮罩混色<br/>对比度实测"
          fontSize: 32
          bold: true
          color: "#FFFFFF"
""", encoding="utf-8")

    deck_dir = tdir / "deck"
    r_comp = run_cli("compile", str(bp_path), "-o", str(deck_dir))
    assert r_comp.returncode == 0, f"compile failed: {r_comp.stderr}"
    comp_j = json.loads(r_comp.stdout)
    assert not comp_j.get("connector_warnings"), f"dot-anchor connector warnings: {comp_j}"

    r_chk = run_cli("check", str(deck_dir), "--json")
    chk_j = json.loads(r_chk.stdout)
    lc_issues = [i for i in chk_j.get("issues", []) if i.get("type") == "LowContrast" and i.get("elementId") == "title_on_scrim"]
    assert not lc_issues, f"Expected alpha=0.35 dark scrim over #B4B4B4 to pass LowContrast via blending, got: {lc_issues}"

    shots_dir = tdir / "shots"
    r_shot = run_cli("screenshot", str(deck_dir), "-o", str(shots_dir), "--scale", "1.5", "--no-sheet")
    assert r_shot.returncode == 0, f"float --scale 1.5 failed: {r_shot.stderr}"
    shot_j = json.loads(r_shot.stdout)
    with Image.open(shot_j["pages"][0]) as im:
        assert im.size == (1440, 810), f"Expected 1440x810 for --scale 1.5, got {im.size}"

    out_pptx = tdir / "out.pptx"
    r_exp = run_cli("export", str(deck_dir), "-o", str(out_pptx))
    assert r_exp.returncode == 0, f"export failed: {r_exp.stderr}"
    prs = Presentation(str(out_pptx))
    all_txt = "\n".join(shp.text_frame.text for sl in prs.slides for shp in sl.shapes if shp.has_text_frame)
    assert "<br" not in all_txt and "第一行\n第二行" in all_txt, f"Unexpected <br/> handling in PPTX: {all_txt!r}"

    print("  [ISS-032 Desktop Regressions: Zero-@ Docs + Dot Anchors + <br/> Parity + Scrim Alpha-Blend + Float Scale]: PASS")


def test_iss033_layout_diversity_variants() -> None:
    """Verify ISS-033: 16-theme layout_profiles, all 5 portal macros x variants (light + dark), check 0-error, and PPTX export."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from scripts.core.layout_variants import ALLOWED_VARIANTS, LAYOUT_PROFILES
    from scripts.core.skeleton_expander import load_themes

    # 1. Every theme in themes.json must have a valid layout_profile
    themes = load_themes()
    assert len(themes) >= 16
    for tid, cfg in themes.items():
        prof = cfg.get("layout_profile")
        assert prof in LAYOUT_PROFILES, f"Theme {tid} missing or invalid layout_profile: {prof}"

    tdir = WORK / "iss033_layout_diversity"
    if tdir.exists():
        shutil.rmtree(tdir)
    tdir.mkdir(parents=True, exist_ok=True)

    # 2. Test explicit variants across all 5 macros on a light theme (stone_burgundy_exec)
    bp_light = tdir / "bp_light_variants.yaml"
    bp_light.write_text("""theme_id: stone_burgundy_exec
title: "版式多样性全变体回归测试"
footer_text: "回归测试"
slides:
  - {macro: cover_split_image, slug: cov_tb, variant: top_bottom_editorial, kicker: "CULTURE", title: "上留白大字与下宽画幅封面", subtitle: "纯净画幅不加脏蒙版", image: "covers_16x9/cov_warm_05.jpg", org: "测试组", date: "2026.12"}
  - {macro: cover_split_image, slug: cov_ls, variant: left_solid_split, kicker: "SPLIT", title: "左深实色右出血图封面", subtitle: "硬切分屏强视觉识别", image: "covers_16x9/cov_warm_05.jpg", org: "测试组", date: "2026.12"}
  - {macro: cover_split_image, slug: cov_cp, variant: center_poster, kicker: "POSTER", title: "居中双框典雅海报封面", subtitle: "大面积留白呼吸感", image: "covers_16x9/cov_warm_05.jpg", org: "测试组", date: "2026.12"}
  - macro: toc_editorial
    slug: toc_grid
    variant: grid_cards
    section: "CONTENTS"
    title: "四章网格目录布局"
    items:
      - {title: "千年成书脉络", desc: "从史实到百回本的演化历程"}
      - {title: "团队组织隐喻", desc: "五人远征团队的互补治理模型"}
      - {title: "心性修炼哲学", desc: "九九八十一难背后的自我成长"}
      - {title: "当代全球回响", desc: "跨媒介重构东方文化符号"}
  - macro: toc_editorial
    slug: toc_cols
    variant: columns
    section: "CONTENTS"
    title: "横向四栏巨型数字目录"
    items:
      - {title: "千年成书脉络", desc: "史实与民间说唱合流"}
      - {title: "团队组织隐喻", desc: "角色分工与权力制衡"}
      - {title: "心性修炼哲学", desc: "破执与内在自律成长"}
      - {title: "当代全球回响", desc: "走向世界的文化名片"}
  - macro: toc_editorial
    slug: toc_dark
    variant: dark_split
    section: "CONTENTS"
    toc_heading: "四个维度读懂经典"
    toc_desc: "系统拆解四大文化纵深。"
    items:
      - {title: "千年成书脉络", desc: "史实与民间说唱合流"}
      - {title: "团队组织隐喻", desc: "角色分工与权力制衡"}
      - {title: "心性修炼哲学", desc: "破执与内在自律成长"}
      - {title: "当代全球回响", desc: "走向世界的文化名片"}
  - macro: chapter_divider
    slug: ch_sp
    variant: split_panel
    number: "01"
    title: "左深大数字右导览章节页"
    subtitle: "兼顾视觉转场与章节导航"
    items: ["核心视角一：结构演进", "核心视角二：机制拆解", "核心视角三：当代启示"]
  - {macro: chapter_divider, slug: ch_cm, variant: center_minimal, number: "02", title: "居中 68pt 双线大号章节页", subtitle: "远距一眼识别章节序号"}
  - {macro: chapter_divider, slug: ch_bb, variant: bottom_band, number: "03", title: "上纯净画幅下深通栏章节页", subtitle: "保持原图 100% 通透质感", image: "chapters_16x9/ch_warm_03.jpg"}
  - macro: timeline_horizontal
    slug: tl_vs
    variant: vertical_steps
    section: "01 · 演进"
    title: "纵向阶梯编号流时间轴（含底部结论条）"
    so_what: "纵向阶梯布局在字数更丰富时依然保持高可读性。"
    stages:
      - {time: "第一阶段", title: "史实原型", desc: "奠定西行地理与精神底图"}
      - {time: "第二阶段", title: "民间演义", desc: "话本杂剧丰富奇幻主线"}
      - {time: "第三阶段", title: "百回本定型", desc: "完成整体哲学结构编排", highlight: true}
      - {time: "第四阶段", title: "当代新生", desc: "影视动画与游戏全球破圈"}
  - {macro: closing_loop, slug: cl_cs, variant: center_signoff, title: "居中双框收尾金句", subtitle: "愿带着韧性与智慧走好每一步", org: "测试组", contact: "欢迎交流 · Q&A", date: "2026.12"}
  - macro: closing_loop
    slug: cl_ss
    variant: split_summary
    title: "左右分屏核心收束封底"
    subtitle: "三项关键带走结论"
    next_steps: ["团队互补形成长期韧性", "破执成长决定能力上限", "经典叙事持续跨媒介焕新"]
    org: "测试组"
  - {macro: closing_loop, slug: cl_be, variant: banner_echo, title: "首尾呼应宽画幅收尾页", subtitle: "自动继承封面底图营造谢幕仪式感", org: "测试组", date: "2026.12"}
""", encoding="utf-8")

    deck_light = tdir / "deck_light"
    r_c1 = run_cli("compile", str(bp_light), "-o", str(deck_light))
    assert r_c1.returncode == 0, f"light variants compile failed: {r_c1.stderr}"
    c1 = json.loads(r_c1.stdout)
    assert c1["layout_profile"] == "poster"
    assert len(c1["resolved_variants"]) == 13 and not c1["style_warnings"]

    chk1 = json.loads(run_cli("check", str(deck_light), "--json").stdout)
    assert chk1["ok"], f"light variants check failed: {chk1['lines']}"

    pptx1 = tdir / "light_variants.pptx"
    assert run_cli("export", str(deck_light), "-o", str(pptx1)).returncode == 0
    assert len(Presentation(str(pptx1)).slides) == 13

    # 3. Verify dark theme auto layout_profile (obsidian_pioneer_red -> showcase) + unknown variant graceful fallback
    bp_dark = tdir / "bp_dark_auto.yaml"
    bp_dark.write_text("""theme_id: obsidian_pioneer_red
title: "深色主题自动气质回归"
slides:
  - {macro: cover_split_image, slug: cov, kicker: "LAUNCH", title: "深色主题自动分屏封面", subtitle: "自动匹配 showcase 气质", image: "covers_16x9/cov_07_brand_01.jpg"}
  - macro: toc_editorial
    slug: toc
    toc_heading: "发布议程"
    items:
      - {title: "架构突破", desc: "全新纯电平台"}
      - {title: "智能座舱", desc: "全域交互升级"}
      - {title: "量产节奏", desc: "年底全国交付"}
  - {macro: chapter_divider, slug: ch1, number: "01", title: "深色通栏底带章节页", subtitle: "不压花原图质感", image: "chapters_16x9/ch_dark_02.jpg"}
  - {macro: closing_loop, slug: cl_bad, variant: nonexistent_style, title: "首尾呼应自动收尾", subtitle: "未知变体自动优雅回退并告警"}
""", encoding="utf-8")

    deck_dark = tdir / "deck_dark"
    r_c2 = run_cli("compile", str(bp_dark), "-o", str(deck_dark))
    assert r_c2.returncode == 0, f"dark auto compile failed: {r_c2.stderr}"
    c2 = json.loads(r_c2.stdout)
    assert c2["layout_profile"] == "showcase"
    rv_map = {item["macro"]: item["variant"] for item in c2["resolved_variants"]}
    assert rv_map == {
        "cover_split_image": "left_solid_split",
        "toc_editorial": "dark_split",
        "chapter_divider": "bottom_band",
        "closing_loop": "banner_echo",
    }, f"Unexpected showcase profile resolution: {rv_map}"
    assert any("nonexistent_style" in w for w in c2["style_warnings"]), f"Expected unknown variant warning: {c2['style_warnings']}"

    chk2 = json.loads(run_cli("check", str(deck_dark), "--json").stdout)
    assert chk2["ok"], f"dark auto variants check failed: {chk2['lines']}"

    pptx2 = tdir / "dark_auto.pptx"
    assert run_cli("export", str(deck_dark), "-o", str(pptx2)).returncode == 0
    assert len(Presentation(str(pptx2)).slides) == 4

    print("  [ISS-033 Layout Diversity: 16 Theme Profiles + 5 Portal Macros x 13 New Variants (Light & Dark) + PPTX Export]: PASS")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    print("Running Unit & Edge-Case Tests...")
    test_negative_checks_and_autofix()
    test_all_7_atomic_elements_and_charts()
    test_p0_visual_upgrade_features()
    test_p1_visual_upgrade_features()
    test_p2_tier3_visual_upgrade_features()
    test_p0_harness_balance_contrast_and_collision()
    test_p1a_3d_cutouts_icons_and_media_recommender()
    test_p1b_tonal_fields_so_what_window_frame_and_rhythm()
    test_route_a_phase1_vector_optical_typography_and_checker()
    test_route_b_phase2_layout_connectors_and_storytelling()
    test_patch_theme_dark_gradient_sync_and_legacy_migration()
    test_v3_template_reference_roundtrip_and_harness()
    test_iss029_audit_regressions()
    test_iss032_desktop_regressions()
    test_iss033_layout_diversity_variants()
    print("ALL UNIT & EDGE-CASE TESTS PASSED 100%!")


if __name__ == "__main__":
    main()
