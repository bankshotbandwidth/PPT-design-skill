#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit & Integration Tests for byd-ppt-maker Core CLI Pipeline:
1. Compile editorial blueprint YAML -> standard .pptd v2
2. Dual-layer check (static + headless Edge real-font DOM check + orphan wrap)
3. Screenshot rendering (@2x PNGs + contact_sheet.png)
4. 100% Native Editable OOXML .pptx export (verify shapes, text, tables, native charts!)
5. Reverse convert (.pptx -> .pptd v2 round-trip)
6. Surgical single-page patch, theme/brand VI switch, and rollback
"""
from __future__ import annotations

import json
import tempfile
import subprocess
import sys
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "byd_ppt.py"
WORK = ROOT / "workspace" / "_test_core_pipeline"


def run_cli(*args: str, expect_ok: bool = True) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(CLI), *args]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if expect_ok and res.returncode != 0:
        raise AssertionError(f"CLI failed ({res.returncode}): {' '.join(cmd)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        run_pipeline(Path(directory))


def run_pipeline(work: Path) -> None:
    bp_path = work / "sample_blueprint.yaml"
    bp_path.write_text("""
title: Q3 智驾研发平台经营与架构评审
theme_id: swiss_navy_copper
brand_id: byd
use_brand_logo: true
footer_text: 内部评审材料 · 严禁外传
slides:
  - macro: cover_editorial
    slug: cover
    kicker: Q3 ENGINEERING & ARCHITECTURE REVIEW
    title: 智驾数据闭环平台 Q3 架构升级评审
    subtitle: 从算力瓶颈突破到端到端训练效率倍增的工程实践
    status_line: 核心状态：算力利用率 78%（+16pp）｜ P99 吞吐达标 ｜ 2 项遗留风险待拍板
    org: 智能驾驶研发中心
    date: 2026年Q3
  - macro: toc_editorial
    slug: toc
    section: 00 // AGENDA
    title: 本次评审聚焦四大工程结论与两项资源决策
    toc_heading: CONTENTS
    toc_desc: 全文共 6 页核心实证，涵盖经营指标、架构演进、性能压测与下季度路线图。
    items:
      - {title: 经营与效率指标总览, desc: 算力利用率、单卡成本与数据回流延迟三项核心指标}
      - {title: 目标分层技术架构, desc: 统一特征湖、异构混部调度与多模态检索层}
      - {title: 吞吐量压测与对比, desc: 新旧架构 Q1-Q4 吞吐量演进及关键瓶颈拆解}
      - {title: 方案权衡与下季规划, desc: 存储冷热分层对比表与里程碑排期}
  - macro: kpi_editorial_row
    slug: kpi
    section: 01 // METRICS
    title: Q3 算力利用率突破 78%，单 TB 训练存储成本下降 31%
    subtitle: 数据口径：2026年7月-9月坪山与西安两地智算集群全量账单
    metrics:
      - {label: GPU 集群利用率, value: "78.4%", delta: "+16.2pp YoY", note: "异构弹性混部上线后，夜间空闲波谷全面填平"}
      - {label: 数据回流端到端延迟, value: "4.2h", delta: "-58% QoQ", note: "边端预筛选过滤无效帧，上云带宽节省 42%"}
      - {label: 单 TB 存储综合成本, value: "¥412", delta: "-31% QoQ", note: "热温冷三级自动沉降策略覆盖 85% 历史切片"}
    takeaway: 弹性混部调度与冷热分层存储贡献了 84% 的降本增效成果，建议 Q4 推广至座舱大模型训练集群。
    source: 数据来源：智算平台监控看板 (2026-09-30)
  - macro: architecture_layers
    slug: arch
    section: 02 // ARCHITECTURE
    title: 四层解耦架构打通采集、标注、训练与仿真闭环
    layers:
      - name: 业务应用层
        modules:
          - {name: 端到端智驾训练, detail: "千卡分布式训练任务"}
          - {name: 闭环仿真评测, detail: "每日 50 万公里回归"}
          - {name: 难例挖掘看板, detail: "语义检索秒级响应"}
      - name: 智算调度中枢
        highlight: true
        modules:
          - {name: 异构混部调度器, detail: "训练/推理潮汐弹性"}
          - {name: 分布式缓存加速, detail: "Alluxio 热点预取"}
      - name: 统一多模态数据湖
        modules:
          - {name: 矢量切片仓, detail: "Parquet + Lance 列存"}
          - {name: 自动化标注流水线, detail: "大模型预标准确率 94%"}
          - {name: 血缘与合规审计, detail: "全链路脱敏水印"}
      - name: 基础设施底座
        modules:
          - {name: 坪山智算中心, detail: "国产算力混池"}
          - {name: 对象存储冷热池, detail: "EC 纠删码降本"}
  - macro: chart_left_insights
    slug: chart
    section: 03 // BENCHMARK
    title: 吞吐量连续四个季度阶梯跃升，Q3 达到 168 TB/日
    callout_number: "2.4x"
    callout_label: 相比 Q1 单日有效吞吐提升倍数
    chart:
      title: 智驾数据管道日均有效吞吐量 (TB/日)
      data:
        cols: [季度, 旧架构, 新架构]
        rows:
          - [Q1, 68, 70]
          - [Q2, 72, 118]
          - [Q3, 74, 168]
          - [Q4目标, 75, 210]
      series:
        - {type: bar, name: 旧架构基线, encode: {x: 季度, y: 旧架构}, fill: "$line"}
        - {type: bar, name: 新架构实测, encode: {x: 季度, y: 新架构}, fill: "$primary"}
    insights:
      - {heading: 热点预取消除 IO 等待, body: "GPU 数据加载等待占比由 27% 降至 6%，单 Epoch 耗时缩短 38%。"}
      - {heading: Q4 瓶颈在跨机房同步, body: "需在 11 月前完成专线 QoS 改造，支撑 210 TB/日目标。"}
      - {heading: 零故障平稳切换, body: "双写灰度 14 天验证数据一致性 100%，旧链路已下线。"}
  - macro: table_three_line
    slug: table
    section: 04 // DECISION
    title: 推荐采用自研冷热分层方案，2 年 TCO 较纯云方案低 46%
    headers: [评估维度, 方案A：纯公有云对象存储, 方案B：自建混合冷热分层（推荐）, 关键权衡说明]
    columnWidths: [0.18, 0.27, 0.28, 0.27]
    rows:
      - [2年总成本 TCO, "¥2,840 万", "¥1,530 万（-46%）", "自建前期 CapEx 较高，10个月回本"]
      - [训练读取带宽, "受限于专线出口", "内网万兆无阻塞直连", "千卡并行读取延迟降低 62%"]
      - [数据合规安全, "需额外加密网关", "100% 内网物理隔离", "完全满足车企测绘数据合规红线"]
      - [运维复杂度, "低（托管免维）", "中（需 2 名 SRE）", "已具备成熟监控与自动化巡检工具"]
    note: 决策建议：请评审委员会批准方案 B 首期硬件采购预算（¥680 万），预计 12 月底完成首期机柜上架。
  - macro: closing_loop
    slug: closing
    title: 下一步行动与评审拍板清单
    subtitle: 预计两周内启动采购与跨机房专线扩容，确保 Q4 吞吐目标按期落地
    next_steps:
      - "10月15日前完成方案 B 预算签批与供应商比价定标"
      - "10月25日前完成座舱大模型团队异构混部首批试点接入"
      - "11月10日前完成跨机房 QoS 专线压测并输出 P99 验收报告"
    org: 智能驾驶研发中心 · 平台架构组
    date: 2026-10
""", encoding="utf-8")

    deck_dir = work / "deck_v1"
    print("[1/6] Compiling blueprint -> .pptd v2...")
    run_cli("compile", str(bp_path), "-o", str(deck_dir))
    assert (deck_dir / "deck.pptd").exists()
    assert len(list((deck_dir / "pages").glob("*.page"))) == 7

    print("[2/6] Running dual-layer check (static + headless Edge real-font DOM)...")
    chk = run_cli("check", str(deck_dir), "--json")
    chk_data = json.loads(chk.stdout)
    print(f"      Check result: errors={chk_data['error_count']}, warnings={chk_data['warning_count']}")
    assert chk_data["ok"], f"Unexpected check errors: {chk_data['lines']}"

    print("[3/6] Rendering @2x PNG screenshots + contact_sheet.png...")
    shot = run_cli("screenshot", str(deck_dir), "-o", str(work / "shots"))
    shot_data = json.loads(shot.stdout)
    assert len(shot_data["pages"]) == 7
    assert Path(shot_data["contact_sheet"]).exists()
    assert not shot_data["external_urls_blocked"], "External URL leaked!"

    print("[4/6] Exporting 100% native editable .pptx...")
    out_pptx = work / "output_v1.pptx"
    run_cli("export", str(deck_dir), "-o", str(out_pptx))
    assert out_pptx.exists() and out_pptx.stat().st_size > 20_000

    # Verify native PPTX internals via python-pptx!
    prs = Presentation(str(out_pptx))
    assert len(prs.slides) == 7
    chart_slides = [i + 1 for i, s in enumerate(prs.slides) if any(sh.has_chart for sh in s.shapes)]
    table_slides = [i + 1 for i, s in enumerate(prs.slides) if any(sh.has_table for sh in s.shapes)]
    assert 5 in chart_slides, f"Slide 5 should have native editable chart! Got {chart_slides}"
    assert 6 in table_slides, f"Slide 6 should have native editable table! Got {table_slides}"
    print(f"      Native PPTX verified: 7 slides, native chart on slide {chart_slides}, native table on slide {table_slides}")

    print("[5/6] Testing reverse convert (.pptx -> .pptd v2 round-trip)...")
    conv_dir = work / "converted_pptd"
    run_cli("convert", str(out_pptx), "-o", str(conv_dir))
    assert (conv_dir / "output_v1.pptd").exists()
    assert len(list((conv_dir / "pages").glob("*.page"))) == 7
    chk_conv = run_cli("check", str(conv_dir), "--no-dom", "--json")
    assert json.loads(chk_conv.stdout)["ok"], "Converted .pptd failed validation!"

    print("[6/6] Testing surgical single-page patch, theme switch, and rollback...")
    run_cli("patch", "text", str(deck_dir), "-p", "3", "--id", "action_title", "--text", "Q3 算力利用率突破 82%（修订版），存储降本超预期")
    run_cli("patch", "theme", str(deck_dir), "--theme", "editorial_ink_green", "--brand", "denza", "--brand-logo")
    out_pptx_v2 = work / "output_v2_patched.pptx"
    run_cli("export", str(deck_dir), "-o", str(out_pptx_v2))
    prs2 = Presentation(str(out_pptx_v2))
    s3_texts = " ".join(sh.text_frame.text for sh in prs2.slides[2].shapes if sh.has_text_frame)
    assert "82%（修订版）" in s3_texts, f"Patched text missing on slide 3: {s3_texts}"
    run_cli("patch", "rollback", str(deck_dir), "--rev", "1")

    print("\nALL 6 CORE PIPELINE TESTS PASSED 100%!")


if __name__ == "__main__":
    main()
