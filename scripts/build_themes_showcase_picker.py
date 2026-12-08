#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Render 16 REAL finished sample slides (one per master theme in assets/themes/themes.json)
using the actual byd-ppt-maker engine (curated covers, transparent 3D cutouts, Bento,
spotlight & dual-axis charts, arch crops, and Opt-In official brand logos), then stitch
them into a crisp 4x4 visual gallery at assets/themes/themes_picker.png.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.core.renderer_html import build_page_html
from scripts.core.schema import dump_yaml_clean, load_yaml_safe
from scripts.core.skeleton_expander import compile_blueprint_to_pptd
from scripts.shared.browser_engine import find_local_browser, make_intranet_route_blocker


def _load_font(size: int, bold: bool = True):
    cands = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\arialbd.ttf",
    ]
    for c in cands:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _rgb(h: str) -> tuple[int, int, int]:
    s = h.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


# Curated showcase slide spec for each of the 16 master themes
THEME_SHOWCASE_SPECS: dict[str, dict[str, Any]] = {
    "editorial_ink_green": {
        "slide": {
            "macro": "cover_split_image",
            "image": "covers_16x9/cov_01_mgmt_01.jpg",
            "kicker": "ANNUAL BOARD REPORT",
            "title": "集团年度经营复盘与增长战略",
            "subtitle": "暖宣纸白 × 深墨绿 × 哑光黄铜 · 董事会与经营汇报典范",
            "org": "经营管理委员会",
            "date": "2026.12",
        }
    },
    "swiss_navy_copper": {
        "slide": {
            "macro": "bento_asymmetric",
            "section": "架构评审",
            "title": "新一代智算平台核心架构全面升级",
            "title_highlight": "核心架构全面升级",
            "tags": ["瑞士网格", "研发评审"],
            "hero": {
                "tag": "端到端时延",
                "icon": "fas:microchip",
                "value": "18ms",
                "delta": "-46% ↘",
                "title": "全链路低时延推理底座",
                "body": "异构算力调度与量化加速协同，核心服务 P99 响应稳定低于 20ms。",
                "tone": "primary",
            },
            "top_right": {
                "tag": "集群吞吐",
                "value": "3.4×",
                "title": "万卡训练效率跃升",
                "body": "通信拓扑重构与自动容错机制将有效算力利用率推升至 92%。",
                "tone": "accent",
            },
            "bottom_left": {"tag": "高可用", "icon": "fas:shield-halved", "value": "99.99%", "title": "多活容灾", "body": "跨地域秒级自动切换。"},
            "bottom_right": {"tag": "成本优化", "icon": "fas:bolt", "value": "-31%", "title": "推理单价", "body": "单位 Token 算力成本显著下降。"},
        }
    },
    "steel_signal_8d": {
        "slide": {
            "macro": "image_left_points",
            "section": "品质 8D 复盘",
            "title": "产线异常根因定位与防呆闭环机制",
            "title_highlight": "防呆闭环机制",
            "image": "cutouts_png/cut_41_quality_beacon.png",
            "image_shape": "cutout",
            "floating_badge": {"value": "99.94%", "label": "一次合格率 FPY"},
            "points": [
                {"heading": "D4 根因锁定", "body": "光学检测工位夹具微偏导致 0.3% 误报，已完成全线激光校准。"},
                {"heading": "D5 永久对策", "body": "上线 AI 视觉双检与 SPC 实时预警，拦截率提升至 100%。"},
                {"heading": "D7 横向展开", "body": "同步复制至 6 大制造基地，不良率同比下降 48%。"},
            ],
        }
    },
    "klein_swiss_editorial": {
        "slide": {
            "macro": "cover_split_image",
            "image": "covers_16x9/cov_04_biz_01.jpg",
            "kicker": "STRATEGIC PROPOSAL",
            "title": "新一代智慧出行商业合作企划",
            "subtitle": "克莱因蓝 × 现代主义瑞士网格 · 高张力立项与大客户提案",
            "org": "战略合作专项组",
            "date": "2026.12",
        }
    },
    "stone_burgundy_exec": {
        "slide": {
            "macro": "chart_left_insights",
            "section": "经营投决分析",
            "title": "营收规模稳步扩张且同比增速维持高位",
            "tags": ["复合双轴图"],
            "callout_number": "218亿",
            "callout_label": "Q4 单季营收创历史新高",
            "chart": {
                "title": "季度营收（亿元）与同比增速（%）",
                "data": {
                    "cols": ["季度", "营收", "增速"],
                    "rows": [["Q1", 142, 18.5], ["Q2", 168, 24.2], ["Q3", 191, 29.8], ["Q4", 218, 34.6]],
                },
                "series": [
                    {"type": "bar", "name": "营收(亿)", "encode": {"x": "季度", "y": "营收"}},
                    {"type": "line", "name": "增速(%)", "yAxisIndex": 1, "encode": {"x": "季度", "y": "增速"}},
                ],
            },
            "insights": [
                {"heading": "结构持续优化", "body": "高毛利主力车型占比突破 42%，单车净利稳步提升。"},
                {"heading": "海外增速领跑", "body": "海外本地化交付提速，成为第二增长曲线。"},
            ],
        }
    },
    "warm_paper_pine": {
        "slide": {
            "macro": "image_left_points",
            "section": "内部赋能培训",
            "title": "AI 辅助研发高效工作流实战课程",
            "image": "cutouts_png/cut_16_study_desk.png",
            "image_shape": "cutout",
            "floating_badge": {"value": "4.9 / 5.0", "label": "学员综合满意度"},
            "points": [
                {"heading": "模块一：需求结构化拆解", "body": "用提示词模板将模糊业务需求 3 分钟转为可执行规格书。"},
                {"heading": "模块二：代码与测试协同", "body": "结合自动化单测门禁，平均编码交付效率提升 2.3 倍。"},
                {"heading": "模块三：安全合规红线", "body": "纯内网工具链规范与核心代码脱敏审查最佳实践。"},
            ],
        }
    },
    "obsidian_pioneer_red": {
        "slide": {
            "macro": "cover_split_image",
            "dark": True,
            "image": "covers_16x9/cov_07_brand_01.jpg",
            "kicker": "FLAGSHIP TECH LAUNCH",
            "title": "重构旗舰电动驾控边界",
            "subtitle": "曜石黑 × 先锋红 × 象牙白 · 重磅技术与车型发布会专属暗调",
            "org": "产品技术发布会",
            "date": "2026.12",
        }
    },
    "midnight_lime_tech": {
        "slide": {
            "macro": "cover_split_image",
            "dark": True,
            "image": "covers_16x9/cov_07_brand_03.jpg",
            "kicker": "AI FRONTIER KEYNOTE",
            "title": "端到端世界模型智驾跃迁",
            "subtitle": "深墨黑 × 荧光青绿 · AI 大模型与智驾前沿路演风",
            "org": "智能驾驶技术峰会",
            "date": "2026.12",
        }
    },
    "petroleum_teal_b2b": {
        "slide": {
            "macro": "image_left_points",
            "section": "绿色能源方案",
            "title": "光储充一体化园区构建零碳供应链",
            "image": "cutouts_png/cut_07_green_energy.png",
            "image_shape": "cutout",
            "floating_badge": {"value": "-42%", "label": "单车制造碳排放"},
            "points": [
                {"heading": "源网荷储智能协同", "body": "分布式光伏与兆瓦级储能微网联动，绿电自给率达 65%。"},
                {"heading": "全周期降本增效", "body": "峰谷电价智能套利，单园区年节约电费超 4,200 万元。"},
                {"heading": "国际碳足迹合规", "body": "全链条绿电溯源认证，满足欧洲市场准入标准。"},
            ],
        }
    },
    "monochrome_editorial": {
        "slide": {
            "macro": "kpi_editorial_row",
            "section": "深度行业研报",
            "title": "新能源汽车渗透率迈入结构性加速期",
            "pill_deltas": True,
            "metrics": [
                {"label": "国内新能源渗透率", "value": "52.4%", "delta": "+8.6pp ↗", "note": "连续 6 个月稳居半数以上"},
                {"label": "头部集中度 CR3", "value": "58.1%", "delta": "+4.2pp ↗", "note": "规模效应与垂直整合壁垒凸显"},
                {"label": "海外出口增速", "value": "+64%", "delta": "创新高", "note": "欧洲与东南亚本地化提速"},
            ],
            "takeaway": "极简黑白报刊排印结合朱红单点高亮，让高密度金融与战略研报阅读零负担。",
        }
    },
    "byd_official_light": {
        "brand_id": "byd",
        "use_brand_logo": True,
        "slide": {
            "macro": "cover_editorial",
            "image": "covers_16x9/cov_01_mgmt_03.jpg",
            "kicker": "BYD OFFICIAL VI · OPT-IN",
            "title": "集团季度经营分析与重点工作部署",
            "subtitle": "纯净暖灰白 × 比亚迪先锋红 · 正式对外/对内官方 VI 标准版",
            "status_line": "核心指标全面达成 · 持续领跑全球新能源市场",
            "date": "2026.12",
        },
    },
    "denza_executive_navy": {
        "brand_id": "denza",
        "use_brand_logo": True,
        "slide": {
            "macro": "cover_editorial",
            "image": "covers_16x9/cov_07_brand_04.jpg",
            "kicker": "DENZA EXECUTIVE VI · OPT-IN",
            "title": "新豪华智能座舱体验升级方案",
            "subtitle": "温润云白 × 腾势深海靛蓝 × 香槟金 · 高端豪华商务调性",
            "status_line": "旗舰级舒享体验 · 智慧安全全面进阶",
            "date": "2026.12",
        },
    },
    "vibrant_cobalt_coral": {
        "slide": {
            "macro": "bento_asymmetric",
            "section": "现代科技活力",
            "title": "四大核心能力驱动研效全面跃迁",
            "title_highlight": "研效全面跃迁",
            "tags": ["Apple Bento", "活力首选"],
            "hero": {
                "tag": "AI 引擎",
                "icon": "fas:bolt",
                "value": "3.8×",
                "delta": "+64% ↗",
                "title": "端到端智能协同底座",
                "body": "极净亮白底搭配晴空电光蓝与珊瑚橘，兼具现代大厂质感与鲜明活力。",
                "tone": "primary",
            },
            "top_right": {
                "tag": "降本增效",
                "value": "24.8%",
                "delta": "+3.4pp ↗",
                "title": "综合效率创新高",
                "body": "工具链自动化闭环将平均交付周期压缩一半以上。",
                "tone": "accent",
            },
            "bottom_left": {"tag": "零错位", "icon": "fas:shield-halved", "value": "100%", "title": "双层硬检", "body": "真机字体防溢出。"},
            "bottom_right": {"tag": "全可编辑", "icon": "fas:layer-group", "value": "原生", "title": "OOXML", "body": "WPS/PPT 随心改。"},
        }
    },
    "fresh_mint_amber": {
        "slide": {
            "macro": "image_left_points",
            "section": "轻盈协作与ESG",
            "title": "绿色智慧园区与轻盈团队共创体验",
            "title_highlight": "轻盈团队共创",
            "image": "insets_4x3/ins_28.jpg",
            "image_shape": "arch",
            "floating_badge": {"value": "100%", "label": "绿电微网覆盖"},
            "points": [
                {"heading": "薄荷青 × 阳光琥珀", "body": "Notion 式轻盈清透视觉，非常适合内部培训、ESG 汇报与团队共创。"},
                {"heading": "杂志级拱门异形画框", "body": "打破呆板方框图片，搭配右下角悬浮数据小卡更有呼吸感。"},
            ],
        }
    },
    "byd_vibrant_white_red": {
        "brand_id": "byd",
        "use_brand_logo": True,
        "slide": {
            "macro": "chart_left_insights",
            "section": "活力战报 · OPT-IN",
            "title": "Q4 终端交付量实现跨越式增长突破",
            "title_highlight": "跨越式增长突破",
            "tags": ["活力亮白红", "聚焦图表"],
            "callout_number": "+38.2%",
            "callout_label": "Q4 单季环比增速拐点",
            "chart": {
                "title": "各季度交付量趋势（万台）",
                "highlight_categories": ["Q4"],
                "highlight_color": "$primary",
                "dim_color": "#CBD5E1",
                "highlight_callout": "拐点 +38%",
                "legend": False,
                "data": {"cols": ["季度", "销量"], "rows": [["Q1", 62], ["Q2", 78], ["Q3", 91], ["Q4", 126]]},
                "series": [{"type": "bar", "name": "销量", "encode": {"x": "季度", "y": "销量"}}],
            },
            "insights": [
                {"heading": "彻底化解红 Logo 沉闷感", "body": "纯亮白底 + 活力玫红 + 晴空青点缀，年轻化路演与战报极佳选择。"},
                {"heading": "单柱聚光灯高亮", "body": "非重点季度自动退灰，视线一眼锁定 Q4 增长拐点。"},
            ],
        },
    },
    "sunrise_peach_indigo": {
        "slide": {
            "macro": "cover_split_image",
            "image": "covers_16x9/cov_illus_04.jpg",
            "kicker": "FRESH EDITORIAL ILLUSTRATION",
            "title": "奔赴零碳未来 · 年度文化盛典",
            "subtitle": "晨曦奶白 × 深靛蓝 × 活力蜜桃橘 · 清新插画封面最佳拍档",
            "org": "品牌与文化专项组",
            "date": "2026.12",
        }
    },
}


def build_real_themes_picker() -> Path:
    themes = json.loads((ROOT / "assets" / "themes" / "themes.json").read_text(encoding="utf-8"))["themes"]
    items = list(themes.items())

    tmp_root = Path(tempfile.mkdtemp(prefix="byd_theme_picker_"))
    rendered_thumbs: list[tuple[int, str, dict[str, Any], Path]] = []

    try:
        exe = find_local_browser()
        blocked: list[str] = []
        with sync_playwright() as pw:
            launch_args = {"headless": True}
            if exe:
                launch_args["executable_path"] = exe
            browser = pw.chromium.launch(**launch_args)
            ctx = browser.new_context(viewport={"width": 960, "height": 540}, device_scale_factor=1)
            page = ctx.new_page()
            page.route("**/*", make_intranet_route_blocker(blocked))

            for idx, (tid, cfg) in enumerate(items, start=1):
                spec = THEME_SHOWCASE_SPECS.get(tid) or {
                    "slide": {
                        "macro": "cover_editorial",
                        "kicker": tid.upper(),
                        "title": cfg["name"],
                        "subtitle": cfg["description"],
                    }
                }
                bp = {
                    "title": cfg["name"],
                    "theme_id": tid,
                    "footer_text": f"Theme #{idx:02d} · {tid}",
                    "slides": [spec["slide"]],
                }
                if spec.get("brand_id"):
                    bp["brand_id"] = spec["brand_id"]
                if spec.get("use_brand_logo"):
                    bp["use_brand_logo"] = True

                bp_file = tmp_root / f"bp_{idx:02d}.yaml"
                bp_file.write_text(dump_yaml_clean(bp), encoding="utf-8")
                deck_dir = tmp_root / f"deck_{idx:02d}"
                entry = compile_blueprint_to_pptd(bp_file, deck_dir)
                pptd, _ = load_yaml_safe(entry)
                pdata, _ = load_yaml_safe(deck_dir / pptd["pages"][0])

                html_str = build_page_html(pptd, pdata, deck_dir)
                hfile = tmp_root / f"pg_{idx:02d}.html"
                hfile.write_text(html_str, encoding="utf-8")
                page.goto(hfile.resolve().as_uri(), wait_until="load")
                page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                png_p = tmp_root / f"slide_{idx:02d}.png"
                page.screenshot(path=str(png_p), full_page=False)
                rendered_thumbs.append((idx, tid, cfg, png_p))

            browser.close()

        # Stitch 4x4 high-res real template gallery
        cols = 4
        rows = math.ceil(len(rendered_thumbs) / cols)
        tw, th = 560, 315  # crisp 16:9 thumbnail
        hdr_h = 38
        pad = 24
        top_banner = 74

        W = cols * tw + (cols + 1) * pad
        H = top_banner + rows * (th + hdr_h) + (rows + 1) * pad
        canvas = Image.new("RGB", (W, H), (241, 244, 249))
        dr = ImageDraw.Draw(canvas)

        f_banner = _load_font(28, bold=True)
        f_sub = _load_font(15, bold=False)
        f_badge = _load_font(16, bold=True)
        f_name = _load_font(16, bold=True)

        dr.text(
            (pad, 18),
            f"BYD PPT Maker · {len(rendered_thumbs)} 套真实成品主题模板速览墙（回复编号 1~{len(rendered_thumbs)} 一键选用）",
            fill=(15, 23, 42),
            font=f_banner,
        )
        dr.text(
            (pad, 52),
            "1~6 稳重商务与研发  |  7~8 暗黑重磅发布  |  9~10 工业与报刊研报  |  11~12 品牌官方 VI（Opt-In）  |  13~16 高明度现代活力风（含插画/Bento/聚焦图）",
            fill=(71, 85, 105),
            font=f_sub,
        )

        for i, (idx, tid, cfg, png_p) in enumerate(rendered_thumbs):
            r, c = divmod(i, cols)
            x = pad + c * (tw + pad)
            y = top_banner + pad + r * (th + hdr_h + pad)
            col = cfg["colors"]

            # Clean card header bar above the slide thumbnail
            dr.rounded_rectangle([x, y, x + tw, y + hdr_h + th], radius=10, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
            # Number pill
            pill_bg = _rgb(col["primary"])
            dr.rounded_rectangle([x + 8, y + 6, x + 52, y + 32], radius=6, fill=pill_bg)
            # Ensure legible text on bright lime primary (#08)
            num_txt_col = (15, 23, 42) if tid == "midnight_lime_tech" else (255, 255, 255)
            dr.text((x + 17, y + 8), f"#{idx:02d}", fill=num_txt_col, font=f_badge)

            # Theme display name
            short_name = cfg["name"].replace("（Opt-In）", "").strip()
            dr.text((x + 60, y + 8), short_name, fill=(15, 23, 42), font=f_name)

            # 4 tiny color swatches on right side of header
            for si, sk in enumerate(["bg", "primary", "accent", "text"]):
                sx = x + tw - 16 - (4 - si) * 20
                sy = y + 11
                dr.ellipse([sx, sy, sx + 14, sy + 14], fill=_rgb(col[sk]), outline=(180, 188, 200), width=1)

            # Paste crisp 16:9 rendered slide preview
            with Image.open(png_p) as sim:
                sim_r = sim.convert("RGB").resize((tw - 4, th - 2), Image.Resampling.LANCZOS)
                canvas.paste(sim_r, (x + 2, y + hdr_h))

        out_p = ROOT / "assets" / "themes" / "themes_picker.png"
        canvas.save(out_p, quality=92, optimize=True)
        print(f"Real 16-theme showcase picker built: {out_p} ({W}x{H})")
        return out_p
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    build_real_themes_picker()
