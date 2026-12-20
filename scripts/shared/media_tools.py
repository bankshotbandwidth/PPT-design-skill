#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lightweight read-only media sensing & semantic recommendation tools for byd-ppt-maker (Better Harness):
  1. probe_local_media: Measure objective resolution, aspect ratio, orientation & brightness
     of user-provided images so the agent can make informed layout decisions.
  2. query_curated_media: Search the offline curated library with business synonym
     expansion & zero-empty fallback (no need to load 32KB manifest.json into model context).
  3. recommend_deck_media: One-shot visual kit recommender returning matched covers, chapters,
     3D transparent cutouts, insets & vector icons for a scenario/topic/tone.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .icons import ICON_PATHS

SKILL_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = SKILL_ROOT / "assets" / "curated_media" / "manifest.json"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

CATEGORY_ALIASES = {
    "cover": "covers_16x9",
    "covers": "covers_16x9",
    "covers_16x9": "covers_16x9",
    "chapter": "chapters_16x9",
    "chapters": "chapters_16x9",
    "chapters_16x9": "chapters_16x9",
    "inset": "insets_4x3",
    "insets": "insets_4x3",
    "insets_4x3": "insets_4x3",
    "cutout": "cutouts_png",
    "cutouts": "cutouts_png",
    "cutouts_png": "cutouts_png",
    "3d": "cutouts_png",
    "mark": "marks",
    "marks": "marks",
    "排版辅助": "marks",
}

# Business & engineering synonym clusters so queries like "储能/大模型/降本/出海" reliably hit 3D cutouts & covers
SYNONYM_GROUPS: tuple[tuple[str, ...], ...] = (
    ("电池", "电芯", "刀片", "储能", "动力", "续航", "ctb", "battery", "pack", "超充", "充电", "charger"),
    ("芯片", "算力", "半导体", "晶圆", "大模型", "ai", "智能体", "agent", "神经网络", "llm", "gpu", "npu", "chip", "neural", "智算", "人工智能"),
    ("智驾", "自动驾驶", "激光雷达", "座舱", "车机", "网联", "adas", "lidar", "cockpit", "car", "汽车", "新能源车", "suv", "越野", "车型", "ev"),
    ("电机", "电驱", "底盘", "总成", "动力总成", "motor"),
    ("数据", "中台", "数据库", "湖仓", "database"),
    ("云端", "云原生", "服务器", "集群", "机架", "智算", "算力", "cloud", "server"),
    ("工厂", "产线", "制造", "智造", "机械臂", "齿轮", "factory", "robot", "gear"),
    ("品质", "质量", "quality"),
    ("预警", "警报", "beacon"),
    ("合规", "安全", "风控", "盾牌", "shield"),
    ("bi", "看板", "报表", "dashboard", "数据", "柱状图"),
    ("客服", "热线", "呼叫中心", "话务", "耳麦", "headset"),
    ("网关", "路由器", "网络设备", "gateway", "router"),
    ("文化", "古典", "文学", "阅读", "书页", "书堆", "新中式", "宣纸"),
    ("经营", "增长", "营收", "利润", "降本", "增效", "成本", "财务", "投决", "growth", "cost", "看板"),
    ("kpi", "okr", "目标", "战略", "target"),
    ("里程碑", "calendar", "milestone"),
    ("奖杯", "荣誉", "trophy"),
    ("供应链", "出海", "全球", "海外", "货轮", "物流", "仓储", "港口", "globe", "ship", "logistics"),
    ("合作", "握手", "招商", "handshake"),
    ("展厅", "展览", "showroom"),
    ("零碳", "碳中和", "绿电", "光伏", "风电", "esg", "环保", "园区", "城市", "智慧城市", "green", "leaf", "city"),
    ("training", "培训", "课程", "赋能", "学习", "书堆", "讲堂", "study", "books"),
    ("团队", "协作", "沟通", "办公", "多端", "device", "speech"),
    ("流程", "工作流", "自动化", "workflow"),
    ("发布", "路演", "演讲", "火箭", "启航", "创新", "突破", "洞察", "放大镜", "rocket", "bulb", "microphone", "lens", "plane"),
)

# Cool/zero-yellow preferred cover IDs for light mode so --recommend-deck naturally aligns with cleanroom silver aesthetic
COOL_LIGHT_COVERS = {
    "cov_02_tech_01", "cov_02_tech_02", "cov_02_tech_03", "cov_03_qual_02", "cov_03_qual_03",
    "cov_04_biz_02", "cov_04_biz_03", "cov_05_ana_02", "cov_05_ana_04",
    "cov_warm_02", "cov_warm_04", "cov_warm_08", "cov_warm_09", "cov_warm_11", "cov_warm_13", "cov_warm_14",
    "cov_illus_01", "cov_illus_08", "cov_illus_10",
}

# 3D Cutout visual style tiers: prevent playful/cartoon mascots from clashing with executive & hardcore R&D decks
PRECISION_INDUSTRIAL_CUTOUTS = {
    "cut_01_ev_suv", "cut_02_battery", "cut_03_ai_chip", "cut_05_robot_arm", "cut_06_cloud_server",
    "cut_08_shield_ok", "cut_09_ev_charger", "cut_11_prism", "cut_12_gears", "cut_13_growth_bars",
    "cut_19_cargo_ship", "cut_20_analytics_lens", "cut_25_smart_cockpit", "cut_26_lidar_sensor",
    "cut_27_adas_highway", "cut_28_e_motor", "cut_29_offroad_suv", "cut_32_neural_net",
    "cut_33_dashboard", "cut_34_database", "cut_35_multi_device", "cut_36_workflow",
    "cut_41_quality_beacon", "cut_42_logistics", "cut_45_esg_leaf", "cut_49_headset", "cut_50_gateway",
    "cut_52_agv",
}
FRIENDLY_CLAY_CUTOUTS = {
    "cut_04_rocket", "cut_10_target", "cut_23_paper_plane", "cut_24_puzzle",
    "cut_31_ai_agent", "cut_39_okr_calendar", "cut_40_milestone_steps", "cut_46_speech_bubbles",
}
PLAYFUL_QUERY_CUES = ("黏土", "粘土", "柔彩", "办公", "卡通", "吉祥物", "小机器人", "培训", "新人", "课程", "活动", "大赛", "比赛", "趣味", "火箭", "拼图", "纸飞机")


def _cutout_style_tier(item: dict[str, Any]) -> str:
    if item.get("style_tier") in ("friendly", "precision", "editorial"):
        return item["style_tier"]
    item_id = item.get("id")
    if item_id in PRECISION_INDUSTRIAL_CUTOUTS:
        return "precision"
    if item_id in FRIENDLY_CLAY_CUTOUTS:
        return "friendly"
    return "editorial"

ICON_KEYWORDS = {
    "office-folder": ("归档", "文件夹", "文档管理"),
    "meeting-notes": ("会议纪要", "周会", "例会"),
    "pin-note": ("便签", "待办"),
    "review-board": ("项目看板", "复盘", "项目管理"),
    "workshop": ("汇报", "分享会", "讲座"),
    "mail-send": ("邮件", "发送"),
    "team-chat": ("沟通", "反馈", "讨论"),
    "announcement": ("公告", "通知", "宣讲"),
    "deadline": ("截止", "排期", "日程"),
    "learning": ("培训", "学习", "课程"),
    "tea-break": ("茶歇", "咖啡", "午间"),
    "sprout": ("成长", "培养", "新人"),
    "vision-scan": ("视觉检测", "机器视觉", "质检"),
    "caliper": ("卡尺", "尺寸测量", "精密测量"),
    "trace-code": ("追溯", "条码", "扫码"),
    "root-cause": ("根因", "鱼骨图", "8d"),
    "rework": ("返工", "复检", "整改"),
    "conveyor": ("输送线", "产线", "流水线"),
    "warehouse": ("仓库", "仓储"),
    "pallet": ("托盘", "码垛"),
    "mobile-robot": ("agv", "amr", "线边配送", "搬运机器人"),
    "freight-truck": ("货运", "卡车", "陆运"),
    "cargo-ship": ("滚装船", "出海", "海运"),
    "delivery-check": ("签收", "交付", "验收"),
}

SCENARIO_DEFAULT_ICONS: dict[str, list[str]] = {
    "01-management-report": ["fas:chart-line", "fas:bullseye", "fas:arrow-trend-up", "fas:trophy", "fas:calendar", "fas:users", "fas:clipboard-check", "fas:flag"],
    "02-tech-engineering": ["fas:microchip", "fas:server", "fas:database", "fas:layer-group", "fas:cloud", "fas:code", "fas:bolt", "fas:shield-halved"],
    "03-quality-8d-review": ["fas:shield-halved", "fas:triangle-exclamation", "fas:magnifying-glass", "fas:gears", "fas:industry", "fas:circle-check", "fas:wrench", "fas:list-check"],
    "04-business-proposal": ["fas:rocket", "fas:handshake", "fas:globe", "fas:coins", "fas:chart-bar", "fas:building", "fas:leaf", "fas:arrow-trend-up"],
    "05-analysis-decision": ["fas:chart-pie", "fas:scale-balanced", "fas:magnifying-glass", "fas:chart-line", "fas:compass", "fas:coins", "fas:target", "fas:file-lines"],
    "06-education-training": ["fas:graduation-cap", "fas:book-open", "fas:lightbulb", "fas:users", "fas:clipboard-check", "fas:clock", "fas:star", "fas:circle-check"],
    "07-brand-product-launch": ["fas:car", "fas:battery-full", "fas:bolt", "fas:gauge-high", "fas:microchip", "fas:rocket", "fas:star", "fas:shield-halved"],
}

SCENARIO_PREFIX_MAP = {
    "01": "01-management-report",
    "02": "02-tech-engineering",
    "03": "03-quality-8d-review",
    "04": "04-business-proposal",
    "05": "05-analysis-decision",
    "06": "06-education-training",
    "07": "07-brand-product-launch",
}


def _normalize_scenario(scenario: str | None) -> str:
    s = (scenario or "").strip().lower()
    if not s:
        return ""
    for pref, full in SCENARIO_PREFIX_MAP.items():
        if s.startswith(pref) or s in full.split("-"):
            return full
    return s


# Separate Latin words even at Chinese boundaries. Filenames, paths and scenario
# codes are not descriptions. Only descriptive words from the ID are searchable.
_WORD = re.compile(r"[a-z0-9]+|[一-鿿]+")
# A process can suggest a setting, never prove the pictured device is the one in the source.
# These links are directional: a server need not imply edge computing, for instance.
_SCENES = {
    "端云协同": ("云端", "服务器"), "云边协同": ("云端", "网关"), "推理集群": ("算力", "服务器"),
    "车载语音": ("智能座舱",), "语音交互": ("智能座舱", "麦克风"), "语音识别": ("麦克风",),
    "分拣": ("仓储",), "入库": ("仓储",), "出库": ("仓储",), "库内": ("仓储",),
    "amr": ("物流箱",), "无人搬运车": ("物流箱",),
    "用电结构": ("电力", "绿电"), "光储": ("光伏", "储能"),
    "质检": ("质量", "检测"), "设备运维": ("设备", "维修"), "故障诊断": ("故障", "检测"),
    "权限治理": ("数据权限",), "复盘": ("经营汇报",), "资源协同": ("协作",),
}
_TERMS = {term for group in (*SYNONYM_GROUPS, *ICON_KEYWORDS.values(), _SCENES) for term in group if term[0] >= "一" and len(term) >= 2}


def _expand_tokens(query: str) -> tuple[list[str], list[str]]:
    words = _WORD.findall(query.lower())
    # Recover known subjects in unsegmented Chinese without reverse substring matching.
    direct = list(dict.fromkeys(words + sorted(term for term in _TERMS if term in query)))
    related = dict.fromkeys(term for group in SYNONYM_GROUPS if set(group).intersection(direct)
                            for term in group if term not in direct)
    for word in direct:
        for term in _SCENES.get(word, ()):
            if term not in direct:
                related.setdefault(term, None)
    return direct, list(related)


def _matches(tokens: list[str] | tuple[str, ...], tag: str, words: set[str]) -> list[str]:
    return [t for t in tokens if (t in tag if t[0] >= "一" else t in words)]


def _probe_one_image(img_file: Path) -> dict[str, Any] | None:
    try:
        from PIL import Image
        with Image.open(img_file) as im:
            w, h = im.size
            gray = im.convert("L").resize((64, 64), Image.Resampling.BILINEAR)
            from PIL import ImageStat
            avg_luma = ImageStat.Stat(gray).mean[0]
    except Exception:
        return None
    ratio = round(w / max(1, h), 2)
    if ratio >= 2.1:
        orient = "ultra_wide"
    elif ratio >= 1.25:
        orient = "wide"
    elif ratio <= 0.8:
        orient = "tall"
    else:
        orient = "square"
    return {
        "file": img_file.name,
        "path": img_file.resolve().as_posix(),
        "width": w,
        "height": h,
        "aspect_ratio": ratio,
        "orientation": orient,
        "brightness": "dark" if avg_luma < 110 else "light",
        "avg_luma": round(avg_luma, 1),
    }


def probe_local_media(target: Path) -> list[dict[str, Any]]:
    """Probe a single image file or all images directly inside a directory."""
    if not target.exists():
        return []
    candidates: list[Path] = []
    if target.is_file():
        if target.suffix.lower() in IMAGE_EXTS:
            candidates.append(target)
    elif target.is_dir():
        for p in sorted(target.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
                candidates.append(p)
    results: list[dict[str, Any]] = []
    for img_file in candidates:
        info = _probe_one_image(img_file)
        if info is not None:
            results.append(info)
    return results


def _compact_item(cat: str, it: dict[str, Any], fallback: bool = False) -> dict[str, Any]:
    item_id = str(it.get("id", ""))
    compact: dict[str, Any] = {
        "category": cat,
        "id": item_id,
        "file": it.get("file", ""),
        "scenario": it.get("scenario", ""),
        "tag": it.get("tag", it.get("name", "")),
        "tone": it.get("tone", ""),
    }
    if cat in ("covers_16x9","chapters_16x9"):
        from ..v5.composition import guidance
        info = guidance(item_id)
        if info:
            compact.update(textSide=info["side"], subject=info["subject"], textZone=info["zone"])
    if cat == "marks":
        compact["size"] = [it["width"], it["height"]]
    if cat == "cutouts_png":
        compact["style_tier"] = _cutout_style_tier(it)
    if it.get("accent"):
        compact["accent"] = it["accent"]
    if fallback:
        compact["fallback"] = True
        compact["match"] = "fallback"
    return compact


def media_sheets(items: list[dict[str, Any]], output: Path) -> list[str]:
    """Uncropped thumbnails in probe order. Never write over a source or a prior preview."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    if output.suffix.lower() not in {".jpg", ".jpeg"}:
        raise ValueError("Use a new .jpg file for the contact sheet")
    paths = [output if i == 0 else output.with_name(f"{output.stem}_{i // 9 + 1}{output.suffix}")
             for i in range(0, len(items), 9)]
    if any(path.exists() for path in paths):
        raise FileExistsError("Choose a new contact sheet name")
    font = ImageFont.truetype(str(SKILL_ROOT / "assets/fonts/13-Noto-Sans-SC.ttf"), 19)
    for index, path in enumerate(paths):
        start = index * 9
        batch = items[start:start + 9]
        cols = 3 if len(batch) > 4 else min(len(batch), 2)
        rows = (len(batch) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 580, rows * 360), "#E9EEF4")
        draw = ImageDraw.Draw(sheet)
        for pos, item in enumerate(batch):
            x, y = pos % cols * 580, pos // cols * 360
            filename = item["file"]
            label = filename if len(filename) <= 24 else filename[:11] + "…" + filename[-12:]
            draw.text((x + 10, y + 4), f"{start+pos+1:02d}   {label}", fill="#172C47", font=font)
            with Image.open(item["path"]) as im:
                im.thumbnail((560, 308), Image.Resampling.LANCZOS)
                thumb = ImageOps.exif_transpose(im).convert("RGBA")
                thumb.thumbnail((560, 308))
                sheet.paste(thumb, (x + (580-thumb.width)//2, y + 36 + (308-thumb.height)//2), thumb)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            sheet.save(stream, format="JPEG", quality=89)
    return [str(path) for path in paths]


def query_curated_media(
    category: str | None = None,
    query: str = "",
    scenario: str | None = None,
    tone: str | None = None,
    top: int = 6,
    *, palette: dict | None = None,
) -> list[dict[str, Any]]:
    """Query offline curated_media manifest with semantic synonym expansion & zero-empty fallback."""
    mapped = CATEGORY_ALIASES.get((category or "").strip().lower())
    # Small decorative elements are opt-in and never compete with scene images.
    marks = mapped == "marks"
    catalog = MANIFEST_PATH.parent / "marks" / "index.json" if marks else MANIFEST_PATH
    if not catalog.is_file():
        return []
    data = json.loads(catalog.read_text(encoding="utf-8"))
    cats = (mapped,) if mapped else ("covers_16x9", "chapters_16x9", "insets_4x3", "cutouts_png")

    direct_tokens, syn_tokens = _expand_tokens(query or "")
    scen_q = _normalize_scenario(scenario)
    tone_q = (tone or "").strip().lower()

    scored: list[tuple[bool, bool, float, int, int, dict[str, Any]]] = []
    fallback_pool: list[tuple[float, int, dict[str, Any]]] = []
    order_idx = 0

    for cat in cats:
        items = data.get(cat) or []
        for it in items:
            if not isinstance(it, dict):
                continue
            order_idx += 1
            item_tone = str(it.get("tone") or "").lower()
            # Cutouts are transparent PNGs without light/dark tone restriction
            if tone_q and cat != "cutouts_png" and item_tone and item_tone != tone_q:
                continue
            item_scen = str(it.get("scenario") or "").lower()
            scen_match = (not scen_q) or (scen_q in item_scen) or (scen_q[:2] == item_scen[:2])
            if scen_q and not scen_match and not direct_tokens and cat in ("covers_16x9", "cutouts_png"):
                continue

            tag_l = str(it.get("tag") or "").lower()
            words = set(_WORD.findall(tag_l + " " + str(it.get("id", "")).lower().partition("_")[2]))
            if not marks:
                words = {w for w in words if not w.isdigit()}

            cool_bonus = 0.6 if (cat == "covers_16x9" and tone_q != "dark" and it.get("id") in COOL_LIGHT_COVERS) else 0.0
            scen_bonus = 1.2 if (scen_q and scen_match) else 0.0
            style_adj = 0.0
            if cat == "cutouts_png":
                tier = _cutout_style_tier(it)
                wants_playful = (scen_q == "06-education-training") or any(cue in (query or "").lower() for cue in PLAYFUL_QUERY_CUES)
                if wants_playful:
                    style_adj = 0.9 if tier == "friendly" else (0.4 if tier == "editorial" else 0.0)
                else:
                    style_adj = 1.8 if tier == "precision" else (0.5 if tier == "editorial" else -3.2)
            fallback_pool.append((-(scen_bonus + cool_bonus + style_adj), order_idx, _compact_item(cat, it, fallback=True)))

            direct = _matches(direct_tokens, tag_l, words)
            related = [] if marks else _matches(syn_tokens, tag_l, words)
            if direct_tokens and not (direct or related):
                continue
            item = _compact_item(cat, it)
            item["match"] = "direct" if direct else "related" if related else "browse"
            item["terms"] = (direct or related)[:3]
            # Subject evidence outranks any combination of style and scenario bonuses.
            score = len(direct) + 0.25 * min(3, len(related)) + scen_bonus + cool_bonus + style_adj
            # Break semantic ties using catalog metadata, without decoding the images.
            distance = 0
            if palette and it.get("accent"):
                try:
                    rgb = bytes.fromhex(it["accent"].lstrip("#"))
                    distance = min(sum((x-y)**2 for x, y in zip(rgb, bytes.fromhex(palette[k].lstrip("#"))))
                                   for k in ("primary", "accent") if palette.get(k))
                except (ValueError, AttributeError):
                    pass
            # Exact cutout names should beat partial matches even on a formal theme.
            exact = cat == "cutouts_png" and bool(direct) and (query or "").strip().lower() in tag_l
            scored.append((not direct, not exact, -score, distance, order_idx, item))

    limit = max(1, min(20, int(top)))
    if scored:
        scored.sort()
        return [row[-1] for row in scored[:limit]]

    if marks:
        return []

    # Zero-empty fallback: always return best scenario/tone candidates so the agent never gives up on visuals
    fallback_pool.sort(key=lambda x: (x[0], x[1]))
    return [row[2] for row in fallback_pool[:limit]]


def recommend_deck_media(
    scenario: str | None = None,
    query: str = "",
    tone: str | None = "light",
) -> dict[str, Any]:
    """One-call visual kit recommender: returns matched covers, chapters, 3D cutouts, insets & icons."""
    scen_norm = _normalize_scenario(scenario) or "01-management-report"
    tone_norm = (tone or "light").strip().lower()
    if tone_norm not in ("light", "dark"):
        tone_norm = "light"

    covers = query_curated_media(category="cover", query=query, scenario=scen_norm, tone=tone_norm, top=2)
    chapters = query_curated_media(category="chapter", query=query, scenario=scen_norm, tone=tone_norm, top=2)
    cutouts = query_curated_media(category="cutout", query=query, scenario=scen_norm, tone=None, top=4)
    insets = query_curated_media(category="inset", query=query, scenario=scen_norm, tone=None, top=2)

    # Pick 8 relevant offline vector icons
    icons = list(SCENARIO_DEFAULT_ICONS.get(scen_norm, SCENARIO_DEFAULT_ICONS["01-management-report"]))
    raw_tokens, syn_tokens = _expand_tokens(query or "")
    words = set(raw_tokens)
    extra_icons = [
        f"fas:{key}" for key, terms in ICON_KEYWORDS.items()
        if _matches(terms, query or "", words)
    ]
    for tk in raw_tokens + syn_tokens:
        for ik in ICON_PATHS:
            if len(tk) >= 2 and tk in ik.split("-"):
                f_ik = f"fas:{ik}"
                if f_ik not in extra_icons:
                    extra_icons.append(f_ik)
    merged_icons = list(dict.fromkeys(extra_icons + icons))[:8]
    candidates = covers + chapters + cutouts + insets
    hits = sum(not item.get("fallback") for item in candidates)
    cover_hits = sum(not item.get("fallback") for item in covers)
    chapter_hits = sum(not item.get("fallback") for item in chapters)

    return {
        "ok": True,
        "scenario": scen_norm,
        "fallback": not hits,
        "matched_images": hits,
        "matched_covers": cover_hits,
        "matched_chapters": chapter_hits,
        "tone": tone_norm,
        "covers": covers,
        "chapters": chapters,
        "cutouts": cutouts,
        "insets": insets,
        "icons": merged_icons,
    }
