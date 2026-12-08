#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Integrate 16 fresh editorial illustration visuals into manifest.json (total 104) & rebuild sheets."""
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
        ("cov_illus_01.jpg", "01-management-report", "清新水彩淡彩现代绿色总部园区"),
        ("cov_illus_02.jpg", "06-education-training", "扁平几何天蓝薄荷纸飞机穿越云阶"),
        ("cov_illus_03.jpg", "06-education-training", "日系水粉阳光窗边书桌绿植咖啡"),
        ("cov_illus_04.jpg", "04-business-proposal", "法式清线海岸绿道新能源车与风车"),
        ("cov_illus_05.jpg", "01-management-report", "北欧扁平柔彩拼图指南针与创新树叶"),
        ("cov_illus_06.jpg", "01-management-report", "现代东方淡雅青绿远山朝阳飞鹤"),
        ("cov_illus_07.jpg", "04-business-proposal", "清新植物水彩阳光玻璃温室翠叶"),
        ("cov_illus_08.jpg", "05-analysis-decision", "清新蓝白跨海大桥城市天际线海鸥"),
        ("cov_illus_09.jpg", "06-education-training", "珍珠白浅蓝蜜桃色飘浮书页与丝带"),
        ("cov_illus_10.jpg", "04-business-proposal", "清新等距微缩光伏生态园区与绿道"),
    ]
    new_insets = [
        ("ins_27.jpg", "清新扁平插画阳光创意白板协作室"),
        ("ins_28.jpg", "清新等距插画光储充绿电微网园区"),
        ("ins_29.jpg", "日系水彩阳光原木阶梯图书馆"),
        ("ins_30.jpg", "清新概念插画阶梯数据柱与嫩芽指南针"),
        ("ins_31.jpg", "法式清线插画碧海晴空白帆船启航"),
        ("ins_32.jpg", "日系水粉手绘本彩色文具与清茶桌面"),
    ]

    existing_cov = {x["id"] for x in manifest["covers_16x9"]}
    existing_ins = {x["id"] for x in manifest["insets_4x3"]}
    preview_16 = []

    for i, (fn, scen, tag) in enumerate(new_covers, 1):
        sp = media / "covers_16x9" / "_illus_pack" / f"img_{i:02d}.jpg"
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
            "mood": "fresh_illustration",
            "accent": pal.get("accent", "#264E3B"),
        }
        if entry["id"] not in existing_cov:
            manifest["covers_16x9"].append(entry)
        preview_16.append(entry)

    for i, (fn, tag) in enumerate(new_insets, 1):
        sp = media / "insets_4x3" / "_illus_pack" / f"img_{i:02d}.jpg"
        dp = media / "insets_4x3" / fn
        if sp.exists():
            shutil.move(str(sp), str(dp))
        entry = {
            "id": fn[:-4],
            "file": f"insets_4x3/{fn}",
            "tone": "light",
            "mood": "fresh_illustration",
            "tag": tag,
        }
        if entry["id"] not in existing_ins:
            manifest["insets_4x3"].append(entry)
        preview_16.append(entry)

    for tmp in ["covers_16x9/_illus_pack", "insets_4x3/_illus_pack"]:
        p = media / tmp
        if p.exists():
            shutil.rmtree(p)

    manifest["version"] = "1.2-fresh-illus-104"
    manifest["total"] = len(manifest["covers_16x9"]) + len(manifest["chapters_16x9"]) + len(manifest["insets_4x3"])
    (media / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        fnt = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 14)
    except Exception:
        fnt = ImageFont.load_default()

    def make_sheet(items, out_p, cols=4, tw=440, th=248):
        pad = 18
        rows = math.ceil(len(items) / cols)
        im_all = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + 26) + (rows + 1) * pad), (246, 245, 242))
        dr = ImageDraw.Draw(im_all)
        for idx, it in enumerate(items):
            r, c = divmod(idx, cols)
            x = pad + c * (tw + pad)
            y = pad + r * (th + 26 + pad)
            dr.text((x + 2, y), f"#{idx+1:02d} {it['id']} · {it['tag']}", fill=(28, 34, 42), font=fnt)
            with Image.open(media / it["file"]) as im:
                im_all.paste(im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y + 24))
        im_all.save(out_p, quality=88)

    make_sheet(manifest["covers_16x9"], media / "covers_sheet.jpg", cols=5, tw=360, th=202)
    make_sheet(manifest["insets_4x3"], media / "insets_sheet.jpg", cols=4, tw=360, th=270)
    make_sheet(preview_16, media / "illus_fresh_pack_16.jpg", cols=4)
    print(f"Updated manifest total={manifest['total']} (covers={len(manifest['covers_16x9'])}, chapters={len(manifest['chapters_16x9'])}, insets={len(manifest['insets_4x3'])})")


if __name__ == "__main__":
    main()
