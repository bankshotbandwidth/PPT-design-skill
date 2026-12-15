---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作 Skill。基于 .pptd v2 自由原子画布与编辑级骨架宏双轨架构，支持 7 大高频办公场景、154 张离线无字精选视觉、16 套主题速览墙、7 大品牌 Opt-In 官方 VI 与 100% 纯 Python 原生可编辑 .pptx 双向工具链（probe-media / media / compile / check / screenshot / export / convert / patch）。
---

# 比亚迪集团企业级 PPT 制作 Skill（`byd-ppt-maker`）

## 环境与核心工具
- **根目录（`SKILL_ROOT`）**：本 `SKILL.md` 所在目录，所有脚本与离线资产均从此处读取；单次会话产物写入 `workspace/<session_id>/`（路径含中文/空格时一律加双引号，命令统一使用 `bash` 与正斜杠 `/`）。
- **核心 CLI**：`python "<SKILL_ROOT>/scripts/byd_ppt.py" <subcommand>`
  - `probe-media <用户图片目录>`：探测本地用户图片的客观分辨率、宽高比、横竖方向与明暗（**有用户图片时先跑**）；
  - `media --recommend-deck --scenario 01..07 --query "关键词" [--tone light|dark]`：一键推荐整套配图方案（含封面 + 章节 + 4 个高匹配 3D 透明主体 `cutout` + 实证图 + 8 个推荐矢量图标）；也支持 `--category cover|chapter|inset|cutout --query "关键词"` 按类检索（内置业务同义词与零空载保底，**不要直接读取 32KB `manifest.json`**）；
  - `compile <blueprint.yaml> -o <deck_dir>`：编译图纸并返回 `pages / layout_profile / resolved_variants / copied_media / missing_media / style_warnings / connector_warnings / truncated_warnings` 回执；
  - `check <deck_dir> [--level auto] [--json]`：静态规范 + 页面几何均衡度（`MissingTitle / PageUnderfilled / BalanceWarning`）+ 无头浏览器真实字形与对比度检测（`TextOverflow / TextOverlap / ChineseOrphanWrap / LowContrast`，附带 `bounds` 与 `fontSize`）；
  - `screenshot <deck_dir> -o <shots_dir> --scale 2`：渲染单页 PNG 与自动分页九宫格（≤9 页为 `contact_sheet.png`，>9 页按 9 页/张拆分为 `contact_sheet_1.png, _2.png...`）；
  - `export <deck_dir> -o <out.pptx>`：导出 100% 原生可编辑 `.pptx`（WPS 无默认阴影、实心线条、企业标准字体白名单），返回 `pages / media_count / skipped_images / fonts`；
  - `convert <in.pptx> -o <deck_dir>`：反向解析既有 `.pptx` 模板为可编辑 `.pptd v2`，返回含配色、尺寸、图表及转换损失的 `summary` 回执；
  - `patch <text|el|theme|delete|rollback> <deck_dir> ...`：单页秒级无损微调（`patch el` 可直接修改单个元素的 `bounds / fontSize / fit / fill`）。

---

## 绝对红线与审美铁律
1. **中立通用**：面向集团全事业部通用，**严禁默认硬编码开发部门署名或强制开启 BYD Logo**；仅在用户明确要求时开启 7 大品牌官方 VI（`brand_id` + `use_brand_logo: true`）。
2. **严禁虚构数据**：缺失核心数据/指标时走一次性追问或显式标注 `[待补充]`。
3. **反圆角卡片堆砌（No Card Slop）**：用 `0.5pt~1.5pt` 精密实线、大留白、非对称 12 列栅格与强字号对比建立层级；表格用极简三线表，图表去外框弱网格，**默认不开启阴影与花哨动画特效**，字体遵循企业标准（中文 `微软雅黑 / 思源黑体`，英文数字 `Arial / Calibri / Segoe UI`）。
4. **视觉面积即信息权重**：同层级并列项（如 A/B/C 三类方向）必须等宽等面积排布，严禁为凑格数塞进 `bento_asymmetric` 等主从非对称版式导致重点失真。
5. **表格节制与版式多样性**：三线表仅用于多维明细、参数对照、日程/奖项清单（整套 PPT 全宽表格尽量 ≤ 2 页且不连续）；遇到「分层级、分阶段、新旧对比、并列维度」等结构化文字，严禁照搬原文档表格，优先转化为分层架构、横向流程、左右对比、KPI 指标行、信息图或自由 `.page` 等宽分栏。
6. **100% 原生可编辑**：文字、表格、图表均保持原生可编辑，不拍扁成死图。

---

## 执行流程（5 步闭环）

### 第一步：意图路由与 16 套主题墙选择门禁
新建任务必须使用**独立 ASCII `session_id`**（如 `workspace/deck_20261210_1/`），严禁复用历史目录覆盖旧稿：
- **分支 1（多轮微调）**：仅当用户明确要求修改已有 PPT 且对应 `workspace/<session_id>/deck.pptd` 存在 → 直接跳至 **第五步（Patch）**，不推翻重写。
- **分支 2（改既有 `.pptx`）**：执行 `convert` 转为 `.pptd v2` → `screenshot` 理解原风格 → 按要求局改或重排，按第三、四步检查导出。保留原文时先调整空间，必要时分页，勿删减。
- **分支 3（新建 PPT）**：
  - **用户指定设计参考时优先遵循其范围**。区分内容来源与设计来源。参考 PPTX 先在独立目录 `convert`，看原稿预览或结合转换回执与 `screenshot` 观察代表页。选用相符的 `.page` 构图，按新材料替换内容，缺少的页型沿用其设计自由排版；仅参考配色时不照搬布局。清除旧署名、备注、示例数据和旧业务图，保留原生编辑能力，并按第二步用内置精选视觉克制补位点睛。
  - **信息不齐全（需求极度模糊，缺核心主题/事实/材料）**：先**一次性追问**核心主题、关键结论/文档材料、汇报对象与期望页数（绝不连环追问）。补齐后沿用已指定的设计参考，否则按下方风格路由执行。
  - **信息齐全且没有设计参考时的风格路由**：
    - **未说明风格偏好**（如仅说“帮我做个 PPT”）：先简短复述理解到的核心主题与建议结构，**必须展示 `assets/themes/themes_picker.png`（16 套真实成品主题模板速览墙）**并附带 1~2 个贴合场景的推荐编号，请用户看图回复编号 `1~16`（同时提示可指定 7 大品牌官方 Logo、贴参考图配色或直接回复“用推荐的”），切勿在用户未看过主题墙时私自拍板开做。
    - **已明确说出风格偏好/方向**（如“蓝色科技风”、“极简商务”、“暖色清新”、“腾势风格”或具体编号）：直接从 16 套内置主题中匹配最契合的一套立即进入下一步，不再展示主题墙打断用户。

### 第二步：设计并生成图纸（宏为快捷起点，自由 `.page` 画布不受限）
按需读取 `references/editorial-design-rules.md`、`references/pptd-spec.md` 与 `references/scenarios.md`：
1. **素材匹配与克制点睛**：① 用户本地真实图片/截图（先跑 `probe-media` 看清尺寸与明暗）→ ② 无用户现成配图时，**统一先跑 `byd_ppt.py media --recommend-deck --scenario <场景> --query "<主题关键词>"` 领料**（返回 `covers_16x9 / chapters_16x9 / insets_4x3 / cutouts_png` 短路径与 66 款 `fas:*` 图标，`.page` 可直接填 `src` 免拷贝）：
   - **无参考稿新建**：封面、目录、章节过渡、时间轴与封底 5 大门面宏支持纯净图文 `variant`（且默认随 16 套主题气质自动差异化，不再千篇一律，亦可随时用 `chrome: false` 自由画布自定义构图）；3D 透明主体重点点睛正文 Bento/3:7/封底或硬核科技封面（每套 2~4 处）。
   - **参考 PPTX 新建（守骨架、补视觉、禁滥用）**：原稿封面/章节若已有鲜明几何造型或专属主视觉，**严禁强铺全屏底图覆盖**（仅原稿本为照片底图需换旧图或仅参考配色时才用 `covers_16x9 / chapters_16x9`）；在**原稿旧配图/示意图占位框、新延展页面及重点页大片留白区**，用匹配的 `insets_4x3` 实景图、透明底 `cutouts_png` 3D 主体（**整套控制在 2~4 处、单页 ≤ 1 个，图表/表格/满字页不塞装饰图，画风层级一致**）及同色系 `fas:*` 图标补位升级。
   - ③ 若内置图库返回 `fallback: true`（如古风/文化/定制具象题材无语义匹配）或用户明确要求定制画面，优先调用 `text2img-drawer` 生成贴题配图（失败即回退离线库；检索离线库时省略 `--category` 可一次返回全部分类）。
2. **双轨自由生成（宏与自由画布平权）**：内置骨架与默认页眉仅用于用户未指定版式的部分。常规清单/KPI/三线表可用 `blueprint.yaml` 调用宏快速起步（核对 `missing_media / style_warnings / connector_warnings / truncated_warnings` 为空），**同时鼓励每套 PPT 至少有 2~3 页正文重点逻辑页（里程碑、矩阵、对比、架构、复合看板等）直接使用 `chrome: true` + `layout (row/col/grid)` + `connectors`（嵌套 ≤ 3 层，见 `references/pptd-spec.md` 第四章）自由拼装，打破模板感；封面/目录/过渡/封底同样既可用 `variant` 提速，也可设 `chrome: false` 用 `layout` 或 `elements` 自由创作**。常规内容页复用页眉页脚，`HeaderDrift` 提醒时核对标题位置。
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" compile "workspace/<session_id>/blueprint.yaml" -o "workspace/<session_id>/deck"
```

### 第三步：双层机器质量门校验（必跑，秒级闭环）
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" check "workspace/<session_id>/deck" --level auto --json
```
- `--level auto` 自动修复静态数值类型；针对 `TextOverflow` / `TextOverlap` / `ChineseOrphanWrap` / `LowContrast` / `PageUnderfilled` / `BalanceWarning` / `MissingTitle`，结合报错附带的 `[bounds, fontSize]` 直接用 `patch el` 或修改 `.page` 收敛至 `0 Error` 且无明显空洞/低对比度告警。

### 第四步：预览截图、快慢分流导出（常规页免 VLM 极速直出）
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" screenshot "workspace/<session_id>/deck" -o "workspace/<session_id>/shots" --scale 2
```
1. **极速直出快车道（默认，省 25~40s）**：无设计参考且全套使用**内置骨架宏或 `layout + connectors` 编译页 + 内置精选离线图库**，且第三步 `check` 已通过（`0 Error`），**无需调用 `read_image` 复查九宫格，直接执行 `export` 导出交付**！
2. **高风险单页点射（按需，`Max Retry <= 1`）**：仅当某页①嵌入了**用户提供的未知本地图片/复杂截图**，或②**手写了大量原始绝对坐标 `elements` 画布**，或③需对照参考稿核实关键构图与图表时，才对该单页 `shots/pages/page-N.png` 调用一次 `read_image` 检查主体遮挡与构图（不读模糊九宫格；精修满 1 轮或工具不可用时立即停止重试并 `export`）。
3. 导出并核对 `skipped_images` 为空，交付 `.pptx` 路径与预览图（交付末尾用 1 句简洁提示用户：如需调整某页文案/数据、更换封面或章节底图、修改单页版式或切换配色主题/品牌 Logo，直接说明即可秒级无损局部微调，无需整套重做）：
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" export "workspace/<session_id>/deck" -o "workspace/<session_id>/output/<演示文稿名>_v1.pptx"
```

### 第五步：单页秒级无损微调（Patch Engine）
收到局部修改指令时，直接精准 Patch 后单页重检并重导出（`< 1.5s`）：
- 改文案：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch text "workspace/<session_id>/deck" -p 3 --id action_title --text "新标题"`
- 改单元素坐标/字号/适配/底色：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch el "workspace/<session_id>/deck" -p 5 --id left_img --fit contain --bounds 48,120,420,310`
- 换主题/品牌 Logo：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch theme "workspace/<session_id>/deck" --theme cleanroom_optical_silver --brand denza --brand-logo`
- 删页/回滚：`patch delete ... -p 4` / `patch rollback ... --rev 1`
