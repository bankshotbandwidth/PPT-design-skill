#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Integrate the 24 bright/airy/warm seedream-5-5 visuals into curated_media manifest & preview sheets."""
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


def main() -> None:
    media = ROOT / "assets" / "curated_media"
    manifest = json.loads((media / "manifest.json").read_text(encoding="utf-8"))

    new_covers = [
        ("cov_warm_01.jpg", "01-management-report", "清晨暖米弧形洞石庭院与橄榄枝日影"),
        ("cov_warm_02.jpg", "04-business-proposal", "晴空天蓝纯白折纸风帆轻盈跃升"),
        ("cov_warm_03.jpg", "06-education-training", "暖阳百叶窗原木与白陶尤加利静物"),
        ("cov_warm_04.jpg", "04-business-proposal", "明亮海滨极简白露台与晴朗蔚蓝海天"),
        ("cov_warm_05.jpg", "01-management-report", "暖杏宣纸晨雾远山新中式清雅意境"),
        ("cov_warm_06.jpg", "06-education-training", "柔粉杏乳白哑光陶瓷流线暖阳长影"),
        ("cov_warm_07.jpg", "01-management-report", "珍珠白浅杏半透明丝绸柔光波纹"),
        ("cov_warm_08.jpg", "06-education-training", "清亮白墙拱门与薄荷青瓷晴空光影"),
        ("cov_warm_09.jpg", "06-education-training", "明快天蓝暖橘纸艺阶梯与折纸飞机"),
        ("cov_warm_10.jpg", "04-business-proposal", "通透阳光玻璃温室清翠绿植晨光"),
        ("cov_warm_11.jpg", "05-analysis-decision", "清透浅湖蓝水波光斑折射白色大理石"),
        ("cov_warm_12.jpg", "01-management-report", "暖奶油珊瑚橘与蜂蜜玻璃日出积木"),
    ]
    new_chapters = [
        ("ch_warm_01.jpg", "柔光晨曦暖杏棉纸渐变"),
        ("ch_warm_02.jpg", "清新浅天蓝水彩晕染纸纹"),
        ("ch_warm_03.jpg", "暖阳透橄榄叶影落白墙"),
        ("ch_warm_04.jpg", "珍珠白与浅金丝滑光晕"),
        ("ch_warm_05.jpg", "清透薄荷白长虹玻璃柔光"),
        ("ch_warm_06.jpg", "温柔浅桃暖米晨云地平线"),
    ]
    new_insets = [
        ("ins_21.jpg", "阳光明媚绿色园区木廊步道"),
        ("ins_22.jpg", "暖阳原木共创桌面手冲咖啡与笔记本"),
        ("ins_23.jpg", "蓝天晴空绿色生态社区与碧水河道"),
        ("ins_24.jpg", "温暖北欧白桦木阅读休闲空间"),
        ("ins_25.jpg", "阳光折射琥珀天蓝玻璃球彩虹光影"),
        ("ins_26.jpg", "明快纸艺白帆船与浅海蓝波纹"),
    ]

    existing_cov_ids = {x["id"] for x in manifest["covers_16x9"]}
    existing_ch_ids = {x["id"] for x in manifest["chapters_16x9"]}
    existing_ins_ids = {x["id"] for x in manifest["insets_4x3"]}
    new_preview_items = []

    for i, (fn, scen, tag) in enumerate(new_covers, 1):
        sp = media / "covers_16x9" / "_warm_pack" / f"img_{i:02d}.jpg"
        dp = media / "covers_16x9" / fn
        if sp.exists():
            shutil.move(str(sp), str(dp))
        pal = extract_palette_from_image(dp) if dp.exists() else {}
        entry = {
            "id": fn[:-4],
            "file": f"covers_16x9/{fn}",
            "scenario": scen,
            "tag": tag,
            "tone": "light",
            "mood": "bright_warm",
            "accent": pal.get("accent", "#B08D3E"),
        }
        if entry["id"] not in existing_cov_ids:
            manifest["covers_16x9"].append(entry)
        new_preview_items.append(entry)

    for i, (fn, tag) in enumerate(new_chapters, 1):
        sp = media / "chapters_16x9" / "_warm_pack" / f"img_{i:02d}.jpg"
        dp = media / "chapters_16x9" / fn
        if sp.exists():
            shutil.move(str(sp), str(dp))
        entry = {"id": fn[:-4], "file": f"chapters_16x9/{fn}", "tone": "light", "mood": "bright_warm", "tag": tag}
        if entry["id"] not in existing_ch_ids:
            manifest["chapters_16x9"].append(entry)
        new_preview_items.append(entry)

    for i, (fn, tag) in enumerate(new_insets, 1):
        sp = media / "insets_4x3" / "_warm_pack" / f"img_{i:02d}.jpg"
        dp = media / "insets_4x3" / fn
        if sp.exists():
            shutil.move(str(sp), str(dp))
        entry = {"id": fn[:-4], "file": f"insets_4x3/{fn}", "tone": "light", "mood": "bright_warm", "tag": tag}
        if entry["id"] not in existing_ins_ids:
            manifest["insets_4x3"].append(entry)
        new_preview_items.append(entry)

    for tmp in ["covers_16x9/_warm_pack", "chapters_16x9/_warm_pack", "insets_4x3/_warm_pack"]:
        p = media / tmp
        if p.exists():
            shutil.rmtree(p)

    manifest["version"] = "1.1-bright-warm-88"
    manifest["total"] = len(manifest["covers_16x9"]) + len(manifest["chapters_16x9"]) + len(manifest["insets_4x3"])
    (media / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        fnt = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 14)
    except Exception:
        fnt = ImageFont.load_default()

    def make_sheet(items, out_p, cols=4, tw=440, th=248):
        pad = 18
        rows = math.ceil(len(items) / cols)
        im_all = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + 26) + (rows + 1) * pad), (245, 244, 240))
        dr = ImageDraw.Draw(im_all)
        for idx, it in enumerate(items):
            r, c = divmod(idx, cols)
            x = pad + c * (tw + pad)
            y = pad + r * (th + 26 + pad)
            dr.text((x + 2, y), f"#{idx+1:02d} {it['id']} · {it['tag']}", fill=(28, 34, 42), font=fnt)
            with Image.open(media / it["file"]) as im:
                im_all.paste(im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y + 24))
        im_all.save(out_p, quality=88)

    make_sheet(manifest["covers_16x9"], media / "covers_sheet.jpg", cols=4)
    make_sheet(manifest["chapters_16x9"], media / "chapters_sheet.jpg", cols=4)
    make_sheet(manifest["insets_4x3"], media / "insets_sheet.jpg", cols=5, tw=320, th=240)
    make_sheet(new_preview_items, media / "warm_bright_pack_24.jpg", cols=4)
    print(f"Updated manifest total={manifest['total']} (covers={len(manifest['covers_16x9'])}, chapters={len(manifest['chapters_16x9'])}, insets={len(manifest['insets_4x3'])})")


if __name__ == "__main__":
    main()
