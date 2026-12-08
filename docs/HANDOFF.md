# BYD Enterprise PPT Maker Skill（`byd-ppt-maker`）项目交接文档（HANDOFF）

> **交接日期**：2026-12-08  
> **项目路径**：`d:\04_个人\海报制作skill\byd-ppt-maker`  
> **GitHub 仓库**：`https://github.com/bankshotbandwidth/PPT-design-skill`（`main` 分支已同步）  
> **参考母本**：
> - `kimi-slides` 归档：`d:\04_个人\海报制作skill\PPT制作skill`（`.pptd v2` 协议、反卡片审美纪律与字体参考）
> - 现有海报制作 Skill：`d:\04_个人\海报制作skill`（共享底座、7 大品牌 VI、本机 Edge 硬检与取色器）

---

## 一、 项目背景与已完成状态总览

本项目面向比亚迪集团纯内网桌面智能体，基于 **`kimi-slides` 的 `.pptd v2` 图纸路线** 与 **现有海报 Skill 的纯内网双闭环架构**，已完成 **v1.0 全链路工程实现、视觉资产建库、自动化测试验收、文档与 GitHub 推送**。

### 核心已交付能力（100% 实测通过）
1. **纯 Python 六合一 CLI 工具链**（`scripts/byd_ppt.py`，零 `kimi-slides.exe` 依赖，100% 自主可控）：
   - `compile`（`scripts/core/skeleton_expander.py`）：14 套去圆角卡片化瑞士 12 列栅格骨架宏，将高层 `blueprint.yaml` 确定性编译为 `[960, 540]`（`1px = 1pt = 12700 EMU`）标准 `.pptd v2` 目录（`deck.pptd + pages/*.page + media/`）。
   - `check`（`scripts/core/schema.py` + `scripts/core/checker.py`）：
     - Layer 1 静态校验：YAML 语法、必填字段、`$theme` 引用、画布越界、图表数据/环路/瀑布汇总校验、反 AI 卡片警告（`AiCardPatternWarning`），支持 `--level auto` 自动修复。
     - Layer 2 本机 Edge 真实字形硬检：实测 `TextOverflow`（精确到 px）、`TextOcclusion`、`SrcNotFound` 与中文标题末行单字寡行（`ChineseOrphanWrap`）。
   - `screenshot`（`scripts/core/renderer_html.py`）：严格 `[960, 540]` 绝对定位镜像渲染 `@2x` PNG（`1920×1080`）+ 页码角标置顶零遮挡的 `contact_sheet.png` 九宫格全览图（用于内部 `Qwen-VL` 视觉终检）。
   - `export`（`scripts/core/exporter_pptx.py` + `shape_ooxml.py` + `chart_builder.py`）：**100% 原生可编辑 OOXML `.pptx` 导出**，覆盖全部 7 种 `.pptd v2` 元素：
     - `text`：富文本 HTML 子集转原生 `txBox`（零默认边距、禁用不可控 `auto_size`、支持安全办公字栈映射防跑版）；
     - `shape`：177 种 OOXML `prstGeom` + `adjustments` + `custom` SVG 路径转 `<a:custGeom>` 原生矢量形状；
     - `line`：原生连接符与箭头（`stealth/arrow/diamond/oval`）；
     - `image`：Pillow 精准 `cover/contain/crop/roundRect/ellipse` 预处理 + SVG 矢量转 `@3x` 透明图；
     - `icon`：60+ 离线矢量办公图标（`scripts/shared/icons.py`）；
     - `table`：原生合并单元格表格 + `lxml` 单边细线支持金融研报级三线表；
     - `chart`：双轨可编辑——9 类常规图表导出为**带内嵌 Excel 数据的原生 PPT 图表**；瀑布图自动编译为**原生矢量矩形组 + 可编辑数字文本框**。
   - `convert`（`scripts/core/converter_pptx.py`）：支持员工上传既有 `.pptx` 模板/旧 PPT 逆向解析为 `.pptd v2 + pages/*.page + media/` 进行二次编辑。
   - `patch`（`scripts/core/patch_deck.py`）：单页改字、整套换主题、Opt-In 开关 7 大品牌矢量 Logo、删页与 `.snapshots/rev_N` 版本回滚（`< 1.5s` 重出）。

2. **离线高审美资产库（100% 离线自包含，拦截一切外网请求）**：
   - **104 张 `seedream-5-5` 预烘焙无字精选底图**（`assets/curated_media/manifest.json`）：
     - `covers_16x9/`：**50 张**左 55% 留白 `1920×1080` 封面（28 张科技商务/建筑 + 12 张清亮温暖 + 10 张清新插画风）；
     - `chapters_16x9/`：**22 张**低对比章节过渡纹理（8 浅色 + 8 深色 + 6 清亮温暖）；
     - `insets_4x3/`：**32 张**内页 `1600×1200` 实证与概念配图（20 张商务/工业 + 6 张清亮温暖 + 6 张清新插画风）；
     - 配套 5 张速览墙：`covers_sheet.jpg`、`chapters_sheet.jpg`、`insets_sheet.jpg`、`warm_bright_pack_24.jpg`、`illus_fresh_pack_16.jpg`。
   - **13 款压缩子集化免费商用字体**（`assets/fonts/`）：从 Kimi 内置字体用 `fontTools.subset` 压缩（`64.5 MB → 21.8 MB`），完整保留 GB2312 6,763 常用汉字 + 比亚迪业务术语。
   - **12 套杂志级预置主题母版**（`assets/themes/themes.json` + `themes_picker.png`）。
   - **7 大品牌 Opt-In 官方 VI**（`assets/brands/` + `scripts/shared/brand_vi.py`）：`byd / denza / yangwang / fangchengbao / findreams / dynasty / ocean`。
   - **7 大比亚迪本地化场景指南**（`references/scenarios/01~07`）：经营管理汇报、技术架构与研发评审、品质安全与 8D 复盘（已移除纯学术场景）、商务合作与立项提案、市场分析与经营决策、内部培训课件、品牌与产品技术发布。

3. **文档与成品作品集**：
   - 核心指令（含模糊需求一次性追问门禁）：`SKILL.md`
   - 通俗工作原理讲解文档：`docs/SKILL_GUIDE.md` + 离线交互网页 `docs/SKILL_GUIDE.html`
   - 内网部署与宿主集成指南：`docs/DEPLOYMENT_GUIDE.md`
   - 7 大场景实测原生 `.pptx` 与九宫格成品墙：`examples/README.md` + `examples/01~07/`

---

## 二、 自动化测试与回归验证命令（新会话改完代码必跑）

所有测试均在本地 Windows + Python 3.14 + `python-pptx 1.0.2` + 本机 Edge 实测 **100% PASS（0 Error / 0 Warning）**：

```powershell
cd "d:\04_个人\海报制作skill\byd-ppt-maker"
python tests/test_core_pipeline.py             # 6步端到端核心流水线（含 convert 与 patch 回滚）
python tests/test_unit_and_edge_cases.py       # 全部7类原子图元 + 环形/瀑布图 + 负面规则拦截
python tests/run_e2e_7scenarios_benchmark.py   # 7大比亚迪场景全量基准测试 + 更新 examples/ 成品
```

---

## 三、 必须坚守的工程与业务红线

1. **中台去部门化**：严禁默认写死任何开发部门（如“大数据管理部”“AI研发中心”）或硬编码 `BYD`；所有品牌 Logo 与署名严格 Opt-In / 提取自用户输入。
2. **模糊需求防跑偏**：极模糊输入必须触发 `SKILL.md` 中的**一次性追问门禁**（绝不连环追问，绝不脑补虚构数据）。
3. **纯内网 0 外网依赖**：`scripts/shared/browser_engine.py` 强制拦截一切 `http://` / `https://` 请求，严禁引入外部 CDN 字体、图标或图片 URL。
4. **100% 原生可编辑 `.pptx`**：任何新增版式宏或信息图组件，必须同时在 `renderer_html.py`（截图）与 `exporter_pptx.py`（原生 OOXML）保持 1:1 一致，严禁偷懒拍扁成死图。

---

## 四、 下一阶段待推进方向（紧接本会话末尾讨论）

内部同事实测反馈：**整体排版和可编辑性表现良好，但当前默认浅色主题（如暖纸墨绿黄铜 + 比亚迪红 Logo）偏沉稳严肃、配色不够活泼，且可进一步拉高视觉创意上限**。

关于下一阶段视觉体验全面升级的 7 大维度具体技术方案与优先级排期，请直接查阅配套文档：
👉 **`docs/VISUAL_UPGRADE_ROADMAP.md`**

### 新开会话快速启动提示词参考
> “请先阅读 `d:\04_个人\海报制作skill\byd-ppt-maker\docs\HANDOFF.md` 和 `docs/VISUAL_UPGRADE_ROADMAP.md`，我们要开始推进 `byd-ppt-maker` 的视觉上限升级（例如第一梯队的高明度活泼主题、柔彩胶囊/荧光笔高亮、Apple Bento 版式宏与聚焦高亮图表），先确认改动方案再执行并跑全量回归测试推送 GitHub。”
