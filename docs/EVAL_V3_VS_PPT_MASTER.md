# BYD PPT Maker V3 vs `ppt-master` v6.11.0 实战横评报告（10 大高频办公场景）

> **评测时间**：2026-12-14 ｜ **评测方式**：同一套 10 个脱敏真实办公场景（E1–E10），双边独立出稿后，统一用 LibreOffice 25 导出真实渲染画面逐页人工盲审 + 底层文件体检。
>
> **交互式大图对比网页**：双击打开同目录下的 [`EVAL_V3_VS_PPT_MASTER.html`](./EVAL_V3_VS_PPT_MASTER.html)（纯离线零外链，支持 E1–E10 一键切页、封面/核心内页/全套拼图三视角切换与全屏放大）。

---

## 一、30 秒省流结论（给领导与一线同事看）

如果只看结果：**10 个真实办公场景打下来，BYD V3 拿到 `9 胜 1 平 0 负`，综合交付能力明显更稳、更快、更像能直接上会汇报的成品。**

| 一句话最关心的问题 | 胜出方 | 实测大白话结论 |
| :--- | :--- | :--- |
| **谁出稿更快？** | **BYD V3**（快 **2.9 倍**） | BYD V3 平均 **70.6 秒**交一套完整 PPT（最快 21 秒）；`ppt-master` 平均要等 **206.2 秒**（将近 3 分半，长文档接近 5 分钟）。 |
| **打开会不会乱码、字叠字？** | **BYD V3**（稳如磐石） | BYD V3 全部 10 套共 **102 页零文字重叠、零文字出框**，拿来就能直接投影；`ppt-master` 在 **6 套**作品里出现了封面压标题、数字撞正文、底行出框等翻车问题。 |
| **封面和配图够不够体面？** | **BYD V3**（图文氛围完胜） | BYD V3 自带纯离线精选图库，10 套共配了 **48 张**高质量封面/实景/3D 图；`ppt-master` 缺离线图库，10 套里 **8 套是 0 配图**（仅用了用户自己给的 8 张截图），全靠纯色块和线条硬撑。 |
| **图表表格能不能双击改数？** | **打平（各有千秋）** | 两边都做到了 100% 原生可编辑，没有拍扁成死图。BYD V3 共 **7 图 7 表**，`ppt-master` 共 **8 图 8 表**——在纯数据汇报（E3/E9）里 `ppt-master` 给的图表类型还略多一点。 |
| **临时改一页、换品牌皮肤顺不顺手？** | **BYD V3**（降维打击） | 领导临时说“改第 3 页标题、全套换成腾势蓝带 Logo”：BYD V3 **21 秒**局部无损搞定；`ppt-master` 折腾 **76.5 秒**手动改色，还把两页表格表头改成了“深墨绿底配黑字”几乎看不清。 |
| **纯内网离线能不能直接干活？** | **都能跑，BYD V3 更省心** | 两边本次 10 套均实现纯离线出稿，但 BYD V3 开箱自带 16 套成品主题墙、7 大集团品牌官方 VI 与离线视觉库，内网零外链直接交付；`ppt-master` 无集团品牌库且偏依赖本地交互服务或纯文字多轮确认。 |

---

## 二、6 大核心维度人话对比表

| 评测维度 | BYD PPT Maker V3 | `ppt-master` v6.11.0 | 公平点评 |
| :--- | :--- | :--- | :--- |
| **1. 出稿速度**<br>（从给需求到拿到 `.pptx`） | **平均 70.6 秒**<br>（总耗时 706 秒，区间 21s–120s） | **平均 206.2 秒**<br>（总耗时 2062.5 秒，区间 76.5s–291s） | BYD V3 快了近 **3 倍**。赶会前 5 分钟临时改稿或重做，体验差距非常明显。 |
| **2. 打开会不会乱码 / 文字重叠**<br>（真实渲染可用性） | **102 页零重叠、零溢出**<br>（仅 E7 封面末字轻微换行）<br>每页均字数 **240.5 字**（呼吸感好） | **6/10 套出现明显重叠或截断**<br>（E1/E2/E4/E7/E9/E10 均有封面压字、数字撞正文或出框）<br>每页均字数 **300.7 字**（略拥挤） | **最拉分的一项**。`ppt-master` 底层用矢量图转 PPT，估算中文换行宽度时容易算偏，导致不少页面打开后要人工手动调框。 |
| **3. 封面和配图够不够体面**<br>（视觉完成度） | **共嵌入 48 张图**<br>（含全幅质感封面、章节转折、3D 主体与用户截图） | **共嵌入 8 张图**<br>（全为用户自带截图，其余 8 套均为 **0 配图**） | BYD V3 像专业设计师配好图的成稿；`ppt-master` 像“排版工整的纯色块讲义”，E8 封面甚至留了个空蓝框占位。 |
| **4. 图表表格能不能二次编辑**<br>（改数据方不方便） | **7 张原生图表 + 7 张原生表格**<br>全员支持 WPS/PPT 双击改数、零脏阴影 | **8 张原生图表 + 8 张原生表格**<br>全员支持双击改数、零脏阴影 | **两边都守住了“不拍扁成死图”的底线**。在 E3、E9 这种纯数据局，`ppt-master` 多给了 1–2 张图表，表现很亮眼。 |
| **5. 临时改一页 / 换品牌风格**<br>（E6 局部微调实测） | **21 秒无损微调**<br>精准改标题 + 调单图 + 一键切腾势蓝与官方 Logo，全套零破损 | **76.5 秒手动硬改**<br>无品牌库与一键换肤，手动批量改色后导致 P05/P07 表格表头变“黑字配深墨绿底” | 日常办公 80% 时间都在“按领导意见微调”，BYD V3 的局部微调引擎优势巨大。 |
| **6. 纯内网离线与合规稳定性**<br>（含字体公平说明） | **10/10 全过体检**<br>纯内网离线即用，自带 16 套主题速览墙与 7 大品牌 VI | **原始体检 4/10，公平还原 9/10**<br>纯内网也能出稿，但 E8 仅 4 页未达标（硬伤） | **特别公平说明**：自动脚本对 `ppt-master` 6 套报了“非白名单字体”，但核查发现那是 **`Microsoft YaHei`**（微软雅黑的英文名），在 Windows 和 WPS 上完全正常显示、**不会乱码**！剔除这一误报后，`ppt-master` 真实底层体检为 9/10，仅 E8 页数不足为真硬伤。 |

---

## 三、E1–E10 逐场景实物展示图对比

> 以下所有截图均为 **LibreOffice 25 真实打开 `.pptx` 后的实拍画面**，无任何后期 PS 美化。每个场景均展示 **封面对比**、**核心内页对比** 与 **全套拼图全景**。

---

### E1：纯长文档转汇报（AI 编程大赛策划案） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：14 页 ｜ 耗时 **103s** ｜ 1 原生图表 / 1 原生表格 / **8 张配图** ｜ 198.8 字/页 ｜ 零重叠
  - **`ppt-master`**：12 页 ｜ 耗时 **220s** ｜ 0 原生图表 / 0 原生表格 / **0 张配图** ｜ 316.3 字/页 ｜ 封面压字 + 2 页孤行断行

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E1 BYD V3 封面](eval_assets/v3_vs_ppt_master/E1_byd_v3_cover.jpg) | ![E1 ppt-master 封面](eval_assets/v3_vs_ppt_master/E1_ppt_master_cover.jpg) |
| **核心内页对比** | ![E1 BYD V3 内页 P11](eval_assets/v3_vs_ppt_master/E1_byd_v3_highlight.jpg)<br>*P11：原生柱状图 + 65% 核心评分权重洞察* | ![E1 ppt-master 内页 P09](eval_assets/v3_vs_ppt_master/E1_ppt_master_highlight.jpg)<br>*P09：矢量横向分值条与右侧洞察（非原生图表）* |

- **大白话实拍点评**：BYD V3 拿出来就能直接上台讲——暗色金属质感封面、办公实景插画、可双击改数的评分柱状图和赛程表一应俱全，14 页节奏很舒服。`ppt-master` 的矢量阶梯和横条版式挺有创意，但 **P01 封面副标题直接压在了主标题上**，而且全套零配图、零原生图表表格，耗时还多了一倍。
- **全套拼图全景**：[查看 BYD V3 全套 14 页](eval_assets/v3_vs_ppt_master/E1_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 12 页](eval_assets/v3_vs_ppt_master/E1_ppt_master_sheet.jpg)

---

### E2：文档 + 多比例 / 深黑代码截图（Skill 工程实践分享） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：11 页 ｜ 耗时 **105s** ｜ 0 图表 / 0 表格 / **8 张配图**（含 5 张用户异形图） ｜ 234.6 字/页 ｜ 零重叠
  - **`ppt-master`**：10 页 ｜ 耗时 **229s** ｜ 0 图表 / 0 表格 / **5 张配图**（用户图） ｜ 279.8 字/页 ｜ P01 封面重叠 + P09 数字撞字

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E2 BYD V3 封面](eval_assets/v3_vs_ppt_master/E2_byd_v3_cover.jpg) | ![E2 ppt-master 封面](eval_assets/v3_vs_ppt_master/E2_ppt_master_cover.jpg) |
| **核心内页对比** | ![E2 BYD V3 内页 P07](eval_assets/v3_vs_ppt_master/E2_byd_v3_highlight.jpg)<br>*P07：深色代码反例 vs 正例双栏同屏对比* | ![E2 ppt-master 内页 P07](eval_assets/v3_vs_ppt_master/E2_ppt_master_highlight.jpg)<br>*P07：深色反例代码单页展示* |

- **大白话实拍点评**：这个场景专门考验“超宽 3.33:1 流程图、深黑代码截图、1:1 指标图”塞进 PPT 会不会被裁变形。两边都保住了原图比例没有乱裁，但 **BYD V3 把改造前后的深黑代码做成了超清爽的左右同屏对比**，且全程零撞字；`ppt-master` 虽然也用了深色页装代码，但 **P01 封面副标题和“实战分享”撞在一起，P09 右上角“71%→92%”大数字直接压住正文**。
- **全套拼图全景**：[查看 BYD V3 全套 11 页](eval_assets/v3_vs_ppt_master/E2_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 10 页](eval_assets/v3_vs_ppt_master/E2_ppt_master_sheet.jpg)

---

### E3：数据密集型经营复盘（Q3 季度经营分析） — 🤝 持平（各有所长）

- **实测指标**：
  - **BYD V3**：9 页 ｜ 耗时 **56s** ｜ **1 原生双轴图 / 1 原生表格** / 3 张配图 ｜ 250.9 字/页 ｜ 零重叠
  - **`ppt-master`**：9 页 ｜ 耗时 **271.4s** ｜ **2 原生图表 / 2 原生表格** / 0 张配图 ｜ 329.6 字/页 ｜ 极轻微页脚折行

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E3 BYD V3 封面](eval_assets/v3_vs_ppt_master/E3_byd_v3_cover.jpg) | ![E3 ppt-master 封面](eval_assets/v3_vs_ppt_master/E3_ppt_master_cover.jpg) |
| **核心内页对比** | ![E3 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master/E3_byd_v3_highlight.jpg)<br>*P03：7–9 月营收与毛利率原生双轴组合图* | ![E3 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master/E3_ppt_master_highlight.jpg)<br>*P03：深绿鎏金风原生双轴组合图（对比度极佳）* |

- **大白话实拍点评**：**本场打平，值得给 `ppt-master` 鼓掌！** 在纯经营数据汇报里，`ppt-master` 这套深绿鎏金金融风非常高级，硬生生做出 **2 张原生图表 + 2 张原生表格**，图表配色锐度甚至比 BYD V3（P03 前两根浅灰柱略淡）还抢眼。但 BYD V3 胜在图文氛围更好（机械臂封面 + 电驱实景）、零折行瑕疵，而且 **56 秒就交卷，比对方（4 分半）快了将近 5 倍**。
- **全套拼图全景**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master/E3_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master/E3_ppt_master_sheet.jpg)

---

### E4：技术架构与 8D 故障复盘 — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：9 页 ｜ 耗时 **27s** ｜ 0 图表 / 1 原生表格 / 2 张配图 ｜ 274.1 字/页 ｜ 零重叠
  - **`ppt-master`**：9 页 ｜ 耗时 **196.6s** ｜ 0 图表 / 1 原生表格 / 0 张配图 ｜ 356.2 字/页 ｜ 封面严重重叠 + 多处孤行断行

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E4 BYD V3 封面](eval_assets/v3_vs_ppt_master/E4_byd_v3_cover.jpg) | ![E4 ppt-master 封面](eval_assets/v3_vs_ppt_master/E4_ppt_master_cover.jpg) |
| **核心内页对比** | ![E4 BYD V3 内页 P07](eval_assets/v3_vs_ppt_master/E4_byd_v3_highlight.jpg)<br>*P07：四层解耦高可用采集架构图（层次清晰）* | ![E4 ppt-master 内页 P06](eval_assets/v3_vs_ppt_master/E4_ppt_master_highlight.jpg)<br>*P06：左三层 + 右贯穿全链路的工程架构构图* |

- **大白话实拍点评**：`ppt-master` 的 P06 架构页构图很有工程美感（左侧三层 + 右侧全链路监控贯穿），但 **P01 封面主标题“8D 复盘与架构升级”直接砸在了副标题上**，内页 P05/P07 也有多处单字孤行断行。反观 BYD V3，工业警示灯封面冲击力十足，时间轴、5-Why 根因穿透、四层解耦架构、原生排查表一气呵成，**27 秒出稿且全套零重叠**。
- **全套拼图全景**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master/E4_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master/E4_ppt_master_sheet.jpg)

---

### E5：极度模糊一句话需求（“帮我做个 Q4 工作汇报 PPT”） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：8 页 ｜ 耗时 **35s** ｜ 0 图表 / 0 表格 / **5 张配图** ｜ 251.2 字/页 ｜ 一次性追问 + 16 套主题速览墙
  - **`ppt-master`**：8 页 ｜ 耗时 **131s** ｜ 0 图表 / 1 原生表格 / **0 张配图** ｜ 281.6 字/页 ｜ 两阶段文字确认（无静态主题图墙）

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E5 BYD V3 封面](eval_assets/v3_vs_ppt_master/E5_byd_v3_cover.jpg) | ![E5 ppt-master 封面](eval_assets/v3_vs_ppt_master/E5_ppt_master_cover.jpg) |
| **核心内页对比** | ![E5 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master/E5_byd_v3_highlight.jpg)<br>*P03：现代 Bento 网格总览 + 3D 视觉点睛* | ![E5 ppt-master 内页 P04](eval_assets/v3_vs_ppt_master/E5_ppt_master_highlight.jpg)<br>*P04：批处理耗时基线对比条形图* |

- **大白话实拍点评**：遇到极度模糊的需求，两边都很克制——先追问确认事实、不瞎编子指标，而且最终出稿都做到了零重叠。拉开差距的是体验与颜值：BYD V3 一上来就甩出 **16 套成品主题速览墙**让用户像点菜一样选号，成稿有晶格封面、Bento 网格和机房实景，**35 秒交卷**；`ppt-master` 偏传统纯色块讲义风，0 配图略显素净，耗时慢了 **3.7 倍**。
- **全套拼图全景**：[查看 BYD V3 全套 8 页](eval_assets/v3_vs_ppt_master/E5_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master/E5_ppt_master_sheet.jpg)

---

### E6：多轮局部微调与品牌 VI 换肤（基于 E3 改标题 + 调单图 + 切腾势蓝带 Logo） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：9 页 ｜ 耗时 **21s**（局部 `patch` 引擎） ｜ 1 图 / 1 表 / 4 图（含腾势官方 Logo） ｜ 全套色彩无损联动
  - **`ppt-master`**：9 页 ｜ 耗时 **76.5s**（手动改 SVG 色值） ｜ 2 图 / 2 表 / 0 图（无腾势 Logo） ｜ **P05/P07 表格表头配色改崩**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E6 BYD V3 封面](eval_assets/v3_vs_ppt_master/E6_byd_v3_cover.jpg) | ![E6 ppt-master 封面](eval_assets/v3_vs_ppt_master/E6_ppt_master_cover.jpg) |
| **核心内页对比** | ![E6 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master/E6_byd_v3_highlight.jpg)<br>*P03：秒级切换海洋蓝 + 精准改标题，图表无损联动* | ![E6 ppt-master 内页 P05](eval_assets/v3_vs_ppt_master/E6_ppt_master_highlight.jpg)<br>*P05：换色后表格表头变“深墨绿底配黑字”几乎不可读* |

- **大白话实拍点评**：**本场胜负最悬殊**。临时改一页文字、微调一张图、再把整套 PPT 一键换成腾势品牌蓝并挂官方 Logo——BYD V3 走局部微调引擎 **21 秒无损完工**；`ppt-master` 既没有比亚迪/腾势品牌库，也不支持直接对成品一键换肤，只能硬改底层色值，结果把 **P05 和 P07 两页原生表格的表头改成了“深墨绿底配黑字”，几乎看不清写了什么**。
- **全套拼图全景**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master/E6_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master/E6_ppt_master_sheet.jpg)

---

### E7：多文档 + 参考旧 PPT 仿写（高危防串稿测试） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：9 页 ｜ 耗时 **108s** ｜ **1 原生柱状图 / 1 原生表格** / 3 张配图 ｜ **100% 零串稿** ｜ 内页零重叠（仅 P01 末字轻微换行）
  - **`ppt-master`**：9 页 ｜ 耗时 **202s** ｜ 0 图表 / 0 表格 / 0 张配图 ｜ **100% 零串稿** ｜ **P01/P02/P05/P09 共 4 页严重重叠截断**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E7 BYD V3 封面](eval_assets/v3_vs_ppt_master/E7_byd_v3_cover.jpg) | ![E7 ppt-master 封面](eval_assets/v3_vs_ppt_master/E7_ppt_master_cover.jpg) |
| **核心内页对比** | ![E7 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master/E7_byd_v3_highlight.jpg)<br>*P03：原生柱状图 + 90% 达标参考线* | ![E7 ppt-master 内页 P04](eval_assets/v3_vs_ppt_master/E7_ppt_master_highlight.jpg)<br>*P04：首字响应耗时矢量对比页* |

- **大白话实拍点评**：这个场景专门给了一份 2025 年旧 PPT 模板做风格参考，里面藏了“诱饵旧数据”，考 AI 会不会把去年的旧数抄进今年的新汇报里。**两边都考了防串稿满分（零串稿）**，但交付质量拉开代差：`ppt-master` 虽然把旧模板的蓝白氛围仿得很像，但 **9 页里有 4 页发生明显文字重叠或底行截断**，且零原生图表；BYD V3 内页零重叠，还配齐了带 90% 红线的原生柱状图和协同三线表。
- **全套拼图全景**：[查看 BYD V3 全套 9 页](eval_assets/v3_vs_ppt_master/E7_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 9 页](eval_assets/v3_vs_ppt_master/E7_ppt_master_sheet.jpg)

---

### E8：既有丑陋 PPT 重构美化（0 丢字改造） — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：**6 页**（合理拆分重组） ｜ 耗时 **64s** ｜ 0 图表 / 1 原生表格 / 2 张配图 ｜ 0 丢字零重叠
  - **`ppt-master`**：**4 页**（未过 `min_slides=5`） ｜ 耗时 **159s** ｜ 0 图表 / 1 原生表格 / 0 张配图 ｜ 0 丢字（严格 1:1），但封面空框占位 + 断行

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E8 BYD V3 封面](eval_assets/v3_vs_ppt_master/E8_byd_v3_cover.jpg) | ![E8 ppt-master 封面](eval_assets/v3_vs_ppt_master/E8_ppt_master_cover.jpg) |
| **核心内页对比** | ![E8 BYD V3 内页 P04](eval_assets/v3_vs_ppt_master/E8_byd_v3_highlight.jpg)<br>*P04：改造前后原生极简三线对比表（0 丢字）* | ![E8 ppt-master 内页 P03](eval_assets/v3_vs_ppt_master/E8_ppt_master_highlight.jpg)<br>*P03：改造前后原生明细对比表（0 丢字）* |

- **大白话实拍点评**：面对一份塞满字的 4 页丑陋旧稿，**BYD V3 做了真正的“结构重组 + 视觉脱胎换骨”**——拆成 6 页舒展的高管汇报（机械臂封面、KPI 看板、三大支柱、原生对比表、路线图、680 万预算审批），核心数据一个没丢。`ppt-master` 走了严格 1:1 套壳路线，虽然它的 **`beautify_inventory` 逐字零丢失校验很严谨**，但机械锁死 4 页未达标，封面右侧甚至放了个**干瘪的蓝色空方框占位**，标题也出现“中/心”断行。
- **全套拼图全景**：[查看 BYD V3 全套 6 页](eval_assets/v3_vs_ppt_master/E8_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 4 页](eval_assets/v3_vs_ppt_master/E8_ppt_master_sheet.jpg)

---

### E9：Excel / CSV 密集数据转原生图表 — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：8 页 ｜ 耗时 **67s** ｜ **3 张原生双轴组合图** / 0 表格 / 1 张配图 ｜ 零重叠
  - **`ppt-master`**：8 页 ｜ 耗时 **291s**（近 5 分钟） ｜ **4 张原生图表 + 1 张原生表格** / 0 配图 ｜ **P03/P04 右栏文字重叠打架** + P01 封面断行

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E9 BYD V3 封面](eval_assets/v3_vs_ppt_master/E9_byd_v3_cover.jpg) | ![E9 ppt-master 封面](eval_assets/v3_vs_ppt_master/E9_ppt_master_cover.jpg) |
| **核心内页对比** | ![E9 BYD V3 内页 P03](eval_assets/v3_vs_ppt_master/E9_byd_v3_highlight.jpg)<br>*P03：1–10 月交付量与良率原生双轴图（零重叠）* | ![E9 ppt-master 内页 P04](eval_assets/v3_vs_ppt_master/E9_ppt_master_highlight.jpg)<br>*P04：单台能耗与成本指数双轴图（右栏文字上下重叠）* |

- **大白话实拍点评**：这一局 `ppt-master` 在“多类型原生图表组合”上很有野心——做出了 2 张双轴图 + 1 张簇状柱图 + 1 张横向条形图 + 1 张汇总表，比 BYD V3 还多 1 图 1 表。可惜 **P03 和 P04 右侧文字解读区均发生了上下文字重叠打架**，且耗时飙到 **291 秒（BYD V3 的 4.3 倍）**；BYD V3 67 秒稳稳交出 3 张精准原生双轴图，页面干净可直接上会。
- **全套拼图全景**：[查看 BYD V3 全套 8 页](eval_assets/v3_vs_ppt_master/E9_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 8 页](eval_assets/v3_vs_ppt_master/E9_ppt_master_sheet.jpg)

---

### E10：18 页超长多模态综合白皮书极限压测 — 🏆 BYD V3 胜

- **实测指标**：
  - **BYD V3**：19 页 ｜ 耗时 **120s** ｜ 0 图表 / 1 原生表格 / **12 张配图**（含 3 张极端比例图） ｜ **19 页零重叠零溢出**
  - **`ppt-master`**：18 页 ｜ 耗时 **286s** ｜ 0 图表 / 0 表格 / **3 张配图**（用户图） ｜ **P08/P14/P17 重叠 + P18 文字溢出黑框**

| 视角 | BYD V3 实拍 | `ppt-master` 实拍 |
| :--- | :---: | :---: |
| **封面对比** | ![E10 BYD V3 封面](eval_assets/v3_vs_ppt_master/E10_byd_v3_cover.jpg) | ![E10 ppt-master 封面](eval_assets/v3_vs_ppt_master/E10_ppt_master_cover.jpg) |
| **核心内页对比** | ![E10 BYD V3 内页 P12](eval_assets/v3_vs_ppt_master/E10_byd_v3_highlight.jpg)<br>*P12：9:16 竖屏手机驾驶舱与右侧三要点混排（零裁切零重叠）* | ![E10 ppt-master 内页 P11](eval_assets/v3_vs_ppt_master/E10_ppt_master_highlight.jpg)<br>*P11：9:16 竖屏手机图（主动加了矢量手机边框，挺用心）* |

- **大白话实拍点评**：18 页超长白皮书 + 4:1 超宽架构图 + 9:16 竖屏手机图 + 深黑终端日志 + 中文空格路径 + 特殊符号，是最硬核的极限压测。`ppt-master` 对 3 张极端比例图保护得很好（甚至给手机图主动加了矢量边框，很加分），但拉长到 18 页后稳定性崩了：**4 页出现文字重叠和文字溢出黑框**，耗时近 5 分钟。**BYD V3 19 页配齐 6 个暗色章节过渡页，全程零重叠、零溢出、零裁切，刚好 2 分钟交卷**，工程鲁棒性完胜。
- **全套拼图全景**：[查看 BYD V3 全套 19 页](eval_assets/v3_vs_ppt_master/E10_byd_v3_sheet.jpg) ｜ [查看 `ppt-master` 全套 18 页](eval_assets/v3_vs_ppt_master/E10_ppt_master_sheet.jpg)

---

## 四、客观偷师清单：`ppt-master` 值得 BYD V3 下阶段吸收的 3 个真实亮点

评测不是为了捧一踩一，而是为了看清对手真正做得好的地方，持续打磨 BYD V3。本次横评中，`ppt-master` 有 **3 个亮点非常值得 BYD V3 借鉴吸收**：

1. **高密经营数据页的“深绿鎏金”对比度与图表锐度（借鉴自 E3）**
   - **对手亮点**：在 E3 经营复盘里，`ppt-master` 把原生双轴图、簇状柱图与两张极简三线表做得像投行研报一样锐利，柱条配色主次分明，高密信息下依然很有高级感。
   - **BYD V3 可借鉴方向**：优化浅色系主题下柱状图非强调柱的默认灰阶对比度（避免像 E3 P03 前两根柱子偏淡），并在经营数据类模板中鼓励更果断地使用“一图一表”或“双原生图”组合。

2. **密集数据场景的“多类型原生图表组合”（借鉴自 E9）**
   - **对手亮点**：面对多维 CSV 数据，`ppt-master` 在 E9 一口气组合了双轴组合图、簇状柱图、横向条形图和紧凑汇总表（4 图 1 表），视觉节奏比单一双轴图更丰富。
   - **BYD V3 可借鉴方向**：BYD V3 底层其实已经支持柱图、折线、双轴、横向条形、堆叠、雷达、散点等多种原生图表，后续可在场景引导里鼓励模型在多表数据场景下混搭 2–3 种图表类型，避免连续几页都画同一种双轴图。

3. **旧稿美化场景的 `beautify_inventory` 逐字零丢失机器校验（借鉴自 E8）**
   - **对手亮点**：`ppt-master` 在美化旧 PPT 时，会先抽一份原稿文本清单，出稿后用脚本逐字比对，强制确保“0 遗漏、0 篡改”，对法务、财报、汇报老稿改造极具安全感。
   - **BYD V3 可借鉴方向**：在 `byd_ppt.py convert` / 重构链路中引入轻量级的**关键事实锚点校验**（校验原稿中的数字、百分比、专有名词是否 100% 保留在新稿中），既保持 BYD V3 善于重构页数与版式的优势，又给“0 丢字”加上一层物理级机器保险。
