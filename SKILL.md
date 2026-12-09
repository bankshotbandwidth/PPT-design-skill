---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作 Skill。融合 kimi-slides 的 .pptd v2 结构化图纸路线与反圆角卡片杂志级审美纪律，以及海报制作 Skill 的纯内网双闭环工程底座。支持 7 大比亚迪高频办公场景（管理汇报、研发架构、品质8D复盘、商务企划、经营决策、内部培训、品牌发布），内置 154 张离线无字高定视觉库（含 48 款透明底 3D 悬浮主体）、16 套预置主题母版、20 套原生可编辑骨架与矢量信息图宏、13 款压缩内置免费商用字体、7 大品牌 Opt-In 官方 VI 与 100% 纯 Python 原生可编辑 .pptx 双向工具链（compile / check / screenshot / export / convert / patch）。
---

# 比亚迪集团企业级 PPT 制作 Skill（`byd-ppt-maker`）

## 配套能力与路径约定
- **Skill 根目录（`SKILL_ROOT`）**：本 `SKILL.md` 所在目录。所有 `scripts/`、`assets/`、`references/` 均从 `SKILL_ROOT` 读取；每次会话的图纸、截图与最终 `.pptx` 产出写入当前工作区的 `workspace/<session_id>/`。
- **多模态视觉终检（`multimodal_understanding`）**：直接调用内部多模态视觉理解工具 `multimodal_understanding` 审视 `contact_sheet.png`（全览九宫格）及疑似瑕疵单页 PNG，严格限次 `Max Retry <= 2`。
- **可选实时生图（`text2img-drawer`）**：素材采用三级优先级——① **优先使用用户本地文件夹自带的文档与真实图片/截图**（先跑 `python "<SKILL_ROOT>/scripts/byd_ppt.py" probe-media "<用户图片目录>"` 获取每张图的客观分辨率、宽高比与明暗，再决定版式与 `contain/cover`）；② 缺失封面/过渡/立体配图时，**用 `python "<SKILL_ROOT>/scripts/byd_ppt.py" media --category cover|chapter|inset|cutout --query "关键词" --top 6` 按需检索 154 张离线无字精选图**（不要直接整文件读取 32KB `manifest.json`）；③ 仅当用户明确要求定制特定具象视觉时调用内部文生图工具 `text2img-drawer`，失败或超时立即回退离线图库。

---

## 中台通用红线与大师级审美铁律（务必严格遵守）
1. **严禁默认署名开发部门**：本 Skill 面向集团全事业部与子品牌通用，**严禁默认写死「大数据管理部」「AI研发中心」或硬编码「BYD」**；组织署名与品牌 Logo 严格按用户输入提取，未提及时保持中立留空。
2. **严禁虚构事实与数据**：严禁脑补未提供的经营数据、客户案例、实验指标或日期；缺失关键信息时走**一次性追问门禁**或在草稿中显式标注 `[待补充]`。
3. **反 AI 圆角卡片泛滥铁律（No Card Slop）**：除非用户明确要求，**严禁使用圆角矩形卡片、彩色侧边条卡片或呆板三等分/四等分模板堆砌内容**；必须使用 `0.5pt~1.5pt` 精密分割线、大留白、非对称 12 列瑞士栅格（`3:7` / `4:6` / `2:8`）与强字号字重梯度建立层级。
4. **图表与表格去默认化**：图表一律去外框、弱网格、主题同系色赋色；表格一律采用极简三线表（无竖框、无重斑马纹）；**100% 导出原生可编辑 `.pptx`**（绝不把文字或图表拍扁成死图）。
5. **Opt-In 7 大品牌官方 VI**：仅当用户明确提及集团或王朝、海洋、腾势、方程豹、仰望、弗迪并要求套用官方品牌视觉时，才启用 `brand_id` 与 `use_brand_logo: true`。

---

## 核心执行流程（严格遵循 5 步双闭环）

### 第一步：意图判别、模糊需求追问门禁与会话路由
首先判断用户意图与当前会话目录（新建任务必须使用**纯英文/数字且带时间戳或独立命名的 `session_id`**，如 `workspace/deck_20261209_1/`，严禁复用历史成品目录覆盖旧稿）：
- **分支 1：多轮局部微调**（**本次指令明确是对已有 PPT 的修改**，且对应 `workspace/<session_id>/deck.pptd` 已存在）→ 直接跳至 **第五步（单页秒级 Patch）**，严禁重写整套 PPT！
- **分支 2：上传既有 `.pptx` 模板或旧 PPT 修改** → 调用 `python "<SKILL_ROOT>/scripts/byd_ppt.py" convert "<上传.pptx>" -o "workspace/<session_id>/deck"`，随后用 `screenshot` 生成预览图读图理解原模板风格，再按需局部修改或续写新页并 `export`。
- **分支 3：首次从零或基于文档制作 PPT**：
  1. **需求完整度判断与「16 套真实成品模板墙」展示门禁**：
     - **情况 A：用户输入极度模糊**（如只说“帮我做个季度汇报 PPT”“做份项目立项 PPT”），缺乏核心事实、大纲或文档材料，**严禁直接脑补编造整套内容**！
       - **先一次性追问核心需求**（绝不连环追问，此轮先不发模板墙）：请用户补充 **① 核心主题与核心结论/数据要点**（或直接上传/贴入会议纪要、Word、飞书文档）以及 **② 汇报对象与期望页数**（如向部门总监汇报约 8~10 页，或全员培训约 12~15 页）。
       - 待用户补充完需求信息后，再进入下方「展示 16 套真实成品主题模板速览墙」供选风格。
     - **情况 B：用户已上传文档、贴入大段文本或需求信息已较完整**（且用户未在消息中明确指定主题编号或要求“别问了直接出”）：
       - **直接用 Markdown 图片语法 0 秒展示 `assets/themes/themes_picker.png`（16 套真实成品主题模板速览墙）**，请用户回复编号 `1~16` 选择喜欢的成品风格（同时一句话提示：也可指定开启 BYD/子品牌官方 Logo、贴一张参考图照着配色，或直接回复“你帮我定 / 直接出”按场景最佳推荐立即生成）。
       - 若用户已明确指定风格/主题或要求“直接出”，则直接跳过选图门禁，识别 7 大场景之一进入下一步！
  2. **命中场景指南（按需仅加载对应 1 份）**：
     | 场景 ID | 典型触发需求 | 对应规范文档 |
     | :--- | :--- | :--- |
     | `01-management-report` | 周/月/季度汇报、OKR 述职、项目总结、经营复盘 | `references/scenarios/01-management-report.md` |
     | `02-tech-engineering` | 系统架构评审、AI/数据平台方案、技术选型、安全评审 | `references/scenarios/02-tech-engineering.md` |
     | `03-quality-8d-review` | 品质安全复盘、产线/线上故障复盘、8D 改善报告 | `references/scenarios/03-quality-8d-review.md` |
     | `04-business-proposal` | 商业合作提案、产品企划、立项申请、大客户方案 | `references/scenarios/04-business-proposal.md` |
     | `05-analysis-decision` | 竞品分析、市场洞察、经营测算、投资与采购决策 | `references/scenarios/05-analysis-decision.md` |
     | `06-education-training` | 内部培训课件、制度宣贯、新人赋能、技术科普 | `references/scenarios/06-education-training.md` |
     | `07-brand-product-launch` | 子品牌宣发、车型/技术发布会、大型活动路演 | `references/scenarios/07-brand-product-launch.md` |

---

### 第二步：按 `.pptd v2` 规范生成图纸（骨架宏 + 自由原子图元双轨）
读取 `references/editorial-design-rules.md`、`references/pptd-spec.md` 与命中的 1 份场景指南：
1. **叙事与节奏规划**：每页必须有明确的**结论先行主标题（Action Title）**；严禁连续两页使用相同排版骨架；合理穿插 `cover_split_image` / `chapter_divider` / `quote_manifesto` 制造翻页呼吸感。
2. **底图与素材匹配**：若用户工作目录自带真实照片、产品图或截图，先用 `byd_ppt.py probe-media "<目录>"` 探测客观尺寸与明暗后优先采用；其余封面/过渡/实证/3D 主体通过 `byd_ppt.py media --category ... --query "..."` 按需检索匹配；**正文数据/表格/架构页保持纯净纸感/亮白底色，默认不开启阴影与花哨动画特效，字体遵循企业标准（微软雅黑/思源黑体 + Arial/Calibri）**。
3. **双轨生成图纸（宏为快捷起点，自由画布不受限）**：
   - **快速稳态路径（常规汇报）**：编写结构化 `workspace/<session_id>/blueprint.yaml`（可组合调用 **20 套**编辑级骨架/矢量信息图宏 `macro` 及自定义 `elements`，字段速查见 `references/pptd-spec.md`），执行：
     ```bash
     python "<SKILL_ROOT>/scripts/byd_ppt.py" compile "workspace/<session_id>/blueprint.yaml" -o "workspace/<session_id>/deck"
     ```
   - **高定自由路径（复杂定制页 / 非常规比例截图 / 创意版式）**：宏仅作为快捷脚手架；当遇到超宽截图、多图拼版或特殊版式时，直接写入或局部修改 `pages/*.page`（`[960, 540]` 画布，自由组合 `text / shape / line / image / icon / table / chart` 7 种原子元素），不要被宏的固定槽位框死。

---

### 第三步：双层机器质量门校验（`byd_ppt.py check`，必跑）
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" check "workspace/<session_id>/deck" --level auto --json
```
- **Layer 1（静态规范门）**：校验 YAML 语法、必填字段、`$theme` 引用、画布越界、图表数据完整性、反 AI 卡片警告；`--level auto` 仅自动修复静态 schema 类型问题（如补 `elementId`、字符串数字转型）。
- **Layer 2（本机 Edge 真实字形门）**：实测真实字体折行高度，精准报错 `TextOverflow`（超出的具体 px）、`TextOcclusion`（元素遮挡）、`SrcNotFound`（破图）与 **`ChineseOrphanWrap`（中文标题末行单字寡行）**；DOM 溢出/寡行告警需通过调整对应 `.page` 元素的字号/框高或精简文案收敛。
- 若存在任何 `Error` 或严重 `TextOverflow` / `ChineseOrphanWrap`，精准修改对应 `.page` 后重跑 `check` 直至收敛（通常 1~2 轮）。

---

### 第四步：镜像截图与多模态美学终检（`screenshot` + VLM 漏斗目检，`Max Retry <= 2`，兜底必交付）
```bash
python "<SKILL_ROOT>/scripts/byd_ppt.py" screenshot "workspace/<session_id>/deck" -o "workspace/<session_id>/shots" --scale 2
```
1. **全局漏斗目检**：先调用 `multimodal_understanding` 读取预览拼图（≤9 页为 `contact_sheet.png`，>9 页会自动按每 9 页分批生成 `contact_sheet_1.png / contact_sheet_2.png...`，以保证清晰度）。**九宫格仅用于核查配色一致性、翻页节奏、图文对比度与留白均衡，不用于逐字读小字**；
2. **重点页放大精修（最多 2 轮止损）**：对疑似排版瑕疵页、深底白字页或截图密集页，直接读取 `shots/pages/page-N.png` 放大审视并修改对应 `.page`（注意：VLM 对代码截图/符号可能出现 OCR 误读，仅以画面真实渲染为准，切勿凭 OCR 幻觉误改原文），单页重跑 `check -p N` 与 `screenshot -p N`；
3. **防卡死兜底放行红线（绝不阻塞 `.pptx` 导出）**：
   - **满 2 轮强制导出**：`Max Retry <= 2` 是止损上限而非死锁条件；只要第三步机器硬检 `check` 为 `0 Error`，达到 2 轮精修上限后**无论是否仍有轻微视觉瑕疵，必须立刻停止重试并进入下方 `export` 正常交付**（如有残留小瑕疵，交付时如实提示用户可局部微调）；
   - **多模态工具异常重试与降级**：若 `multimodal_understanding` 临时报错或超时，先重试最多 **2 次**；若连续重试 2 次仍失败或工具不可用，再降级跳过视觉终检，以第三步机器硬检结果为准立刻执行 `export` 导出 `.pptx` 与 `contact_sheet.png` 交付。
4. **导出 100% 原生可编辑 `.pptx` 并交付**：
   ```bash
   python "<SKILL_ROOT>/scripts/byd_ppt.py" export "workspace/<session_id>/deck" -o "workspace/<session_id>/output/<演示文稿名>_v1.pptx"
   ```
   导出命令会返回结构化摘要（`pages / media_count / skipped_images / fonts`），交付前可快速核对 `skipped_images` 为空。交付时向用户提供：
   - 原生可编辑 `.pptx` 绝对路径链接；
   - 聊天框直接展示 `contact_sheet.png` 高清全览预览图；
   - 一句极简可定制引导：“如需修改某页文字/图表数据、增删页面、**更换配色主题（16 套）/ 封面底图（50 张）/ 透明底 3D 立体主体（48 款）**、贴一张参考图照着配色、**增加 7 大品牌官方 Logo**、开启全屏平滑切换或回滚版本，直接回复即可（回复‘发我主题墙/封面墙/3D图’可随时看图挑选）。”

---

### 第五步：单页秒级无损微调（Patch Engine）
收到修改指令时，严禁推翻重做，精准执行单页 Patch 后重导出 `.pptx`（`< 1.5s`）：
- **改单页文案**：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch text workspace/<session_id>/deck -p 3 --id action_title --text "新标题"`
- **一键换主题 / 套用 7 大品牌官方 VI 与矢量 Logo**：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch theme workspace/<session_id>/deck --theme editorial_ink_green --brand denza --brand-logo`
- **删除指定页**：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch delete workspace/<session_id>/deck -p 4`
- **回滚历史版本**：`python "<SKILL_ROOT>/scripts/byd_ppt.py" patch rollback workspace/<session_id>/deck --rev 1`
- 随后仅对改动页跑 `check -p N` / `screenshot -p N` 并 `export` 更新 `.pptx`。
