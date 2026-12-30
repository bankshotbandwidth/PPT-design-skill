---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作、旧稿美化、模板迁移及局部修改。离线生成可编辑 PPTX，宏优先，弹性布局补充。支持 16 套主题、自定义模板及按需品牌 VI。
---

# 企业级 PPT 制作

以用户原话与原件为准。保留范围、单位、口径、趋势反例和未决项。只有原文给了对应门槛才判断达标。写最高、最低、唯一等结论前，逐项核对同口径的完整范围。异常状态与数值排名分开判断。不猜年份、原因、承诺或出处。建议与决定分清。只美化时保留原意。

`ppt` 指宿主工具，终端用 `python "<SKILL_ROOT>/scripts/byd_ppt.py"`。`<SKILL_ROOT>` 为本文件所在目录。每次新建独立 `workspace/<session_id>/`，保留原件，路径用双引号、正斜杠和实际会话路径。缺依赖优先用托管 Python。

## 先确定用途与风格

**每轮先确认用户是否已定风格。** 需要选主题时，展示 [16 套主题墙](assets/themes/themes_picker.png)，一次问清缺的用途、读者、篇幅与风格，到此停笔。沿用墙上原编号，直接写入 theme_id，勿给推荐项重新编号。若用户只补了内容、对象或页数，只等风格选定或授权代选，先不写稿。

- 文档、PDF、表格、照片、截图默认只取内容、数据与素材，新建仍需选主题。已指定配色、设计参考或授权代选就直接制作。给出视觉方向并明确交由你设计也属授权。明确要自选时优先展示主题墙。
- 附有 PPT 时按用户原话分清用途。套模板保留版式，借风格沿用视觉语言，局改或续写继承原稿。重新美化保留原意、有效素材和叙事顺序，仅作资料可重组。后两者按新建选主题。用途含糊才询问，风格未定时同轮附主题墙。允许留空处标 [待补充]。
- 局改已有图纸直接 `ppt patch list "deck" -p 2,3` 查对象，再 patch 并导出。找不到对象请用户指认。后续各轮沿用该图纸直接 patch 和核验导出，勿重编、改写蓝图。
- 优化旧稿先 `ppt convert "原稿.pptx" -o "source"` 看损失、未解析页和原图，已有图纸优先复用。重转另选目录。保留原生图表、表格、截图，逐组核对系列、主次轴和单位。只提内容可加 --content-only。美化先看原稿哪里难读，清晰的页保留。重点、单位、责任与日期别比原稿更难认。
- 参考 PPT 用 `ppt audit "模板.pptx" --outline`。严格套版按原页几何换内容，先 convert 看对象坐标，只替换允许换的原图位，勿用相似宏重排或新增装饰。借风格只复用 design.blueprint 的视觉语言，依据新材料重新选图和版式。清除示例、署名和备注。对照用 `ppt audit "成品.pptx" --reference "模板.pptx" --pairs 1:1,3:5`。style-dna 只接收参考图片。

不默认署名或加品牌。仅明确要求时用 brand_id 和 use_brand_logo: true。中文用微软雅黑或思源黑体，英文数字用 Arial、Calibri 或 Segoe UI。文字、图表、表格保持原生可编辑。

## 设计与写稿

**选版时就看题材。** 新建、借风格、重新美化，先找最能帮读者认出业务的实物或场景，和能用图解释的正文。用 `ppt example quick --theme 2 --scenario plant,tech --query "行业对象 具体设备"`，换成已选主题、1–3 组和材料中的具体名词。catalog 返回短名单，相关示意不等于实物。无命中可去掉 --query 看分类。拿不准外观时同次加 `-o choices.jpg`，用 read_image 看 contact_sheets。

分类有 tech 技术、plant 制造仓储、auto 汽车产品、biz 经营、world 出海能源、office 办公、learn 培训、clay 柔彩办公3D、fresh 清新、chapter 转场。图标有 icons 目标与验证、analysis 数据技术、factory 工业、team 团队。标注有 emphasis 箭头与重点、status 状态与编号、decor 装饰。补看一组用 `ppt media --category catalog --scenario office`。

多张附件用 `ppt probe-media "图片目录" -o originals.jpg` 一次查尺寸。需要看内容时用 read_image 看 contact_sheets，把原图放进成品。截图默认用 contain。要读代码、节点名或小字时，优先单图通栏，用标题讲结论。可另取局部放大，保留原图。图内有标题时避免复述，别把文件名、像素和设计说明当文案。

原件优先作证据，示意图不能作实证。把目录里的 `lib/…` 直接写入蓝图 image、cutout 或 src，`fas:…` 写入并列项 icon。图解原理、流程或现场时，优先一张相关实景、3D 或矢量主体配 2–4 条要点（image_left_points）。能让读者更快认出对象、看懂步骤才用图。无关图、重复图、会挤小主数字的装饰都省略。查数、审批优先突出数字与关系。无贴切素材可纯排版，确有需要才用 text2img-drawer，失败退回原生排版。

**一页一个视觉重心。** 让读者一眼找到主数字、对比或待决事项。并列才等分，留白围绕重点。标题基线统一，比较页保持同构，转场换节奏。标题讲清了就省掉重复结论条。短句（每项 1–2 句）的 2×2、3 列或 4 列并列页优先用无框行列或编号+细线，禁止给短句套 `surface: card` 满高白框；仅在需要对比强调、数据块或图文复合模块时才用底色块。奇数项允许留空，勿凑数。

**能用宏就用宏，关系或容量不合适用弹性布局。** 指定原版式优先。蓝图用 theme_id 和 slides，每页独立 slug。宏名写 macro。短稿一次写完，长稿分段追加。日期和含逗号的文本加引号。
- 封面优先从目录挑能看出行业或任务的场景图全幅叠字（cover_split_image，variant 为 split_overlay），或用 cover_editorial.cutout 放透明主体。场景图留白不足可选透明主体。长标题用双引号中的 `\n` 在词组间分行。无合适素材用 cover_editorial 全宽大字，dark 选深色渐变或浅色。章节用 chapter_divider，场景图、深色转场或大章号随内容选。
- 先想读者要做的判断，再选构图。相同口径保持同构，任务变了就换重心。quick 有字段，按需用 `ppt example goal_pair chart_pair approval_top` 批查变体。想看实图用 `ppt example cases 培训 --theme 2 -o cases.jpg`，可换成目标、分图、表格、审批。只借构图。
- 目标对照用 kpi_editorial_row。两项同级用 variant: goal_pair，metrics 各填 label、value、target（含“目标”）、gap（方向和差值）、可选 note。明确不达标可在该项写 tone: alert。一个差距主导用 gap_focus。没目标用普通 metrics，主次悬殊才加 hero。背景事实放 takeaway。
- 趋势用 chart_left_insights。不同量纲优先 chart_pair 并排分图，同一长时间轴上下看用 chart_stack，两者用 charts 列两张原生图，title 带单位。单图多期用 chart_wide。查数用 table_three_line，可用 emphasis 明确指出异常或重点，保留状态原文，标题点名对象，不凭高低猜异常。
- 审批用 asymmetric_3_7。预算与行动分列用 approval_top，主张配节点用 approval_side。分开写 approval 和 actions，保留未决状态。owner、due、target 只填原文明确给出的信息，未给就省略。无审批用 points 或 closing_loop 的 action_list。致谢用 center_signoff。
- 现场培训先选图文宏。用 image_left_points 的 image_steps 配横图讲 2–4 步，image_center 用 3D 或矢量主体串起 2 或 4 个要点。把例子写进 body，正文优先 16 磅以上，避免连续多栏小字。多图用 image_series，按顺序用 storyboard，一主两辅用 image_lead。通栏大图和单图附录写短标题和 `layout: {elementType: image, src: 原图.png}`，自动放大。仅需补充业务含义或出处时加 caption。目录超过 6 项、平面架构超过 4 层用弹性布局或拆页，保全每项。
- 弹性页用 chrome + layout，省略 bounds。仅复杂连线、精确复刻或特殊构图局部加 connectors 或 elements，图片写 elementType 和 src。宏与画布分开。难以选版时才查 references/design-choices.md。
- **每页配完整口播逐字稿（`notes`）。** 除非用户明确不要备注，否则每一页（封面、目录、章节、正文、封底）都在蓝图写入 `notes` 字段，按约 150–250 字/页写成自然口语化的演讲逐字稿，导出后直接写入 PPT 备注区供演讲者视图使用：封面含开场与议题引入，章节页承上启下，正文展开画面背后的逻辑、数据依据与业务含义，页尾附自然翻页过渡，封底收束总结（可用换行分段）。严守事实红线，不编造原文没有的数据、原因或承诺。

## 核验后交付

1. 整稿写完再 `ppt compile "blueprint.yaml" -o "deck"`。有 MD、TXT、CSV、PPTX 原件可加 --source。导出前用 review、source_excerpts 核对原图与事实，not_in_draft 只查必须保留的数字。先处理 fix_before_export 和 truncated_details，核对 resolved_effects 与实际图位；同时检查 review.notes_coverage，若有 missing_notes 先补齐漏页逐字稿。light_body 是预计偏空，按内容选择突出重点、配图或合页。有意留白可保留。改蓝图须重编，看 changes 和变化页。
2. 首次就用最终文件名 `ppt export "deck" -o "主题名称.pptx" --verify "shots"`。已含硬检与预览，保数可加 --source。layout_status 为 ready 且内容无误，直接交付这个文件和预览。需要看图就用 read_image 看 preview.contact_sheets 或具体页，勿另做检查稿。
3. blocked 先修硬错，review 核对 review_pages，partial 或 unchecked 说明未验范围。sparse_body 是实测正文集中在中间窄带，flat_type 指字号层次弱，hollow_cards 指带框卡片内文字占比过低、下方空洞过大（短要点优先去掉 `surface: card` 改无框行列或重组版式），均为提示。核验后只为明确的事实错误、漏项或阅读障碍返工，有证据再改，合并修完再验。视觉复查最多两次。
4. 有局改时沿用图纸和预览目录。遇 StaleBlueprint 重编最新蓝图，有局改用独立目录。版本存疑用 `ppt audit "成品.pptx" --deck "deck"`。辅助工具失败时离线兜底并说明未核验范围。

## 局改示例

- `ppt patch text "deck" -p 3 --id action_title --text "新标题"`
- `ppt patch notes "deck" -p 3 --text "各位好，这一页我们重点看……"`（用 `patch list "deck" -p 3 --id notes` 可查看当前页完整逐字稿）
- `ppt patch el "deck" -p 2 --id left_img --fit contain`，也可改 --bounds、--font-size 或 --fill
- `ppt patch theme "deck" --theme 1`。换品牌配色改用 --brand，明确要求开启标志才加 --brand-logo，随后直接导出
- `ppt patch delete "deck" -p 4`，回滚用 `ppt patch rollback "deck" --rev 1`
