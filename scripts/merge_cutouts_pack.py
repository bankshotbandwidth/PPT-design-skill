#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Normalize, trim & optimize 24 transparent PNG cutouts, integrate into manifest.json (total 128) & build cutouts_sheet.jpg."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

CUTOUT_META = [
    ("_b1/img_01.png", "cut_01_ev_suv.png", "07-brand-product-launch", "珍珠白现代新能源SUV 3D悬浮主体"),
    ("_b1/img_02.png", "cut_02_battery.png", "02-tech-engineering", "电光蓝刀片动力电池模组3D主体"),
    ("_b1/img_03.png", "cut_03_ai_chip.png", "02-tech-engineering", "精密AI芯片与磨砂核心3D主体"),
    ("_b1/img_04.png", "cut_04_rocket.png", "04-business-proposal", "白蓝珊瑚焰升空火箭3D主体"),
    ("_b1/img_05.png", "cut_05_robot_arm.png", "03-quality-8d-review", "智造工厂银蓝机械臂3D主体"),
    ("_b1/img_06.png", "cut_06_cloud_server.png", "02-tech-engineering", "悬浮云端算力集群节点3D主体"),
    ("_b1/img_07.png", "cut_07_green_energy.png", "04-business-proposal", "风电与光伏绿电微网微缩3D主体"),
    ("_b1/img_08.png", "cut_08_shield_ok.png", "03-quality-8d-review", "磨砂玻璃安全合规对勾盾牌3D主体"),
    ("_b1/img_09.png", "cut_09_ev_charger.png", "07-brand-product-launch", "薄荷光环超充桩3D主体"),
    ("_b1/img_10.png", "cut_10_target.png", "01-management-report", "战略靶心与精准命中箭矢3D主体"),
    ("_b1/img_11.png", "cut_11_prism.png", "05-analysis-decision", "光学棱镜柔彩分光3D主体"),
    ("_b1/img_12.png", "cut_12_gears.png", "03-quality-8d-review", "黄铜与电光蓝精密咬合齿轮3D主体"),
    ("_b2/img_01.png", "cut_13_growth_bars.png", "01-management-report", "磨砂玻璃上升柱状图与珊瑚箭头3D主体"),
    ("_b2/img_02.png", "cut_14_globe.png", "04-business-proposal", "薄荷海洋蓝全球航线陶瓷地球3D主体"),
    ("_b2/img_03.png", "cut_15_trophy.png", "01-management-report", "哑光香槟金荣誉奖杯3D主体"),
    ("_b2/img_04.png", "cut_16_study_desk.png", "06-education-training", "北欧橡木台灯与手账笔记本3D主体"),
    ("_b2/img_05.png", "cut_17_idea_bulb.png", "06-education-training", "暖琥珀创新灯泡与嫩芽3D主体"),
    ("_b2/img_06.png", "cut_18_plant.png", "06-education-training", "奶白陶盆清新绿植3D主体"),
    ("_b2/img_07.png", "cut_19_cargo_ship.png", "05-analysis-decision", "全球出海滚装货轮3D主体"),
    ("_b2/img_08.png", "cut_20_analytics_lens.png", "05-analysis-decision", "数据洞察放大镜与晶核3D主体"),
    ("_b2/img_09.png", "cut_21_books.png", "06-education-training", "柔彩精装书堆知识体系3D主体"),
    ("_b2/img_10.png", "cut_22_hourglass.png", "01-management-report", "磨砂玻璃流金沙漏里程碑3D主体"),
    ("_b2/img_11.png", "cut_23_paper_plane.png", "04-business-proposal", "天蓝珊瑚折纸飞机启航3D主体"),
    ("_b2/img_12.png", "cut_24_puzzle.png", "01-management-report", "蓝青珊瑚三色协同拼图3D主体"),
    ("_b3/img_01.png", "cut_25_smart_cockpit.png", "07-brand-product-launch", "未来智能座舱曲面屏与方向盘3D主体"),
    ("_b3/img_02.png", "cut_26_lidar_sensor.png", "02-tech-engineering", "车顶激光雷达精密光学传感器3D主体"),
    ("_b3/img_03.png", "cut_27_adas_highway.png", "07-brand-product-launch", "高阶智驾3D道路导航与新能源车主体"),
    ("_b3/img_04.png", "cut_28_e_motor.png", "02-tech-engineering", "拉丝铝电光蓝精密电驱总成3D主体"),
    ("_b3/img_05.png", "cut_29_offroad_suv.png", "07-brand-product-launch", "哑光银硬派新能源越野SUV 3D主体"),
    ("_b3_rem/img_01.png", "cut_30_showroom.png", "04-business-proposal", "极简玻璃汽车智慧展厅微缩3D主体"),
    ("_b3/img_07.png", "cut_31_ai_agent.png", "02-tech-engineering", "白蓝AI智能体小机器人助手3D主体"),
    ("_b3/img_08.png", "cut_32_neural_net.png", "02-tech-engineering", "磨砂玻璃3D神经网络发光节点球体"),
    ("_b3/img_09.png", "cut_33_dashboard.png", "05-analysis-decision", "悬浮磨砂玻璃数据看板大屏3D主体"),
    ("_b3/img_10.png", "cut_34_database.png", "02-tech-engineering", "电光蓝发光圆柱数据库集群3D主体"),
    ("_b3/img_11.png", "cut_35_multi_device.png", "06-education-training", "电脑平板手机多端协同生态3D主体"),
    ("_b3/img_12.png", "cut_36_workflow.png", "02-tech-engineering", "自动化工作流节点与精密齿轮3D主体"),
    ("_b4/img_01.png", "cut_37_cost_scale.png", "05-analysis-decision", "黄铜天平与降本增效金币决策3D主体"),
    ("_b4/img_02.png", "cut_38_handshake.png", "04-business-proposal", "白蓝生态合作握手徽章3D主体"),
    ("_b4/img_03.png", "cut_39_okr_calendar.png", "01-management-report", "OKR日历与绿色对勾待办清单3D主体"),
    ("_b4/img_04.png", "cut_40_milestone_steps.png", "01-management-report", "蓝白上升阶梯与珊瑚里程碑旗帜3D主体"),
    ("_b4/img_05.png", "cut_41_quality_beacon.png", "03-quality-8d-review", "工业琥珀品质预警信号灯3D主体"),
    ("_b4_rem1/img_01.png", "cut_42_logistics.png", "03-quality-8d-review", "智慧供应链仓储物流箱与集装箱3D主体"),
    ("_b4_rem1/img_02.png", "cut_43_microphone.png", "06-education-training", "哑光银发布会演讲麦克风3D主体"),
    ("_b4_rem1/img_03.png", "cut_44_medal.png", "06-education-training", "香槟金质量认证勋章与玻璃徽章3D主体"),
    ("_b4_rem1/img_04.png", "cut_45_esg_leaf.png", "04-business-proposal", "翡翠绿叶磨砂光环碳中和ESG 3D主体"),
    ("_b4_rem2/img_01.png", "cut_46_speech_bubbles.png", "06-education-training", "蓝橘团队协作对话气泡3D主体"),
    ("_b4_rem2/img_02.png", "cut_47_coffee_notes.png", "06-education-training", "暖白咖啡杯与创意手账铅笔3D主体"),
    ("_b4_rem2/img_03.png", "cut_48_smart_city.png", "04-business-proposal", "绿色光伏智慧城市街区微缩3D主体"),
]


def _trim_and_resize(src: Path, dst: Path, max_dim: int = 860) -> tuple[int, int]:
    with Image.open(src) as im:
        im = im.convert("RGBA")
        # Tight alpha crop with small 16px safety padding
        alpha = im.split()[3]
        bbox = alpha.getbbox()
        if bbox:
            pad = 16
            x0 = max(0, bbox[0] - pad)
            y0 = max(0, bbox[1] - pad)
            x1 = min(im.width, bbox[2] + pad)
            y1 = min(im.height, bbox[3] + pad)
            im = im.crop((x0, y0, x1, y1))
        im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        im.save(dst, format="PNG", optimize=True)
        return im.size


def main() -> None:
    media = ROOT / "assets" / "curated_media"
    cut_dir = media / "cutouts_png"
    manifest = json.loads((media / "manifest.json").read_text(encoding="utf-8"))
    cutouts_list: list[dict] = []

    for rel_src, dst_name, scen, tag in CUTOUT_META:
        sp = cut_dir / rel_src
        dp = cut_dir / dst_name
        if sp.exists():
            w, h = _trim_and_resize(sp, dp)
        elif dp.exists():
            with Image.open(dp) as im:
                w, h = im.size
        else:
            continue
        cutouts_list.append({
            "id": dst_name[:-4],
            "file": f"cutouts_png/{dst_name}",
            "scenario": scen,
            "tag": tag,
            "transparent": True,
            "width": w,
            "height": h,
        })

    for tmp in ("_b1", "_b2", "_b3", "_b3_rem", "_b4", "_b4_rem1", "_b4_rem2"):
        tp = cut_dir / tmp
        if tp.exists():
            shutil.rmtree(tp)

    manifest["cutouts_png"] = cutouts_list
    manifest["version"] = "1.4-cutouts-48-total-152"
    manifest["total"] = (
        len(manifest.get("covers_16x9", []))
        + len(manifest.get("chapters_16x9", []))
        + len(manifest.get("insets_4x3", []))
        + len(cutouts_list)
    )
    (media / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Build cutouts_sheet.jpg on soft pastel tile backgrounds to showcase transparent alpha edges
    cols, tw, th, pad = 6, 260, 220, 16
    rows = math.ceil(len(cutouts_list) / cols)
    im_all = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * (th + 26) + (rows + 1) * pad + 44), (245, 247, 251))
    dr = ImageDraw.Draw(im_all)
    try:
        f_hdr = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 20)
        f_lbl = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 12)
    except Exception:
        f_hdr = f_lbl = ImageFont.load_default()

    dr.text((pad, 14), f"BYD PPT Maker · {len(cutouts_list)} 款离线透明底 3D 悬浮主体库（cutouts_png）", fill=(15, 23, 42), font=f_hdr)
    tile_bgs = [(239, 246, 255), (236, 253, 245), (255, 243, 232), (241, 245, 249)]

    for i, it in enumerate(cutouts_list):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = 48 + pad + r * (th + 26 + pad)
        dr.text((x + 2, y), f"#{i+1:02d} {it['id']}", fill=(30, 41, 59), font=f_lbl)
        bg_c = tile_bgs[i % len(tile_bgs)]
        dr.rounded_rectangle([x, y + 20, x + tw, y + 20 + th], radius=12, fill=bg_c, outline=(219, 234, 254), width=1)
        with Image.open(media / it["file"]).convert("RGBA") as cim:
            cim.thumbnail((tw - 24, th - 24), Image.Resampling.LANCZOS)
            px = x + (tw - cim.width) // 2
            py = y + 20 + (th - cim.height) // 2
            im_all.paste(cim, (px, py), cim)

    out_sheet = media / "cutouts_sheet.jpg"
    im_all.save(out_sheet, quality=90)
    print(f"Cutouts catalog built: {len(cutouts_list)} transparent PNGs, total manifest={manifest['total']}, sheet={out_sheet}")


if __name__ == "__main__":
    main()
