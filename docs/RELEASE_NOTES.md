# PPT 制作 Skill 版本说明

[下载 V4.11 实验版](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.11/byd-ppt-maker.zip) · [下载 V4.10 稳定版](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.10/byd-ppt-maker.zip) · [查看所有 Release](https://github.com/bankshotbandwidth/PPT-design-skill/releases) · [问题与修复记录](ISSUE_FIX_LOG.md)

先按需求选版本。下表的版本号可打开对应 Release，内含验证范围、已知限制、固定版本的包和校验值。历史数据取自各版当时的记录，任务和样本数可能不同。

| 版本 | 主要能力 |
| --- | --- |
| [v4.11](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.11) | 实验版。按内容自主排版，安排主数、图表和正文配图，保留原有素材库 |
| [v4.10](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.10) | 分类搭配关键词选图，保留模板图位，放大时间轴与审批表的关键信息 |
| [v4.9](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.9) | 12 种可检索正文构图，支持目标差距、分图、表格异常标注和审批分工 |
| [v4.8](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.8) | 按版面放大关键数字，修复组合图标签重叠，突出表格中的明确异常 |
| [v4.7](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.7) | 模型自主选用 350 件素材，正文排版可检测大幅留白 |
| [v4.6.1](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.6.1) | 修订离线图片读取与写锁超时，打包前后双重检查 |
| [v4.6](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.6) | 保留组合图主次轴与缺测值，给横向截图更多空间 |
| [v4.5.2](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.5.2) | 无图封面改用全宽标题，章节保留主体，结尾按需收束 |
| [v4.5.1](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.5.1) | 集中预览原图，提前核对数字和表格 |
| [v4.5](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.5) | 复用参考稿风格，给正文大图更多空间 |
| [v4.4](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.4) | 常规页优先用内置宏，复杂内容可弹性排版 |
| [v4.3](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.3) | 写稿前预览内容，统一图表刻度与核验流程 |
| [v4.2](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.2) | 图片填充随稿导出，防止交付旧版图纸 |
| [v4.1](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.1) | 组合式设计工具与 DeerFlow 交付验证 |
| [v4.0](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.0) | 提前发现内容截断、模板残留和图表数字偏差 |
| [v3.0](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v3.0) | 可控图片裁切、缺图提醒与自由画布示例 |
| [v2.0](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v2.0) | 改善品牌标志对齐与深色封面的可读性 |
| [v1.0](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v1.0) | 原生可编辑 PPT 与离线素材查询 |

## 旧标签对应关系

| 原标签 | 对应版本 | 说明 |
| --- | --- | --- |
| `v1.0-archive`、`v1.0-stable` | `v1.0` | 三个标签指向同一提交，保留旧环境归档 |
| `v2.0-stable` | `v2.0` | 包含旧 V2 分支末次提交及后续四次提交 |
| [v3.0-pre-layout-fix](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v3.0-pre-layout-fix) | V3 排版修订前快照 | 保留当时的 16 主题选择墙和 10 场景视觉对照，仅供排查早期布局 |
| `v3.0-pre-v4` | `v3.0` | 进入 V4 前的 V3 版本 |

## v4.11 · 正文自由排版与图表选择（实验版）

v4.11 是正文自由排版的实验版。讲设备时可以先选主体图，再围绕它安排动作说明。讲经营数据时可以单独设置主数、单位和对照值的字号，按阅读任务选择原生图表或表格。需要稳定复用既有版式时，仍可选用原来的 29 个宏。

### 这次改了什么

- 主指南让模型先确定每页要传达的判断，再用自由画布或行列布局组织正文。新增[图文、趋势图和表格示例](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.11/references/body-canvas.md)。
- 快速查询和素材目录会说明如何在正文中放置透明主体、场景图与插画。延续 v4.10 的 16 套主题、350 件离线素材和原生 PPTX 导出。部署包没有新增联网或 JavaScript 依赖。

### 三组真实模型对照

以 v4.10 为基线，v4.11 和 MiniMax Skill 搭配 PptxGenJS 的方案分别参与对照。三组使用相同的 DeerFlow 单智能体和 DeepSeek V4.1 Flash 1017。每组用同样的三份虚构材料各生成一次，每份 5 页。9 次会话均导出成功，共 45 页，取每次最后成功导出的原稿。

| 场景 | v4.10 | v4.11 | 需要复核的地方 |
| --- | --- | --- | --- |
| 经营复盘 | 预算数字 78 磅 | 预算数字 38 磅 | 投屏前检查审批金额，核对执行状态是否有依据 |
| 新人培训 | 小字占 85.9% | 小字占 70.8% | 连续两页仍使用相似双栏 |
| 仓储机器人 | 小字占 61.6% | 小字占 31.6% | 正文画对了两路汇合，封面箭头却暗示先后经过 |

小字比例按 LibreOffice 渲染后折算至 960 磅宽统计，分母为除封面外的全部汉字，含脚注，分子为小于 16 磅的汉字。v4.11 的 12 页正文中，10 页使用自由画布，只有仓储第 2 页使用了透明主体配图。每个场景每版只有一份样本，无法据此判断长期稳定性。详见[问题记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.11/docs/ISSUE_FIX_LOG.md)。

### 离线验证与部署

本地 295 项回归全部通过，另通过核心流程和边界测试。干净部署包通过 7 个固定场景、39 页的编译、检查、截图和导出，未出现错误或警告。

固定图纸回放覆盖 5 份、28 页，按原步骤重放一处局部修改后，28 页渲染均与基线一致。350 个素材 ID 均在离线导出中找到对应对象。内网 WPS 和 SkillHub 平台复扫待验证。

下载 [v4.11 实验版部署包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.11/byd-ppt-maker.zip) 上传至 SkillHub。GitHub 自动生成的 Source code 归档供查阅源码。生产环境可继续使用 [v4.10 稳定版部署包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.10/byd-ppt-maker.zip)。

部署包 SHA-256 为 `4d3f47bb2bcc29a7ef0f90fc65754ab16ade34a4e006d786067331018988ed3a`。

## v4.10 · 按题材选图，改善模板遵循和旧稿投屏可读性

v4.10 改善了参考模板和旧稿美化时的选图与排版。严格套版时，先保留原有区块，只在允许替换的图位选图。借鉴风格或重新美化时，可以从题材出发查找素材。没有合适的图，或者图片会挤小核心读数时，保留文字、图表和留白。延续 16 套主题、29 个宏和 350 件离线素材。

### 选图和排版

- **按题材查素材**　可同时指定分类和关键词。例如用 `ppt example quick --theme 2 --scenario plant,tech --query "仓储 分拣"` 查看短名单，区分直接命中和相关示意。相关场景图不能证明具体设备型号。
- **带图也能读清数字**　透明主体旁的标题、主数与说明根据剩余空间排版。横向和纵向时间轴按实际内容选用统一字号。审批表按行分配高度，给负责人、日期和预算留出空间。
- **分清业务状态与排名**　表中标为滞后的项目不一定数值最低，写结论前应按相同口径核对所有对象。

### 单智能体实跑

使用 DeerFlow 和 DeepSeek V4.1 Flash 1017。v4.9 取上一轮留存的真实成品，v4.10 使用最终包重跑相同的 5 个虚构任务。逐题核对提示词、附件摘要和模型配置。每版每题一次，均交付 5/5，各 28 页，取每次会话最后成功导出的文件。开发阶段另跑的 5 份和人工调版示范均未计入。

| 场景 | v4.9 | v4.10 |
| --- | --- | --- |
| 物流旧稿美化 | 晶圆配图，推广说明 12 磅 | 仓储搬运图，推广说明 16 磅 |
| 借风格制作技术汇报 | 纯文字封面，里程碑说明 12 磅 | 3D 座舱封面，里程碑说明 16 磅 |
| 经营旧稿美化 | 审批金额 66 磅，日期 14 磅 | 审批金额 75 磅，日期 16 磅 |
| 跨业务严格套版 | 53/78 个对象接近原位 | 76/78 个对象接近原位 |
| 基础严格套版 | 17/17 个对象接近原位 | 17/17 个对象接近原位，未加装饰 |

同页同类对象按位置和宽高逐项匹配，各自容差为画布对应边长的 1%。表格按整体计数。用 LibreOffice 转 PDF，按 960 磅宽画幅折算。排除封面后，小于 16 磅的汉字占比由 40.7%（1,277/3,139）降至 33.3%（1,070/3,217）。文案和版式变化也会影响占比，借风格与跨业务套版两组的小字占比略有上升。

### 离线复测和已知限制

- **查图复测**　使用开发中已有的 37 组词，排除兜底和章节纹理，有候选的查询从 20 组增至 30 组。该结果只衡量这批词能否找到候选，不衡量最终选图是否贴题。
- **固定图纸**　7 份图纸回放均可导出。保持相同文案与构图时，两种时间轴的说明均由 12 磅升至 17 磅。实际模型选用的构图和文案不同，读数见上表。
- **本地验证**　295 项单元测试通过，其中 1 项切换至 DeerFlow 专用环境补测。独立边界测试、6 项核心流水线和 7 个固定场景共 39 页回归通过。固定场景零错误、零告警。源码与 ZIP 安全扫描通过。
- **仍需复核**　物流审批页自排金额从 84 磅降到 56 磅，技术页仍有 13 磅说明。严格沿用模板颜色时，异常行可能不够醒目。技术稿中有把降幅写成绝对结论的情况。5 份末次导出均无硬错误，经营美化有一条连续表格提示。内网 WPS 与 SkillHub 平台复扫待验证。详见[问题记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.10/docs/ISSUE_FIX_LOG.md)。

### 部署与回退

请下载 [byd-ppt-maker.zip](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.10/byd-ppt-maker.zip) 上传至 SkillHub。GitHub 自动生成的 Source code 归档用于查阅源码。如需回退，请使用 [v4.9 原始部署包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.9/byd-ppt-maker.zip)。

部署包共 339 个文件，71,971,531 字节（68.64 MiB）。SHA-256 为 `8f3d2b7a013bc297261c3cf321203b0f113369211d856441a799d46bc971ee6e`。

## v4.9 · 12 种正文构图，支持目标差距、分图、异常标注与审批分工

本版沿用原有 29 个宏，在 6 个常用宏中新增 12 种正文构图。保留 16 套主题、350 件离线素材和原生可编辑的文字、图表及表格。单智能体可以按页面任务查案例、选构图，复杂页面仍可使用弹性布局和自由画布。

### 这次可以怎么用

| 想让读者先看到什么 | 新增构图 | 适用场景 |
| --- | --- | --- |
| 目标差多少 | `goal_pair`、`gap_focus` | 两项同级逐一对照，或把一个缺口放大。可明确标红异常差距 |
| 两条趋势怎么变 | `chart_pair`、`chart_stack`、`chart_wide` | 不同单位分图，按月份上下对照，或用通栏看长序列 |
| 哪个对象需要关注 | `table_brief`、`table_side` | 保留原表，先看上方摘要或侧面重点。普通三线表也能按首列名称和表头指定强调格 |
| 什么待批、谁来办 | `approval_top`、`approval_side` | 审批与行动分区，负责人、日期、验收目标各自对齐 |
| 怎样操作或学习 | `image_steps`、`image_center`、`image_lead` | 横图带步骤、主体配要点、一张主图配两张辅图 |

用 `ppt example cases` 查目录，`ppt example cases 分图 --theme 2 -o choices.jpg` 看当前主题的预览，`ppt example chart_pair` 获取可运行蓝图。没有可用浏览器时仍能查文字说明和样例。

### 单智能体实跑

使用 DeerFlow 和 DeepSeek V4.1 Flash 1017，分别用 v4.8、v4.9 首轮开发包、v4.9 最终包完成同三道虚构题。每题每版各跑一次，每份 5 页。三版均交付 3/3，共 9 份 45 页。模型自行选择主题和版式。另有一批隔离包名称与评测配置不一致，三次均未发出正式模型请求，未计入实跑。

| 正文页中小于 16 磅的汉字占比 | v4.8 | v4.9 首轮 | v4.9 最终 |
| --- | ---: | ---: | ---: |
| 经营复盘 | 28% | 34% | 15% |
| 新人培训 | 76% | 95% | 65% |
| 采购风险 | 30% | 32% | 11% |

以 LibreOffice 转出的 PDF 为准，折算到 960 磅画布。分母是每份稿件第 2–5 页的全部汉字，包含标题与注释。样本较少，内容和主题也随模型选择变化，结果仅供本组对照。

### 验证与已知限制

- **工程回归**　291 项自动化测试、独立边界测试和 6 项核心流程通过。发布前重跑 18 项安全、打包与构图专项，均通过。源码和临时 ZIP 通过本地安全扫描。
- **固定样稿**　解压包通过 7 个场景共 39 页回归。另将 12 个案例逐一应用到 16 套主题，共 192 页。这两组均为 0 错误、0 告警。同源回放另核对两份首轮蓝图的 8 张正文页，文字、表格与图表数列一致。
- **实跑限制**　最终包的 12 张正文页有 7 张使用新构图，共选中 4 种。经营与采购仍采用相同结构，各有 1 条连续通栏表格提示。培训正文页中文字号中位数为 14 磅。多次导出、原文限定词遗漏和擅自补充统计口径仍需复核。内网 WPS 与 SkillHub 平台复扫待验证。详见[问题记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.9/docs/ISSUE_FIX_LOG.md)。

### 部署与回退

请下载 [byd-ppt-maker.zip](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.9/byd-ppt-maker.zip) 上传至 SkillHub。GitHub 自动生成的 Source code 归档用于查阅源码。如需回退，请使用 [v4.8 原始部署包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.8/byd-ppt-maker.zip)。

部署包共 339 个文件，71,968,918 字节（68.63 MiB）。SHA-256 为 `50d546f50775e426b5e5bf7caa12f625aebe6d8e2be2274af527e41483848380`。

## v4.8 · 放大关键读数，修复组合图标签重叠，突出表格异常

本版面向需要投屏讲解的经营复盘、项目进展与培训材料。延续 16 套主题、29 个宏和 350 件离线素材，保留原生可编辑的文字、表格和图表。

### 主要变化

- **同等重要的数字并排读。** 两个指标各有目标时，可用同级字号并列展示实际值、目标与差距。只有一项需要优先看时，仍可突出主指标。数字与单位按可用宽度排版，百分号、正负号随数字保留。
- **组合图只显示需要的读数。** 修复浅色柱与深色柱并存时，部分办公软件在柱顶额外显示月份、系列名及图例键，遮住折线标签的问题。柱底文字随底色切换黑白，图表按可用空间放大读数。
- **更容易找到异常对象。** 普通三线表只有一列以“状态”结尾时，按明确状态区分达标、滞后与进行中。异常状态加深底色并突出首列对象，保留状态原文。没有给定状态时不按数值高低猜测。
- **减少讲解页的小字与孤字换行。** 双栏、图文、决策页和表格根据空间调整字号，同级说明保持一致。按时间或步骤讲解时，可选同向排列的图文序列。

### 与 v4.7 的对照

使用相同的五页虚构蓝图，分别通过 v4.7 和 v4.8 部署包离线导出。以下为该样稿的实际字号，单位为磅。内容更长或数据更密时，字号会随版面调整。

| 样稿读数 | v4.7 | v4.8 |
| --- | ---: | ---: |
| 两项同级主数字 | 42 | 86 |
| 目标说明 | 12 | 20 |
| 四行表格正文 | 12 | 18 |
| 审批金额 | 48 | 84 |
| 单系列柱图读数 | 9 | 17 |

### 验证范围与限制

- **单智能体实跑**　v4.7 和 v4.8 开发候选分别制作经营复盘、新人培训各一份，每份 5 页，两个版本均交付 2/2。样本量较小，培训稿仍出现重复修改和小字。本次发布前的组合图、表格与正文换行修订采用离线回放复测，未重新调用模型。
- **发布包离线回放**　用最终包重新导出上述候选的两份蓝图，共 10 页。另以项目交付、采购、质量整改、运维四组虚构内容复测 8 页，核对 42 个图表数据点和 64 个表格单元格，内容保持一致。
- **工程验证**　281 项自动化测试通过，含 8 项安全与打包专项。独立边界脚本和 6 项核心流程通过。干净解压后 7 个固定场景共 39 页通过，0 错误、0 告警。待入包源码和临时 ZIP 均通过本地扫描。
- **仍需留意**　密集图可能保留小字号或隐藏柱底标签。自定义状态词及“风险等级”等列不会自动推断异常。长文换行、业务结论与数据口径仍需复核。WPS 实机与内部 SkillHub 复扫待验证。详见[问题记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.8/docs/ISSUE_FIX_LOG.md)。

### 部署与回退

下载 [byd-ppt-maker.zip](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.8/byd-ppt-maker.zip) 上传至 SkillHub。GitHub 自动生成的 Source code 供源码查阅。如需回退，请使用 [v4.7 原始部署包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.7/byd-ppt-maker.zip)。

部署包共 336 个文件，71,954,930 字节（68.62 MiB）。SHA-256 为 `8d010ca3ab7a8cf5c6f283fe73230110d37e92b496e4fe318cdd87c51997adeb`。

## v4.7 · 模型自主选用 350 件素材，正文排版可检测大幅留白

本版适合需要结合原始附件与内置素材制作培训、技术分享和经营汇报的场景。保留 16 套主题和现有宏体系，完整图库随包离线部署。

### 主要变化

- 过去按主题查图容易遗漏正文素材。现在模型可在选版时同时浏览 1–3 个分类，按含义选择 ID，多页共用。17 类目录覆盖 200 件场景图、配图和主体，64 件辅助标注和 86 个去重图标。
- 短文并列时根据可用空间调整字号、间距和图标位置。核验按可见文字行反馈上下留白，仅供改稿参考。没有合适的图片时可保留文字页。
- 支持将符合内置格式的矢量插画和标注导出为可编辑的组合图形。蓝图引用未登记的图标时保留原文并提示，避免显示含义错误的替代图标。

### 验证范围

DeerFlow 2.3.0-dev 与 DeepSeek V4.1 Flash 1017 使用相同的入职培训、技术分享、模拟经营复盘三组输入。基线为选材改造前的本地开发版。各组末次成功导出的耗时相加，Token 为输入和输出合计，重导仅计首次成功后的额外成功导出。

| 轮次 | 导出任务 | 页数 | 末稿耗时合计 | Token 合计 | 重导 |
| --- | --- | --- | --- | --- | --- |
| 改造前 | 3/3 | 30 | 294.3 秒 | 1,694,249 | 2 |
| 改造首轮 | 3/3 | 28 | 499.5 秒 | 2,970,358 | 4 |
| v4.7 | 3/3 | 28 | 443.8 秒 | 2,528,729 | 3 |

最终轮技术稿保留 5/5 张用户原图，正文另选 3 个图标和 2 个透明主体。入职稿使用 6 件办公主体，经营稿保留 3 张原生图表。最终轮三次重导的图纸均有变化。总耗时和 Token 仍高于改造前，样本量有限。

- 离线回放同文技术稿，第 12、13 页正文文字的纵向跨度由 19% 增至 26%，仍能提示偏空。人工指定素材的对照示例不计入实跑。
- 主测试环境 273 项中 272 项通过，跳过的可选 DeerFlow 图测试在独立环境补测通过。核心流水线 6/6 通过。重新打包后，7 组固定蓝图共 39 页通过离线检查、截图及导出，零错误、零警告。
- 时间线仍可能留白偏多。经营稿存在趋势文案误判，LibreOffice 下个别双轴图标签拥挤。需核对业务结论。WPS 实机与内部 SkillHub 复扫待验证。详见[问题清单](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.7/docs/ISSUE_FIX_LOG.md)。

### 部署与回退

下载 [byd-ppt-maker.zip](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.7/byd-ppt-maker.zip) 上传至 SkillHub。GitHub 自动生成的 Source code 仅供源码查阅。需回退时可下载 [v4.6.1 原始部署包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.6.1/byd-ppt-maker.zip)。

部署包共 336 个文件，71,950,433 字节（68.62 MiB）。SHA-256 为 `83c4ee18451921a1ebe1fa48597da487d5bbbec047a2ab42df80baf12ddf6c30`。

## v4.6.1 · 修订离线图片读取与写锁超时，打包前后双重检查

本次修订针对 V4.6 上传 SkillHub 时收到的 6 条告警，适用于内网离线制作、预览和导出 PPT。**本地检查已通过，内部 SkillHub 复扫待验证。**

### 解决了什么问题

- 图片读取先校验路径和文件类型，再通过只读流解码。图纸中的图片引用限制在图纸目录和内置资源目录内。
- 标题字号调整有明确的尝试上限。读取锁文件状态失败时也会检查超时，避免持续等待。
- 预览缓存只处理本地文件地址，移除网络库导入，无需新增联网权限。

### 现在能做什么

打包时先检查待入包源码，再检查临时 ZIP 中的实际代码、清单和文件完整性。检查失败时保留上一次通过的包。仓库协作规范已加入安全规则和回归流程。

### 如何验证

- 本地复查 225 个文件，逐项与源码比对。30 个 Python 文件未命中本次涉及的扫描规则，158 张内置位图均可解码。
- 260 项回归通过，其中 259 项在主环境通过，1 项在 DeerFlow 环境单独验证。另通过 6 项核心流程、边界脚本和 7 个端到端场景。
- 用 V4.6 和本版解压包离线导出相同的 4 套样稿。两轮比对的 51 个 PPTX 关键部件均一致。首轮有 3 页浏览器预览出现像素差异，在全新目录复测后 18 页像素均一致。

### 仍有限制

本地规则依据已收到的告警建立，内部平台的完整扫描规则未知。此次未重新调用模型评测。详见[问题清单中的 ISS-020、ISS-182 和 ISS-183](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.6.1/docs/ISSUE_FIX_LOG.md)。

### 部署包

[下载 byd-ppt-maker.zip](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.6.1/byd-ppt-maker.zip) 用于 SkillHub 上传。GitHub 自动生成的 Source code 压缩包仅供查看源码。

SHA-256　`0ad0cbf6ba0e636fd4f4ce244807c2692aca4ed3e0042fac3315e8438feaa5c4`

## v4.6 · 保留组合图主次轴与缺测值，给横向截图更多空间

适合重制旧稿、展示代码或架构截图，以及交付可编辑的数据图表。仍保留 16 套主题和 29 个宏。

### 解决了什么问题

组合图转换可能丢失系列或坐标轴信息，缺测点可能被写成零，固定图文栏让横向截图过小。

### 现在能做什么

保留受支持组合图的系列、单位格式与主次轴，缺测值留空，对不支持的类型给出提示。统一更多预览和导出样式，根据图片比例和说明文字调整栏宽。

### 如何验证

8 张历史原生图表往返核对通过。相对 V4.5.1，第二轮 17 组都有核验稿，15 组完整交互通过，19 张附件原件全部保留。图文栏修订后另跑 3 组，全部通过。固定蓝图中两张代码图各自的页面占比从 20.2% 提高到 36.3%，独立重新选版时为 27.8%。

### 仍有限制

与 V4.5.1 共同有稿的 16 组中，总 Token 减少 9.7%，末稿中位耗时增加 18.1%。全轮同轮重导仍为 21 次。主题选择与局改目标缺失各影响一组。WPS 和 PowerPoint 实机显示仍待核验。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.6/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.6/docs/EVAL-v4.6.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.6)

SHA-256　`477ae99f38b23e1bed5f782404d70f503574a688665e151daf24a389ed7d0643`

## v4.5.2 · 无图封面改用全宽标题，章节保留主体，结尾按需收束

适合技术分享、项目汇报和业务复盘。保留 16 套主题与 29 个内置宏。

### 解决了什么问题

缺图时封面右侧仍有空色块，章节可能漏掉透明主体，总结页空间分配固定，结尾自动追加问答。

### 现在能做什么

无图可用浅色或深色渐变的全宽标题，有图可用全幅场景图或透明主体。章节按素材选版，总结按行数分配空间，结尾可以一句主张、行动项或简短致谢收束。

### 如何验证

用相同的 67 份历史蓝图离线回放 281 张关键页。63 张宏封面中空侧栏从 15 张降至 0 张，32 张透明主体和 16 张场景图封面全部保留。72 项行动全部保留，原有 9 处双框和 5 处自动问答消除。

### 仍有限制

已有蓝图须重新编译才会应用新布局。本版未单独重跑 17 组真实模型会话，选图和选版效果仍取决于模型。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.5.2/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.5.2/docs/ISSUE_FIX_LOG.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.5.2)

SHA-256　`2ae16f93aafb77f223036d5296d274329395f5d6715a6fe38dd6ef694d799173`

## v4.5.1 · 集中预览原图，提前核对数字和表格

适合带多张截图、表格和来源数据的技术分享。

### 解决了什么问题

逐张查看素材费时，数据遗漏或表格越界可能在导出后才发现。

### 现在能做什么

写稿前集中预览附件，编译时检查数字和表格。单图可省略图注，弹性行列为连线标签留出空间。

### 如何验证

发布包真实 17 组中，16 组有核验稿，14 组完整通过。已出稿的 14 张独立附件均为原件。

### 仍有限制

另 5 张来自无稿的任务。全量口径为 14/19，不能据已出稿样本推断全部任务都成功。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.5.1/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.5.1/docs/EVAL-v4.5.1.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.5.1)

SHA-256　`7c68a4909e4326a67bf5c9ef1ea94dc72e9b9e17f80023dbb8ada21d647e127a`

## v4.5 · 复用参考稿风格，给正文大图更多空间

适合参考已有演示稿的配色和标题样式，重新编排文档及截图。

### 解决了什么问题

模板视觉线索不易复用，图注或短标题也会挤占主图空间。

### 现在能做什么

直接查看参考稿配色与标题样式，短标题单图页放大图片，核验与出图共用结果。

### 如何验证

固定蓝图离线回放中，文档配图案例 17 页，参考稿配文档案例 14 页。两组各 5 张附件均按原件嵌入。

### 仍有限制

该项回放只验证相同输入下的排版，无法单独证明模型选版或整段会话提速。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.5/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.5/docs/EVAL-v4.5.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.5)

SHA-256　`a9ae9d3a92f79662233d85ecbe9bc4f7fe6826f507fae063f7bd531e2e2815df`

## v4.4 · 常规页优先用内置宏，复杂内容可弹性排版

适合把文档、图片或参考演示稿组合成一套新稿。

### 解决了什么问题

完全手工定位容易造成目录叠字、图文挤压或图片缩小。

### 现在能做什么

支持 29 个内置宏，复杂页面可切换到弹性布局，特殊构图保留自由画布。导出时可同时核对版面和成品。

### 如何验证

首轮 17 组真实交互中，16 组有核验成品、15 组完整通过，采用 19/19 张附件。

### 仍有限制

选版由模型决定。共同有稿的 16 组相对 V4.3 首稿中位时间缩短 3.3%，末稿时间增加 22.3%。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.4/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.4/docs/EVAL-v4.4.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.4)

SHA-256　`a97e48b0371f8141599f6177aee25f53255cdb5d39a00e210bc9567dd5ea6f43`

## v4.3 · 写稿前预览内容，统一图表刻度与核验流程

适合资料多、需要比较多个图表的汇报。

### 解决了什么问题

起稿前不易快速掌握附件内容，同组图表的刻度也容易影响横向比较。

### 现在能做什么

可预览内容、共享图表刻度并复用部分导出核验结果。

### 如何验证

15 题实跑中，核验成品从 V4.2 的 14 份增至 15 份，完整交互和机审同时通过从 11 组增至 12 组。

### 仍有限制

共同有稿的 14 题，末稿中位时间从 130.55 秒增至 167.80 秒。工具改进没有带来全程提速。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.3/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.3/docs/EVAL-v4.3.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.3)

SHA-256　`415d080cf4e05755f6b9f937852e09b47dc3463e8bd6e40b6609dd0e9875fddc`

## v4.2 · 图片填充随稿导出，防止交付旧版图纸

适合原稿转换、带图形蒙版的设计和反复改稿。

### 解决了什么问题

形状内的图片在预览里可见，打开成品却可能缺失。蓝图更新后也可能误导出旧图纸。

### 现在能做什么

统一检索版式和素材，使用原生图片填充，检查导出版本和文件完整性，回滚时保留来源信息。

### 如何验证

历史记录 ISS-124、ISS-127 和 ISS-130 覆盖旧稿导出、图片填充往返和版本回滚。

### 仍有限制

任意第三方演示稿可能包含不支持的对象，转换后仍需查看损失说明。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.2/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.2/docs/ISSUE_FIX_LOG.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.2)

SHA-256　`749c0d06e7c9e59ad5db05a32f26afddadc370be44beabacf8a5ac3fd3d19cd3`

## v4.1 · 组合式设计工具与 DeerFlow 交付验证

适合在桌面智能体中组合版式、核对原始资料并交付成稿。

### 解决了什么问题

查找设计写法需要多次翻阅资料，导出后也容易重复交付同一份文件。

### 现在能做什么

支持组合设计工具和来源复查，用导出回执说明成品位置。仓库提供可复跑的交互验收场景。

### 如何验证

历史两轮各实跑 15 题。共同完成的 10 题中，同稿重导由 5 次降到 0 次。

### 仍有限制

该对照包含交付路径说明的变化。修改内容后重新导出的情况仍然存在。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.1/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.1/docs/DeerFlow-Eval-2026-12-17.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.1)

SHA-256　`7eb01ebcd98445ce89057c72f2f4dcc9e6b9409dfdc2b8e65fa660dfb4181ba2`

## v4.0 · 提前发现内容截断、模板残留和图表数字偏差

适合篇幅较长、含数据图表或多次局部修改的汇报。

### 解决了什么问题

内容被截掉、模板旧文字残留和重编覆盖局部修改，都可能到交付前才发现。

### 现在能做什么

提供内容截断详情、模板残留检查和图表数字对照。重编前保护已修改的稿件，可集中查看需要复查的页面。

### 如何验证

版本记录 ISS-046 中的 5 个端到端场景均通过。

### 仍有限制

数字能对上仍需人工核对指标含义、单位与结论。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v4.0/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v4.0/docs/ISSUE_FIX_LOG.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v4.0)

SHA-256　`6f3975d37726f6af9edd689edc9694fcc55097b4eec891fac68530bf90268b70`

## v3.0 · 可控图片裁切、缺图提醒与自由画布示例

适合需要决定图片保留区域，或使用复杂图文构图的演示稿。

### 解决了什么问题

图片路径失效时难以及时发现，裁切后主体也可能偏出画面。

### 现在能做什么

编译时报告缺图，预览、导出和局改共用裁切位置。可查阅 20 套内置宏和自由画布写法。

### 如何验证

历史版本提供 21 页示例，覆盖 20 个宏和 1 个自由画布示例。此版对应 v3.0-pre-v4。

### 仍有限制

仅有缺图检查无法判断选图是否贴题。需要复现布局修订前的效果时可查阅 v3.0-pre-layout-fix。

### 部署包

在该版本下下载 `byd-ppt-maker.zip`，上传 SkillHub。GitHub 自动生成的 Source code 包仅供查看源码。

[下载部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v3.0/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v3.0/docs/ISSUE_FIX_LOG.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v3.0)

SHA-256　`84256aa51018dfb9c8fb2afb0ed5df2e967f4f15f7339607c1862bbab9c6bf18`

## v2.0 · 改善品牌标志对齐与深色封面的可读性

适合需要品牌标志、深色封面和内网离线交付的业务汇报。

### 解决了什么问题

标志位置容易偏移，深色封面小字不够清晰，短句末字可能单独落行。

### 现在能做什么

按需启用品牌标志并在封面右上角对齐，优化深色文字对比和换行。精简装饰字体，增加打包前检查。

### 如何验证

历史稳定标签记录 10/10 份原生文件结构审计通过。新标签与 v2.0-stable 指向同一提交，已包含 V2 开发分支的最后改动。

### 仍有限制

原包含 README，排版参考文档与该提交存在差异。保留原件供复盘，文档以标签源码为准。

### 历史归档

此包保留历史行为，仅用于复盘。请查看上面的兼容性限制。

[原始存档](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v2.0/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v2.0/docs/ISSUE_FIX_LOG.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v2.0)

SHA-256　`32f8d5b967d7d9b6e8c82c52570c0af0c7b07f5e9f9dfe3bc7c7786dfc2fce0e`

## v1.0 · 原生可编辑 PPT 与离线素材查询

适合回看早期的内网制作流程，文字和图形可以直接在演示文稿里修改。

### 解决了什么问题

默认阴影容易让色块和分隔线显得发灰，缺少字体时标题也可能走样。

### 现在能做什么

清除 Office 的默认阴影，限制易缺失的字体。可在排版前查找本地素材、查看图片尺寸和比例。

### 如何验证

本次核对了历史源码和原包完整性。原标签 v1.0-stable 与 v1.0-archive 均指向同一提交。

### 仍有限制

原包使用旧版看图工具名，包含 README，并触发现行打包扫描的关键词提示。仅作归档，未按当前环境重新验收。

### 历史归档

此包保留历史行为，仅用于复盘。请查看上面的兼容性限制。

[原始存档](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/tags/v1.0/dist/byd-ppt-maker.zip) · [查看验证记录](https://github.com/bankshotbandwidth/PPT-design-skill/blob/v1.0/docs/ISSUE_FIX_LOG.md) · [浏览版本源码](https://github.com/bankshotbandwidth/PPT-design-skill/tree/v1.0)

SHA-256　`ef5d06a9e0cf3ba43f01c2c414992eee5467e0bb2671aa37d941c422eef35aa1`
