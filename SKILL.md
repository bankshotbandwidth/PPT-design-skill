---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作 Skill。基于 .pptd v2 自由原子画布与编辑级骨架宏双轨架构，支持 7 大高频办公场景、154 张离线无字精选视觉、16 套主题速览墙、7 大品牌 Opt-In 官方 VI 与 100% 纯 Python 原生可编辑 .pptx 双向工具链（probe-media / media / compile / check / screenshot / export / audit / convert / patch）。
---

# 比亚迪集团企业级 PPT 制作 Skill（`byd-ppt-maker`）

## 环境与核心工具
- **根目录（`SKILL_ROOT`）**：本 `SKILL.md` 所在目录，所有脚本与离线资产均从此处读取；单次会话产物写入 `workspace/<session_id>/`（路径含中文/空格时一律加双引号，命令统一使用 `bash` 与正斜杠 `/`）。
- **核心 CLI**：`python "<SKILL_ROOT>/scripts/byd_ppt.py" <subcommand>`（优先使用当前运行时已装依赖的托管 Python；若默认 `python` 报 `MissingDependency`，切换至环境托管虚拟环境的 Python 重试）
  - `probe-media <用户图片目录>`：探测本地用户图片的客观分辨率、宽高比、横竖方向与明暗（需要选图或判断裁切时使用）；
  - `media --recommend-deck --scenario 01..07 --query "关键词" [--tone light|dark]`：一键推荐整套配图方案（含封面 + 章节 + 4 个高匹配 3D 透明主体 `cutout` + 实证图 + 8 个推荐矢量图标，顶层显式返回 `matched_images / matched_covers / matched_chapters / fallback`）；也支持 `--category cover|chapter|inset|cutout --query "关键词"` 按类检索（内置业务同义词与零空载保底，**不要直接读取 32KB `manifest.json`**）；
  - `compile <blueprint.yaml> -o <deck_dir> [--force]`：编译图纸并返回 `pages / layout_profile / resolved_variants / copied_media / missing_media / missing_media_details / style_warnings / connector_warnings / truncated_warnings / truncated_details` 回执（缺图直接 `ok: false` 阻断；目标目录已有局改时默认拒覆，需整套重编可输出新目录或加 `--force` 自动备份后再覆盖）；
  - `check <deck_dir> [--level auto] [--json]`：静态规范 + 页面几何均衡度（`MissingTitle / PageUnderfilled / BalanceWarning`）+ 无头浏览器真实字形与对比度检测（`TextOverflow / TextOverlap / ChineseOrphanWrap / LowContrast`，附带 `bounds` 与 `fontSize`）；
  - `screenshot <deck_dir> -o <shots_dir> --scale 2`：渲染单页 PNG（`shots/pages/page-N.png`）与自动分页九宫格（≤9 页为 `contact_sheet.png`，>9 页按 9 页/张拆分为 `contact_sheet_1.png, _2.png...`）；
  - `export <deck_dir> -o <out.pptx>`：导出 100% 原生可编辑 `.pptx`（WPS 无默认阴影、实心线条、企业标准字体白名单），返回 `pages / media_count / skipped_images / fonts`；
  - `audit <pptx> [--outline] [--source 原稿.pptx] [--reference 模板.pptx] [--full]`：只读核对内容去向、关键数字覆盖率、每页文本大纲与几何差异（加 `--full` 展开全部明细），详见 `references/pptd-spec.md` 末节；
  - `convert <in.pptx> -o <deck_dir> [--content-only]`：反向解析既有 `.pptx` 模板为可编辑 `.pptd v2`（`--content-only` 仅抽正文/图/表并剥离母版装饰；提取多图时自动生成 `media_contact_sheet.png` 索引图），返回含配色、尺寸、图表及转换损失的 `summary` 回执；
  - `patch <text|el|theme|delete|rollback> <deck_dir> ...`：单页秒级无损微调（`patch el` 可直接修改单个元素的 `bounds / fontSize / fit / --fit-pos / fill`）；
  - `style-dna <参考图.png>`：从参考图片离线提取配色与最近主题。

---

## 交付底线与设计原则
1. **中立通用**：面向集团全事业部通用，**严禁默认硬编码开发部门署名或强制开启 BYD Logo**；仅在用户明确要求时开启 7 大品牌官方 VI（`brand_id` + `use_brand_logo: true`）。
2. **结论有据**：先判断读者要弄清什么，再选证据和版式。区分事实、推断与建议，保留对象、时间、单位和比较基准。严禁虚构数据、原因、个人贡献或目标，不把计划写成结果。关键材料缺失时一次问清或标注 `[待补充]`。仅美化时保留原文。
3. **视觉秩序**：用对齐、间距和字重区分层级，避免堆砌圆角卡片。默认关闭阴影和花哨动画。企业字体为中文 `微软雅黑 / 思源黑体`，英文数字 `Arial / Calibri / Segoe UI`。
4. **视觉重点**：让第一眼看到的内容对应读者最关心的问题。公平对照时保持尺度和视觉权重可比，有明确主次时突出关键证据。用户指定的参考范围优先。
5. **按用途排版**：现场讲解突出关键变化，独立阅读保留必要上下文。逐项核数可连续用原生表格，比较时保持列序和对齐，表达趋势、流程或层级时再选合适的图。
6. **100% 原生可编辑**：文字、表格、图表均保持原生可编辑，不拍扁成死图。

---

## 执行流程（5 步闭环）

### 第一步：意图路由与 16 套主题墙选择门禁
新建任务必须使用**独立 ASCII `session_id`**（如 `workspace/deck_20261210_1/`），严禁复用历史目录覆盖旧稿：
- **分支 1（多轮微调）**：仅当用户明确要求修改已有 PPT 且对应 `workspace/<session_id>/deck.pptd` 存在 → 直接跳至 **第五步（Patch）**，不推翻重写。
- **分支 2（优化旧稿）**：保留原件，先在独立目录 `convert`。保留内容时优先在转换副本上局改，必要时仅重排受影响页。先核对转换损失和 `unresolved_pages`，不以装饰图替代缺失原图。导出后用 `audit 成品.pptx --source 原稿.pptx` 定位遗漏。
- **分支 3（新建 PPT）**：
  - **用户指定设计参考时优先遵循其范围**。分清内容源和设计源。多模板共用事实，各自参照模板的构图和层级。先用 `audit 模板.pptx` 了解结构，按需 `convert` 复用页面，核对原件代表页，清除模板中的示例数据、旧业务图、旧署名和备注。导出后可用 `audit 成品.pptx --reference 模板.pptx --pairs 1:1,3:5` 对照页型。仅要求配色时可沿用原布局。
  - **复杂任务按需记 `brief.md`**（仅多材料分角色、多模板并行交付、严保真多禁止项或跨轮接力时写入 `workspace/<session_id>/brief.md`，简单任务不写）：简记内容源、设计源、独立交付目录与用户明确要求的保留/禁止项，切版本与交付前回看核对（范例见 `references/pptd-spec.md` 末节）。
  - **信息不齐全（需求极度模糊，缺核心主题/事实/材料）**：先**一次性追问**核心主题、关键结论/文档材料、汇报对象与期望页数（绝不连环追问）。补齐后沿用已指定的设计参考，否则按下方风格路由执行。
  - **信息齐全且没有设计参考时的风格路由**：
    - **未说明风格偏好**（如仅说“帮我做个 PPT”）：先简短复述理解到的核心主题与建议结构，**必须展示 `assets/themes/themes_picker.png`（16 套真实成品主题模板速览墙）**并附带 1~2 个贴合场景的推荐编号，请用户看图回复编号 `1~16`（同时提示可指定 7 大品牌官方 Logo、贴参考图配色或直接回复“用推荐的”），切勿在用户未看过主题墙时私自拍板开做。
    - **已明确说出风格偏好/方向**（如“蓝色科技风”、“极简商务”、“暖色清新”、“腾势风格”或具体编号）：直接从 16 套内置主题中匹配最契合的一套立即进入下一步，不再展示主题墙打断用户。

### 第二步：设计并生成图纸（宏为快捷起点，自由 `.page` 画布不受限）
按需读取 `references/editorial-design-rules.md`、`references/pptd-spec.md`、`references/scenarios.md` 与覆盖全部 20 套宏 + 同材料三轨表达（宏 / 弹性布局 / 自由画布）的完整可跑范例 `references/blueprint-examples.yaml`（直接对照范例写蓝图，无需翻脚本源码）：
1. **全场景统一视觉素材策略（新建 / 文档转 PPT / 优化旧稿 / 参考模板统一沿用）**：
   - **用户证据图优先**：保留用户本地实拍与业务截图，必要时先用 `probe-media` 查尺寸与明暗（架构/代码/UI 截图用 `contain` 保全信息）。
   - **封面底图与章节过渡图（内置优先、无匹配再生图）**：需要底图时先调用 `byd_ppt.py media --recommend-deck --scenario <场景> --query "<主题关键词>"` 检索内置图库（内置短路径可直接填 `src`）；若 `fallback: true`（或 `matched_covers / matched_chapters == 0`，如人文/古风/特定具象题材无匹配），再调用 `text2img-drawer` 生成贴题无字底图，失败则回退离线素材或原生排版（参考稿封面/章节已有鲜明几何主视觉时尊重原构图，不强铺覆盖）。
   - **内页可视化素材（尽量可视化表达；内置优先、无匹配可生图，但绝不滥用）**：只要某页文字内容适合用 **3D 透明主体（`cutouts_png`）、66 款矢量图标（`fas:*`）、原生图表（`chart`）、信息图（金字塔/飞轮/矩阵）或实景配图（`insets_4x3`）** 辅助表达，就要主动通过 `media` CLI 检索并用上以提升视觉体验；若内置图库无匹配（`fallback: true`）且画面有助于理解或质感跃升，同样可调用 `text2img-drawer` 生成贴题无字配图（失败即回退离线库或原生图文）。严禁为凑图堆砌无关装饰，也不在已满载的表格/图表页硬塞摆件。标题与图注一律用原生文字。
2. **按表达需要选工具**。常规页可用宏与 `variant`。复杂页可用 `chrome + layout + connectors` 或 `elements`，尊重用户的构图约束。图片子项写 `elementType: image` 和 `src`。核对编译回执中的缺图、截断和样式提醒，按页修正。保留旧稿的局改无需从头编写蓝图。
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" compile "workspace/<session_id>/blueprint.yaml" -o "workspace/<session_id>/deck"
```

### 第三步：双层机器质量门校验（必跑，秒级闭环）
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" check "workspace/<session_id>/deck" --level auto --json
```
- `--level auto` 自动修复静态数值类型；针对 `TextOverflow` / `TextOverlap` / `ChineseOrphanWrap` / `LowContrast` / `PageUnderfilled` / `BalanceWarning` / `MissingTitle`，结合报错附带的 `[bounds, fontSize]` 优先修复硬错误，结合设计意图判断留白与节奏提示。

若 `dom.status` 非 `complete`，查看跳过页和未判定项。机器硬检仍须通过，必要时只看风险页并说明未核验范围，不反复尝试。

### 第四步：预览截图、快慢分流导出（常规页免 VLM 极速直出）
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" screenshot "workspace/<session_id>/deck" -o "workspace/<session_id>/shots" --scale 2
```
1. **常规页快速导出**：无设计参考且全套使用**内置骨架宏或 `layout + connectors` 编译页 + 内置精选离线图库**，且第三步 `check` 已通过（`0 Error` 且 DOM 已覆盖），**无需调用 `read_image` 复查九宫格，直接执行 `export` 导出交付**！
2. **按需整套总览与高风险单页点射（`Max Retry <= 1`）**：
   - **按需总览**（仅在**多页旧稿重排、双模板对比或全局换主题**时使用，常规新建页跳过）：先看 `screenshot` 返回的 `overview_metrics`（如 `title_jump_pages` 标题跳动），必要时用 `read_image` 扫一眼 `contact_sheet.png` 查跨页撞脸或风格漂移，再只针对可疑页点射高清单页；
   - **高风险单页点射**：关注①嵌入了**生成图、未知本地图片或复杂截图**，或②**手写了原始绝对坐标 `elements` 画布**，或③需对照参考稿核实关键构图与图表，或④ `check` 跳过/未判定页。对风险页 `shots/pages/page-N.png` 调用一次 `read_image`，依次核查**主体裁切与截图清晰度、第一视觉焦点是否指向核心信息、标题断言是否被画面证据支持**（按 `references/editorial-design-rules.md` 末节定向 `patch`；精修满 1 轮或工具不可用时立即停止重试并 `export`，未核验项如实说明）。
3. 导出后核对 `skipped_images` 和未解决的原稿缺项；若会话存在 `brief.md`，对照其交付份数、保真要求与禁止项逐项确认。未核实的内容如实说明，交付 `.pptx` 路径与预览图（交付末尾用 1 句简洁提示用户：如需调整某页文案/数据、更换封面或章节底图、修改单页版式或切换配色主题/品牌 Logo，直接说明即可秒级无损局部微调，无需整套重做）：
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" export "workspace/<session_id>/deck" -o "workspace/<session_id>/output/<演示文稿名>_v1.pptx"
```

### 第五步：单页秒级无损微调（Patch Engine）
局改优先 patch 并复用同一截图目录，`-p 1,3` 可批量查看指定页。全局样式变化需重查受影响页。
- 改文案：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch text "workspace/<session_id>/deck" -p 3 --id action_title --text "新标题"`
- 改单元素坐标/字号/适配与裁切锚点/底色：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch el "workspace/<session_id>/deck" -p 5 --id cover_banner --fit cover --fit-pos bottom`
- 换主题/品牌 Logo：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch theme "workspace/<session_id>/deck" --theme cleanroom_optical_silver --brand denza --brand-logo`
- 删页/回滚：`patch delete ... -p 4` / `patch rollback ... --rev 1`
