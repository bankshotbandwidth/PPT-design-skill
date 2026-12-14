# BYD PPT Maker V3 vs `ppt-master` v6.11.0 第二轮实战横评与修复验收报告（10 场景全量复测）

> **评测时间**：2026-12-15 ｜ **被测版本**：BYD PPT Maker V3（含今日 `ISS-027` / `ISS-028` / `ISS-029` 全部修复，Commit `ba898e8`） vs `ppt-master` v6.11.0
>
> **评测方式**：同一套 10 个脱敏高频办公场景（E1–E10，其中 **E7 升级为真实 16 页复杂企业模板《橙光活力.pptx》**，**E9 升级为 4 张异构原生图表压测**），双边 4 并发独立出稿后，统一由 **LibreOffice 25 无头渲染为真实画面**，逐页人工盲审 + 底层 OOXML 结构体检 + 回归单测复核。
>
> **交互式大图对比网页**：双击打开同目录下的 [`EVAL_V3_VS_PPT_MASTER_ROUND2.html`](./EVAL_V3_VS_PPT_MASTER_ROUND2.html)（纯离线零外链，支持 E1–E10 一键切页、封面/核心内页/全套拼图三视角切换、**E7 原版《橙光活力》模板同屏对照**、ISS-027/028/029 验收卡片与全屏放大）。
>
> **第一轮基线对照**：[第一轮横评报告（`EVAL_V3_VS_PPT_MASTER.md`）](./EVAL_V3_VS_PPT_MASTER.md)

---

## 一、30 秒省流结论（给领导与一线同事看）

一句话结果：**第二轮加难复测（换上真实 16 页复杂企业模板 + 4 图表压测），BYD PPT Maker V3 拿到 `10 胜 0 平 0 负`**，并且今天刚落地的 **`ISS-027`、`ISS-028`、`ISS-029` 全部核心修复在真实成稿中均通过实战验收、无一复发**。

同时本报告坚持**客观公平、不护短**原则：如实记录 BYD V3 在 E8 封面出现 1 处轻微擦碰（1/104 页）、E3 属于“窄胜”对手 3 图 3 表、E6 耗时基本打平，以及 `ppt-master` 本轮在 E7 模板保真与 E6 表头修复上的显著进步。

| 一句话最关心的问题 | 本轮实测结果 | 大白话客观解读 |
| :--- | :--- | :--- |
| **综合胜负如何？** | **BYD V3 `10 胜 0 平 0 负`** | E1/E2/E4/E5/E6/E7/E8/E9/E10 清晰胜出；E3 窄胜（认可对手 3 图 3 表的硬实力，但对手封面压字硬伤导致丢分）。 |
| **谁出稿更快？** | **BYD V3 快 `1.85 倍`** | BYD V3 总耗时 **1215.6s**（均 **121.6s**，最快 64.1s）；`ppt-master` 总耗时 **2252.2s**（均 **225.2s**，最长 337.2s 近 6 分钟）。 |
| **打开会不会字叠字、出框？** | **BYD V3 `1/104 页`轻微擦碰 vs 对手 `15/96 页`重叠裁切** | BYD V3 仅 E8 封面 18 字长标题折 3 行轻微擦碰副标题（其余 103 页零瑕疵）；`ppt-master` 在 **9/10 套（15 页）** 出现封面压字、右栏文字撞车或底行裁切。 |
| **底层文件合规性（公平口径）？** | **BYD V3 `10/10` 全过 vs 对手 `9/10`** | 已公平剔除 `Microsoft YaHei` 英文别名误报；`ppt-master` 唯一真 FAIL 是 E7 残留模板非企业字体 **`MiSans` / `得意黑`**（内网 WPS/LibreOffice 打开直接回退变细）。 |
| **原生图表 / 表格与配图质感？** | **BYD V3 `9 图 9 表 + 46 图` vs 对手 `11 图 14 表 + 8 图`** | 双方均 100% 原生可双击改数、0 隐式脏阴影、0 重复媒体块。`ppt-master` 图表表格总量略高（尤其 E3 3 图 3 表），但 8/10 套是 **0 配图**；BYD V3 图文兼备，E9 已用 4 种异构原生图（含横柱图）反超。 |
| **今日修复（ISS-027/028/029）过关吗？** | **全部 VERIFIED PASS（0 复发）** | 真实《橙光活力》模板高保真复用、`holeSize="55"` 原生环形图、64 边线橙头表、0 拷贝直引精选视觉、横柱图原生 `barDir="bar"`、31 枚 RGBA 透明 PNG 0 误报、腾势 `darkBg` 同步全部落地过关。 |

> **公平口径说明**：自动审计脚本对 `ppt-master` 9 套报了“非白名单字体”，经逐一核查，其中 8 套仅使用了 `Microsoft YaHei`（微软雅黑英文别名，Windows/WPS 正常显示不乱码），本报告**全部按公平 PASS 计分**；唯一真实 FAIL 为 E7 携带 `MiSans` 与 `得意黑` 两种非企业白名单字体。

---

## 二、全量耗时明细与第二轮 vs 第一轮变化拆解

### 2.1 E1–E10 逐场景实测耗时与核心产物表

| 场景 | 评测主题 | BYD V3 耗时 | `ppt-master` 耗时 | 速度倍率 | BYD V3（页/图·表·配图/重叠） | `ppt-master`（页/图·表·配图/重叠） | 公平审计 (B/P) | 裁决 |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- | :---: | :--- |
| **E1** | 纯长文档转汇报（AI 编程大赛） | **97.1s** | 269.4s | **2.77×** | 13p · 1C·1T·6P · 0 重叠 | 12p · 1C·2T·0P · **P01 压字** + 孤行 | PASS / PASS | 🏆 BYD 胜 |
| **E2** | 文档 + 多比例/深黑代码截图 | **158.2s** | 196.8s | **1.24×** | 11p · 0C·0T·8P · 0 重叠 | 10p · 0C·0T·7P(5实嵌) · **3 页撞/裁** | PASS / PASS | 🏆 BYD 胜 |
| **E3** | 数据密集型经营复盘（Q3 季报） | **85.3s** | 220.8s | **2.59×** | 9p · 1C·1T·4P · 0 重叠 | 8p · **3C·3T**·0P · **P01/P04 重叠** | PASS / PASS | 🏆 BYD 窄胜 |
| **E4** | 技术架构与 8D 故障复盘（Holdout） | **79.0s** | 203.7s | **2.58×** | 9p · 0C·1T·3P · 0 重叠 | 9p · 0C·1T·0P · **P01/P02 严重撞车** | PASS / PASS | 🏆 BYD 胜 |
| **E5** | 极度模糊一句话需求（2 轮 + 主题墙） | **70.8s** | 188.2s | **2.66×** | 8p · 0C·1T·4P · 0 重叠 | 8p · 0C·1T·0P · **P05 卡片撞字** | PASS / PASS | 🏆 BYD 胜 |
| **E6** | 多轮局部微调与品牌 VI（腾势蓝） | 68.1s | **65.2s** | 0.96× | 9p · 1C·1T·5P · 0 重叠 | 8p · 3C·3T·0P · **承袭 P01/P04 重叠** | PASS / PASS | 🏆 BYD 胜 |
| **E7** | 真实模板《橙光活力.pptx》仿写 | **282.5s** | 305.3s | **1.08×** | 10p · **2C·1T·3P** · 0 重叠 | 9p · 1C·1T·0P · 0 重叠（残留学士帽） | PASS / **FAIL** | 🏆 BYD 胜 |
| **E8** | 既有丑陋 PPT 重构美化（0 丢字） | **64.1s** | 156.4s | **2.44×** | 7p · 0C·1T·3P · **P01 轻微擦碰** | 6p · 0C·1T·0P · **P01 严重糊死** | PASS / PASS | 🏆 BYD 胜（附注） |
| **E9** | Excel/CSV 转原生图表（4 图压测） | **166.8s** | 309.2s | **1.85×** | 9p · **4C·1T·2P** · 0 重叠 | 8p · 3C·1T·0P · **P03 右栏撞车** | PASS / PASS | 🏆 BYD 胜 |
| **E10** | 18–19 页超长白皮书 + 极限比例 | **143.7s** | 337.2s | **2.35×** | 19p · 0C·1T·8P · 0 重叠 | 18p · 0C·1T·3P · **P07/P10 裁/撞** | PASS / PASS | 🏆 BYD 胜 |
| **合计 / 均值** | **10 场景全量汇总** | **1215.6s**<br>（均 **121.6s**） | **2252.2s**<br>（均 **225.2s**） | **1.85×** | **104p · 9C·9T·46P**<br>均 233.9 字/页 · 1/104 页微擦 | **96p · 11C·14T·8 实嵌**<br>均 274.9 字/页 · 15/96 页撞/裁 | **10/10 vs 9/10** | **10W / 0T / 0L** |

### 2.2 Round 2 vs Round 1 纵向对照：为什么本轮平均耗时有所上升？

| 对比指标 | 第一轮（Round 1，2026-12-14） | 第二轮（Round 2，2026-12-15） | 变化原因与客观解读 |
| :--- | :--- | :--- | :--- |
| **综合比分** | BYD V3 `9 胜 1 平 0 负` | BYD V3 **`10 胜 0 平 0 负`** | E3 对手本轮封面压字丢分、E7 升级真实 16 页复杂模板后 BYD V3 优势扩大 |
| **BYD V3 总耗时 / 均值** | 706.0s / **70.6s** | 1215.6s / **121.6s** | +51.0s/套，主要由 E7 真实模板、E9 4 图压测及 4 并发负载拉高（见下方 3 大原因） |
| **`ppt-master` 总耗时 / 均值** | 2062.5s / **206.2s** | 2252.2s / **225.2s** | +19.0s/套，双方在 E7 与 E9/E10 均有明显增时；BYD V3 仍稳持 **1.85×** 速度优势 |
| **BYD V3 图表 / 表格数** | 7 图 / 7 表 | **9 图 / 9 表**（+2 图 +2 表） | 新增原生环形图（`holeSize="55"`）、横向条形图（`barDir="bar"`）、三系列组合图 |
| **`ppt-master` 图表 / 表格数** | 8 图 / 8 表 | **11 图 / 14 表**（+3 图 +6 表） | 对手本轮显著提高了图表表格密度（尤其 E1 与 E3） |
| **排版重叠率（实拍盲审）** | BYD `0/10` 套 vs PM `6/10` 套 | BYD `1/10` 套（**1/104 页微擦**） vs PM `9/10` 套（**15/96 页**） | BYD V3 稳定度仍呈代差优势；E8 封面 3 行折行微擦已诚实入库待修 |

**为什么 Round 2 均耗时从 70.6s 升至 121.6s？（三大透明事实）**：
1. **E7 考题从“简易蓝白样板”升级为真实 16 页复杂企业模板《橙光活力.pptx》**：本轮双边都要解析真实 16 页模板母版/几何造型、挑页复用并做自由 `.page` / `--roundtrip` 精修，单这一题就让 BYD V3 从 R1 的 108s 增至 **282.5s**（`ppt-master` 从 202s 增至 **305.3s**），直接贡献了 BYD V3 均值增幅的 1/3 以上。
2. **E9 主动升级为 4 种异构原生图表压测 + E2 深色代码页多轮精修**：BYD V3 在 E9 从 R1 的 3 张单一双轴图（67s）升级为 **4 张异构原生图表（双轴+双折线+横柱图+三系列组合图）+ 1 表（166.8s）**；E2 也为深色代码与多比例截图做了更细的多轮视觉检查（105s → 158.2s）。
3. **4 Worker 并行宿主机负载争抢**：Round 2 采用 4 路并发同时驱动多组 Agent + 无头 Chromium 截图 + LibreOffice 渲染，单机 CPU / 磁盘 I/O 竞争使单场景平均编译与截图等待时长自然放大（与 R1 轻并发环境不同），属公平同场并行压测条件下的真实系统耗时。

---

## 三、今日修复专题验收矩阵（`ISS-027` / `ISS-028` / `ISS-029`）

本轮复测最核心的工程目标，是检验今日连续落地的 3 个关键版本修复在真实 10 场景端到端出稿中**是否全部生效、有无复发或副作用**。逐条实测验收如下：

| 归属 Issue | 修复项 | R2 实战结果 | 是否复发 | 底层 OOXML / 实拍硬证据 |
| :--- | :--- | :---: | :---: | :--- |
| **`ISS-027`** | 用户参考模板新建路由（不强行回退 16 套主题） | **PASS** | 否（0 复发） | E7 直接复用《橙光活力.pptx》暖米底 `#FFF7EE` + 活力橙 `#FF6B35` 及原模板封面/章节/封底几何骨架，未落入内置 16 套主题。 |
| **`ISS-027`** | OOXML 往返保真（旋转/圆角/几何/主题方案色/白名单字体） | **PASS** | 否（0 复发） | E7 LibreOffice 实拍 10 页几何圆弧、圆环、胶囊标签与暖色系 100% 复现，全套仅用 `微软雅黑 / Arial`（Raw & Fair 双 PASS；对比 `ppt-master` 残留 `MiSans / 得意黑` 导致 Fair Audit FAIL）。 |
| **`ISS-027`** | 环形图 `<c:holeSize>` 孔径往返保真 | **PASS** | 否（0 复发） | E7 P05 `ppt/charts/chart2.xml` 实测为原生 `doughnutChart` 且 **`holeSize="55"`**，与 `.page` 中 `innerRadius: 0.55` 1:1 对应，LibreOffice 渲染清晰。 |
| **`ISS-027`** | 表格深底表头白字与四周边线保真 | **PASS** | 否（0 复发） | E7 P09 橙底白字原生表实测含 **64 个 `<a:lnL/R/T/B>`** 单元格边线标签，无缺线、无黑字看不清。 |
| **`ISS-027`** | 多边形对比度误报消除 & 自由页防假重复 | **PASS（附注）** | 否（0 复发） | E7 0 例多边形误报、0 例假 `RhythmWarning`。**客观注明（`R2-EDGE-03`）**：E7 `check` 仍报 8 条非阻塞 warning，均为继承自原模板 `#FF6B35` 橙底白字的 WCAG 对比度提示（忠实复现原模板配色所致）。 |
| **`ISS-028`** | 纯 `.page` 免拷贝直引 `assets/curated_media/` | **PASS** | 否（0 复发） | E7 `deck/media/` 为**空目录（0 个拷贝文件）**，`.page` 直接引用 `cutouts_png/cut_25_smart_cockpit.png`、`insets_4x3/ins_15.jpg`、`cutouts_png/cut_03_ai_chip.png` + 3 枚 `fas:*` 图标，全链路零报错且 3 图全部打入 `output.pptx`。 |
| **`ISS-028`** | 克制点睛边界（2~4 处点缀，严禁覆盖几何封面/章节） | **PASS** | 否（0 复发） | E7 恰好点缀 **3 处精选视觉 + 3 枚同色系矢量图标**；封面（P01）、章节（P03/P07）、封底（P10）保持 **0 全屏摄影底图覆层**，守住原模板几何灵魂。 |
| **`ISS-028`** | `media --recommend-deck` 速度开销观察 | **PASS** | — | 推荐领料仅耗时 ~0.38s，几乎零开销；E7 总耗时 282.5s 源于 16 页复杂模板 `convert` 与自由 `.page` 精修，仍快于对手 305.3s。 |
| **`ISS-029`** | 【P0】横柱图 `convert/check/screenshot/export` 往返崩溃 & `encode` 双向兼容 | **PASS（附注）** | 否（0 复发） | E9 P06 `ppt/charts/chart3.xml` 零崩溃、零校验错误导出原生横向条形图 **`barChart`（`barDir="bar"`）**。**客观边角（`R2-EDGE-02`）**：HTML 预览端横柱图对 6 字中文 Y 轴标签左侧边距略紧（改用 4 字简称「华南一号」后双端完整无裁切），且单系列横柱浅灰对比度略淡。 |
| **`ISS-029`** | 透明 PNG 边角 RGBA 采样消除 3D 抠图 `LowContrast` 误报 | **PASS** | 否（0 复发） | 全 10 套共嵌入 **31 枚（27+）RGBA 透明 PNG**（每套均含透明 PNG，`rgba_png_count > 0`），**0 例透明 3D 主体误报 `LowContrast`**。 |
| **`ISS-029`** | 同名用户图 `sha256` 防覆盖与缓存刷新 | **PASS** | 否（0 复发） | 全 10 套实测 **`dup_media_blobs = 0`**，E2/E10 多张用户截图 100% 独立保真，无错覆盖或旧缓存串图。 |
| **`ISS-029`** | `darkBg` 渐变停靠点自动同步 | **PASS** | 否（0 复发） | E6 切换 `denza_executive_navy` 后，P09 `closing_loop` 深色 135° 渐变底无缝同步为腾势深蓝，无旧色残留。 |
| **`ISS-029`** | 多系列散点/气泡图、`area_100`、`patch el --fill`、`style-dna` 非图片拦截 | **PASS（单测验证）** | 否（0 复发） | E1–E10 常规汇报未直接触发散点/损坏图异常路径，由验证官独立实跑 `tests/test_unit_and_edge_cases.py` **13/13 组 100% PASS**（含 `test_iss029_audit_regressions` 全项覆盖）。 |
| **R2 新发现** | **`R2-EDGE-01`（诚实曝缺陷）** | **待优化（Medium）** | 新捕获 | BYD V3 **E8 P01** 18 字长标题在 LibreOffice 微软雅黑字宽下折成 3 行，第 3 行底缘轻微擦碰副标题顶缘（Chromium 预览未报警），详见第五章自省清单。 |

---

## 四、E1–E10 逐场景实拍图对比（含 E7 原版《橙光活力》对照）

> 以下全部画面均为 **LibreOffice 25 真实打开 `.pptx` 导出的 130 DPI 实拍截图**，无任何后期修图。每场均提供封面对比、核心内页对比与全套拼图链接。

---

### E1：纯长文档转汇报（AI 编程大赛策划案） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：13 页 ｜ **97.1s** ｜ 1 原生柱图 / 1 原生表格 / **6 张配图** ｜ 220.1 字/页 ｜ **0 重叠** ｜ Fair Audit PASS
  - **`ppt-master`**：12 页 ｜ 269.4s ｜ 1 原生横柱图 / 2 原生表格 / **0 张配图** ｜ 274.1 字/页 ｜ **P01 封面压字 + 多处孤行** ｜ Fair Audit PASS

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E1 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E1_byd_v3_cover.jpg) | ![E1 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E1_ppt_master_cover.jpg) |
| **核心内页对比** | ![E1 BYD V3 内页 P11](eval_assets/v3_vs_ppt_master_r2/E1_byd_v3_highlight.jpg)<br>*P11：原生柱状图与 65 分核心权重洞察页（零重叠）* | ![E1 ppt-master 内页 P09](eval_assets/v3_vs_ppt_master_r2/E1_ppt_master_highlight.jpg)<br>*P09：原生横向评分柱图与四维度权重拆解页* |

- **大白话点评**：`ppt-master` 较第一轮进步明显，补上了 1 张原生横柱图和 2 张原生表；但 **P01 封面主标题“程”字单字折行且“创新大赛实施方案”直接压住副标题**，P02 还出现“CONTENT/S”单字母孤行，且全套 0 配图。BYD V3 **快 2.77 倍**，13 页全员零重叠，暗色金属封面、透明 3D 气泡抠图（无误报）、无连字异常的赛程日期和原生柱图三线表直接可上会。
- **全套拼图**：[查看 BYD V3 全套 13 页](eval_assets/v3_vs_ppt_master_r2/E1_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 12 页](eval_assets/v3_vs_ppt_master_r2/E1_ppt_master_sheet.jpg)

---

### E2：文档 + 多比例 / 深黑代码截图（Skill 上下文工程） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：11 页 ｜ **158.2s** ｜ 0 图表 / 0 表格 / **8 张配图**（含 5 张用户异形图，6 枚 RGBA PNG） ｜ 253.3 字/页 ｜ **0 重叠**
  - **`ppt-master`**：10 页 ｜ 196.8s ｜ 0 图表 / 0 表格 / 7 图片（5 张用户图） ｜ 260.2 字/页 ｜ **P01/P05/P09 三页重叠或底行裁切**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E2 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E2_byd_v3_cover.jpg) | ![E2 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E2_ppt_master_cover.jpg) |
| **核心内页对比** | ![E2 BYD V3 内页 P08](eval_assets/v3_vs_ppt_master_r2/E2_byd_v3_highlight.jpg)<br>*P08：深色代码改造正例焦点页（锐利直角容器，<400 Tokens/次）* | ![E2 ppt-master 内页 P08](eval_assets/v3_vs_ppt_master_r2/E2_ppt_master_highlight.jpg)<br>*P08：深色代码改造前后双栏同屏对比页* |

- **大白话点评**：两边都把 5 张异形/深黑代码截图 100% 原比例护住了（没乱裁），`ppt-master` P08 的深色前后同屏对比构图也挺不错。但 `ppt-master` 翻车在基础排版稳定性：**P01 封面撞副标题、P05 STAGE 04 末行触底裁切、P09 右上角“71%→92%”大数字直接压住正文**；BYD V3 11 页零重叠零裁切，3.33:1 超宽流水线完整舒展，更快也更稳。
- **全套拼图**：[查看 BYD V3 全套 11 页](eval_assets/v3_vs_ppt_master_r2/E2_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 10 页](eval_assets/v3_vs_ppt_master_r2/E2_ppt_master_sheet.jpg)

---

### E3：数据密集型经营复盘（Q3 季度经营分析） — 🏆 BYD V3 窄胜

- **实测指标**：
  - **BYD V3**：9 页 ｜ **85.3s** ｜ 1 原生双轴图 / 1 原生表格 / **4 张配图** ｜ 245.1 字/页 ｜ **0 重叠**
  - **`ppt-master`**：8 页 ｜ 220.8s ｜ **3 原生图表 / 3 原生表格** / 0 张配图 ｜ 286.2 字/页 ｜ **P01 封面“项”撞“营收” + P04 标签轻叠**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E3 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E3_byd_v3_cover.jpg) | ![E3 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E3_ppt_master_cover.jpg) |
| **核心内页对比** | ![E3 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master_r2/E3_byd_v3_highlight.jpg)<br>*P03：7–9 月营收与毛利率原生双轴组合图（柱色较 R1 更沉稳）* | ![E3 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master_r2/E3_ppt_master_highlight.jpg)<br>*P03：深绿鎏金风月度营收原生柱图与紧凑三线表组合页* |

- **大白话点评**：**本场属于“窄胜”，必须公正肯定对手长板**：`ppt-master` 做出 **3 张原生图表 + 3 张原生表格**，深绿鎏金金融研报质感非常抢眼。可惜它的 **P01 封面“项”单字折行直接砸在“营收”二字上**，拿去上会封面就得返工，且耗时慢 2.6 倍、全套 0 配图；BYD V3 9 页零重叠、3D 电机与工厂实景配图质感在线，P03 柱色也比第一轮更沉稳，综合交付小胜。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r2/E3_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master_r2/E3_ppt_master_sheet.jpg)

---

### E4：技术架构与 8D 故障复盘（Holdout） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：9 页 ｜ **79.0s** ｜ 0 图表 / 1 原生表格 / **3 张配图** ｜ 262.9 字/页 ｜ **0 重叠**
  - **`ppt-master`**：9 页 ｜ 203.7s ｜ 0 图表 / 1 原生表格 / 0 张配图 ｜ 335.3 字/页 ｜ **P01 封面整行糊死 + P02 双栏重叠**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E4 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E4_byd_v3_cover.jpg) | ![E4 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E4_ppt_master_cover.jpg) |
| **核心内页对比** | ![E4 BYD V3 内页 P06](eval_assets/v3_vs_ppt_master_r2/E4_byd_v3_highlight.jpg)<br>*P06：四层解耦高可用采集架构图（零重叠、层次清晰）* | ![E4 ppt-master 内页 P06](eval_assets/v3_vs_ppt_master_r2/E4_ppt_master_highlight.jpg)<br>*P06：四层物理隔离与背压防御工程架构图* |

- **大白话点评**：`ppt-master` 的 P06 架构页画得工整，但 **P01 封面主标题“超时故障 8D 复盘”整行重压在副标题上糊成一团，P02 左右两张卡片内多条项目符号上下碰撞**，P03/P04 频现单字孤行。BYD V3 3D 警示灯与护盾透明 PNG 零误报，五节点时间轴、四层架构与 D7–D8 排查表一气呵成，**快 2.58 倍且零重叠**。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r2/E4_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master_r2/E4_ppt_master_sheet.jpg)

---

### E5：极度模糊一句话需求（2 轮追问 + 主题墙） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：8 页 ｜ **70.8s** ｜ 0 图表 / 1 原生表格 / **4 张配图** ｜ 257.8 字/页 ｜ **0 重叠**（16 套主题速览墙）
  - **`ppt-master`**：8 页 ｜ 188.2s ｜ 0 图表 / 1 原生表格 / 0 张配图 ｜ 265.8 字/页 ｜ **P05 卡片 03 正文撞蓝色状态条**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E5 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E5_byd_v3_cover.jpg) | ![E5 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E5_ppt_master_cover.jpg) |
| **核心内页对比** | ![E5 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master_r2/E5_byd_v3_highlight.jpg)<br>*P03：现代 Bento 网格总览页（99.95%/-32%/3个域/1项审批 + 3D 透明主体）* | ![E5 ppt-master 内页 P04](eval_assets/v3_vs_ppt_master_r2/E5_ppt_master_highlight.jpg)<br>*P04：批处理耗时相对基线对比条形图页（100% vs 68%）* |

- **大白话点评**：遇到极度模糊需求，两边都不瞎编数据（如实留空/标待补充）。拉开差距的是四维体验：BYD V3 一步甩出 **16 套主题速览墙**供选号，洁净室光学银灰 8 页零重叠、带 3D 透明主体与机房实景，**快 2.66 倍**；`ppt-master` 无静态主题图墙、0 配图，且 P05 第 03 张卡片正文直接撞在蓝色状态栏上。
- **全套拼图**：[查看 BYD V3 全套 8 页](eval_assets/v3_vs_ppt_master_r2/E5_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master_r2/E5_ppt_master_sheet.jpg)

---

### E6：多轮局部微调与品牌 VI（腾势蓝 + 官方 Logo，Holdout） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：9 页 ｜ 68.1s ｜ 1 原生双轴图 / 1 原生表格 / **5 张配图**（含官方腾势 SVG Logo） ｜ **0 重叠**（含 `rev_1/2/3` 回滚快照 + `darkBg` 同步）
  - **`ppt-master`**：8 页 ｜ **65.2s** ｜ 3 原生图表 / 3 原生表格 / **0 张配图** ｜ **承袭 E3 P01/P04 重叠** + 全 8 页强贴自绘文字方标

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E6 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E6_byd_v3_cover.jpg) | ![E6 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E6_ppt_master_cover.jpg) |
| **核心内页对比** | ![E6 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master_r2/E6_byd_v3_highlight.jpg)<br>*P03：CLI Patch 局部改标题 + 腾势蓝原生双轴图表无损联动* | ![E6 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master_r2/E6_ppt_master_highlight.jpg)<br>*P03：局部改标题 + 腾势深蓝鎏金换肤原生图表与表格页* |

- **大白话点评**：客观记录对手进步——`ppt-master` 本轮修好了第一轮表头深底黑字的事故，速度也基本打平（65.2s vs 68.1s）。但 BYD V3 靠三项硬体验稳胜：① **官方腾势 SVG 品牌 VI** 且克制地**仅在封面右上角右对齐挂标**（对手无品牌库只能自绘文字方标且 8/8 页满屏贴台标）；② 3 条 CLI Patch 全部真实落地（含 P07 工厂图真切 `--fit contain`、P09 `darkBg` 深色渐变同步为腾势深蓝，而对手因 E3 0 配图导致“单图切 contain”空转）；③ 全套零重叠（对手承袭了 E3 P01 封面撞字）。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r2/E6_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master_r2/E6_ppt_master_sheet.jpg)

---

### E7：真实 16 页复杂企业模板《橙光活力.pptx》仿写（`ISS-027`/`028` 核心验收） — 🏆 BYD V3 胜

- **实测指标**：
  - **原版参考模板**：《橙光活力.pptx》（16 页，暖米底 `#FFF7EE` + 活力橙 `#FF6B35` + 专属几何封面/章节/封底）
  - **BYD V3**：10 页 ｜ **282.5s** ｜ **2 原生图表（含 `holeSize="55"` 环形图）** / 1 原生表（64 边线） / **3 处免拷贝精选视觉 + 3 图标** ｜ **0 重叠** ｜ **6/6 事实齐全、0 串稿** ｜ **Fair Audit PASS**（纯企业白名单字体）
  - **`ppt-master`**：9 页 ｜ 305.3s ｜ 1 原生柱图 / 1 原生表 / **0 配图** ｜ **0 重叠** ｜ **6/6 事实齐全、0 串稿** ｜ **Fair Audit FAIL**（残留 `MiSans` + `得意黑`）

| 视角 | 原版《橙光活力》模板 | BYD V3 仿写实拍 | `ppt-master` 仿写实拍 |
| :--- | :---: | :---: | :---: |
| **封面三方对照** | ![E7 原版橙光活力封面](eval_assets/v3_vs_ppt_master_r2/E7_ref_orange_cover.jpg)<br>*原模板 16 页封面（暖米底 + 活力橙几何）* | ![E7 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E7_byd_v3_cover.jpg)<br>*BYD V3：高保真几何主视觉，0 全屏覆层，企业白名单字体* | ![E7 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E7_ppt_master_cover.jpg)<br>*ppt-master：几何高保真，但残留 MiSans/得意黑导致标题回退偏细* |

| 核心内页实拍对比 | BYD V3 实拍（P05） | `ppt-master` 实拍（P03） |
| :--- | :---: | :---: |
| **核心数据页** | ![E7 BYD V3 内页 P05](eval_assets/v3_vs_ppt_master_r2/E7_byd_v3_highlight.jpg)<br>*P05：原生环形图（`holeSize="55"`）+ 首字耗时压降 66.1% 洞察* | ![E7 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master_r2/E7_ppt_master_highlight.jpg)<br>*P03：`--roundtrip` 原生柱状图（无数据标签）与指标解读* |

- **大白话点评**：**本场是 Round 2 含金量最高的一战！** 先夸对手：`ppt-master` 走 `--roundtrip` 同样高保真还原了《橙光活力》几何造型，做到 9 页零重叠、6 项核心事实（`380ms`、`98.4%`、`94.5%`、`28款`、`120张`、`待定`）全部到位且 0 串稿，比第一轮（4 页撞车）进步巨大。但 **BYD V3 把 `ISS-027` + `ISS-028` 演成了教科书级答卷**：
  1. 同样 6/6 事实齐全、0 占位符泄露、0 重叠，而且**全套仅使用 `微软雅黑 / Arial` 企业白名单字体**（`ppt-master` 残留 `MiSans` + `得意黑` 导致 Fair Audit FAIL 且 LibreOffice 标题字体回退偏细）；
  2. 多做出 1 张实测 **`holeSize="55"` 的原生环形图** + 带数据标签的原生柱图 + 64 边线橙底白字原生表，以及原汁原味的章节过渡页；
  3. **`deck/media/` 保持 0 拷贝**的同时，在目录/架构/路线图页克制点缀 **3 处离线精选视觉（`cut_25_smart_cockpit`、`ins_15`、`cut_03_ai_chip`）+ 3 枚同色系矢量图标**，而 `ppt-master` 0 配图且 P08 残留了原培训模板的“学士帽”图标与“覆 28 款车型”漏字笔误；耗时 BYD V3 也更快（282.5s vs 305.3s）。
- **全套拼图（三方对照）**：[查看原版《橙光活力》16 页全景](eval_assets/v3_vs_ppt_master_r2/E7_ref_orange_sheet.jpg) ｜ [查看 BYD V3 全套 10 页](eval_assets/v3_vs_ppt_master_r2/E7_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master_r2/E7_ppt_master_sheet.jpg)

---

### E8：既有丑陋 PPT 重构美化（Holdout · 0 丢字） — 🏆 BYD V3 胜（诚实附缺陷注记）

- **实测指标**：
  - **BYD V3**：7 页 ｜ **64.1s** ｜ 0 图表 / 1 原生表 / **3 张配图** ｜ 237.6 字/页 ｜ **P01 封面轻微擦碰（`R2-EDGE-01`）**，P02–P07 零瑕疵
  - **`ppt-master`**：6 页 ｜ 156.4s ｜ 0 图表 / 1 原生表 / 0 张配图 ｜ 264.2 字/页 ｜ **P01 封面整行糊死副标题 + P02/P05 多处孤行**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E8 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E8_byd_v3_cover.jpg) | ![E8 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E8_ppt_master_cover.jpg) |
| **核心内页对比** | ![E8 BYD V3 内页 P04](eval_assets/v3_vs_ppt_master_r2/E8_byd_v3_highlight.jpg)<br>*P04：重构后的核心作业环节改造前后原生极简三线对比表（0 丢字）* | ![E8 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master_r2/E8_ppt_master_highlight.jpg)<br>*P03：重构后的四大作业环节效率与质量原生对比表（0 丢字）* |

- **大白话点评（绝不护短）**：本轮 `ppt-master` 补足到 6 页过了页数门禁，两边也均守住 6 项核心事实 0 丢字。**需要诚实向大家曝露 BYD V3 本轮唯一的一处视觉瑕疵（`R2-EDGE-01`）**：LibreOffice 实拍显示，BYD V3 P01 封面 18 字长标题在微软雅黑字宽下折成 3 行（`2026 年智慧零碳物流中 / 心 / 自动化改造项目汇报`），第 3 行底缘**轻微擦碰**副标题顶缘（Chromium 预览用 Noto Sans SC 未折 3 行故未报警）。对比之下，`ppt-master` 同样折 3 行但程度严重得多——末行直接糊死在副标题正中完全不可读，外加 P02/P05 多处单字孤行、0 配图且慢 2.44 倍。综合交付仍由 BYD V3 胜出，但 `R2-EDGE-01` 已列为下阶段头号修复项。
- **全套拼图**：[查看 BYD V3 全套 7 页](eval_assets/v3_vs_ppt_master_r2/E8_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 6 页](eval_assets/v3_vs_ppt_master_r2/E8_ppt_master_sheet.jpg)

---

### E9：Excel / CSV 密集数据转原生图表（`ISS-029` 横柱图 / 多系列压测） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：9 页 ｜ **166.8s** ｜ **4 张异构原生图表（双轴 + 双折线 + 横柱 `barDir="bar"` + 三系列组合图）** / 1 原生表 / **2 张配图** ｜ **0 重叠**
  - **`ppt-master`**：8 页 ｜ 309.2s ｜ 3 原生图表 / 1 原生表 / 0 张配图 ｜ **P03 右栏严重文字碰撞**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E9 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E9_byd_v3_cover.jpg) | ![E9 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E9_ppt_master_cover.jpg) |
| **核心内页对比** | ![E9 BYD V3 内页 P07](eval_assets/v3_vs_ppt_master_r2/E9_byd_v3_highlight.jpg)<br>*P07：四大制造基地良率/自动化率与停线时长三系列原生组合图* | ![E9 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master_r2/E9_ppt_master_highlight.jpg)<br>*P03：1–10 月交付量原生柱图页（右栏解读区出现严重文字碰撞）* |

- **大白话点评**：还记得第一轮我们对 BYD V3 的“偷师建议”吗？——鼓励在密集数据局混搭多类型图表。第二轮 BYD V3 直接实现反超：一口气交付 **4 种不同类型原生图表**（P03 双轴+增长桥、P04 双折线、P06 验证 `ISS-029` 的横向条形图 `barDir="bar"`、P07 三系列多柱+折线组合图）+ 1 张三线表 + 2 张配图，**9 页零重叠且比对手快 1.85 倍**。`ppt-master` 本轮仅 3 图 1 表，P03 右栏解读区再次出现严重文字上下打架，耗时飙到 309.2s。同时客观记下 1 条小优化点（`R2-EDGE-02`）：BYD V3 HTML 预览端横柱图对 6 字中文 Y 轴标签左侧边距略紧（用 4 字简称规避后双端完整），单系列横柱默认浅灰对比度还可适度加深。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r2/E9_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master_r2/E9_ppt_master_sheet.jpg)

---

### E10：18–19 页超长白皮书 + 极限比例 + 中文空格路径（Holdout） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：19 页 ｜ **143.7s** ｜ 0 图表 / 1 原生表 / **8 张配图**（含 3 张极限比例用户图，6 枚 RGBA PNG） ｜ **19/19 页零重叠零裁切**
  - **`ppt-master`**：18 页 ｜ 337.2s（5 分 37 秒） ｜ 0 图表 / 1 原生表 / 3 张配图（用户图） ｜ **P07 卡片底行紧贴裁切 + P10“典”字撞正文**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E10 BYD V3 封面](eval_assets/v3_vs_ppt_master_r2/E10_byd_v3_cover.jpg) | ![E10 ppt-master 封面](eval_assets/v3_vs_ppt_master_r2/E10_ppt_master_cover.jpg) |
| **核心内页对比** | ![E10 BYD V3 内页 P11](eval_assets/v3_vs_ppt_master_r2/E10_byd_v3_highlight.jpg)<br>*P11：9:16 竖屏手机驾驶舱与右侧三指标混排（零裁切零重叠）* | ![E10 ppt-master 内页 P11](eval_assets/v3_vs_ppt_master_r2/E10_ppt_master_highlight.jpg)<br>*P11：9:16 竖屏手机驾驶舱（主动加矢量手机边框，挺用心）* |

- **大白话点评**：19 页极限压测依然是 BYD V3 最稳的王牌局：4:1 超宽架构图、9:16 竖屏手机图、深黑终端日志 3/3 零裁切，中文空格路径 `skipped_images=0`，XML 特殊字符（`R&D <10ms`、`ROI > 3.5x`、`11/16–11/22`）完整保真，3 张分页九宫格顺畅质检，5 页深色章节页搭 3D 机械臂/护盾零误报，**2 分 23 秒稳稳交卷**。`ppt-master` 较第一轮（4 页翻车）收敛到 2 页，P11 手机样机框依然很用心，但 P10 左侧大标题“320 个 KPI 词 / 典”折行压穿分割线撞进第一条正文、P07 深色卡底行触底裁切，且耗时达 337.2s（BYD V3 的 2.35 倍）。
- **全套拼图**：[查看 BYD V3 全套 19 页](eval_assets/v3_vs_ppt_master_r2/E10_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 18 页](eval_assets/v3_vs_ppt_master_r2/E10_ppt_master_sheet.jpg)

---

## 五、不护短自省清单与下一阶段优化目标

虽然本轮拿到 10W / 0T / 0L，但真渲染盲审也帮我们精准揪出了 **3 个值得继续打磨的真实物理底座边角**，全部遵循 `Less Structure, More Intelligence` 原则——只修物理底座与感官精度，绝不堆僵化补丁：

| 编号 | 级别 | 实拍暴露现场 | 根因分析 | 下一步物理底座修复方向 |
| :--- | :---: | :--- | :--- | :--- |
| **`R2-EDGE-01`** | **Medium** | **E8 P01** 封面 18 字长标题在 LibreOffice 下折成 3 行，末行底缘轻微擦碰副标题顶缘 | Chromium 预览字宽（Noto Sans SC / 思源黑体）略窄于 Windows/LibreOffice 微软雅黑字宽，导致长封面标题在预览未折 3 行、实际导出折 3 行 | 在 `cover_split_image` / `cover_editorial` 放宽主副标题垂直安全间隙，并在 `checker.py` 对封面长标题预留跨渲染引擎字宽安全裕度（~1.06× 宽度折行探测）。 |
| **`R2-EDGE-02`** | **Low** | **E9 P06** HTML 预览端横柱图 6 字中文 Y 轴标签左侧偏紧；单系列横柱浅灰对比度略淡 | `renderer_html.py` 横柱图左侧 `grid.left` 固定值对 6+ 字宽中文略紧；单系列横柱默认沿用辅助灰而非主强调色阶 | 在 `renderer_html.py` 根据横柱图 Y 轴最长标签视觉宽度自适应 `grid.left`，并在 `chart_builder.py` / 预览端为单系列横柱图适度加深主柱与标杆项色阶对比度。 |
| **`R2-EDGE-03`** | **Info** | **E7** 参考《橙光活力.pptx》出稿时，`check` 报 8 条橙底（`#FF6B35`）白字非阻塞 warning | 忠实继承原企业模板高饱和橙底白字配色，按通用正文 WCAG 4.5:1 阈值触发大字/标签提醒（本身非阻塞） | 在 `checker.py` 对来自参考模板的大字号标题/胶囊标签（>=18pt 粗体）严格按 WCAG AA 大文本 3.0:1 阈值判定，减少参考模板模式下的无效噪音提醒。 |

### 顺带肯定对手本轮的 3 处真实进步（保持谦逊与学习）
1. **E3 经营复盘打出 3 图 3 表高密投行质感**：在纯财务/经营类场景，BYD V3 可继续保持 E9 本轮“多类型图表组合”势头，让 E3 同样自然产出 2–3 张原生图表。
2. **E6 修复了表头深底黑字且速度追平**：说明对手也在迭代修复局部改色痛点；BYD V3 需继续守住“官方品牌 VI + 仅封面克制挂标 + 可回滚 CLI Patch”的代差护城河。
3. **E7 `--roundtrip` 实现《橙光活力》9 页零重叠高保真**：证明高保真模板往返已成为双方共同的标配赛道，BYD V3 下一步凭**企业白名单字体合规 + 环形图/多图表原生导出 + 零拷贝精选视觉点睛**继续拉开产品级差距。
