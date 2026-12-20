# BYD Enterprise PPT Maker Skill（`byd-ppt-maker` · V5.0 独立试点）

[下载 V5.0 分支实验包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/refs/heads/dev/v5.0/dist/byd-ppt-maker.zip) · [下载 V4.10 稳定包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.10/byd-ppt-maker.zip) · [查看版本说明](docs/RELEASE_NOTES.md) · [历史版本与回退](https://github.com/bankshotbandwidth/PPT-design-skill/releases)

**这里是 V5.0 独立开发分支 `dev/v5.0`。** 以 v4.10 为基线，单智能体为新稿逐页设计，按图片主体、留白和明暗安排封面与章节标题。严格套版、旧稿和局改保留原图纸流程。查看[逐页设计指南](references/v5-design.md)、[素材构图指南](references/v5-visuals.md)与[真实模型试验记录](docs/V5-PHASE1.md)。

### 试用 V5.0

使用独立测试环境，避免替换同名稳定版。当前逐页 JS 路线仅在 macOS 系统沙箱下验证。宿主需预置受信的 Node 和 PptxGenJS，并将 NODE_PATH 指向单一离线依赖目录。预览需要 LibreOffice 与 pdftoppm。运行环境没有通过检查时，指定 V5 的评测应报告阻塞。

```sh
git clone --branch dev/v5.0 --single-branch https://github.com/bankshotbandwidth/PPT-design-skill.git PPT-design-skill-v5
cd PPT-design-skill-v5
python scripts/byd_ppt.py v5 doctor
```

[下载素材投票网页](https://raw.githubusercontent.com/bankshotbandwidth/PPT-design-skill/main/tools/ppt-vote/PPT素材评选.html) · [查看评选工具与使用说明](tools/ppt-vote/)（独立工具，不随 SkillHub 部署包分发）

新稿先选 16 套主题之一，已指定风格或授权代选可跳过。文档、表格和图片默认提供素材。有 PPT 且用途不明时，一次问清是沿用版式、借鉴风格、重新美化、局改还是只取资料。

V4.10 支持合并分类和关键词查找离线素材。严格套版时保留原图位，借风格和旧稿美化时按内容选图。带 3D 主体的封面、时间轴和审批表会根据空间调整字号。单智能体用相同的 5 个任务对照 V4.9，两版各交付 28 页。自排金额和技术说明仍可能偏小。详见 [V4.10 实跑对照与已知限制](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.10)。

V4.9 在 6 个既有宏中新增 12 种正文构图，可对照目标差距、分开呈现不同单位的趋势、按行名和表头强调异常，以及分列审批事项与行动安排。用 `ppt example cases` 查目录，`ppt example cases 培训 --theme 2 -o choices.jpg` 预览指定主题下的案例。详见 [V4.9 验证结果与已知限制](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.9) 和[选版指南](references/design-choices.md)。

V4.8 让同级指标和目标说明在投屏时更容易读清，修复混色柱线图多余标签遮挡，突出三线表中已明确的异常状态。保留 16 套主题、29 个宏和 350 件离线素材。干净部署包通过 7 个场景、39 页回归。密集图、长文与自定义状态词仍需复核。详见 [V4.8 验证结果与已知限制](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.8)。

V4.7 支持从 17 类、350 件离线素材中自主选图，跨页复用素材 ID，按可见文字检查正文留白。三组实跑均导出，耗时及 Token 仍高于选材改造前。部署包保留完整图库，大小 68.62 MiB。详见 [V4.7 验证结果与已知限制](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.7)。

V4.6.1 针对 SkillHub 上传告警修订本地图片读取、写锁超时及预览路径解析。打包前后均执行安全检查。已通过本地回归，内部平台复扫待验证。详见 [V4.6.1 发布说明](https://github.com/bankshotbandwidth/PPT-design-skill/releases/tag/v4.6.1)。

V4.6 保留 16 套主题和 29 个宏，改进原生组合图、文字与表格保真、图文栏宽度和预览复用。第二轮实跑 17 组都有核验稿，15 组完整通过。共同有稿任务总 Token 降低，末稿时间中位数上升。详见 [17 组对照与图文栏复验](docs/EVAL-v4.6.md) 和 [问题清单](docs/ISSUE_FIX_LOG.md)。

V4.5.2 优化封面、章节、总结和收尾。无图封面提供浅色和深色全宽标题，移除空侧栏。场景图、透明主体与行动项仍按内容选版，延续 29 个宏和 16 套主题。固定 67 份历史蓝图的 281 张关键页进行离线回放，63 张宏封面中的空侧栏由 15 张降至 0 张。真实模型对照仍以 V4.5.1 为基准。详见[验证记录和已知问题](docs/ISSUE_FIX_LOG.md)。

V4.5.1 支持用 `probe-media 图片目录 -o originals.jpg` 在写稿前浏览多张附件。编译时可提前核对数字和表格，单图页可省略图注，弹性行列为连线标签留出位置。品牌局改同步明暗色板。见 [DeerFlow 与 DeepSeek 1017 实跑对照](docs/EVAL-v4.5.1.md) 和 [问题清单](docs/ISSUE_FIX_LOG.md)。

V4.5 用 `python scripts/byd_ppt.py example quick` 一次看 29 个宏的字段和弹性布局。借鉴模板可从 `audit --outline` 获取配色与标题样式。图注贴合原图，短标题单图页优先放大图片。`export --verify` 共用核验和出图结果，按 layout_status 判断是否需要复查。见[离线回放与验证](docs/EVAL-v4.5.md)。

V4.4 逐页优先使用 29 个内置宏，复杂内容用弹性布局，自由画布保留给特殊构图。运行 `python scripts/byd_ppt.py example` 查看适用场景。用 `export --verify` 核验后导出，交付前可用 `audit 成品.pptx --deck deck` 复核文件与图纸。详见[实施方案](docs/V4.4-LAYOUT-PLAN.md)和[实测对照](docs/EVAL-v4.4.md)。

## 换电脑运行 V4

建议使用 64 位 Python 3.11–3.14、Git 和 Edge 或 Chrome。以下命令从 v4.10 稳定版标签拉取完整仓库，在项目自己的虚拟环境内安装依赖，并用固定样本验证编译、浏览器检查、截图和可编辑 PPTX 导出。自测不调用模型，不需要密钥。

```powershell
git clone --branch v4.10 --single-branch https://github.com/bankshotbandwidth/PPT-design-skill.git
cd PPT-design-skill
python -X utf8 tests/start_1017.py --smoke
```

在仓库根目录执行下一条即可用百炼 1017 独立制作三页脱敏样稿。首次按提示输入北京工作空间的完整 Base URL，末尾为 `/compatible-mode/v1`。密钥通过隐藏输入或环境变量 `DASHSCOPE_API_KEY` 提供。测试会向指定模型服务发送指引及所用材料，产生 API 用量。

```powershell
python -X utf8 tests/start_1017.py
```

- 只验证连接可加 `--probe`。测试旧稿美化加 `--case E8`。输出及调用记录位于 `workspace/ds1017/` 各次运行的子目录。
- 启动器仅用于研发，首次安装从当前 pip 源获取依赖，找不到本机浏览器时安装 Playwright Chromium。若系统仅有 `python3` 或 `py`，相应替换命令开头。虚拟环境保存在 `workspace/venv-v4/`。
- V4 离线部署使用 [v4.10 原版包](https://github.com/bankshotbandwidth/PPT-design-skill/releases/download/v4.10/byd-ppt-maker.zip)。本分支的 [dist/byd-ppt-maker.zip](dist/byd-ppt-maker.zip) 仅供 V5.0 试用。研发测试器、样本、项目文档仅在完整仓库中，不随部署包分发。
- [DeerFlow 主 Agent 安装与复跑](docs/DeepSeek-1017-Eval.md#可选的-deerflow-主-agent-对照) · [15 场景验收结果](docs/DeerFlow-Eval-2026-12-17.md) · [分轮计时 CSV](docs/eval_assets/deerflow-2026-12-17.csv)
- [1017 使用与网关配置](docs/DeepSeek-1017-Eval.md) · [V4 诊断与改进建议](docs/V4-1017-Diagnosis.md) · [V4 升级实施计划](docs/V4-Design-Upgrade-Plan.md) · [40 项能力与验收](docs/T10-Verification.md) · [问题记录](docs/ISSUE_FIX_LOG.md)
- 前期研究包括 [架构评审原稿](docs/PPT-Skill-V3-Architecture-Review.docx)、[七项优化实施指南](docs/PPT-Skill-V3-Implementation-Guide.docx)、[审美基线](docs/PPT-Skill-V3-Design-Baseline.md) 和 [可离线打开的 HTML](docs/PPT-Skill-V3-Design-Baseline.html)。这些文档以 V3 为基线，当前执行方式以上述 V4 指南为准。

> **新手同事、产品经理与内部部署同学推荐入口**：
> - **交互式可视化工作原理演示网页（双击浏览器直开，100% 纯内网离线，可点击演示全流程与查看每个文件作用）**：[docs/SKILL_GUIDE.html](docs/SKILL_GUIDE.html)
> - **通俗易懂图文讲解文档（Markdown + Mermaid 流程图 + 全景文件职责表）**：[docs/SKILL_GUIDE.md](docs/SKILL_GUIDE.md)
> - **7 大场景成品 PPT 作品集（含原生 `.pptx` 下载与预览拼图）**：[examples/README.md](examples/README.md)
> - **企业内网部署与桌面智能体集成清单**：[docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
> - **核心 Agent 指令入口**：[SKILL.md](SKILL.md)

V4.3 新增按原文试排、同排字号联动、留白实测和双轴刻度同步。同一轮核验与预览共用浏览器，重编可只读变化页。详见[脱敏对照结果](docs/EVAL-v4.3.md)。

```powershell
python scripts/byd_ppt.py example image_right decision --theme 2 --query "园区 光伏" --text "屋顶装机 4.8 MW" --text "储能仍在评审" -o choices.jpg
```

示例会在本地新建一张构图对照图。图中示例内容仅用于比较，命中素材可按需要选用。只想查看文字候选时省略 `-o choices.jpg`。保留手写画布、16 套主题墙和原生编辑能力。

V4.2 将主题、构图样例和离线素材整合到 `example` 入口。导出时检查蓝图版本、页数和图片引用，转换前保护已有局改，回滚时同步恢复来源信息。详见[修复记录](docs/ISSUE_FIX_LOG.md#问题总览索引)。

需要固定版本或回滚部署时，可直接下载 [v4.2 部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/v4.2/dist/byd-ppt-maker.zip) 或 [v4.1 部署包](https://github.com/bankshotbandwidth/PPT-design-skill/raw/v4.1/dist/byd-ppt-maker.zip)。

- **100% 原生可编辑 `.pptx`**：纯 Python 自研 OOXML 导出引擎，显式清零 Office 默认隐式阴影（`<a:effectRef idx="0">`），企业标准字体白名单（`微软雅黑 / 思源黑体` + `Arial / Calibri / Segoe UI`），90 款图标与多段正交/平滑连接线 100% 原生 `<a:custGeom>` 矢量导出（`0` 位图），原生 Excel 图表支持 `target_line` 目标线、`growth_bridge` 增长桥与扁平无 3D 脏标记雷达图。
- **模型按页直接选材（开发版）**。`ppt example quick --theme 2 --scenario tech,icons` 一次看版式与相关短目录，省略 --scenario 只看分类及版式。模型选中的 `lib/…` 可直接写入蓝图，图标沿用 `fas:…`。可选 `ppt media --id lib/vec_library,fas:file-lines -o picks.jpg` 对照缩略图。编译 light_body 与核验 sparse_body 提供正文留白提示。详见 [设计选择](references/design-choices.md)。
- **柔彩办公 3D 素材**。用 `ppt media --category cutout --query 柔彩黏土 --top 14` 查看整组，也可按“流程审批”“费用报销”“会议邀约”等用途搜索。
- **64 件正文排版矢量素材**。用 `ppt media --category marks --query 荧光笔` 单独查找箭头、标注、文具、引号、编号、状态、前后对比与装饰。按原比例插入，保留可编辑的形状和标签文字。常规配图推荐不混入这些小素材。
- **高级电影感与工业层次兼具**：内置 **16 套大师级主题母版与真实成品速览墙**、**可组合宏与自由画布求解器**、**200 张离线无字精选视觉库**（56 张 `16:9` 封面底图 + 26 张章节背景 + 53 张 `4:3` 插图，含 18 张办公矢量插画 + 65 款透明底 3D Cutout，含 14 件柔彩办公素材）——**封面与章节转折页优先选用全幅质感底图，3D 透明主体重点点睛正文 Bento / 3:7 / 封底**，深色页自带动态令牌 `135°` 原生渐变背景。
- **双层硬检 + 快慢分流交付**：`check`（Layer 1 静态规范 + Layer 2 本机无头 Edge 真实字形测高/重叠/寡字/穿字/表格撑爆/对比度硬检）+ `screenshot`（`@2x` 单页与 >9 页自动分页九宫格）；常规页通过机检和内容核对即可交付，用户截图或复杂自由页按需用 `read_image` 复核。
- **逆向复用、保真审计 & 秒级无损微调**：内置 `convert`（既有 `.pptx` 逆向转 `.pptd`，支持 `--content-only` 剥离母版装饰并自动生成 `media_contact_sheet.png`）、`audit`（只读核对大纲、数字覆盖率与模板几何锚点）与 `patch`（单页改字 / 改单元素坐标与裁切 / 一键切主题与 7 大品牌官方 VI，`< 1.5s` 重出）。

---

## 核心能力与 11 大离线子命令一览

| 维度 | V4 核心实现 |
| :--- | :--- |
| **7 大高频办公场景** | 经营管理汇报、技术架构与研发评审、**品质安全与 8D 复盘**、商务合作与立项提案、市场分析与经营决策、内部培训课件、品牌与产品技术发布 |
| **模糊需求防跑偏** | 极模糊输入走**一次性精简追问门禁**（严禁脑补数据）+ 0 秒展示 `assets/themes/themes_picker.png`（16 套主题速览墙）选编号 |
| **纯 Python 11 大子命令** | `example`（按需取单页样例）、 `probe-media`（用户图尺寸/比例/明暗探测）、`media`（200 张图库语义/画风分层推荐）、`compile`（内容宏、变体、效果及 `layout/connectors` 求解）、`check`（双层硬检 + `--level auto`）、`screenshot`（自动分页拼图 + 增量缓存）、`export`（原生 `.pptx`）、`audit`（内容/数字/模板几何只读审计）、`convert`（`.pptx → .pptd`，支持 `--content-only`）、`patch`（`text/el/theme/delete/rollback`）、`style-dna`（离线参考图配色提取） |
| **Opt-In 7 大品牌 VI** | 支持集团及王朝、海洋、腾势、方程豹、仰望、弗迪 7 大品牌双底色矢量 Logo 与标准色板；默认中立去部门化，仅按需开启 |
| **纯内网 0 外网依赖** | 自动复用本机 Microsoft Edge / Chrome 并硬拦截一切外网请求；字体库已精简至 2 款 `4 MB` 兜底字体 + 企业标准白名单 |

---

## 快速验证与 CLI 速查

```powershell
# 1. 安装运行依赖（裸机环境全量安装；已有桌面环境可按 CLI 缺失提示补装）
python -m pip install -r tests/requirements-v4.txt

# 2. 运行全量单元测试（15 组）与核心流水线测试（6 步）
python tests/test_unit_and_edge_cases.py
python tests/test_core_pipeline.py

# 3. 打包干净的内部 SkillHub 上传包（自动排除 tests/docs/workspace 并执行安全扫描）
python package_skillhub.py
```

### 常用 CLI 命令
```powershell
python scripts/byd_ppt.py probe-media workspace/user_images
python scripts/byd_ppt.py media --recommend-deck --scenario 01 --query "经营复盘 算力"
python scripts/byd_ppt.py compile blueprint.yaml -o workspace/demo/deck
python scripts/byd_ppt.py check workspace/demo/deck --level auto --json
python scripts/byd_ppt.py screenshot workspace/demo/deck -o workspace/demo/shots --scale 2
python scripts/byd_ppt.py export workspace/demo/deck -o workspace/demo/output.pptx
python scripts/byd_ppt.py audit workspace/demo/output.pptx --source old.pptx --reference tpl.pptx --pairs 1:1,3:5
python scripts/byd_ppt.py convert uploaded_template.pptx -o workspace/demo/imported --content-only
python scripts/byd_ppt.py style-dna reference_cover.png
python scripts/byd_ppt.py patch text workspace/demo/deck -p 3 --id action_title --text "新标题"
python scripts/byd_ppt.py patch el workspace/demo/deck -p 1 --id cover_banner --fit cover --fit-pos bottom
python scripts/byd_ppt.py patch theme workspace/demo/deck --theme denza_executive_navy --brand denza --brand-logo
```
