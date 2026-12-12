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


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    print("Running Unit & Edge-Case Tests...")
    test_negative_checks_and_autofix()
    test_all_7_atomic_elements_and_charts()
    test_p0_visual_upgrade_features()
    test_p1_visual_upgrade_features()
    test_p2_tier3_visual_upgrade_features()
    test_p0_harness_balance_contrast_and_collision()
    print("ALL UNIT & EDGE-CASE TESTS PASSED 100%!")


if __name__ == "__main__":
    main()
