# BYD Enterprise PPT Maker Skill（`byd-ppt-maker`）项目交接文档（HANDOFF）

> **更新日期**：2026-12-09  
> **项目路径**：`d:\04_个人\海报制作skill\byd-ppt-maker`  
> **本机模拟测试安装路径**：`C:\Users\Administrator\.agents\skills\byd-ppt-maker`（工具绑定为 `read_file` + `seedream-5-5` MCP，用于本机全真生产模拟）  
> **GitHub 仓库（公司内部 SkillHub 部署源）**：`https://github.com/bankshotbandwidth/PPT-design-skill`（`main` 分支已同步，工具绑定为内部 `multimodal_understanding` + `text2img-drawer`）  
> **参考母本**：
> - `kimi-slides` 归档：`d:\04_个人\海报制作skill\PPT制作skill`（`.pptd v2` 协议、反卡片审美纪律与字体参考）
> - 现有海报制作 Skill：`d:\04_个人\海报制作skill`（共享底座、7 大品牌 VI、本机 Edge 硬检与取色器）

---

## 一、 项目当前版本与已完成能力总览（v2.0 · P0+P1+P2 全量闭环）

本项目面向比亚迪集团桌面智能体（同时兼容 Windows 本地运行时与 Linux 云端容器运行时），已全面完成 **v1.0 底座 + `VISUAL_UPGRADE_ROADMAP.md` 全部三大梯队（P0 / P1 / P2）视觉跃迁升级 + 48 款透明底 3D 主体扩容 + 16 套真实成品模板速览墙 + 全链路深度审计优化**，所有自动化测试 **100% PASS**。

### 核心已交付能力（100% 实测通过）
1. **纯 Python 七合一 CLI 工具链**（`scripts/byd_ppt.py`，零 `kimi-slides.exe` 依赖，100% 自主可控）：
   - `compile`（`scripts/core/skeleton_expander.py`）：
     - **20 套原生可编辑骨架与矢量信息图宏**（14 套瑞士 12 列栅格基础宏 + 6 套高阶视觉/信息图宏：`bento_asymmetric` 非对称 Apple Bento 拼图、`flywheel_cycle` 环形飞轮、`funnel_pyramid` 漏斗/金字塔、`progress_bars_board` 进度条/哑铃看板、`pictogram_stats` 象形图标阵、`matrix_2x2` 四象限气泡矩阵）。
     - 支持主题 ID 或速览墙数字编号 `1~16` 直接解析；支持 `tags` / `badge` 柔彩胶囊、`title_highlight` / `quote_highlight` 荧光笔高亮、`pill_deltas` 胶囊涨跌标、`watermark` 出血巨型水印、`image_shape: arch|pill|cutout` 异形裁切与破框透明主体、`floating_badge` 悬浮数据浮标、`auto_palette_from_cover` 封面图色共生取色、`style_reference` 风格 DNA 迁移与 `morph: true` 平滑切换。
     - 自动将用户本地文件夹图片（含宏图、背景图及自由 `elements` 图片）本地化拷入 `deck/media/`，封面左渐变护字层动态匹配当前主题 `bg/darkBg`。
   - `check`（`scripts/core/schema.py` + `scripts/core/checker.py`）：
     - Layer 1 静态校验：YAML 语法、必填字段、`$theme` 引用、画布越界、图表完整性/环路/瀑布汇总校验；升级 `AiCardPatternWarning` 精准放行无边框非对称 Bento 拼图，同时继续拦截等宽 AI 卡片堆砌；支持 `--level auto` 自动修复。
     - Layer 2 本机/云端无头浏览器真实字形硬检：实测 `TextOverflow`（精确到 px）、`TextOcclusion`、`SrcNotFound` 与中文标题末行单字寡行（`ChineseOrphanWrap`），并为 `watermark_*` 自动豁免误报。
   - `screenshot`（`scripts/core/renderer_html.py`）：严格 `[960, 540]` 绝对定位镜像渲染 `@2x` PNG（`1920×1080`）+ 页码角标置顶零遮挡的 `contact_sheet.png` 九宫格全览图（已 1:1 补全瀑布图、双轴柱线图防重叠标签、单柱聚焦高亮退灰与 `custom` 矢量透明度支持）。
   - `export`（`scripts/core/exporter_pptx.py` + `shape_ooxml.py` + `chart_builder.py`）：**100% 原生可编辑 OOXML `.pptx` 导出**，覆盖全部 7 种 `.pptd v2` 元素：
     - 内置 `_SvgRasterizerPool` 单浏览器池化缓存，图标与品牌 Logo 导出提速至 **40 倍**（基准场景从 `13.6s` 降至 `7.3s`）；
     - 文本框支持 `<a:alpha>` 透明度导出、富文本 HTML 子集与安全办公字栈映射，超大 `$bigNum` 指标启用 `Coda` 几何数字展示字；
     - 图表双轨可编辑：支持**单柱聚焦高亮 + 非重点退灰 `#CBD5E1` + 原生注释胶囊**，支持**原生 Excel 复合双轴柱+线组合图**（柱状标签 `inBase` 白色置底、折线标签顶部同色加粗，彻底防重叠），以及原生矢量瀑布图；
     - 支持 OOXML 原生 **Morph 平滑切换**（`<mc:AlternateContent><p159:morph option="byObject"/>` + 旧版淡入回退）与 `morphId → !!<morphId>` 跨页锚点命名。
   - `convert`（`scripts/core/converter_pptx.py`）：支持既有 `.pptx` 逆向解析为 `.pptd v2 + pages/*.page + media/` 二次编辑。
   - `patch`（`scripts/core/patch_deck.py`）：单页改字、整套换主题（支持数字 `1~16`、暗色主题自动匹配浅色反白 Logo）、Opt-In 开关 7 大品牌矢量 Logo、删页与 `.snapshots/rev_N` 回滚（`< 1.5s` 重出）。
   - `style-dna`（`scripts/shared/color_extractor.py`）：`< 35ms` 纯离线参考图风格 DNA 提取，输出明暗模式、WCAG-AA 全套色板、6 色图表色板与最邻近内置主题 ID。

2. **离线高审美资产库（100% 离线自包含，拦截一切外网请求）**：
   - **154 张预烘焙无字精选视觉库**（`assets/curated_media/manifest.json`）：
     - `covers_16x9/`：**52 张**左 55% 留白 `1920×1080` 封面（28 张科技商务/建筑 + 14 张清亮温暖含 `cov_warm_13/14` + 10 张清新插画风）；
     - `chapters_16x9/`：**22 张**低对比章节过渡纹理（8 浅色 + 8 深色 + 6 清亮温暖）；
     - `insets_4x3/`：**32 张**内页 `1600×1200` 实证与概念配图（20 张商务/工业 + 6 张清亮温暖 + 6 张清新插画风）；
     - `cutouts_png/`：**48 款**透明底 3D 悬浮立体主体（覆盖汽车三电/智驾、AI 研发、品质 8D、经营决策、培训与绿色能源全场景，经 `scripts/merge_cutouts_pack.py` 自动裁边压缩）；
     - 配套 6 张速览墙：`covers_sheet.jpg`、`chapters_sheet.jpg`、`insets_sheet.jpg`、`warm_bright_pack_24.jpg`、`illus_fresh_pack_16.jpg`、`cutouts_sheet.jpg`。
   - **16 套杂志级预置主题母版**（`assets/themes/themes.json`）：原 12 套 + P0 新增 4 套高明度活力主题（`vibrant_cobalt_coral`、`fresh_mint_amber`、`byd_vibrant_white_red`、`sunrise_peach_indigo`）。
   - **16 套真实成品主题模板速览墙**（`assets/themes/themes_picker.png`，`2360×1606`）：由 `scripts/build_themes_showcase_picker.py` 用真实引擎逐套渲染 16 张真实成品页（融入真实封面、3D 主体、Bento、双轴/聚焦图表、拱门裁切与 Opt-In 品牌 Logo）拼合而成。
   - **13 款压缩子集化免费商用字体**（`assets/fonts/`，21.8 MB）+ **7 大品牌 Opt-In 官方 VI**（`assets/brands/`）+ **7 大比亚迪本地化场景指南**（`references/scenarios/01~07`）。

3. **交互流程、双端兼容、可视化文档与全量 UAT 交付物**：
   - **两段式选模板门禁**：需求模糊时先一次性追问核心需求（先不发模板墙），补齐后再发 `themes_picker.png` 供选 `1~16`；用户已上传文档/大段完整文本时直接展示 `themes_picker.png` 供选风格（若已指定风格或要求“直接出”则跳过）；交付后提示可随时换主题/底图/3D 主体/加 Logo/贴参考图。
   - **用户自有素材最高优先级**：优先扫描并使用用户本地文件夹自带的文档与真实照片/产品图，缺失处再用 154 张离线库补齐。
   - **多模态终检防卡死兜底**：视觉精修上限 `Max Retry <= 2`，满 2 轮且 `check` 为 `0 Error` 时强制放行导出；多模态工具临时报错/超时先重试最多 2 次，仍失败则降级跳过终检直接导出 `.pptx`。
   - **Windows 本地 / Linux 云端容器双端兼容**：`SKILL.md` CLI 路径统一使用正斜杠，`browser_engine.py` 在非 Windows 环境自动启用 `--no-sandbox --disable-setuid-sandbox --disable-dev-shm-usage`。
   - **面向业务与领导的配套文档与实测成品库**：
     - 离线交互式全景工作原理网页：`docs/SKILL_GUIDE.html`（含宏观 5 步流程图、6 层乐高透视交互器、7 大组件说明、双保险质检与原生导出对比，0 外网依赖）
     - 20 条可复制内部 UAT 测试集：`docs/INTERNAL_TEST_CASES.md`
     - 15~18 页长版 20 例全量 UAT 报告与 14 份成品 `.pptx`：`docs/UAT_TEST_REPORT.md` + `examples/uat_20_full/`（`20/20 PASS`，平均 `8.6~10.1s`/套）

---

## 二、 自动化测试与回归验证命令（改完代码必跑）

所有测试均在本地 Windows + Python 3.14 + `python-pptx 1.0.2` + 本机 Edge 实测 **100% PASS（0 Error / 0 Warning）**：

```powershell
cd "d:\04_个人\海报制作skill\byd-ppt-maker"
python tests/test_core_pipeline.py             # 6步端到端核心流水线（含 convert 与 patch 回滚）
python tests/test_unit_and_edge_cases.py       # 负面拦截 + 7类原子图元 + P0/P1/P2 全量能力专项验证
python tests/run_e2e_7scenarios_benchmark.py   # 7大比亚迪场景全量基准测试 + 更新 examples/ 成品
```

---

## 三、 本轮核心提交记录（`main` 分支）

| Commit | 变更摘要 |
| :--- | :--- |
| `47aedcf` | **P0 视觉跃迁**：4 套高明度活力主题、柔彩胶囊、荧光笔高亮、`bento_asymmetric` 宏、图表聚焦退灰 |
| `814f4ca` | **P1 视觉跃迁**：24 款透明底 3D 悬浮主体、5 大原生矢量信息图宏、拱门/胶囊裁切、浮标、`auto_palette_from_cover` |
| `e9b4fb4` | **P2 视觉跃迁**：复合双轴原生柱+线组合图、出血巨型水印、`Coda` 展示数字、OOXML Morph 平滑切换、`style-dna` CLI |
| `7836545` | 修复双轴组合图柱状（`inBase` 白色置底）与折线（顶部同色 `9.5pt`）数据标签重叠问题 |
| `b1d8c1d` | 透明底 3D 悬浮主体库由 24 款扩充至 **48 款**（离线视觉总库达 **152 张**） |
| `db33ae2` | 清理占位符与宿主表述，GitHub 发行版绑定内部工具 `multimodal_understanding` 与 `text2img-drawer` |
| `35a48f9` | 将 `themes_picker.png` 升级为 **16 套真实成品主题模板速览墙**（`build_themes_showcase_picker.py`） |
| `9df80e1` / `856b3c1` / `564ac2c` | 完善模板墙触发流程、VLM 满 2 轮强制导出 + 临时报错 2 次重试降级、跨平台正斜杠路径统一 |
| `e41c5f9` / `102f80a` | 深度审计 9 大优化（SVG 池化提速 40 倍、HTML 瀑布图、Linux 沙箱、暗色 Logo 修复、20 套宏规范手册），并保持 GitHub 内部工具绑定与本机模拟测试环境隔离 |
| `2fa17cc` | 升级离线交互式全景工作原理网页 `docs/SKILL_GUIDE.html`（面向业务与管理层，0 外网请求） |
| `4ceebbd` | 新增 20 例内部桌面智能体可直接复制实测的 UAT/QA 测试集 `docs/INTERNAL_TEST_CASES.md` |
| `f09096d` | 调用本机安装版 Skill 全量跑通 15~18 页长版 20 例 UAT（`20/20 PASS`），发布 14 份长版 `.pptx` 与 `docs/UAT_TEST_REPORT.md` |
| `812e8e7` | 新增 2 张 16:9 极简新能源建筑封面（`cov_warm_13/14`），封面库达 52 张、总离线视觉库达 **154 张** |

---

## 四、 必须坚守的工程与业务红线

1. **双环境工具绑定隔离**：
   - **GitHub `main`（SkillHub 内部部署源）**：`SKILL.md` 始终绑定内部工具 **`multimodal_understanding`** 与 **`text2img-drawer`**；
   - **本机模拟环境（`C:\Users\Administrator\.agents\skills\byd-ppt-maker`）**：可按需使用 `read_file` + `seedream-5-5` MCP 进行真实端到端测试，切勿将模拟工具名误推覆盖 GitHub 发行版。
2. **中台去部门化**：严禁默认写死任何开发部门或硬编码 `BYD`；所有品牌 Logo 与署名严格 Opt-In / 提取自用户输入。
3. **纯内网 0 外网依赖**：`scripts/shared/browser_engine.py` 强制拦截一切 `http://` / `https://` 请求，严禁引入外部 CDN 字体、图标或图片 URL。
4. **100% 原生可编辑 `.pptx`**：任何新增版式宏或信息图组件，必须同时在 `renderer_html.py`（截图）与 `exporter_pptx.py`（原生 OOXML）保持 1:1 一致，严禁偷懒拍扁成死图。
5. **后续可选演进方向**：若真实业务测试中发现员工高频需要“100% 保留外部复杂旧模板母版与动画、仅原地改字改数”，可按需补充一条 `python-pptx` **In-Place 原位修改**通道与现有 `convert` 翻新美化通道互补。
