#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Organize 64 curated seedream-5-5 PPT visuals, build manifest.json, media sheets & themes_picker.png."""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.shared.color_extractor import extract_palette_from_image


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


def build_media_catalog() -> None:
    media = ROOT / "assets" / "curated_media"
    cover_meta = [
        ("_b1/img_01.jpg", "cov_01_mgmt_01.jpg", "01-management-report", "暖白总部玻璃幕墙晨光建筑"),
        ("_b1/img_02.jpg", "cov_01_mgmt_02.jpg", "01-management-report", "浅砂岩黄铜雕塑与磨砂棱镜"),
        ("_b1/img_03.jpg", "cov_01_mgmt_03.jpg", "01-management-report", "现代董事会玻璃廊道橡木百叶"),
        ("_b1/img_04.jpg", "cov_01_mgmt_04.jpg", "01-management-report", "瑞士暖白松绿纸艺浮雕"),
        ("_b1/img_05.jpg", "cov_02_tech_01.jpg", "02-tech-engineering", "雾白拉丝铝与光学玻璃晶圆层"),
        ("_b1/img_06.jpg", "cov_02_tech_02.jpg", "02-tech-engineering", "冷灰洁净室折射棱镜架构"),
        ("_b1/img_07.jpg", "cov_02_tech_03.jpg", "02-tech-engineering", "极简智算中心银白机架铜线"),
        ("_b1/img_08.jpg", "cov_02_tech_04.jpg", "02-tech-engineering", "哑光陶瓷与精钢拓扑互锁环"),
        ("_b2/img_01.jpg", "cov_03_qual_01.jpg", "03-quality-8d-review", "CNC精加工车规齿轮与卡尺"),
        ("_b2/img_02.jpg", "cov_03_qual_02.jpg", "03-quality-8d-review", "银白方形动力电池模组矩阵"),
        ("_b2/img_03.jpg", "cov_03_qual_03.jpg", "03-quality-8d-review", "纯白智造工厂机械臂剪影"),
        ("_b2/img_04.jpg", "cov_03_qual_04.jpg", "03-quality-8d-review", "磨砂亚克力与精钢定位销网格"),
        ("_b2/img_05.jpg", "cov_04_biz_01.jpg", "04-business-proposal", "克莱因蓝瑞士现代主义几何体"),
        ("_b2/img_06.jpg", "cov_04_biz_02.jpg", "04-business-proposal", "晨雾跨海斜拉桥全球视野"),
        ("_b2/img_07.jpg", "cov_04_biz_03.jpg", "04-business-proposal", "石油青流体陶瓷气动翼雕塑"),
        ("_b2/img_08.jpg", "cov_04_biz_04.jpg", "04-business-proposal", "阳光洞石展厅中庭铜扶手"),
        ("_b3/img_01.jpg", "cov_05_ana_01.jpg", "05-analysis-decision", "暖白酒红与黄铜金融几何棱柱"),
        ("_b3/img_02.jpg", "cov_05_ana_02.jpg", "05-analysis-decision", "黑白螺旋混凝土阶梯一抹朱红"),
        ("_b3/img_03.jpg", "cov_05_ana_03.jpg", "05-analysis-decision", "浅石面光学透镜暖琥珀折射"),
        ("_b3/img_04.jpg", "cov_05_ana_04.jpg", "05-analysis-decision", "晨雾海岸港区与风电宏观视野"),
        ("_b3/img_05.jpg", "cov_06_edu_01.jpg", "06-education-training", "暖白亚麻笔记本橡木桌面日影"),
        ("_b3/img_06.jpg", "cov_06_edu_02.jpg", "06-education-training", "米白与松绿纸艺阶梯晨光"),
        ("_b3/img_07.jpg", "cov_06_edu_03.jpg", "06-education-training", "北欧白桦木阶梯讲堂采光"),
        ("_b3/img_08.jpg", "cov_06_edu_04.jpg", "06-education-training", "枫木与青瓷极简教学积木"),
        ("_b3/img_09.jpg", "cov_07_brand_01.jpg", "07-brand-product-launch", "曜石黑空气动力学车身曲面红光刃"),
        ("_b3/img_10.jpg", "cov_07_brand_02.jpg", "07-brand-product-launch", "深黑阳极氧化铝倒角香槟金轮廓"),
        ("_b3/img_11.jpg", "cov_07_brand_03.jpg", "07-brand-product-launch", "墨黑熏玻璃光学矩阵青柠激光线"),
        ("_b3/img_12.jpg", "cov_07_brand_04.jpg", "07-brand-product-launch", "深海蓝拉丝钛金属与细腻皮质内饰"),
    ]

    manifest = {"version": "1.0", "total": 64, "covers_16x9": [], "chapters_16x9": [], "insets_4x3": []}

    for src_rel, dst_name, scen, tag in cover_meta:
        sp = media / "covers_16x9" / src_rel
        dp = media / "covers_16x9" / dst_name
        if sp.exists():
            shutil.move(str(sp), str(dp))
        pal = extract_palette_from_image(dp) if dp.exists() else {}
        manifest["covers_16x9"].append({
            "id": dst_name.replace(".jpg", ""),
            "file": f"covers_16x9/{dst_name}",
            "scenario": scen,
            "tag": tag,
            "tone": "dark" if scen == "07-brand-product-launch" else pal.get("mode", "light"),
            "accent": pal.get("accent", "#16283C"),
        })

    ch_light_tags = [
        "暖白艺术纸百叶窗光影", "雾灰混凝土几何斜光", "暖洞石画廊漫射光", "银蓝长虹玻璃竖纹光韵",
        "柔光哑光丝绸褶皱", "浅沙折纸微光影", "晨雾地平线渐变", "拉丝银白阳极铝面",
    ]
    ch_dark_tags = [
        "曜石黑混凝土香槟金光缝", "深海蓝拉丝金属质感", "深墨绿建筑石膏斜光", "碳纤维陶瓷暗面红光边",
        "深酒红天鹅绒暗石过渡", "墨黑熏长虹玻璃蓝光", "玄武岩微距暖铜侧光", "深靛蓝几何网格微光",
    ]
    for i, tag in enumerate(ch_light_tags, 1):
        sp = media / "chapters_16x9" / "_light" / f"img_{i:02d}.jpg"
        dp = media / "chapters_16x9" / f"ch_light_{i:02d}.jpg"
        if sp.exists():
            shutil.move(str(sp), str(dp))
        manifest["chapters_16x9"].append({"id": f"ch_light_{i:02d}", "file": f"chapters_16x9/ch_light_{i:02d}.jpg", "tone": "light", "tag": tag})
    for i, tag in enumerate(ch_dark_tags, 1):
        sp = media / "chapters_16x9" / "_dark" / f"img_{i:02d}.jpg"
        dp = media / "chapters_16x9" / f"ch_dark_{i:02d}.jpg"
        if sp.exists():
            shutil.move(str(sp), str(dp))
        manifest["chapters_16x9"].append({"id": f"ch_dark_{i:02d}", "file": f"chapters_16x9/ch_dark_{i:02d}.jpg", "tone": "dark", "tag": tag})

    ins_tags = [
        "现代研发园区玻璃中庭", "智能电动汽车自动化产线", "精密方形动力电池阵列", "半导体晶圆与光学镜头", "风洞气动油泥车模",
        "阳光战略会议室洞石桌", "海岸光伏与风电绿能高速", "现代钢结构玻璃交通枢纽", "数显卡尺精密车规检测", "液冷智算服务器洁净走廊",
        "陶瓷黄铜模块化架构积木", "全球电动化智慧港口", "北欧原木玻璃阶梯培训厅", "光学棱镜解析洞察静物", "暗调新能源汽车大灯光刃",
        "纯白混凝土螺旋几何楼梯", "极简办公笔记本与手绘本", "绿色生态垂直花园总部", "拉丝钛金属与碳纤维接缝", "洞石墨绿大理石黄铜雕塑",
    ]
    for i in range(1, 21):
        sub = "_b1" if i <= 10 else "_b2"
        idx = i if i <= 10 else i - 10
        sp = media / "insets_4x3" / sub / f"img_{idx:02d}.jpg"
        dp = media / "insets_4x3" / f"ins_{i:02d}.jpg"
        if sp.exists():
            shutil.move(str(sp), str(dp))
        manifest["insets_4x3"].append({"id": f"ins_{i:02d}", "file": f"insets_4x3/ins_{i:02d}.jpg", "tag": ins_tags[i - 1]})

    for sub in ["covers_16x9/_b1", "covers_16x9/_b2", "covers_16x9/_b3", "chapters_16x9/_light", "chapters_16x9/_dark", "insets_4x3/_b1", "insets_4x3/_b2"]:
        p = media / sub
        if p.exists():
            shutil.rmtree(p)

    (media / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    def make_sheet(items, out_p, cols=4, tw=440, th=248):
        pad = 18
        rows = math.ceil(len(items) / cols)
        im_all = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + 26) + (rows + 1) * pad), (242, 244, 247))
        dr = ImageDraw.Draw(im_all)
        fnt = _load_font(14, bold=True)
        for i, it in enumerate(items):
            r, c = divmod(i, cols)
            x = pad + c * (tw + pad)
            y = pad + r * (th + 26 + pad)
            dr.text((x + 2, y), f"#{i+1:02d} {it['id']} · {it['tag']}", fill=(24, 30, 40), font=fnt)
            with Image.open(media / it["file"]) as im:
                im_all.paste(im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y + 24))
        im_all.save(out_p, quality=88)

    make_sheet(manifest["covers_16x9"], media / "covers_sheet.jpg", cols=4)
    make_sheet(manifest["chapters_16x9"], media / "chapters_sheet.jpg", cols=4)
    make_sheet(manifest["insets_4x3"], media / "insets_sheet.jpg", cols=5, tw=320, th=240)
    print(f"Curated media catalog built: {len(manifest['covers_16x9'])} covers + {len(manifest['chapters_16x9'])} chapters + {len(manifest['insets_4x3'])} insets = 64")


def build_themes_picker() -> None:
    """Build 0-second visual theme picker card (themes_picker.png) for all master themes."""
    themes = json.loads((ROOT / "assets" / "themes" / "themes.json").read_text(encoding="utf-8"))["themes"]
    items = list(themes.items())
    cols, cw, ch, pad = (4 if len(items) > 12 else 3), 440, 210, 22
    rows = math.ceil(len(items) / cols)
    im = Image.new("RGB", (cols * cw + (cols + 1) * pad, rows * ch + (rows + 1) * pad + 64), (244, 245, 248))
    dr = ImageDraw.Draw(im)
    f_hdr = _load_font(24, bold=True)
    f_title = _load_font(16, bold=True)
    f_sub = _load_font(13, bold=False)
    f_num = _load_font(28, bold=True)

    dr.text((pad, 20), f"BYD PPT Maker · {len(items)} 大杂志级预置主题母版速览卡（回复编号 1~{len(items)} 一键选用）", fill=(20, 24, 31), font=f_hdr)

    def _rgb(h: str):
        s = h.lstrip("#")
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

    for i, (tid, cfg) in enumerate(items):
        r, c = divmod(i, cols)
        x = pad + c * (cw + pad)
        y = 68 + pad + r * (ch + pad)
        col = cfg["colors"]
        dr.rectangle([x, y, x + cw, y + ch], fill=_rgb(col["bg"]), outline=_rgb(col["line"]), width=2)
        # Right structural color block
        dr.rectangle([x + cw - 110, y, x + cw, y + ch], fill=_rgb(col["primary"]))
        dr.rectangle([x + cw - 110, y + ch - 28, x + cw, y + ch - 22], fill=_rgb(col["accent"]))
        # Top-left index bar + number
        dr.rectangle([x + 18, y + 18, x + 22, y + 48], fill=_rgb(col["primary"]))
        dr.text((x + 30, y + 14), f"{i+1:02d}", fill=_rgb(col["accent"]), font=f_num)
        dr.text((x + 18, y + 62), cfg["name"], fill=_rgb(col["text"]), font=f_title)
        dr.text((x + 18, y + 92), f"ID: {tid}", fill=_rgb(col["muted"]), font=f_sub)
        # Color swatches
        for si, sk in enumerate(["bg", "primary", "accent", "text", "line"]):
            sx = x + 18 + si * 36
            sy = y + 126
            dr.rectangle([sx, sy, sx + 26, sy + 26], fill=_rgb(col[sk]), outline=(180, 180, 180), width=1)
        dr.line([x + 18, y + 168, x + cw - 128, y + 168], fill=_rgb(col["line"]), width=1)
        dr.text((x + 18, y + 176), cfg["description"][:22] + ("…" if len(cfg["description"]) > 22 else ""), fill=_rgb(col["muted"]), font=f_sub)

    out_p = ROOT / "assets" / "themes" / "themes_picker.png"
    im.save(out_p, quality=92)
    print(f"Themes picker built: {out_p}")


if __name__ == "__main__":
    build_media_catalog()
    build_themes_picker()
