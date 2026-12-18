#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
7-Scenario Enterprise Golden Benchmark & Showcase Generator for byd-ppt-maker.
Builds 7 complete executive-grade PPT decks covering all 7 BYD scenarios with:
- Real curated seedream-5-5 16:9 covers, chapter dividers & 4:3 editorial insets
- Diverse editorial layouts (zero rounded-card slop, asymmetric Swiss grids)
- Dual-layer check (Layer 1 static + Layer 2 local Edge real-font DOM)
- High-res @2x screenshots + numbered contact sheets
- 100% Native Editable .pptx deliverables archived in examples/
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "byd_ppt.py"
WORK = ROOT / "workspace" / "_benchmark_7scenarios"
EXAMPLES = ROOT / "examples"


SCENARIO_BLUEPRINTS: dict[str, str] = {
    "01_management_report": """
title: 2026年Q3 事业部经营管理汇报
theme_id: editorial_ink_green
brand_id: byd
use_brand_logo: true
footer_text: 经营管理月度例会 · 内部资料
slides:
  - macro: cover_split_image
    slug: cover
    image: covers_16x9/cov_01_mgmt_01.jpg
    kicker: Q3 EXECUTIVE BUSINESS REVIEW
    title: 2026年 Q3 经营复盘与 Q4 冲刺计划
    subtitle: 聚焦交付爬坡、毛利改善与海外渠道提速三大核心战役
    org: 经营管理部
    date: 2026年10月
  - macro: kpi_editorial_row
    slug: kpi
    section: 01 // EXECUTIVE SUMMARY
    title: Q3 营收达成预算 104.2%，单车制造费用连续三季下降
    subtitle: 统计口径：2026年7月1日-9月30日合并财务快报
    metrics:
      - {label: 季度交付总量, value: "42.8万", delta: "+24.6% YoY", note: "主力混动车型产能爬坡超计划 1.8 万台"}
      - {label: 综合毛利率, value: "22.6%", delta: "+1.4pp QoQ", note: "电芯自供率提升与大宗锁价贡献 1.1pp"}
      - {label: 海外出口占比, value: "18.5%", delta: "+5.2pp YoY", note: "东南亚与拉美三大枢纽实现月销破万"}
      - {label: 产线直通率 FPY, value: "98.9%", delta: "+0.6pp QoQ", note: "涂装与总装 AI 视觉质检全面投产"}
    takeaway: Q3 整体经营超预期收官，但华北区域冬季交付物流运力存在 12% 缺口，建议 10 月中旬提前锁定滚装船与铁路专列配额。
    source: 数据来源：集团经营驾驶舱 Q3 快报
  - macro: chart_left_insights
    slug: trend
    section: 02 // REVENUE & MARGIN
    title: 交付量与毛利率同步走高，规模效应进入正向飞轮
    callout_number: "+1.4pp"
    callout_label: Q3 环比毛利率净提升幅度
    chart:
      title: 2026年 Q1-Q4 交付量趋势 (万台)
      data:
        cols: [季度, 计划目标, 实际达成]
        rows:
          - [Q1, 31.0, 32.4]
          - [Q2, 36.5, 38.1]
          - [Q3, 41.0, 42.8]
          - [Q4预测, 48.0, 49.5]
      series:
        - {type: bar, name: 计划目标, encode: {x: 季度, y: 计划目标}, fill: "$line"}
        - {type: bar, name: 实际达成, encode: {x: 季度, y: 实际达成}, fill: "$primary"}
    insights:
      - {heading: 高阶智驾版占比升至 38%, body: "高配车型选装率超预期，直接拉动单车均价提升 ¥4,200。"}
      - {heading: 供应链垂直整合降本, body: "碳化硅模块自研导入量产，单车电控 BOM 成本降低 14%。"}
      - {heading: Q4 旺季产能准备就绪, body: "两大基地双班倒排产已锁定 50 万台峰值保障能力。"}
  - macro: asymmetric_3_7
    slug: risks
    section: 03 // KEY RISKS & ACTIONS
    title: 聚焦三项跨部门堵点，建立周度红黄灯销项机制
    left_metric: "03项"
    left_heading: 需管理委员会拍板的关键堵点
    left_body: 均已明确牵头部门与备选预案，若本周完成资源签批，预计可在 11 月前全面清零。
    points:
      - {tag: "01", heading: "华北冬季物流运力缺口 12%", body: "对策：提前签署两家铁路干线长协并启用前置中转仓，需物流部 10/18 前审批预算。"}
      - {tag: "02", heading: "海外右舵版车机本地化适配延期 2 周", body: "对策：抽调 15 名座舱研发骨干驻场联调，确保 11 月底通过欧盟准入测试。"}
      - {tag: "03", heading: "新车型压铸模具良率待爬坡", body: "对策：工艺部联合模具厂优化温控曲线，目标两周内将一次成型良率提至 97.5%。"}
  - macro: timeline_horizontal
    slug: roadmap
    section: 04 // Q4 ROADMAP
    title: Q4 四大关键经营节点与冲刺里程碑
    stages:
      - {time: "10月", title: "产能与运力锁定", desc: "完成双班排产爬坡与冬季铁路运力长协签署"}
      - {time: "11月", title: "海外新版上市", desc: "完成右舵版准入认证并启动东南亚三城同步交付", highlight: true}
      - {time: "12月中", title: "年度销量冲刺", desc: "冲刺 Q4 单季 49.5 万台目标，应收账款周转天数压至 28 天"}
      - {time: "12月底", title: "2027 预算定稿", desc: "完成各产线明年度降本指标分解与 CAPEX 终审"}
  - macro: closing_loop
    slug: closing
    title: 请审阅拍板与下一步协同事项
    subtitle: 围绕冬季运力锁价与海外研发增援两项资源申请，会后 48 小时内启动执行
    next_steps:
      - "批准华北铁路前置中转仓临时预算 ¥320 万（牵头：物流部）"
      - "确认座舱研发 15 人专项突击队抽调名单（牵头：研发中心）"
      - "10月24日召开 Q4 首月交付达成率专项复盘会"
    org: 经营管理部
    date: 2026-10
""",
    "02_tech_engineering": """
title: 智驾多模态数据平台 V3.0 架构评审
theme_id: swiss_navy_copper
footer_text: 研发架构评审委员会 · 内部技术文档
slides:
  - macro: cover_split_image
    slug: cover
    image: covers_16x9/cov_02_tech_01.jpg
    kicker: TECHNICAL ARCHITECTURE REVIEW
    title: 智驾多模态数据闭环平台 V3.0 架构评审
    subtitle: 统一列存湖仓、潮汐异构混部与端到端训练加速工程方案
    org: 基础平台架构组
    date: 2026年Q4
  - macro: architecture_layers
    slug: arch
    section: 01 // SYSTEM ARCHITECTURE
    title: 四层解耦架构打通采集、预标、分布式训练与仿真回归
    layers:
      - name: 智驾业务层
        modules:
          - {name: 端到端模型训练, detail: "4096 卡跨机房任务"}
          - {name: 世界模型仿真, detail: "日均 60 万公里"}
          - {name: 语义难例检索, detail: "亿级帧秒级召回"}
      - name: 算力调度中枢
        highlight: true
        modules:
          - {name: 潮汐异构调度器, detail: "训推混部利用率 78%"}
          - {name: 分布式缓存层, detail: "热点切片内存预取"}
      - name: 统一多模态数据湖
        modules:
          - {name: 列式特征仓, detail: "Lance/Parquet 零拷贝"}
          - {name: 自动化预标引擎, detail: "4D 标注准确率 94.5%"}
          - {name: 合规脱敏网关, detail: "车牌人脸毫秒擦除"}
      - name: 基础设施底座
        modules:
          - {name: 液冷智算集群, detail: "RoCEv2 无损网络"}
          - {name: 冷热分层对象池, detail: "EC 纠删码降本 35%"}
  - macro: image_left_points
    slug: infra
    section: 02 // INFRASTRUCTURE EVIDENCE
    title: 液冷智算底座与无损网络将千卡通信开销压降至 8.4%
    image: insets_4x3/ins_10.jpg
    image_caption: 实景参考：高密度液冷智算服务器集群与无损网络机柜部署
    points:
      - {heading: 通信与计算重叠优化, body: "重构 AllReduce 通信调度，梯度同步隐藏率提升至 91%，千卡线性扩展效率达 0.93。"}
      - {heading: 断点自动续训机制, body: "异步 Checkpoint 落盘耗时由 4 分钟缩短至 18 秒，单节点故障 90 秒自动无感拉起。"}
      - {heading: 存储带宽零瓶颈, body: "本地 NVMe 预取池命中率 89%，彻底消除数据加载造成的 GPU 空转等待。"}
  - macro: table_three_line
    slug: compare
    section: 03 // TRADE-OFF ANALYSIS
    title: 选型结论：自研 Lance 列存格式综合吞吐与成本最优
    headers: [对比维度, 方案A：传统小文件对象存储, 方案B：WebDataset 归档, 方案C：Lance 列存湖仓（推荐）]
    columnWidths: [0.18, 0.27, 0.27, 0.28]
    rows:
      - [随机帧检索延迟, "P99 = 420 ms（高）", "不支持随机检索", "P99 = 14 ms（提升 30x）"]
      - [顺序训练吞吐, "4.2 GB/s", "11.8 GB/s", "13.5 GB/s（零拷贝）"]
      - [存储空间占用, "基线 1.0x", "0.88x", "0.72x（列式压缩）"]
      - [迁移改造成本, "低", "中（需重写打包管道）", "中（已提供标准 SDK 适配）"]
    note: 风险与退出条件：若 11 月千卡压测中 Lance 并发写入锁竞争超过 5%，自动回退至 WebDataset 混合索引预案。
  - macro: closing_loop
    slug: closing
    title: 灰度上线门禁与下阶段验证计划
    subtitle: 采用双写灰度 14 天验证策略，全量指标达标后下线旧存储集群
    next_steps:
      - "11月05日：完成 1024 卡 72 小时稳定性与故障注入压测"
      - "11月18日：接入首批 3 个智驾算法团队双写灰度验证"
      - "12月01日：评审委员会终审通过后切换生产流量"
    org: 基础平台架构组
    date: 2026-Q4
""",
    "03_quality_8d_review": """
title: 电驱控制器焊点虚焊异常 8D 质量复盘报告
theme_id: steel_signal_8d
footer_text: 品质管理与制造工程部 · 8D 闭环报告
slides:
  - macro: cover_split_image
    slug: cover
    image: covers_16x9/cov_03_qual_01.jpg
    kicker: QUALITY 8D ROOT CAUSE REVIEW
    title: 电驱控制器功率端子虚焊异常 8D 复盘报告
    subtitle: 从产线流出拦截、5-Why 根因锁定到全基地防错横展闭环
    org: 品质管理与工艺工程联合专项组
    date: 2026年10月
  - macro: kpi_editorial_row
    slug: d2_scope
    section: 01 // D1-D2 PROBLEM DEFINITION
    title: 异常锁定单批 1,240 件可疑品，100% 厂内拦截零市场流出
    metrics:
      - {label: 产线检出不良数, value: "14件", delta: "DPPM 1,129", note: "集中发生在 B 线 2 号激光焊接工位夜班时段"}
      - {label: 围堵排查总量, value: "1,240件", delta: "100% 闭环", note: "覆盖线边仓、成品库及在途批次，零流向客户端"}
      - {label: 停线响应耗时, value: "28min", delta: "-45% 较标准", note: "MES 异常波动预警触发自动锁机拦截"}
    takeaway: 本次异常未造成客户端质量事故，但暴露了激光焊保护气流量漂移缺乏实时闭环联锁的系统性盲区。
    source: 数据来源：MES 品质追溯系统批次 #20260928-B2
  - macro: timeline_horizontal
    slug: d3_timeline
    section: 02 // INCIDENT TIMELINE
    title: 48 小时内完成异常拦截、根因复现与防错方案验证
    stages:
      - {time: "T+0h", title: "EOL 测试报警", desc: "B 线终检连续检出 3 件导通阻抗偏高，系统自动停线"}
      - {time: "T+2h", title: "全批次围堵", desc: "锁定 9/26-9/28 产出 1,240 件并启动 X-Ray 全检"}
      - {time: "T+16h", title: "金相与 5-Why", desc: "切片确认气孔率超标，锁定保护气比例阀微漏", highlight: true}
      - {time: "T+36h", title: "防错联锁改造", desc: "加装数字流量计与 PLC 阈值停机联锁"}
      - {time: "T+48h", title: "复产验证放行", desc: "连续 500 件 Cpk 达 1.82，恢复正常排产"}
  - macro: image_left_points
    slug: d4_rootcause
    section: 03 // D4 ROOT CAUSE (5-WHY)
    title: 根因锁定：比例阀密封圈老化叠加防错检测盲区
    image: insets_4x3/ins_09.jpg
    image_caption: 精密计量与金相切片验证：保护气流量低于 12 L/min 时焊缝气孔率骤升
    points:
      - {heading: 直接物理原因, body: "2 号焊机氩气比例阀密封圈超期服役出现微漏，夜班气压波动导致流量跌至 10.5 L/min。"}
      - {heading: 流出检测盲区, body: "原工位仅配备机械浮子流量计靠人工每 4 小时点检，无法捕捉瞬态流量跌落。"}
      - {heading: 系统管理漏洞, body: "易损密封件未纳入 TPM 预防性强制更换周期清单，导致超寿命运行 4 个月。"}
  - macro: table_three_line
    slug: d7_horizontal
    section: 04 // D5-D8 CORRECTIVE & HORIZONTAL DEPLOYMENT
    title: 永久措施已同步横展至全国 4 大电驱基地 18 条产线
    headers: [措施类别, 具体永久防错与改善动作, 责任部门, 验证指标与闭环状态]
    columnWidths: [0.16, 0.42, 0.16, 0.26]
    rows:
      - [设备防错 D5, "全线加装数字质量流量计并与 PLC 联锁，低于 13 L/min 自动停机", "设备工程部", "18 条产线 100% 改造完成"]
      - [预防维护 D6, "将电磁阀密封圈纳入 TPM 强制 6 个月更换周期并绑定工单", "生产制造部", "TPM 系统策略已生效"]
      - [视觉复检 D6, "焊后 AOI 增加熔池表面形态异常算法模型", "品质工程部", "漏检率 0%，误报率 < 0.2%"]
      - [标准固化 D8, "更新 PFMEA 与控制计划，纳入新产线导入必检红线", "质量体系部", "文件 V4.2 已受控发布"]
    note: 效果验证：改善后连续 30 天监控 4.8 万件产品，焊点虚焊 DPPM 降至 0，Cpk 稳定维持在 1.78 以上。
  - macro: closing_loop
    slug: closing
    title: 8D 正式结案与长效稽核计划
    subtitle: 纳入下季度集团制造质量飞行检查必查项，确保防错机制零退化
    next_steps:
      - "10月30日前完成供应商同工艺工位防错对标排查"
      - "11月15日由品质体系部开展 30 天长效有效性复核"
    org: 品质管理与工艺工程联合专项组
    date: 2026-10
""",
    "04_business_proposal": """
title: 零碳园区光储充一体化合作提案
theme_id: klein_swiss_editorial
footer_text: 商业合作方案 · 机密
slides:
  - macro: cover_split_image
    slug: cover
    image: covers_16x9/cov_04_biz_01.jpg
    kicker: STRATEGIC COMMERCIAL PROPOSAL
    title: 零碳制造园区光储充一体化合作提案
    subtitle: 以高安全储能与智能微网调度重塑工业园区绿电经济性
    org: 储能与新能源解决方案事业部
    date: 2026年10月
  - macro: quote_manifesto
    slug: thesis
    dark: true
    quote: "工业园区降碳不是成本负担，而是通过峰谷套利与需量管理创造 26% 年化回报的新能源资产。"
    attribution: 核心价值主张 · 3.8 年静态投资回收期
  - macro: image_left_points
    slug: solution
    section: 01 // INTEGRATED SOLUTION
    title: 屋顶光伏 + 刀片储能 + 兆瓦超充构建园区能源自循环
    image: insets_4x3/ins_07.jpg
    image_caption: 方案实景意象：分布式绿电发电与工业园区微网协同调度
    points:
      - {heading: 极简高安全储能柜, body: "采用车规级磷酸铁锂电芯与 Pack 级精准消防，占地面积较传统方案缩减 32%。"}
      - {heading: AI 负荷预测与削峰填谷, body: "结合电价曲线与产线排班动态充放电，日均两充两放最大化峰谷价差收益。"}
      - {heading: 绿证溯源与碳足迹直连, body: "自动生成符合欧盟 CBAM 标准的绿电消纳台账，助力出口型企业合规降税。"}
  - macro: two_col_compare
    slug: compare
    section: 02 // VALUE COMPARISON
    title: 相比传统电网直购电，一体化方案年均节省电费 ¥680 万
    left:
      title: 传统工业园区用电模式
      items:
        - {heading: 尖峰电价刚性承压, body: "夏季生产高峰时段综合电度电价高达 ¥1.28/kWh，成本不可控。"}
        - {heading: 变压器扩容周期长, body: "新增产线或重卡充电桩需高额增容费与 6 个月报装审批。"}
        - {heading: 碳关税合规风险高, body: "缺乏可核验绿电比例，出口欧洲面临高额碳边境调节成本。"}
    right:
      title: 光储充一体化微网方案（推荐）
      items:
        - {heading: 综合用能成本直降 24%, body: "绿电自发自用叠加每日两充两放，峰谷套利年收益 ¥680 万。"}
        - {heading: 动态增容零等待, body: "储能毫秒级响应平抑冲击负荷，无需改造现有配电变压器。"}
        - {heading: 100% 绿电溯源认证, body: "绿电占比提升至 45%，每年减少碳排放 8,400 吨。"}
  - macro: chart_left_insights
    slug: roi
    section: 03 // FINANCIAL ROI
    title: 10 年全生命周期累计净收益达 ¥4,920 万，IRR 达 26.4%
    callout_number: "3.8年"
    callout_label: 静态投资回收周期（含政府绿电补贴）
    chart:
      title: 10 年累计现金流测算 (百万元)
      data:
        cols: [年份, 累计净现金流]
        rows:
          - [Y1, -18.5]
          - [Y2, -11.2]
          - [Y3, -3.6]
          - [Y4, 4.1]
          - [Y6, 19.8]
          - [Y8, 34.5]
          - [Y10, 49.2]
      series:
        - {type: bar, name: 累计净现金流, encode: {x: 年份, y: 累计净现金流}, fill: "$primary"}
    insights:
      - {heading: 零首付 EMC 合同能源管理可选, body: "支持业主 0 资本金投入，前 8 年按节能收益 8:2 分成，资产期满无偿移交。"}
      - {heading: 10 年质保与全托管运维, body: "云端 7×24h 电池健康预警，保障系统可用率 ≥ 99.5%。"}
  - macro: closing_loop
    slug: closing
    title: 下一步合作推进与现场踏勘安排
    subtitle: 14 天内完成免费屋顶承重评估与定制化精确收益仿真报告
    next_steps:
      - "确认贵司园区近 12 个月分时电费账单与配电室一次接线图"
      - "安排工程师团队下周二进场完成屋顶与储能站址勘测"
      - "出具正式 EMC / EPC 双模式商务报价与签约文本"
    org: 储能与新能源解决方案事业部
    date: 2026-10
""",
    "05_analysis_decision": """
title: 东南亚新能源乘用车市场格局与建厂选址决策分析
theme_id: stone_burgundy_exec
footer_text: 战略研究与经营决策参考 · 内部机密
slides:
  - macro: cover_split_image
    slug: cover
    image: covers_16x9/cov_05_ana_01.jpg
    kicker: MARKET INSIGHT & DECISION ANALYSIS
    title: 东南亚新能源乘用车格局与本土建厂决策分析
    subtitle: 政策关税窗口、竞品份额拆解与三国选址财务敏感性测算
    org: 战略规划与市场研究部
    date: 2026年10月
  - macro: chart_left_insights
    slug: share
    section: 01 // MARKET STRUCTURE
    title: 东盟纯电渗透率突破 16%，泰印两国贡献 74% 增量市场
    callout_number: "74%"
    callout_label: 泰国与印尼合计占东盟纯电销量份额
    chart:
      title: 2026H1 东盟主要国家纯电销量结构占比
      data:
        cols: [国家, 销量占比]
        rows:
          - [泰国, 46]
          - [印尼, 28]
          - [马来西亚, 14]
          - [新加坡及其他, 12]
      series:
        - {type: pie, innerRadius: 0.52, encode: {category: 国家, value: 销量占比}}
    insights:
      - {heading: 泰国政策红利进入本土化兑现期, body: "EV 3.5 政策要求 2026 年起按 1:2 比例执行本土化生产补偿，倒逼 KD 建厂。"}
      - {heading: 印尼镍资源与人口红利双驱动, body: "2.8 亿人口基数叠加电池本土化豁免奢侈税，中长期潜力最大。"}
      - {heading: 日系燃油份额加速松动, body: "过去 18 个月日系在泰份额下滑 11pp，中国品牌承接 80% 替代需求。"}
  - macro: table_three_line
    slug: site_eval
    section: 02 // LOCATION SCORING MATRIX
    title: 选址评估：印尼具备长期规模与成本优势，建议作为二期枢纽
    headers: [核心决策维度, 泰国（已投产一期）, 印尼（推荐二期选址）, 马来西亚（CKD 合作）]
    columnWidths: [0.20, 0.26, 0.28, 0.26]
    rows:
      - [关税与本土补贴, "本土化率 ≥40% 免关税", "免 15% 奢侈税 + 增值税减免至 1%", "2026年后整车免税期结束"]
      - [单车综合制造成本, "基线 1.00x", "0.91x（人力与电价低 18%）", "1.06x（规模效应偏弱）"]
      - [供应链配套成熟度, "高（东盟底特律集群）", "中（正极与电池包配套完善）", "中（本土零件保护壁垒高）"]
      - [区域出口辐射能力, "覆盖右舵澳洲与东盟", "覆盖东盟核心 + 澳新市场", "仅限本国为主"]
    note: 决策建议：维持泰国工厂辐射高端右舵车型，批准印尼二期 10 万台产能立项，锁定 2027-2030 税收窗口。
  - macro: asymmetric_3_7
    slug: risks
    section: 03 // SENSITIVITY & GUARDRAILS
    title: 汇率波动与本地化率达标节奏为两大核心敏感因子
    left_metric: "±3.2pp"
    left_heading: 印尼盾汇率波动 10% 对项目 IRR 的影响区间
    left_body: 需通过本土化采购比例提升与美元/本币自然对冲锁定财务安全边际。
    points:
      - {tag: "01", heading: "本地化率爬坡护栏", body: "首年锁定电池包组装与内外饰件本土采购，确保 12 个月内跨过 40% TKDN 门槛。"}
      - {tag: "02", heading: "分阶段轻资产扩产", body: "首期先投 5 万台柔性焊装线，销量达成 80% 利用率后再触发二期涂装扩建。"}
      - {tag: "03", heading: "渠道金融同步配套", body: "联合本地头部商业银行推出低息零售金融，降低首付门槛至 15%。"}
  - macro: closing_loop
    slug: closing
    title: 投决会审议事项与时间节点
    subtitle: 建议批准印尼二期土地锁定意向书及前期可研预算
    next_steps:
      - "11月05日前完成印尼工业园税收优惠条款法律终审"
      - "11月20日前输出详细土建与设备 CAPEX 现金流敏感性模型"
    org: 战略规划与市场研究部
    date: 2026-10
""",
    "06_education_training": """
title: 企业级 AI 智能体办公实战赋能课程
theme_id: warm_paper_pine
footer_text: 集团数字化赋能学院 · 内部培训课件
slides:
  - macro: cover_split_image
    slug: cover
    image: covers_16x9/cov_06_edu_01.jpg
    kicker: INTERNAL TRAINING COURSEWARE
    title: 企业级 AI 智能体办公提效实战课程
    subtitle: 从提示词工程到部门专属 Skill 构建的四步实操指南
    org: 数字化赋能学院
    date: 2026年秋季班
  - macro: toc_editorial
    slug: toc
    section: 00 // COURSE MAP
    title: 90 分钟掌握一套可复用、零幻觉的办公智能体工作流
    toc_heading: SYLLABUS
    toc_desc: 本课程面向非技术背景业务同事，全程基于企业内网安全环境实操演练。
    items:
      - {title: 模块一：走出常见提问误区, desc: 对比“随口一问”与“结构化上下文”的输出质量差距}
      - {title: 模块二：四步构建高稳定任务流, desc: 目标定义 → 知识喂养 → 校验门禁 → 增量迭代}
      - {title: 模块三：信息安全与合规红线, desc: 敏感数据分级脱敏与严禁外网传文件的操作铁律}
      - {title: 模块四：随堂演练与课后速查, desc: 现场用 10 分钟生成一份部门周报与宣发物料}
  - macro: two_col_compare
    slug: pitfalls
    section: 01 // PROMPT DISCIPLINE
    title: 告别“一句话甩锅”，用四要素框架让输出质量立升 3 倍
    left:
      title: 常见低效提问（易产空话与幻觉）
      items:
        - {heading: 缺少角色与受众, body: "“帮我写一份季度总结”——模型只能套用泛泛的互联网腔。"}
        - {heading: 不给原始事实材料, body: "不贴数据和纪要，模型被迫编造不存在的指标和案例。"}
        - {heading: 推倒重来式修改, body: "不满意就重发全篇要求，把原本改好的部分又改乱了。"}
    right:
      title: 高效结构化提问（直接可用）
      items:
        - {heading: 明确汇报对象与目标, body: "“面向研发总监，5 分钟内拍板方案 B 预算，共 8 页”。"}
        - {heading: 附带真实数据口径, body: "直接上传原始 Excel / 会议纪要，明令缺失项标[待补充]。"}
        - {heading: 精准单点增量微调, body: "“锁死其余页，仅把第 3 页图表 Q4 目标值改为 210”。"}
  - macro: image_left_points
    slug: method
    section: 02 // WORKSPACE PRACTICE
    title: 业务专家 + 确定性工具链，才是企业级 AI 落地的最优解
    image: insets_4x3/ins_13.jpg
    image_caption: 课堂演练：将部门 SOP、模板规范与校验规则沉淀为团队共享 Skill
    points:
      - {heading: 沉淀部门隐性经验, body: "把老员工的排版规范、8D 模板与审核红线写成 Markdown 规范文档。"}
      - {heading: 让代码管“对不对”, body: "数据核对、格式校验、文字防溢出交给确定性脚本自动拦截。"}
      - {heading: 让人和模型管“好不好”, body: "业务同事专注核心结论与决策判断，告别熬夜调格式。"}
  - macro: closing_loop
    slug: closing
    dark: false
    title: 课后 10 分钟上手行动清单
    subtitle: 所有课件与内网 Skill 安装包已同步至集团学习平台
    next_steps:
      - "今天下班前，用真实周报草稿演练一次“四要素提问法”"
      - "整理本岗位最常重复的 1 类文档，申报部门专属 Skill 孵化营"
    org: 数字化赋能学院
    date: 2026-10
""",
    "07_brand_product_launch": """
title: 仰望新世代超跑平台核心技术发布
theme_id: obsidian_pioneer_red
brand_id: yangwang
use_brand_logo: true
footer_text: 核心技术前瞻沟通会 · 内部保密
slides:
  - macro: cover_split_image
    slug: cover
    dark: true
    image: covers_16x9/cov_07_brand_01.jpg
    kicker: NEXT-GEN ARCHITECTURE KEYNOTE
    title: 重塑物理边界：新世代四电机电驱平台发布
    subtitle: 以毫秒级扭矩矢量控制与主动悬架协同定义极致安全与驾控
    org: 旗舰技术规划中心
    date: 2026年11月
  - macro: chapter_divider
    slug: ch1
    image: chapters_16x9/ch_dark_01.jpg
    number: "01"
    title: 打破百年机械差速极限
    subtitle: 从被动响应到全轮独立毫秒级矢量控制
  - macro: kpi_editorial_row
    slug: specs
    section: 01 // BREAKTHROUGH SPECS
    title: 峰值功率突破 1,300 匹，四轮扭矩响应快至 10 毫秒
    metrics:
      - {label: 综合峰值马力, value: "1,306PS", delta: "全球量产领先", note: "四台独立高转速扁线电机协同输出"}
      - {label: 扭矩矢量响应, value: "10ms", delta: "较机械快 20x", note: "单轮爆胎 140km/h 仍保持车身稳定直线"}
      - {label: 兆瓦闪充补能, value: "5min", delta: "+400km 续航", note: "全域 1000V 碳化硅高压平台加持"}
    takeaway: 极致性能的底层本质是极致安全——四轮独立驱动让冰雪路面失控与高速爆胎成为历史。
  - macro: image_left_points
    slug: craft
    section: 02 // AERODYNAMICS & CRAFT
    title: 空气动力学与光刃美学共生，风阻系数低至 0.195 Cd
    image: insets_4x3/ins_15.jpg
    image_caption: 旗舰光刃大灯与主动气动导流槽精密一体化成型工艺
    points:
      - {heading: 主动式可调尾翼, body: "极速工况下提供 280kg 峰值下压力，弯道抓地力提升 22%。"}
      - {heading: 一体化碳陶制动, body: "百公里制动距离缩短至 31.8 米，连续 10 次全力制动零热衰减。"}
      - {heading: 声学静谧座舱, body: "双层夹胶声学玻璃配合主动降噪，120km/h 车内噪音仅 56 dB。"}
  - macro: quote_manifesto
    slug: manifesto
    dark: true
    quote: "真正的高端不是配置的堆砌，而是用底层颠覆性技术为每一位驾驶者赋予从容掌控的底气。"
    attribution: 新世代平台首席总工程师
  - macro: closing_loop
    slug: closing
    dark: true
    title: 敬请莅临赛道动态试驾体验
    subtitle: 媒体与核心伙伴专场体验将于本周末在坪山试车场开启
    next_steps:
      - "扫码领取试车场安全须知与分时段动态试驾排期"
      - "技术白皮书完整版将于发布会结束后同步下发"
    org: 旗舰技术规划中心
    date: 2026-11
""",
}


def run_cli(*args: str) -> subprocess.CompletedProcess:
    res = subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        raise RuntimeError(f"CLI failed: {' '.join(args)}\nSTDOUT:{res.stdout}\nSTDERR:{res.stderr}")
    return res


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    report: dict[str, dict] = {}
    all_passed = True

    for scen_id, yaml_str in SCENARIO_BLUEPRINTS.items():
        t0 = time.perf_counter()
        scen_work = WORK / scen_id
        if scen_work.exists():
            shutil.rmtree(scen_work)
        scen_work.mkdir(parents=True)

        bp_file = scen_work / "blueprint.yaml"
        bp_file.write_text(yaml_str.strip() + "\n", encoding="utf-8")
        deck_dir = scen_work / "deck"
        shots_dir = scen_work / "shots"
        ex_dir = EXAMPLES / scen_id
        ex_dir.mkdir(parents=True, exist_ok=True)
        out_pptx = ex_dir / f"{scen_id}.pptx"

        run_cli("compile", str(bp_file), "-o", str(deck_dir))
        chk_res = run_cli("check", str(deck_dir), "--json")
        chk_data = json.loads(chk_res.stdout)
        shot_res = run_cli("screenshot", str(deck_dir), "-o", str(shots_dir), "--scale", "2")
        shot_data = json.loads(shot_res.stdout)
        run_cli("export", str(deck_dir), "-o", str(out_pptx))

        # Copy contact sheet & cover slide to examples/ for README gallery
        shutil.copy2(shot_data["contact_sheet"], ex_dir / "contact_sheet.png")
        shutil.copy2(shot_data["pages"][0], ex_dir / "cover.png")

        prs = Presentation(str(out_pptx))
        elapsed = round(time.perf_counter() - t0, 2)
        ok = (chk_data["ok"] and chk_data["dom"]["status"] == "complete"
              and len(prs.slides) == len(shot_data["pages"]) == len(chk_data["dom"]["checked"])
              and not shot_data["external_urls_blocked"])
        if not ok:
            all_passed = False

        report[scen_id] = {
            "pass": ok,
            "slides": len(prs.slides),
            "errors": chk_data["error_count"],
            "warnings": chk_data["warning_count"],
            "warning_details": chk_data["lines"],
            "pptx_kb": round(out_pptx.stat().st_size / 1024, 1),
            "elapsed_sec": elapsed,
        }
        print(f"[{'PASS' if ok else 'FAIL'}] {scen_id:25s} | {len(prs.slides)} slides | err={chk_data['error_count']} warn={chk_data['warning_count']} | {report[scen_id]['pptx_kb']} KB | {elapsed}s")
        for ln in chk_data["lines"]:
            print(f"       -> {ln}")

    (ROOT / "tests" / "benchmark_report.json").write_text(
        json.dumps({"all_passed": all_passed, "scenarios": report}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    assert all_passed, "One or more scenarios failed!"
    print("\nALL 7 BYD SCENARIO GOLDEN BENCHMARKS PASSED 100%!")


if __name__ == "__main__":
    main()
