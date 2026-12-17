#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Task 14: 4-Checkpoint Browser Preview vs Real Office Rendering Parity Regression Suite.

Builds 8 desensitized high-risk slides covering historical preview-vs-Office discrepancies,
runs compile -> check -> screenshot -> export -> audit -> Office PDF/PNG render -> pixel diff screening,
and outputs per-page side-by-side + diff heatmap PNGs and a structured parity_report.json.

Backends:
  - libreoffice (soffice.com / soffice --headless --convert-to pdf + PyMuPDF)
  - wps         (Windows COM Kwpp.Application / WPP.Application on target intranet WPS host)
  - powerpoint  (Windows COM PowerPoint.Application)
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.core.audit_pptx import audit_pptx
from scripts.core.checker import check_deck_full
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.renderer_html import render_deck_screenshots
from scripts.core.skeleton_expander import compile_blueprint_to_pptd

SAMPLE_META: list[dict[str, str]] = [
    {"page": 1, "slug": "long_cjk_title_wrap", "risk": "中文长标题折行与副标题间距（历史 ISS-030 复现结构）"},
    {"page": 2, "slug": "dense_bottom_and_sowhat", "risk": "高密度多行正文 + 底部总结条防末行裁切/遮挡"},
    {"page": 3, "slug": "mixed_cjk_latin_abbrevs", "risk": "中英文缩写与数字混排字宽/换行一致性"},
    {"page": 4, "slug": "annotation_near_rule", "risk": "弹性画布注释靠近分割灰线 + 连线节点对齐"},
    {"page": 5, "slug": "multiline_table_numbers", "risk": "带表头多行表格折行、列宽、数字右对齐与可编辑性"},
    {"page": 6, "slug": "extreme_aspect_image_crop", "risk": "极端宽高比图片 cover:top / cover:bottom 裁切一致性"},
    {"page": 7, "slug": "native_chart_and_legend", "risk": "原生柱线图表坐标轴基线（窄区间 92~99）与图例渲染"},
    {"page": 8, "slug": "dark_bg_high_contrast", "risk": "深色背景封面/章节文字对比度与色块还原"},
]


def _make_marker_image(path: Path, width: int, height: int, mode: str) -> None:
    """Create a synthetic high-contrast banded test image so crop/anchor shifts are immediately visible."""
    im = Image.new("RGB", (width, height), (240, 244, 248))
    draw = ImageDraw.Draw(im)
    if mode == "wide":
        # 3 horizontal bands (Red TOP, Slate MID, Blue BOTTOM) + left/right corner blocks
        h3 = height // 3
        draw.rectangle([0, 0, width, h3], fill=(215, 55, 55))
        draw.rectangle([0, h3, width, 2 * h3], fill=(55, 75, 105))
        draw.rectangle([0, 2 * h3, width, height], fill=(25, 115, 205))
        # Center cross & border markers
        cx, cy = width // 2, height // 2
        draw.rectangle([cx - 60, cy - 60, cx + 60, cy + 60], fill=(250, 204, 21), outline=(15, 23, 42), width=6)
        draw.rectangle([0, 0, 90, height], fill=(16, 185, 129))
        draw.rectangle([width - 90, 0, width, height], fill=(139, 92, 246))
    else:
        # Tall portrait: Top=Red band, Middle=Neutral grid, Bottom=Deep Teal + Gold target circle
        h3 = height // 3
        draw.rectangle([0, 0, width, h3], fill=(220, 38, 38))
        draw.rectangle([0, h3, width, 2 * h3], fill=(226, 232, 240))
        draw.rectangle([0, 2 * h3, width, height], fill=(15, 118, 110))
        # Gold target in top band & white target in bottom band
        draw.ellipse([width // 2 - 90, h3 // 2 - 90, width // 2 + 90, h3 // 2 + 90], fill=(250, 204, 21))
        draw.ellipse([width // 2 - 90, 2 * h3 + h3 // 2 - 90, width // 2 + 90, 2 * h3 + h3 // 2 + 90], fill=(255, 255, 255))
    im.save(path, format="PNG")


def build_parity_blueprint(work_dir: Path) -> Path:
    """Generate the 8-slide desensitized parity test blueprint and synthetic local images."""
    img_dir = work_dir / "parity_images"
    img_dir.mkdir(parents=True, exist_ok=True)
    wide_img = img_dir / "wide_banner_2400x480.png"
    tall_img = img_dir / "tall_subject_600x1600.png"
    _make_marker_image(wide_img, 2400, 480, "wide")
    _make_marker_image(tall_img, 600, 1600, "tall")

    bp = {
        "title": "渲染一致性回归样本集（脱敏）",
        "theme_id": "1",
        "slides": [
            # P1: Long CJK title at single-line boundary + subtitle clearance (ISS-030 parity repro)
            {
                "slug": "long_cjk_title_wrap",
                "macro": "kpi_editorial_row",
                "section": "样本 01 · 标题折行",
                "title": "跨区域供应链协同中台在峰值订单期的自动化调度与稳定性验证结论",
                "subtitle": "验证中文长标题在 Chromium 与办公软件中的下沉幅度和副标题安全间距",
                "metrics": [
                    {"value": "-42%", "label": "队列积压下降", "delta": "峰值零积压", "desc": "按区域库存实时路由，峰值期间无人工介入。"},
                    {"value": "100%", "label": "超卖拦截率", "delta": "120ms 双写", "desc": "双写对账延迟控制在 120ms 内，零异常漏单。"},
                    {"value": "15秒", "label": "异常自愈耗时", "delta": "自动降级", "desc": "下游超时自动降级至本地缓存，迅速恢复服务。"},
                ],
                "so_what": "核心检查点：浏览器零报错前提下，核查真实办公软件中长标题是否下沉擦碰副标题。",
            },
            # P2: Dense bottom lines + so_what strip clearance
            {
                "slug": "dense_bottom_and_sowhat",
                "macro": "asymmetric_3_7",
                "section": "样本 02 · 末行防遮挡",
                "title": "四项高密度交付改进项均需在底边安全线内完整呈现",
                "subtitle": "验证多行正文末行不被白框或底部总结条遮挡",
                "left_metric": "99.4%",
                "left_heading": "准时交付率",
                "points": [
                    {"tag": "01", "heading": "需求冻结门禁", "body": "上线前 72 小时完成范围锁定并同步干系人，减少临时变更引发的返工与排期漂移。"},
                    {"tag": "02", "heading": "自动化回归集", "body": "核心路径覆盖率提升至 94%，每次合入自动执行接口与界面冒烟校验。"},
                    {"tag": "03", "heading": "灰度发布分层", "body": "按 5% → 25% → 100% 三档放量，指标异常 3 分钟内自动回滚至稳定版本。"},
                    {"tag": "04", "heading": "末行边界压测项", "body": "本条位于页面最底部区域，用于确认最后一行文字在真实办公软件打开时完整可见且不与下方总结条重叠。"},
                ],
                "so_what": "底部总结条应与上方第 04 项保留清晰间距，且条内文字垂直居中无裁切。",
            },
            # P3: Mixed CJK + Latin abbreviations & numbers
            {
                "slug": "mixed_cjk_latin_abbrevs",
                "macro": "two_col_compare",
                "section": "样本 03 · 中英混排",
                "title": "网关架构升级后 QPS 达 48,200 req/s 且 P99 降至 18.5ms",
                "subtitle": "验证 CJK + ASCII 缩写（API / QPS / SLA / TLS / SDK）混排字宽与换行一致性",
                "left": {
                    "title": "旧版单体网关（V2.1）",
                    "items": [
                        {"heading": "峰值吞吐 16,400 QPS", "body": "HTTP/1.1 短连接占比高，TLS 握手耗尽 68% CPU 资源。"},
                        {"heading": "P99 延迟 142.8ms", "body": "JSON 序列化与同步 RPC 阻塞导致长尾请求波动剧烈。"},
                        {"heading": "SLA 99.62% 波动", "body": "单可用区 AZ 故障时平均切换耗时 4.5 分钟。"},
                        {"heading": "SDK 维护 6 套版本", "body": "Java / Go / Python / Node.js 客户端协议不统一。"},
                    ],
                },
                "right": {
                    "title": "新版异步网关（V3.4）",
                    "items": [
                        {"heading": "峰值吞吐 48,200 QPS", "body": "HTTP/2 + gRPC 连接池复用，CPU 峰值利用率降至 41%。"},
                        {"heading": "P99 延迟 18.5ms", "body": "零拷贝 Protobuf 解码与异步 IO 消除阻塞毛刺。"},
                        {"heading": "SLA 99.95% 达标", "body": "多活 AZ 自动摘除故障节点，RTO 控制在 12 秒内。"},
                        {"heading": "统一 OpenAPI + SDK", "body": "自动生成 4 语言 SDK，集成耗时从 3 天压缩至 2 小时。"},
                    ],
                },
                "so_what": "中英文混排换行点在浏览器与办公软件中应保持接近，不出现溢出或截断。",
            },
            # P4: Elastic chrome + layout + connectors (annotations near grey rule)
            {
                "slug": "annotation_near_rule",
                "chrome": True,
                "section": "样本 04 · 注释与连线",
                "title": "三阶段审批流节点对齐与注释距灰线间距校验",
                "subtitle": "验证弹性布局容器、箭头连线与灰线旁注释文字的精确位置关系",
                "layout": {
                    "type": "col",
                    "gap": 18,
                    "children": [
                        {
                            "type": "row",
                            "flex": 3,
                            "gap": 24,
                            "children": [
                                {"id": "n_submit", "surface": "tint", "title": "01 申请提交", "metric": "0.2天", "body": "表单自动校验字段完整性与附件格式。"},
                                {"id": "n_review", "surface": "card", "title": "02 规则预审", "metric": "0.6天", "body": "标准条款自动通过，仅异常项转人工复核。"},
                                {"id": "n_sign", "surface": "primary", "title": "03 电子归档", "metric": "0.4天", "body": "签章完成后同步写入台账并触发履约通知。"},
                            ],
                        },
                        {
                            "id": "note_band",
                            "flex": 1,
                            "surface": "card",
                            "title": "口径与边界注释",
                            "body": "统计口径：2025 Q1–Q4 模拟脱敏工单 1,280 笔；不含外部法务会签暂停时段。注释文字需与上方节点及边框保持清晰留白。",
                        },
                    ],
                },
                "connectors": [
                    {"from": "n_submit", "to": "n_review", "from_side": "right", "to_side": "left", "label": "自动校验"},
                    {"from": "n_review", "to": "n_sign", "from_side": "right", "to_side": "left", "label": "合规放行"},
                ],
                "so_what": "节点箭头应精准连接卡片中线，注释框内多行文本不越界、不压线。",
            },
            # P5: Multi-row table with headers, long CJK wrap, right-aligned numbers
            {
                "slug": "multiline_table_numbers",
                "macro": "table_three_line",
                "section": "样本 05 · 多行表格",
                "title": "五大模拟产线季度产能与良率明细对照表",
                "subtitle": "验证表头加粗、多行中文折行高度、数值右对齐与原生表格可编辑性",
                "columnWidths": [0.18, 0.30, 0.14, 0.14, 0.12, 0.12],
                "headers": ["产线编号", "工艺改造要点（折行压测）", "2024 产能", "2025 产能", "良率", "同比变化"],
                "rows": [
                    ["Line-A01", "视觉在线检测替代人工抽检，减少停机复判", "120.5万件", "158.2万件", "99.4%", "+31.3%"],
                    ["Line-B02", "伺服节拍优化与双工位并联上下料改造", "98.0万件", "121.6万件", "98.9%", "+24.1%"],
                    ["Line-C03", "恒温固化炉分段控温降低批次热变形", "86.4万件", "95.0万件", "99.1%", "+10.0%"],
                    ["Line-D04", "自动换型夹具上线，换线时间压缩 55%", "110.2万件", "134.8万件", "98.7%", "+22.3%"],
                    ["Line-E05", "老旧设备大修期间阶段性降负荷运行", "74.5万件", "71.9万件", "97.6%", "-3.5%"],
                ],
                "so_what": "核查目标：表格行高不挤压文字，右对齐数字列保持垂直齐整，打开后单元格可编辑。",
            },
            # P6: Extreme aspect ratio images (cover:top vs cover:bottom)
            {
                "slug": "extreme_aspect_image_crop",
                "chrome": True,
                "section": "样本 06 · 图片裁切",
                "title": "极端宽高比图片在 cover 锚点下的裁切位置一致性",
                "subtitle": "左图 600×1600 竖图设 cover:top（应见红底金圆）；右图同图设 cover:bottom（应见青底白圆）；下图超宽横幅",
                "layout": {
                    "type": "col",
                    "gap": 14,
                    "children": [
                        {
                            "type": "row",
                            "flex": 3,
                            "gap": 20,
                            "children": [
                                {
                                    "type": "col",
                                    "flex": 1,
                                    "gap": 6,
                                    "children": [
                                        {"elementType": "image", "src": "parity_images/tall_subject_600x1600.png", "fit": {"mode": "cover", "position": "top"}, "flex": 4},
                                        {"title": "竖图 cover:top（应保留顶部红底+金圆）", "body": "若浏览器与 PPTX 裁切一致，画面中央应完整显示金色圆形标记。", "flex": 1, "surface": "tint"},
                                    ],
                                },
                                {
                                    "type": "col",
                                    "flex": 1,
                                    "gap": 6,
                                    "children": [
                                        {"elementType": "image", "src": "parity_images/tall_subject_600x1600.png", "fit": {"mode": "cover", "position": "bottom"}, "flex": 4},
                                        {"title": "竖图 cover:bottom（应保留底部青底+白圆）", "body": "若裁切偏移，将看不到底部青色背景中的白色圆形标记。", "flex": 1, "surface": "tint"},
                                    ],
                                },
                            ],
                        },
                        {
                            "elementType": "image",
                            "src": "parity_images/wide_banner_2400x480.png",
                            "fit": {"mode": "cover", "position": "center"},
                            "flex": 1,
                        },
                    ],
                },
            },
            # P7: Native chart with narrow value range (92~99) to test y-axis zero baseline & legend parity
            {
                "slug": "native_chart_and_legend",
                "macro": "chart_left_insights",
                "section": "样本 07 · 图表基线与图例",
                "title": "四个季度核心指标均在 92%–99% 区间稳步提升",
                "subtitle": "专门构造窄区间柱状图（92~99），复现检验浏览器与办公软件的 Y 轴零基线与图例一致性",
                "chart": {
                    "data": {
                        "cols": ["季度", "达标率", "一次通过率"],
                        "rows": [
                            ["2025 Q1", 92.4, 91.2],
                            ["2025 Q2", 94.8, 93.5],
                            ["2025 Q3", 96.6, 95.8],
                            ["2025 Q4", 98.5, 97.9],
                        ],
                    },
                    "series": [
                        {"type": "bar", "name": "达标率(%)", "encode": {"x": "季度", "y": "达标率"}},
                        {"type": "bar", "name": "一次通过率(%)", "encode": {"x": "季度", "y": "一次通过率"}},
                    ],
                },
                "insights": [
                    {"title": "零基线诚实性检查", "body": "柱状图应从 0 起画；若办公软件自动把 Y 轴切到 88 起画，会夸大 92→98 的视觉差距。"},
                    {"title": "图例与标签防碰撞", "body": "双系列图例与数据标签不得重叠或被绘图区边缘裁切。"},
                    {"title": "底层 Excel 可编辑", "body": "须保留原生图表缓存与内嵌 .xlsx 工作簿，而非静态截图。"},
                ],
                "so_what": "对比预览与成品 Y 轴起点（0 vs 自动缩放），为任务 15 提供直接修复依据。",
            },
            # P8: Dark background cover/chapter contrast parity
            {
                "slug": "dark_bg_high_contrast",
                "macro": "closing_loop",
                "variant": "action_list",
                "dark": True,
                "title": "深色背景下的层级对比与收尾行动清单校验",
                "subtitle": "验证深色渐变底色、浅色主标题、弱化副文与高亮序号在办公软件中的还原度",
                "next_steps": [
                    "在本地 LibreOffice 与内网目标 WPS 上分别核验 8 页样本差异",
                    "将差异归因至导入、布局、导出或终端显示四个检查点之一",
                    "把真实渲染偏差转入任务 15 定点修复并纳入回归守卫",
                ],
                "org": "脱敏回归样本集",
                "date": "2026.12",
            },
        ],
    }
    bp_path = work_dir / "parity_blueprint.yaml"
    bp_path.write_text(yaml.safe_dump(bp, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return bp_path


def detect_environment() -> dict[str, Any]:
    fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    whitelist_fonts = {}
    for label, pat in (("msyh", "msyh*"), ("arial", "arial*"), ("calibri", "calibri*"), ("segoeui", "segoeui*")):
        matches = sorted(p.name for p in fonts_dir.glob(pat)) if fonts_dir.is_dir() else []
        whitelist_fonts[label] = matches[:4]

    soffice = _find_libreoffice()
    lo_ver = None
    if soffice:
        try:
            r = subprocess.run([soffice, "--headless", "--version"], capture_output=True, text=True, errors="replace", timeout=15)
            lo_ver = (r.stdout or r.stderr).strip()
        except Exception as exc:
            lo_ver = f"error: {exc}"

    return {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": platform.python_version(),
        "libreoffice_bin": soffice,
        "libreoffice_version": lo_ver,
        "whitelist_fonts": whitelist_fonts,
    }


def _find_libreoffice() -> str | None:
    for p in (
        r"C:\Program Files\LibreOffice\program\soffice.com",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.com",
        shutil.which("soffice.com"),
        shutil.which("soffice"),
        shutil.which("libreoffice"),
    ):
        if p and Path(p).is_file():
            return str(p)
    return None


def render_pptx_to_pngs(
    pptx_path: Path,
    out_dir: Path,
    *,
    backend: str = "auto",
    target_size: tuple[int, int] = (1920, 1080),
) -> tuple[str, str | None, list[Path]]:
    """Render PPTX to per-page PNGs via LibreOffice+PyMuPDF, WPS COM, or PowerPoint COM."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / (pptx_path.stem + ".pdf")

    used_backend = backend
    backend_version: str | None = None

    if backend in ("wps", "powerpoint"):
        import win32com.client  # type: ignore

        prog_ids = ("Kwpp.Application", "WPP.Application") if backend == "wps" else ("PowerPoint.Application",)
        app = None
        last_err = None
        for pid in prog_ids:
            try:
                app = win32com.client.Dispatch(pid)
                backend_version = f"{pid} {getattr(app, 'Version', '')}".strip()
                break
            except Exception as exc:
                last_err = exc
        if app is None:
            raise RuntimeError(f"Cannot launch {backend} COM backend: {last_err}")
        pres = app.Presentations.Open(str(pptx_path.resolve()), ReadOnly=True, Untitled=False, WithWindow=False)
        try:
            # ppSaveAsPDF = 32
            pres.SaveAs(str(pdf_path.resolve()), 32)
        finally:
            pres.Close()
            app.Quit()
    else:
        soffice = _find_libreoffice()
        if not soffice:
            raise RuntimeError("No LibreOffice binary found. Install LibreOffice or pass --backend wps|powerpoint.")
        used_backend = "libreoffice"
        ver_res = subprocess.run([soffice, "--headless", "--version"], capture_output=True, text=True, errors="replace", timeout=15)
        backend_version = (ver_res.stdout or ver_res.stderr).strip()
        with tempfile.TemporaryDirectory() as prof_dir:
            prof_uri = Path(prof_dir).resolve().as_uri()
            cmd = [
                soffice,
                f"-env:UserInstallation={prof_uri}",
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                str(out_dir.resolve()),
                str(pptx_path.resolve()),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=120)
            if res.returncode != 0 or not pdf_path.is_file():
                raise RuntimeError(f"LibreOffice PDF export failed (rc={res.returncode}): {res.stderr or res.stdout}")

    import fitz  # PyMuPDF

    doc = fitz.open(str(pdf_path))
    pngs: list[Path] = []
    tw, th = target_size
    try:
        for idx, page in enumerate(doc, 1):
            rect = page.rect
            zoom_x = tw / max(1.0, rect.width)
            zoom_y = th / max(1.0, rect.height)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom_x, zoom_y), alpha=False)
            im = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            if im.size != (tw, th):
                im = im.resize((tw, th), Image.Resampling.LANCZOS)
            p_out = out_dir / f"office_page_{idx:02d}.png"
            im.save(p_out, format="PNG")
            pngs.append(p_out)
    finally:
        doc.close()

    return used_backend, backend_version, pngs


def compare_page_images(browser_png: Path, office_png: Path, out_triptych: Path) -> dict[str, Any]:
    """Compute anti-alias-tolerant pixel diff & band-level breakdown, and save 3-panel inspection PNG."""
    import numpy as np  # Only the Office pixel comparison needs NumPy.

    im_b = Image.open(browser_png).convert("RGB")
    im_o = Image.open(office_png).convert("RGB")
    if im_o.size != im_b.size:
        im_o = im_o.resize(im_b.size, Image.Resampling.LANCZOS)

    arr_b = np.asarray(im_b, dtype=np.int16)
    arr_o = np.asarray(im_o, dtype=np.int16)
    abs_diff = np.abs(arr_b - arr_o)
    max_ch = abs_diff.max(axis=2)

    # Filter subtle anti-aliasing (<24/255) to focus on real layout/wrap/color/axis shifts
    sig_mask = max_ch > 24
    mean_abs = float(abs_diff.mean())
    diff_ratio = float(sig_mask.mean()) * 100.0

    h, w = max_ch.shape
    y1, y2 = int(h * 0.22), int(h * 0.84)
    bands = {
        "header_pct": round(float(sig_mask[:y1, :].mean()) * 100.0, 2),
        "body_pct": round(float(sig_mask[y1:y2, :].mean()) * 100.0, 2),
        "footer_pct": round(float(sig_mask[y2:, :].mean()) * 100.0, 2),
    }

    # Build amplified visual diff map on light gray base
    base = (arr_b * 0.25 + 190).clip(0, 255).astype(np.uint8)
    heat = base.copy()
    heat[sig_mask] = np.array([220, 38, 38], dtype=np.uint8)
    im_diff = Image.fromarray(heat, mode="RGB")

    # Save 3-panel triptych (scaled to 640x360 each -> 1960x400)
    pw, ph = 640, 360
    pad = 12
    canvas = Image.new("RGB", (pw * 3 + pad * 4, ph + 44), (248, 250, 252))
    draw = ImageDraw.Draw(canvas)
    for i, (img, lbl) in enumerate((
        (im_b, "Browser Preview (Chromium)"),
        (im_o, "Office Render (PPTX -> PDF)"),
        (im_diff, f"Diff >24px ({diff_ratio:.2f}%)"),
    )):
        x = pad + i * (pw + pad)
        canvas.paste(img.resize((pw, ph), Image.Resampling.LANCZOS), (x, 34))
        draw.rectangle([x, 34, x + pw - 1, 34 + ph - 1], outline=(203, 213, 225), width=2)
        draw.text((x + 6, 10), lbl, fill=(15, 23, 42))
    canvas.save(out_triptych, format="PNG")

    return {
        "mean_abs_diff": round(mean_abs, 2),
        "diff_pixel_pct": round(diff_ratio, 2),
        "bands": bands,
        "suspect": diff_ratio >= 3.5 or bands["header_pct"] >= 3.0 or bands["footer_pct"] >= 3.0,
        "triptych_png": str(out_triptych),
    }


def run_parity_suite(out_dir: Path, *, backend: str = "auto", skip_office: bool = False) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    env = detect_environment()

    bp_path = build_parity_blueprint(out_dir)
    deck_dir = out_dir / "parity_deck"
    if deck_dir.exists():
        shutil.rmtree(deck_dir)
    compile_rep: dict[str, Any] = {}
    compile_blueprint_to_pptd(bp_path, deck_dir, report=compile_rep)

    # Checkpoint 2: Static + DOM check
    chk_rep = check_deck_full(deck_dir, dom_check=True)

    # Browser preview @2x (1920x1080)
    shots_dir = out_dir / "browser_shots"
    shot_rep = render_deck_screenshots(deck_dir, shots_dir, scale=2)
    browser_pngs = [Path(p) for p in shot_rep["pages"]]

    # Checkpoint 3: Native PPTX export + OOXML editability audit
    pptx_path = out_dir / "parity_8samples.pptx"
    export_pptd_to_pptx(deck_dir, pptx_path)
    aud_rep = audit_pptx(pptx_path, outline=True, full=True)

    # Checkpoint 4: Real Office render & pixel diff screening
    office_status: dict[str, Any] = {
        "executed": False,
        "backend": None,
        "backend_version": None,
        "target_wps_verified": False,
    }
    page_results: list[dict[str, Any]] = []
    if not skip_office:
        office_dir = out_dir / "office_shots"
        used_be, be_ver, office_pngs = render_pptx_to_pngs(
            pptx_path, office_dir, backend=backend, target_size=(1920, 1080)
        )
        office_status = {
            "executed": True,
            "backend": used_be,
            "backend_version": be_ver,
            "target_wps_verified": used_be == "wps",
            "note": (
                "Verified on target WPS."
                if used_be == "wps"
                else "Screened with LibreOffice locally; intranet WPS verification still required before final sign-off."
            ),
        }
        diff_dir = out_dir / "parity_diffs"
        diff_dir.mkdir(parents=True, exist_ok=True)
        for meta, b_png, o_png in zip(SAMPLE_META, browser_pngs, office_pngs):
            p_num = meta["page"]
            cmp_res = compare_page_images(b_png, o_png, diff_dir / f"p{p_num:02d}_{meta['slug']}.png")
            page_results.append({
                **meta,
                "browser_png": str(b_png),
                "office_png": str(o_png),
                **cmp_res,
            })

    report = {
        "environment": env,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        "blueprint": str(bp_path),
        "pptx": str(pptx_path),
        "checkpoint_compile": {
            "pages": len(SAMPLE_META),
            "missing_media": compile_rep.get("missing_media", []),
            "truncated_warnings": compile_rep.get("truncated_warnings", []),
            "style_warnings": compile_rep.get("style_warnings", []),
        },
        "checkpoint_check": {
            "ok": chk_rep["ok"],
            "error_count": chk_rep["error_count"],
            "warning_count": chk_rep["warning_count"],
            "dom_status": chk_rep["dom"]["status"],
            "issues": chk_rep["issues"],
        },
        "checkpoint_ooxml": {
            "pages": aud_rep["pages"],
            "chart_editability": aud_rep.get("chart_editability"),
        },
        "checkpoint_office": office_status,
        "pages": page_results,
        "suspect_pages": [p["page"] for p in page_results if p.get("suspect")],
    }
    rep_path = out_dir / "parity_report.json"
    rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run 8-sample Browser-vs-Office rendering parity regression.")
    ap.add_argument("--out", default=str(ROOT / "workspace" / "opt14_parity_run"), help="Output directory")
    ap.add_argument("--backend", choices=("auto", "libreoffice", "wps", "powerpoint"), default="auto")
    ap.add_argument("--skip-office", action="store_true", help="Skip Office PDF/PNG rendering (checkpoints 1-3 only)")
    args = ap.parse_args(argv)
    rep = run_parity_suite(Path(args.out), backend=args.backend, skip_office=args.skip_office)
    print(json.dumps({
        "elapsed_ms": rep["elapsed_ms"],
        "check_ok": rep["checkpoint_check"]["ok"],
        "errors": rep["checkpoint_check"]["error_count"],
        "warnings": rep["checkpoint_check"]["warning_count"],
        "chart_editable": (rep["checkpoint_ooxml"]["chart_editability"] or {}).get("ooxml_editable"),
        "office_backend": rep["checkpoint_office"]["backend"],
        "office_version": rep["checkpoint_office"]["backend_version"],
        "target_wps_verified": rep["checkpoint_office"]["target_wps_verified"],
        "suspect_pages": rep["suspect_pages"],
        "page_diffs": [
            {
                "page": p["page"],
                "slug": p["slug"],
                "diff_pct": p["diff_pixel_pct"],
                "bands": p["bands"],
                "suspect": p["suspect"],
            }
            for p in rep["pages"]
        ],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
