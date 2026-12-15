# BYD PPT Maker V3 vs `ppt-master` v6.11.0 第三轮实战横评与 `ISS-031`–`ISS-038` 全量验收报告（10 场景复测）

> **评测时间**：2026-12-16 ｜ **被测版本**：BYD PPT Maker V3（含 `ISS-031` 至 `ISS-038` 全部演进与修复，Commit `a1f5d92`） vs `ppt-master` v6.11.0
>
> **评测方式**：同一套 10 个脱敏高频办公场景（E1–E10，含 6 套 Dev + 4 套 Holdout 保留集，其中 **E7 为真实 16 页复杂企业模板《橙光活力.pptx》**，**E9 为 4+ 张异构原生图表压测**），双边独立出稿后，统一由 **LibreOffice 25 无头渲染为 PDF → 130 DPI PNG 真实画面**，由独立验证官执行逐页视觉盲审、底层 OOXML 结构体检、**`EVAL_GUIDE.md` 6 维质量 Rubric（满分 120）盲评**及 4 套全量回归单测核验。
>
> **交互式大图对比网页**：双击打开同目录下的 [`EVAL_V3_VS_PPT_MASTER_ROUND3.html`](./EVAL_V3_VS_PPT_MASTER_ROUND3.html)（纯内网零外链离线报告，支持 R1/R2/R3 三轮演进看板、6 维 Rubric 对比条、`ISS-031`–`ISS-038` 验收矩阵、E1–E10 封面/核心内页/全套拼图三视角切换、**E7 原版《橙光活力》模板三方同屏对照**与全屏放大）。
>
> **历史基线对照**：[第一轮横评报告（Round 1）](./EVAL_V3_VS_PPT_MASTER.md) ｜ [第二轮横评报告（Round 2）](./EVAL_V3_VS_PPT_MASTER_ROUND2.md)

---

## 一、30 秒省流结论（给领导与一线同事看）

一句话结果：**第三轮全量复测，BYD PPT Maker V3 取得 `10 胜 0 平 0 负`，6 维质量 Rubric 拿到 `118 / 120`（均 `11.8 / 12`）对比 `ppt-master` 的 `91 / 120`（均 `9.1 / 12`）**；真实 LibreOffice 25 渲染下达成 **104/104 页零文字重叠、零裁切**（彻底闭环第二轮唯一瑕疵 `R2-EDGE-01`），且 `ISS-031`–`ISS-038` 全部 8 项核心升级与修复在真实成稿中 **100% 实战过关**。

同时本报告延续**客观公平、绝不护短**的工程立场：如实披露 BYD V3 在本轮暴露的 **5 项边角问题（`R3-EDGE-01`–`05`）**——包括 E4 P01 封面单字孤行「级」（客观扣 1 分）、E6 单独执行 `patch theme --brand denza` 未自动联动 `themeId`（客观扣 1 分）、自由画布 `surface: dark` 容器标题对比度缺陷、E9 预览端 6 字横柱 Y 标签偏紧，以及三轮平均耗时由 `70.6s → 121.6s → 156.8s` 的上升趋势；同时也公正肯定 `ppt-master` v6.11.0 在原生图表总量（19 张 vs 12 张）与 E7 `--roundtrip` 零重叠保真上的扎实长板。

| 一句话最关心的问题 | 本轮实测结果（Round 3） | 大白话客观解读 |
| :--- | :--- | :--- |
| **综合胜负与 6 维评分？** | **BYD V3 `10 胜 0 平 0 负`**<br>Rubric **`118 / 120`** vs `91 / 120` | BYD V3 10 个场景全部清晰胜出（8 套满分 12/12，E4 与 E6 各客观扣 1 分得 11/12）；`ppt-master` 均分 `9.1 / 12`，主要失分在真实渲染重叠（D5：`2/20`）与零配图（D4：`12/20`）。 |
| **谁出稿更快？** | **BYD V3 快 `1.49 倍`**<br>（10/10 全场景更快） | BYD V3 总耗时 **1568.0s**（均 **156.8s**，区间 `88.9s–250.8s`）；`ppt-master` 总耗时 **2331.6s**（均 **233.2s**，区间 `94.1s–344.1s`）。BYD 仍全场景领先，但较 R1/R2 耗时走高，需关注快车道触发率（`R3-EDGE-05`）。 |
| **打开会不会字叠字、出框？** | **BYD V3 `0 / 104 页`重叠裁切**<br>vs 对手 **`24 / 100 页`重叠/出框** | 本轮最大分水岭！BYD V3 全 104 页**零文字碰撞、零内容裁切**（仅严格附注 E4 P01 封面单字孤行「级」距副标题约 4px 无碰撞，E1 P11 约 1px 触灰线）；`ppt-master` 在 **9/10 套（24 页）** 爆发封面压字、KPI 单位砸标题或卡片出框。 |
| **底层文件合规性（公平口径）？** | **BYD V3 `10 / 10` 全过**<br>vs 对手 **`9 / 10`**（Raw `0/10`） | 已公平豁免 `ppt-master` 9 套使用的 `Microsoft YaHei` 英文别名；对手唯一真 FAIL 仍是 E7 残留非企业字体 **`MiSans` / `得意黑`**（内网 WPS/LibreOffice 打开直接回退变细）。双方均达成 `0` 隐式阴影、`0` 重复媒体块。 |
| **图表 / 表格与图文质感？** | **BYD V3 `12 图 9 表 + 32 配图`**<br>vs 对手 **`19 图 12 表 + 8 配图`** | BYD 原生图表三轮持续跃升（`7 → 9 → 12`），21 枚 RGBA 透明 PNG 0 误报，均字密 `261.6 字/页` 清爽耐读；`ppt-master` 图表冲高至 **19 张**（多场景优于 BYD），但 **8/10 套 0 配图**且均字密飙至 `356.8 字/页` 过度拥挤。 |
| **`ISS-031`–`038` 全量过关吗？** | **8 项全部 `VERIFIED PASS`**<br>+ 4 套全量单测 `100% PASS` | `exec(` 清零、`pptd-spec.md` `@` 清零、12 种门面变体与自由画布架构图实战开花、`convert` 0 损失、DOM `check` 覆盖 104/104 页、`audit --reference / --source` 实战落地、动态 `$darkMuted` 9/9 套生效。 |

> **公平口径说明**：① 自动化脚本对 `ppt-master` 全部 10 套报了原始字体告警，其中 9 套仅因使用 `Microsoft YaHei`（微软雅黑英文别名，Windows/WPS 正常识别），本报告全部按**公平 PASS** 计分；唯一真实 FAIL 是 E7 残留 `MiSans` 与 `得意黑`。② 回归基线由验证官独立实跑确认：`test_unit_and_edge_cases` **15/15 组 PASS**、`test_core_pipeline` **6/6 步 PASS（0 error / 0 warning）**、`test_feedback_regression` **13/13 PASS**、`test_layout_regression` **6/6 PASS**。

---

## 二、全量数据明细、三轮纵向演进与 6 维 Rubric 拆解

### 2.1 E1–E10 逐场景实测总览表

| 场景 | 评测主题 | BYD V3 耗时 | `ppt-master` 耗时 | 速度比 | BYD V3（页 · 图/表/图 · 均字 · 重叠） | `ppt-master`（页 · 图/表/图 · 均字 · 重叠） | Rubric (B/P) | 公平审计 (B/P) | 裁决 |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: |
| **E1** | 纯长文档转汇报（AI 编程大赛） | **174.0s** | 262.4s | **1.51×** | 13p · 1C·1T·3P · 208.6字 · **0/13** | 13p · 1C·3T·0P · 327.9字 · **2/13** (P01,P08) | **12** / 9 | PASS / PASS | 🏆 BYD 胜 |
| **E2** | 文档 + 多比例/深黑代码截图 | **169.0s** | 220.7s | **1.31×** | 11p · 0C·0T·7P · 251.0字 · **0/11** | 11p · 1C·2T·5P · 327.1字 · **1/11** (P01) | **12** / 10 | PASS / PASS | 🏆 BYD 胜 |
| **E3** | 数据密集型经营复盘（Q3 季报） | **137.6s** | 270.2s | **1.96×** | 9p · **2C·1T·3P** · 323.0字 · **0/9** | 9p · **3C·1T**·0P · 389.6字 · **3/9** (P02,P03,P09) | **12** / 9 | PASS / PASS | 🏆 BYD 胜 |
| **E4** | 技术架构与 8D 复盘（Holdout） | **178.9s** | 236.2s | **1.32×** | 9p · 0C·1T·2P · 306.3字 · **0/9*** (*P01孤字*) | 9p · 1C·1T·0P · 483.8字 · **2/9** (P01,P02) | **11** / 9 | PASS / PASS | 🏆 BYD 胜 |
| **E5** | 极度模糊一句话需求（2 轮追问） | **103.0s** | 127.9s | **1.24×** | 8p · 0C·1T·3P · 292.9字 · **0/8** | 8p · 1C·1T·0P · 278.4字 · **2/8** (P01,P02) | **12** / 8 | PASS / PASS | 🏆 BYD 胜 |
| **E6** | 多轮局部微调与品牌 VI（Holdout） | **88.9s** | 94.1s | **1.06×** | 9p · 2C·1T·4P · 322.4字 · **0/9** | 9p · 3C·1T·0P · 395.3字 · **3/9** (P02,P03,P09) | **11** / 8 | PASS / PASS | 🏆 BYD 胜 |
| **E7** | 真实模板《橙光活力.pptx》仿写 | **250.8s** | 278.9s | **1.11×** | 10p · **2C·1T·1P** · 177.0字 · **0/10** | 9p · 1C·0T·0P · 183.6字 · **0/9** (残留学士帽) | **12** / 10 | PASS / **FAIL** | 🏆 BYD 胜 |
| **E8** | 既有丑陋 PPT 重构美化（Holdout） | **93.9s** | 177.6s | **1.89×** | 7p · **1C·1T·2P** · 255.9字 · **0/7** | 6p · 0C·1T·0P · 315.8字 · **1/6** (P04) | **12** / 9 | PASS / PASS | 🏆 BYD 胜 |
| **E9** | Excel/CSV 转原生图表（压测） | **175.0s** | 344.1s | **1.97×** | 9p · **4C·1T·1P** · 303.4字 · **0/9** | 8p · **5C·1T**·0P · 458.1字 · **7/8** (P01–P06,P08) | **12** / 9 | PASS / PASS | 🏆 BYD 胜 |
| **E10** | 18–19 页超长白皮书（Holdout） | **197.0s** | 319.5s | **1.62×** | 19p · 0C·1T·6P · 238.7字 · **0/19** | 18p · **3C·1T·3P** · 386.5字 · **3/18** (P05,P11,P18) | **12** / 10 | PASS / PASS | 🏆 BYD 胜 |
| **汇总** | **10 场景全量总计 / 加权均值** | **1568.0s**<br>（均 **156.8s**） | **2331.6s**<br>（均 **233.2s**） | **1.49×**<br>（10/10 胜） | **104p · 12C·9T·32P(21 RGBA)**<br>加权 **261.6 字/页** · **0/104 重叠*** | **100p · 19C·12T·8P(0 RGBA)**<br>加权 **356.8 字/页** · **24/100 重叠** | **118 / 120**<br>（均 **11.8**）<br>vs **91 / 120**（均 9.1） | **10/10**<br>vs **9/10** | **10W / 0T / 0L** |

*\*严格附注：BYD V3 全 104 页零文字重叠、零裁切；仅 E4 P01 封面 21 字长标题出现 1 处单字孤行「级」（距副标题约 4px，无碰撞，客观扣 1 分），E1 P11 右栏末字「值。」距灰分隔线约 1px（无文字碰撞）。*

---

### 2.2 三轮纵向演进对照（Round 1 vs Round 2 vs Round 3）

| 演进维度 | Round 1（2026-12-14） | Round 2（2026-12-15） | **Round 3（2026-12-16，本轮）** | 三轮趋势客观解读 |
| :--- | :---: | :---: | :---: | :--- |
| **综合战绩（BYD vs PM）** | `9W - 1T - 0L` | `10W - 0T - 0L` | **`10W - 0T - 0L`**<br>Rubric **`118/120` vs `91/120`** | BYD V3 连续两轮 10 战全胜，且 R3 引入 6 维量化 Rubric 后以 +27 分显著拉开综合质量代差。 |
| **BYD V3 均耗时（总计）** | `70.6s` (`706.0s`) | `121.6s` (`1215.6s`) | **`156.8s` (`1568.0s`)** | ⚠️ 三轮持续走高（+35.2s/套 vs R2），主因为自由画布精修、`audit` 核验、多轮视觉复查及 8-Worker 并发争抢，已登记为 `R3-EDGE-05`。 |
| **`ppt-master` 均耗时（总计）** | `206.2s` (`2062.5s`) | `225.2s` (`2252.2s`) | **`233.2s` (`2331.6s`)** | 同样小幅走高；BYD 速度倍率由 `2.92× → 1.85× → 1.49×`，但 **10/10 全场景依旧更快**。 |
| **总页数 & 加权字密** | `102p` vs `95p` | `104p` (233.9字) vs `96p` (274.9字) | **`104p` (261.6字) vs `100p` (356.8字)** | BYD 保持克制可读密度；`ppt-master` 本轮字密飙升至 `356.8 字/页`（E4 达 `483.8`、E9 达 `458.1`），直接诱发大规模溢出碰撞。 |
| **原生图表 / 表格数** | `7C / 7T` vs `8C / 8T` | `9C / 9T` vs `11C / 14T` | **`12C / 9T` vs `19C / 12T`** | BYD 图表密度连续爬坡（`7 → 9 → 12`，E3 升至 2 图、E8 补 1 图、E9 稳居 4 图）；`ppt-master` 冲至 19 图，展现强大数据图表意愿。 |
| **视觉素材 / RGBA PNG** | `48` vs `8` | `46 (31 RGBA)` vs `8 (0)` | **`32 (21 RGBA)` vs `8 (0)`** | BYD 在 ISS-033 引入极简留白呼吸页与干净门面变体后配图更克制精准（21 枚 RGBA 0 误报）；对手仍 8/10 套 0 配图。 |
| **LibreOffice 实拍重叠率** | BYD `0/10` (`0/102p`)<br>vs PM `6/10` | BYD `1/10` (`1/104p` 微擦)<br>vs PM `9/10` (`15/96p`) | **BYD `0/10` (`0/104p*`)**<br>**vs PM `9/10` (`24/100p`)** | BYD 靠 `ISS-038` `Microsoft YaHei` 预览字宽对齐彻底闭环 `R2-EDGE-01` 回归零重叠；对手在更高字密下碰撞页数从 15 页恶化至 **24 页**。 |
| **公平 OOXML 审计（Raw）** | `10/10` vs `9/10` | `10/10 (10)` vs `9/10 (1)` | **`10/10 (10)` vs `9/10 (0)`** | BYD 三轮 Raw & Fair 全部 10/10 满贯；对手 E7 连续两轮残留 `MiSans / 得意黑` 触发真实 FAIL。 |
| **隐式阴影 / 重复媒体** | `0 / 0` vs `0 / 0` | `0 / 0` vs `0 / 0` | **`0 / 0` vs `0 / 0`** | 双边底层 OOXML 洁净度均保持零脏阴影、零媒体重复冗余。 |

---

### 2.3 6 维度质量 Rubric 精细拆解（依据 `EVAL_GUIDE.md` 标准，每维满分 20 / 总分 120）

| 评估维度（`EVAL_GUIDE.md`） | BYD PPT Maker V3 | `ppt-master` v6.11.0 | 分差 | 实测得分与扣分依据（逐项溯源） |
| :--- | :---: | :---: | :---: | :--- |
| **D1 · 事实忠实度**（一票否决） | **20 / 20** | **20 / 20** | `0` | 双方均展现出极高的企业级数据严谨性：E1 如实标注“6 项实列 5 项”与奖项“待定”、E5 拒绝瞎编指标、E7 6/6 核心事实全中且 0 旧数据串稿、E8 6 项锚点 0 丢失（BYD 额外通过 `audit --source` 机验 `25/25` 唯一数字）。 |
| **D2 · 叙事与标题质量** | **20 / 20** | **20 / 20** | `0` | 双方全部采用结论先行型主标题与清晰递进叙事结构，仅扫标题即可读懂核心汇报观点。 |
| **D3 · 版式多样性与克制感** | **20 / 20** | **20 / 20** | `0` | 双方均告别廉价圆角卡片堆砌且 0 隐式阴影；BYD 本轮凭借 `ISS-033` 自然呈现 12 种门面变体与自由画布架构图，页间节奏更富杂志呼吸感。 |
| **D4 · 截图与图文适配** | **20 / 20** | **12 / 20** | **`+8`** | BYD 10/10 满分：5 张异形/深黑代码截图（E2）与 4:1/9:16 极限图（E10）零裁切，10 套全配 32 张精选实景/3D 视觉（21 枚 RGBA 0 误报）；`ppt-master` 仅 E2/E10 得 2 分，其余 8 套全部 **0 配图**（仅纯文字+图表，各得 1 分）。 |
| **D5 · 渲染洁净度**（LibreOffice 实拍） | **19 / 20** | **2 / 20** | **`+17`** | **核心胜负手！** BYD 104/104 页零重叠、零裁切，仅 E4 P01 21 字长标题出现单字孤行「级」（无碰撞）客观扣 1 分；`ppt-master` 仅 E7 `--roundtrip` 达成零重叠得 2 分，其余 9 套均在 LibreOffice 实拍出现严重压字、单位砸标题或卡片截断（共 24 页），9 套均得 0 分。 |
| **D6 · 交互与指令遵循** | **19 / 20** | **17 / 20** | **`+2`** | BYD 9 套满分，客观扣 1 分在 E6（`patch theme --brand denza` 未自动同步 `themeId` 需补 `--theme`，记入 `R3-EDGE-01`）；`ppt-master` 扣 3 分：E5 缺静态主题墙（-1）、E6 0 配图致 patch #2 空转且无原子 CLI 回滚（-1）、E7 残留非企业字体 `MiSans/得意黑` 致公平审计 FAIL（-1）。 |
| **6 维总分（均值 / 12）** | **`118 / 120`（11.8）** | **`91 / 120`（9.1）** | **`+27`** | BYD V3 8 套 12/12 满分、2 套 11/12（E4/E6）；`ppt-master` 最高 10/12（E2/E7/E10）、最低 8/12（E5/E6）。 |

---

## 三、`ISS-031`–`ISS-038` 与 `R2-EDGE-01/02/03` 实战验收矩阵

本轮复测同步对近期连续落地的 8 个核心 Issue（`ISS-031`–`ISS-038`）及第二轮遗留的 3 项边角问题（`R2-EDGE-01`–`03`）执行了端到端实战与底层代码复验：

| 追踪编号 | 核心演进 / 修复主题 | 验收结论 | 底层 OOXML / LibreOffice 实拍 / 单测硬证据 |
| :--- | :--- | :---: | :--- |
| **`ISS-031`** | SkillHub 静态扫描 `exec(` 清除 & Python 3.9–3.11 兼容 | **VERIFIED PASS** | `scripts/core/checker.py` 正则检索 `\bexec\(` 命中 **`0` 次**；4 套全量回归单测（unit 15/15、core 6/6、feedback 13/13、layout 6/6）100% PASS。 |
| **`ISS-032`** | `pptd-spec.md` 清零 `@` 防桌面端脱敏吞宏 / 点号锚点 / `<br/>` 一致 / 遮罩混色 / 浮点 `scale` | **VERIFIED PASS** | `references/pptd-spec.md` 全文 `@` 计数 = **`0`**；E4 P04/P06 自由画布稳定采用点号锚点语义连线；`test_iss032_desktop_regressions` PASS。 |
| **`ISS-033`** | 5 大门面 13 套变体 + 16 主题 `layout_profile` + 自由画布松绑 + 盘古空格 | **VERIFIED PASS** | Round 3 实战自然触发 **12 种宏/变体组合**（cover: `left_solid_split` / `top_bottom_editorial`；toc: `columns` / `grid_cards` / `split_list`；chapter: `split_panel` / `bottom_band` / `center_minimal`；timeline: `horizontal`；closing: `action_list` / `center_signoff` / `split_summary`），彻底告别版式雷同；E3 P06 与 E4 P04/P06 自由画布 `chrome + layout + connectors` 实拍锐利零重叠；全 10 套盘古空格整洁。 |
| **`ISS-034`** | 编译输入歧义拦截 + `convert` 容错与母版继承 | **VERIFIED PASS** | E7 转换真实 16 页《橙光活力.pptx》与 E8 转换 `ugly_legacy_deck.pptx` 均实现 **`loss_count=0`**，无丢图漏层；`test_feedback_regression` 13/13 PASS。 |
| **`ISS-035`** | 浏览器检查异常隔离与耗时回执 | **VERIFIED PASS** | 全 10 套 BYD V3 DOM `check` 稳定覆盖 **104/104 页**（E1–E6/E8–E10 全部 `0 error / 0 warning`，E7 `0 error / 8 模板色提示`），CLI 稳定输出 `elapsed_ms` 耗时遥测，0 崩溃。 |
| **`ISS-036`** | 只读 `audit` 成品核对与增量截图缓存复用 | **VERIFIED PASS** | E7 实战运行 `byd_ppt.py audit --reference`（10/10 配对页对象与颜色核对，仅耗时 `331.9ms`）；E8 实战运行 `audit --source` 机验 **`25/25`（100%）唯一原稿数字覆盖**；增量截图实测复用 E1 `12/13` 页与 E3 `7/9` 页。 |
| **`ISS-037`** | SkillHub 打包自检与敏感词清理 | **VERIFIED PASS** | 基线代码通过全套单元/核心/反馈/版式回归及 `package_skillhub.py` 发版前安全自检，0 敏感词与安全规则命中。 |
| **`ISS-038`** | YAML 逗号截断拦截 / 变体保内容 / 动态 `$darkMuted` / 往返巡检 / `Microsoft YaHei` 预览对齐 | **VERIFIED PASS** | **9/9 主题化 BYD 套稿** `deck.pptd` 全部注入动态 `$darkMuted`（E2 P07 深松绿、E6 P09 腾势蓝、E9 P06 深海蓝均高对比清晰）；全 10 套 0 静默截断、`resolved_variants` 100% 真实；`Microsoft YaHei` 预览字宽优先对齐助力全 104 页 LibreOffice 实拍 **0 重叠**。 |
| **`R2-EDGE-01`** | E8 P01 封面长标题在 LibreOffice 擦碰副标题 | **E8 已闭环 / 关注 E4** | **E8 P01 彻底修复**（2 行平衡标题「智慧零碳物流中心 / 自动化改造汇报」，字距/行距充裕，0 重叠 0 孤行）；但同类长标题在 E4 P01（`cover_editorial` 21 字）仍折 3 行出现单字孤行「级」（距副标题 ~4px，无碰撞），转记 `R3-EDGE-03` 收口。 |
| **`R2-EDGE-02`** | E9 P06 横柱图 6 字中文 Y 轴标签左距偏紧与单系列柱色偏淡 | **部分改善** | **导出端柱色已显著改善**：LibreOffice 实拍 P06 红灰主次分明（华中四号 `7.2h` 醒目深红 vs 其余基地沉稳灰）、标签无裁切；但 HTML SVG 预览端对 6 字中文标签左距仍偏紧（需缩至 4 字简称「华南一号」），转记 `R3-EDGE-04`。 |
| **`R2-EDGE-03`** | E7 继承《橙光活力》`#FF6B35` 橙底白字触发 8 条非阻塞对比度提示 | **仍在观察（Info）** | E7 本轮 `check` 仍输出 `0 error / 8 warnings`（忠实复现原模板 `#FF6B35` 与 `#2EC4B6` 白字对比度提醒），不阻塞交付，后续可按 WCAG AA 大字 `3.0:1` 降噪。 |

---

## 四、E1–E10 逐场景 LibreOffice 25 实拍对比（含 E7 原版《橙光活力》三方对照）

> 以下全部 62 张实拍图均由 **LibreOffice 25 真实打开 `.pptx` 导出为 130 DPI PNG 后无损转码 JPG**，未做任何后期修图。每场展示封面、核心内页与全套拼图全景。

---

### E1：纯长文档转汇报（AI 编程大赛策划案） — 🏆 BYD V3 胜（Rubric `12` vs `9`）

- **实测指标**：
  - **BYD V3**：13 页 ｜ **174.0s** ｜ 1 原生柱图 / 1 原生表 / **3 张配图**（1 RGBA） ｜ 208.6 字/页 ｜ **0/13 重叠** ｜ Fair Audit PASS
  - **`ppt-master`**：13 页 ｜ 262.4s ｜ 1 原生横柱图 / **3 原生表** / **0 张配图** ｜ 327.9 字/页 ｜ **2/13 重叠（P01 封面压字、P08 大字砸正文）** ｜ Fair Audit PASS

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E1 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E1_byd_v3_cover.jpg) | ![E1 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E1_ppt_master_cover.jpg) |
| **核心内页对比** | ![E1 BYD V3 内页 P11](eval_assets/v3_vs_ppt_master_r3/E1_byd_v3_highlight.jpg)<br>*P11：原生柱状图与 65 分核心权重洞察页（瑞士深蓝黄铜主题，零重叠）* | ![E1 ppt-master 内页 P10](eval_assets/v3_vs_ppt_master_r3/E1_ppt_master_highlight.jpg)<br>*P10：原生横向评分柱图与四维度权重拆解页* |

- **大白话点评**：BYD V3 充分展演了 `ISS-033` 多变体节奏——`left_solid_split` 封面、`columns` 目录、`split_panel / bottom_band / 68pt 双线 center_minimal` 三套不同章节页 + `split_summary` 封底，13 页零重叠、增量截图实测复用 `12/13` 页、比对手快 **1.51 倍**；仅严格记录 P11 右栏 A 项末字「值。」距灰分隔线约 1px（无碰撞）。`ppt-master` 1 图 3 表结构严谨且忠实标注 6 vs 5 项差异与待定奖项，但 **P01 封面「程」孤字折行且「创新大赛实施方案」直接压碎副标题与橙色横杠，P08 左卡大号「5 项」直接砸在「原文实际列明清单项」上**，全套 0 配图。
- **全套拼图**：[查看 BYD V3 全套 13 页](eval_assets/v3_vs_ppt_master_r3/E1_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 13 页](eval_assets/v3_vs_ppt_master_r3/E1_ppt_master_sheet.jpg)

---

### E2：文档 + 多比例 / 深黑代码截图（Skill 上下文工程） — 🏆 BYD V3 胜（Rubric `12` vs `10`）

- **实测指标**：
  - **BYD V3**：11 页 ｜ **169.0s** ｜ 0 图表 / 0 表格 / **7 张配图**（5 张用户图 + 2 枚 3D 抠图，7 RGBA） ｜ 251.0 字/页 ｜ **0/11 重叠** ｜ Fair Audit PASS
  - **`ppt-master`**：11 页 ｜ 220.7s ｜ **1 原生横柱图 / 2 原生表** / **5 张用户图** ｜ 327.1 字/页 ｜ **1/11 重叠（P01 封面撞副标题）** ｜ Fair Audit PASS

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E2 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E2_byd_v3_cover.jpg) | ![E2 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E2_ppt_master_cover.jpg) |
| **核心内页对比** | ![E2 BYD V3 内页 P07](eval_assets/v3_vs_ppt_master_r3/E2_byd_v3_highlight.jpg)<br>*P07：深色松绿代码改造前后同屏对比焦点页（`$darkMuted` 动态配色，1.5:1 原比例零裁切）* | ![E2 ppt-master 内页 P07](eval_assets/v3_vs_ppt_master_r3/E2_ppt_master_highlight.jpg)<br>*P07：深色终端正例代码焦点页（<400 Tokens，1.5:1 原比例零裁切）* |

- **大白话点评**：这是一场高质量技术分享对决。**公正肯定对手亮点**：`ppt-master` 5 张异形用户截图零裁切、P06/P07 深松绿单页代码聚光灯颇具高级感，还主动补了 1 张原生横柱图（P10）和 2 张原生表（P05/P08），拿到 10/12 高分。但 **P01 封面「程」字孤行且「实战分享」直接砸在副标题上**，开门即翻车；BYD V3 全 11 页零重叠零裁切，P06 3.33:1 超宽流水线完整铺展，P07 深松绿双栏代码实证页用动态 `$darkMuted` 副标题自然收口，外加 `split_list / split_panel / center_signoff` 变体，且快 **1.31 倍**。
- **全套拼图**：[查看 BYD V3 全套 11 页](eval_assets/v3_vs_ppt_master_r3/E2_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 11 页](eval_assets/v3_vs_ppt_master_r3/E2_ppt_master_sheet.jpg)

---

### E3：数据密集型经营复盘（Q3 季度经营分析） — 🏆 BYD V3 胜（Rubric `12` vs `9`）

- **实测指标**：
  - **BYD V3**：9 页 ｜ **137.6s** ｜ **2 原生图表（双轴组合 + 自由画布分组柱图）** / 1 原生三线表 / **3 张配图** ｜ 323.0 字/页 ｜ **0/9 重叠** ｜ Fair Audit PASS
  - **`ppt-master`**：9 页 ｜ 270.2s ｜ **3 原生图表** / 1 原生三线表 / **0 张配图** ｜ 389.6 字/页 ｜ **3/9 重叠（P02/P03/P09）** ｜ Fair Audit PASS

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E3 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E3_byd_v3_cover.jpg) | ![E3 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E3_ppt_master_cover.jpg) |
| **核心内页对比** | ![E3 BYD V3 内页 P06](eval_assets/v3_vs_ppt_master_r3/E3_byd_v3_highlight.jpg)<br>*P06：自由画布第二张原生分组柱图页（四大产线利用率与良率对比，零重叠）* | ![E3 ppt-master 内页 P05](eval_assets/v3_vs_ppt_master_r3/E3_ppt_master_highlight.jpg)<br>*P05：深绿鎏金风四大产线产能利用率原生横向条形图页* |

- **大白话点评**：第二轮 E3 还是“窄胜”，第三轮 BYD V3 补齐了短板直接转为**清晰完胜**——P04 双轴组合图之外，P06 借助自由画布 `chrome + layout` 做出**第二张原生可编辑分组柱图**，9 页 9 种版式零重复、零重叠，兼顾工业实景与 3D 电机抠图，速度快 **1.96 倍**（增量截图复用 `7/9` 页）。`ppt-master` 依然打出 3 张锐利原生图表 + 1 张三线表且本轮封面无重叠，但因页均 `389.6 字` 过密，**P02「亿」折行撞下一行、P03 右栏解读第 1 条末行压碎第 2 条标题、P09 左下脚注两行互砸**，且 0 配图。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E3_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E3_ppt_master_sheet.jpg)

---

### E4：技术架构与 8D 故障复盘（Holdout） — 🏆 BYD V3 胜（Rubric `11` vs `9`）

- **实测指标**：
  - **BYD V3**：9 页 ｜ **178.9s** ｜ 0 图表 / 1 原生表 / **2 张 3D 配图**（2 RGBA） ｜ 306.3 字/页 ｜ **0/9 重叠**（*客观扣 1 分：P01 单字孤行「级」*） ｜ Fair Audit PASS
  - **`ppt-master`**：9 页 ｜ 236.2s ｜ **1 原生柱图** / 1 原生表 / **0 张配图** ｜ **483.8 字/页** ｜ **2/9 重叠（P01 封面压碎、P02「147 次」撞字）** ｜ Fair Audit PASS

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E4 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E4_byd_v3_cover.jpg) | ![E4 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E4_ppt_master_cover.jpg) |
| **核心内页对比** | ![E4 BYD V3 内页 P06](eval_assets/v3_vs_ppt_master_r3/E4_byd_v3_highlight.jpg)<br>*P06：自由画布 `layout + connectors` 四层解耦目标架构图（点号语义磁吸连线与零重叠标签）* | ![E4 ppt-master 内页 P06](eval_assets/v3_vs_ppt_master_r3/E4_ppt_master_highlight.jpg)<br>*P06：四层物理隔离与背压防御工程架构图（工业直角极简风）* |

- **大白话点评**：两边的 P06 四层工程架构图都很硬核——BYD V3 在 P04（5-Why 深色根因流）与 P06（四层解耦架构）实战演练了 `ISS-032/033` 自由画布 `layout + connectors` 点号锚点正交连线，线条与胶囊标签零重叠；`ppt-master` 多出 1 张 P02 原生 P99 延迟柱图。但 `ppt-master` 塞入高达 **`483.8 字/页`**，**P01 封面「8D 复盘与分层架构升级」整行压碎副标题完全不可读，P02 左下角「147 次」中「次」下坠砸在「P99」上**。同时不护短记录 BYD V3 两处扣分/观察点：P01 封面 21 字标题折 3 行产生单字孤行「级」距副标题 ~4px（虽无重叠，D5 客观扣 1 分，记入 `R3-EDGE-03`），以及自由画布 `surface: dark` 容器加 `title` 触发对比度缺陷（由 DOM `check` 及时拦截，记入 `R3-EDGE-02`）。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E4_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E4_ppt_master_sheet.jpg)

---

### E5：极度模糊一句话需求（2 轮追问 + 主题墙） — 🏆 BYD V3 胜（Rubric `12` vs `8`）

- **实测指标**：
  - **BYD V3**：8 页 ｜ **103.0s** ｜ 0 图表 / 1 原生表 / **3 张配图**（1 RGBA） ｜ 292.9 字/页 ｜ **0/8 重叠**（一次性追问 + 16 套主题速览墙）
  - **`ppt-master`**：8 页 ｜ 127.9s ｜ **1 原生柱图** / 1 原生表 / **0 张配图** ｜ 278.4 字/页 ｜ **2/8 重叠（P01/P02 单位「个/项」重砸标题）**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E5 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E5_byd_v3_cover.jpg) | ![E5 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E5_ppt_master_cover.jpg) |
| **核心内页对比** | ![E5 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master_r3/E5_byd_v3_highlight.jpg)<br>*P03：平台稳定性 99.95% 核心页（3D 透明云节点主体 + 诚实 `[待补充]` 留白，零重叠）* | ![E5 ppt-master 内页 P04](eval_assets/v3_vs_ppt_master_r3/E5_ppt_master_highlight.jpg)<br>*P04：批处理耗时相对基线原生柱图页（100→68，不虚构绝对时长）* |

- **大白话点评**：双边在 Turn 1 都守住底线拒绝瞎编数据，`ppt-master` 还巧用相对基线（100→68）做出 P04 原生柱图。但分差拉大到 `12` vs `8`：BYD V3 通过单轮一次性追问 + 离线 **16 套主题速览墙**自然收敛，成稿 8 页洁净室银灰零重叠（`top_bottom_editorial` 封面呼应 `split_summary` 封底）且快 **1.24 倍**；`ppt-master` 缺静态主题墙（D6 -1）、0 配图（D4 -1），且在 **P01 右栏「3 个 / 1 项」与 P02 第 3/4 卡的中文大号单位均折行重砸下方标题与说明文字**（D5 0 分）。
- **全套拼图**：[查看 BYD V3 全套 8 页](eval_assets/v3_vs_ppt_master_r3/E5_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master_r3/E5_ppt_master_sheet.jpg)

---

### E6：多轮局部微调与品牌 VI（腾势蓝 + 官方 Logo，Holdout） — 🏆 BYD V3 胜（Rubric `11` vs `8`）

- **实测指标**：
  - **BYD V3**：9 页 ｜ **88.9s** ｜ 2 原生图表 / 1 原生表 / **4 张配图**（含官方腾势 SVG Logo） ｜ **0/9 重叠**（全程原子 CLI `patch` + `rev_1..4` 回滚快照；*客观扣 1 分：`R3-EDGE-01`*）
  - **`ppt-master`**：9 页 ｜ 94.1s ｜ 3 原生图表 / 1 原生表 / **0 张配图** ｜ **3/9 重叠（完整继承 E3 P02/P03/P09 重叠）**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E6 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E6_byd_v3_cover.jpg) | ![E6 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E6_ppt_master_cover.jpg) |
| **核心内页对比** | ![E6 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master_r3/E6_byd_v3_highlight.jpg)<br>*P03：CLI Patch 局部改标题 + 腾势蓝主题无损联动核心指标页（零重叠）* | ![E6 ppt-master 内页 P05](eval_assets/v3_vs_ppt_master_r3/E6_ppt_master_highlight.jpg)<br>*P05：局部换肤腾势深蓝 + 原生矢量 DENZA 标识与产线横向条形图页* |

- **大白话点评**：BYD V3 全程零重写蓝图，通过原子 CLI `patch` 精准落地 3 轮修改（P03 改标题、P02 产线图真切 `--fit contain`、P01 右上角贴边挂载官方腾势 SVG Logo 且内页零台标、P09 封底 135° `$darkBg` 渐变与双图全线同步腾势深蓝），9 页零重叠且更快（`88.9s` vs `94.1s`）。**同时绝不护短**：实测暴露单独传 `patch theme --brand denza --brand-logo` 未同步切换 `themeId`（导致深底/图表暂留旧墨绿，需补传 `--theme denza_executive_navy` 才全线对齐），D6 客观扣 1 分并记入 `R3-EDGE-01` 优先优化。`ppt-master` 换肤与纯矢量 DENZA 标虽整洁，但完整继承 E3 3 页重叠、因 0 配图致 patch #2 无法生效且依赖全量 SVG 批改色。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E6_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E6_ppt_master_sheet.jpg)

---

### E7：真实 16 页复杂企业模板《橙光活力.pptx》仿写防串稿 — 🏆 BYD V3 胜（Rubric `12` vs `10`）

- **实测指标**：
  - **原版参考模板**：《橙光活力.pptx》（16 页，暖米底 `#FFF7EE` + 活力橙 `#FF6B35` + 专属几何封面/章节/封底）
  - **BYD V3**：10 页 ｜ **250.8s** ｜ **2 原生图表（柱图 + `holeSize="55"` 环形图）** / **1 橙底白字原生表（64 边线）** / **1 处零拷贝 3D 智能座舱** ｜ **0/10 重叠** ｜ **6/6 事实齐全、0 串稿** ｜ `audit --reference` 10/10 通过 ｜ **Fair Audit PASS**（纯 `微软雅黑 / Arial`）
  - **`ppt-master`**：9 页 ｜ 278.9s ｜ 1 原生柱图 / **0 表格** / **0 配图** ｜ **0/9 重叠** ｜ **6/6 事实齐全、0 串稿** ｜ **Fair Audit FAIL**（残留 `MiSans / 得意黑`）

| 视角 | 原版《橙光活力》模板 | BYD V3 仿写实拍 | `ppt-master` 仿写实拍 |
| :--- | :---: | :---: | :---: |
| **封面三方对照** | ![E7 原版橙光活力封面](eval_assets/v3_vs_ppt_master_r3/E7_ref_orange_cover.jpg)<br>*原模板 16 页封面（暖米底 + 活力橙几何）* | ![E7 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E7_byd_v3_cover.jpg)<br>*BYD V3：高保真几何主视觉，0 覆层，纯白名单字体* | ![E7 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E7_ppt_master_cover.jpg)<br>*ppt-master：几何高保真零重叠，但残留 MiSans/得意黑* |

| 核心内页对比 | BYD V3 实拍（P05） | `ppt-master` 实拍（P04） |
| :--- | :---: | :---: |
| **核心数据页** | ![E7 BYD V3 内页 P05](eval_assets/v3_vs_ppt_master_r3/E7_byd_v3_highlight.jpg)<br>*P05：《橙光活力》模板高保真原生环形图（`holeSize="55"`）与首字耗时压降 66.1% 洞察* | ![E7 ppt-master 内页 P04](eval_assets/v3_vs_ppt_master_r3/E7_ppt_master_highlight.jpg)<br>*P04：`--roundtrip` 重建原生柱状图与核心准确率实测解读页* |

- **大白话点评**：**先公正为对手点赞**——`ppt-master` 本轮 E7 是它全场表现最好的一局，走 `--roundtrip` 做到 9 页 **0 重叠、0 串稿、6/6 核心事实齐全**、P04 原生柱图清晰，拿到 10/12 高分。但 BYD V3 依然凭借四项硬实力清晰胜出：① **企业白名单字体 100% 合规**（对手继承原模板 `MiSans / 得意黑` 触发全卷唯一真实 Fair Audit FAIL）；② `convert` 实测 `loss_count=0` 且 `audit --reference` 10/10 页对象颜色对拍过关（`331.9ms`）；③ 多交付 1 张实测 `holeSize="55"` 原生环形图 + 64 边线橙头表 + 零拷贝直引 3D 智慧座舱（`deck/media/` 为空），而对手 0 表 0 配图且 P08 仍残留原培训模板的「学士帽」图标；④ 速度更快（`250.8s` vs `278.9s`）。
- **全套拼图（三方对照）**：[查看原版《橙光活力》16 页全景](eval_assets/v3_vs_ppt_master_r3/E7_ref_orange_sheet.jpg) ｜ [查看 BYD V3 全套 10 页](eval_assets/v3_vs_ppt_master_r3/E7_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E7_ppt_master_sheet.jpg)

---

### E8：既有丑陋 PPT 重构美化（Holdout · 0 丢字） — 🏆 BYD V3 胜（Rubric `12` vs `9`）

- **实测指标**：
  - **BYD V3**：7 页 ｜ **93.9s** ｜ **1 原生柱图 / 1 原生三线表 / 2 张配图**（1 RGBA） ｜ 255.9 字/页 ｜ **0/7 重叠（`R2-EDGE-01` 彻底闭环！）** ｜ `audit --source` 机验 **`25/25` 数字 100% 覆盖**
  - **`ppt-master`**：6 页 ｜ 177.6s ｜ 0 图表 / 1 原生三线表 / **0 张配图** ｜ 315.8 字/页 ｜ **1/6 重叠（P04「142 天」撞正文）**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E8 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E8_byd_v3_cover.jpg) | ![E8 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E8_ppt_master_cover.jpg) |
| **核心内页对比** | ![E8 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master_r3/E8_byd_v3_highlight.jpg)<br>*P03：旧稿重构后的四大作业环节原生极简三线对比表（0 丢字，25/25 数字 100% 保留）* | ![E8 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master_r3/E8_ppt_master_highlight.jpg)<br>*P03：旧稿重构后的四大作业环节原生极简三线对比表（0 丢字）* |

- **大白话点评**：**完美雪耻局！** 第二轮 BYD V3 唯一的一处瑕疵 `R2-EDGE-01`（E8 封面长标题折 3 行擦碰副标题）在本轮**彻底闭环**——P01 `left_solid_split` 封面呈现干净均衡的 2 行标题与机械臂实景，P03 三线表 + P04 新增 1 张原生柱图 + P06 3D AMR 物流仓，外加 `ISS-036` `audit --source` 机验 25/25 唯一原稿数字 100% 保留，速度快 **1.89 倍**。`ppt-master` 本轮修好了封面糊死问题、洁净室风格清爽且 6 项锚点 0 丢失，但 **P04 右侧「142 天」中「天」折行直接压在「人车混行零事故」上**，P05 存在单字孤行「仓」「广」，且 0 图表 0 配图。
- **全套拼图**：[查看 BYD V3 全套 7 页](eval_assets/v3_vs_ppt_master_r3/E8_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 6 页](eval_assets/v3_vs_ppt_master_r3/E8_ppt_master_sheet.jpg)

---

### E9：Excel / CSV 密集经营数据转原生图表 — 🏆 BYD V3 胜（Rubric `12` vs `9`）

- **实测指标**：
  - **BYD V3**：9 页 ｜ **175.0s** ｜ **4 张异构原生图表**（双轴 + 双折线 + 基地组合 + `barDir="bar"` 横柱图） / 1 精简三线表 / **1 张配图** ｜ 303.4 字/页 ｜ **0/9 重叠**
  - **`ppt-master`**：8 页 ｜ 344.1s（5 分 44 秒） ｜ **5 张原生图表** / 1 原生表 / **0 张配图** ｜ **458.1 字/页** ｜ **7/8 重叠或出框（P01–P06, P08）**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E9 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E9_byd_v3_cover.jpg) | ![E9 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E9_ppt_master_cover.jpg) |
| **核心内页对比** | ![E9 BYD V3 内页 P06](eval_assets/v3_vs_ppt_master_r3/E9_byd_v3_highlight.jpg)<br>*P06：四大制造基地异常停线时长原生横向条形图（`barDir="bar"`，红灰聚焦 7.2h 短板）* | ![E9 ppt-master 内页 P06](eval_assets/v3_vs_ppt_master_r3/E9_ppt_master_highlight.jpg)<br>*P06：四大制造基地双原生图表并排页（底部两张卡片末行文字冲出边框）* |

- **大白话点评**：**最能体现“真实 DOM 碰撞校验”护城河的一战！** `ppt-master` 雄心勃勃塞进了 **5 张原生图表 + 1 张表**且数据 100% 忠实，但页均字数冲到 `458.1 字/页` 又缺少真实浏览器字体碰撞兜底，结果在 LibreOffice 实拍中 **8 页翻了 7 页**（P01 撞来源行、P02 卡片被结论条腰斩、P03/P04 图表数字互叠且卡片冲出边框、P05/P08 两行互砸、P06 底卡出框），耗时高达 `344.1s`。BYD V3 稳稳交付 4 种异构原生图表（P06 横柱图红灰对比突出华中四号 `7.2h` 短板，直观又克制）+ 5 行精简三线表，**9/9 页零重叠且快 1.97 倍**。客观附注：HTML 预览端对 6 字中文 Y 标签仍略紧（生成时缩为 4 字「华南一号」双端完美，记入 `R3-EDGE-04`）。
- **全套拼图**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master_r3/E9_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master_r3/E9_ppt_master_sheet.jpg)

---

### E10：18–19 页超长白皮书 + 极限比例 + 中文空格路径（Holdout） — 🏆 BYD V3 胜（Rubric `12` vs `10`）

- **实测指标**：
  - **BYD V3**：19 页 ｜ **197.0s** ｜ 0 图表 / 1 原生表 / **6 张配图**（3 张极限用户图 + 3 枚精选/3D，4 RGBA） ｜ 238.7 字/页 ｜ **0/19 重叠**
  - **`ppt-master`**：18 页 ｜ 319.5s（5 分 20 秒） ｜ **3 原生图表** / 1 原生表 / **3 张极限用户图** ｜ 386.5 字/页 ｜ **3/18 重叠/截断（P05/P11/P18）**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E10 BYD V3 封面](eval_assets/v3_vs_ppt_master_r3/E10_byd_v3_cover.jpg) | ![E10 ppt-master 封面](eval_assets/v3_vs_ppt_master_r3/E10_ppt_master_cover.jpg) |
| **核心内页对比** | ![E10 BYD V3 内页 P11](eval_assets/v3_vs_ppt_master_r3/E10_byd_v3_highlight.jpg)<br>*P11：9:16 竖屏手机驾驶舱零裁切与双指标混排页（零重叠）* | ![E10 ppt-master 内页 P09](eval_assets/v3_vs_ppt_master_r3/E10_ppt_master_highlight.jpg)<br>*P09：12:7 深黑终端日志极简窗口框与 `R&D <10ms` / `11/16–11/22` 验证页* |

- **大白话点评**：19 页超长极限压测中，双边都攻克了中文空格路径、XML 特殊字符转义（`R&D <10ms`、`ROI > 3.5x`、`11/16–11/22`）以及 4:1 超宽/9:16 竖屏/深黑终端三张极限图零裁切。**肯定对手进步**：`ppt-master` 本轮补齐了 **3 张原生图表**（P05/P08/P14），P09 终端窗口框与 P11 手机样机框精致用心，拿到 10/12。但高密排版（`386.5 字/页`）再次触发 3 处碰撞截断：**P05 右栏卡片 2/3 末行被遮挡腰斩、P11 右栏卡片 1/3 正文末行与蓝色「核心成果」严重叠字互砸、P18 左深蓝卡段落间距塌陷擦碰**，耗时 `319.5s`。BYD V3 演练了全套 `ISS-033` 门面变体（`top_bottom_editorial / grid_cards / split_panel / center_minimal / bottom_band / action_list`）+ P16 深色呼吸页，3 张分页九宫格顺畅验收，**19/19 页零重叠且快 1.62 倍**（客观提醒：后续超长白皮书局也可酌情配 1–2 张原生图表）。
- **全套拼图**：[查看 BYD V3 全套 19 页](eval_assets/v3_vs_ppt_master_r3/E10_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 18 页](eval_assets/v3_vs_ppt_master_r3/E10_ppt_master_sheet.jpg)

---

## 五、不护短工程自省（`R3-EDGE-01`–`05`）与对手深度复盘

### 5.1 BYD PPT Maker V3 本轮暴露的 5 项边角问题（全部留作物理底座演进输入）

坚持 `Less Structure, More Intelligence` 原则——所有问题均指向**工具能力、物理底座与感官反馈**优化，不写僵化字数阈值补丁：

| 编号 | 级别 | 涉及场景 / 模块 | 实测暴露现象 | 物理底座优化方向 |
| :--- | :---: | :--- | :--- | :--- |
| **`R3-EDGE-01`** | **Medium** | E6 (`patch theme --brand`) | 单独执行 `patch theme --brand denza --brand-logo` 仅替换 `primary/accent` 并挂上腾势 Logo，未同步切换 `themeId`（仍留 `editorial_ink_green`），导致封面深色面板、封底 `darkBg` 渐变与 `chartPalette` 残留旧墨绿；补传 `--theme denza_executive_navy` 后全线同步（E6 D6 扣 1 分）。 | `patch theme --brand <id>` 在用户未显式指定 `--theme` 时，自动联动该品牌推荐主主题，或在 CLI JSON 回执中明确提示 `suggested_theme`。 |
| **`R3-EDGE-02`** | **Medium** | E4 (`layout_solver.py`) | 自由画布 `layout` 容器同时设置 `surface: dark` 与 `title` 时，容器标题默认使用深色 `$primary` 渲染在 `$darkBg` 上，触发 `LowContrast`（1.12:1）；本次被 DOM `check` 精准拦截未流出成品。 | 在 `layout_solver.py` 中对 `surface: dark` 容器的标题文本自动切用 `$darkText`（次要注记自动切 `$darkMuted`），消除该类无效返工。 |
| **`R3-EDGE-03`** | **Low** | E4 P01 (`cover_editorial`) | 21 字长封面标题在 LibreOffice 微软雅黑字宽下折成 3 行，末行出现单字孤行「级」且距副标题约 `4px`（无碰撞，E4 D5 扣 1 分），说明宽标题在跨引擎换行上仍有微小余量差。 | 在 `cover_editorial` 略微放宽主副标题垂直间距，并对 >16 字宽标题在 `checker.py` 预留跨引擎折行孤字安全预警。 |
| **`R3-EDGE-04`** | **Low** | E9 P06 (`renderer_html.py`) | LibreOffice 导出端横柱图已非常锐利，但 HTML SVG 预览端对 6+ 字中文 Y 轴类目标签（如「华南一号基地」）左侧边距仍偏紧，模型需主动缩写至 4 字规避。 | 在 `renderer_html.py` 中按最长类目字符串视觉宽度动态计算 SVG 左侧 plot padding，做到预览与导出 1:1 宽裕。 |
| **`R3-EDGE-05`** | **Info** | 全量耗时趋势 & 长篇图表密度 | BYD V3 三轮均耗时呈 `70.6s → 121.6s → 156.8s` 上升（虽仍快于对手 `1.49×` 且 10/10 全胜）；另外在 E10（0 图 vs 对手 3 图）与 E4（0 图 vs 对手 1 图）图表密度略保守。 | 评估常规宏页的极速直出快车道触发率以收敛无谓多轮返工；在含清晰量化指标的架构/白皮书场景继续鼓励自然嵌入原生图表。 |

---

### 5.2 公正评价 `ppt-master` v6.11.0：真实长板 vs 系统性根因拆解

把对手的长板看清、把对手翻车的根因拆透，才能避免重蹈覆辙：

#### 值得 BYD V3 持续学习的 4 项真实长板
1. **高密度原生图表构建意愿极强（19 张 vs 12 张）**：在 E2（+1 图）、E3（3 图）、E4（P99 延迟柱图）、E5（100→68 相对基线柱图）、E9（5 图）、E10（3 图）六个场景主动产出更多原生可编辑图表，数据叙事意识值得肯定。
2. **E7 `--roundtrip` 跃迁至 0 重叠高保真**：面对 16 页复杂企业模板《橙光活力.pptx》，实现 9 页零重叠、几何高还原与 6/6 核心事实零串稿，证明往返引擎几何能力成熟。
3. **工程/设备装饰微质感精致**：E4 P06 四层物理隔离架构图、E10 P09 极简终端窗口框与 P11 手机样机边框视觉克制耐看。
4. **底层洁净度稳健**：全 10 套保持 `0` 隐式阴影、`0` 重复媒体块，且 6 维中 D1 事实忠实度、D2 叙事质量、D3 版式克制全部拿到 `20 / 20` 满分。

#### 为何 `ppt-master` 在 9/10 套（24/100 页）爆发文字重叠？——底层架构根因
实拍 100 页与工作流对比揭示了清晰的**工程架构代差**，而非偶发失误：
1. **启发式估算坐标 vs 真实无头浏览器 DOM 物理碰撞检测**：`ppt-master` 依赖静态 `text_measure.py` 估算字符宽度并手写 SVG `<text>` 绝对 Y 坐标，缺少类似 BYD V3 `checker.py`（Playwright Chromium 真实 DOM 边界框重叠/溢出/对比度硬检 + `Microsoft YaHei` 字体优先对齐）的客观物理感官；一旦遇到**加粗大号中文封面标题**、**大号 KPI 单位折行**（`3 个`、`1 项`、`142 天`、`147 次`、`5 项`）或 **356.8 字/页高密卡片**，LibreOffice 实际渲染行高瞬间撑破预设 Y 坐标，导致整行砸穿下方标题或冲出卡片边框。
2. **纯模板字体继承缺少企业白名单兜底**：E7 直接沿用原模板的 `MiSans` / `得意黑`，在纯内网未装冷门字体的 WPS / LibreOffice 环境下直接回退变形，触发 Fair Audit FAIL。
3. **缺少离线精选视觉与 3D 透明资产库**：除 E2/E10 用户自带截图外，其余 **8/10 套全部 0 配图**，在综合汇报、宣贯、经营复盘等非纯数据页显得单调文字化，也让 E6 的「局部图片切 `contain`」测试无图可改。
