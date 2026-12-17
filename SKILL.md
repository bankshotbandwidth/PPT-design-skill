---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作、旧稿美化、模板迁移及局部修改。离线生成可编辑 PPTX，按页选择直接用宏、组合设计或自由画布。支持 16 套主题、自定义模板及按需品牌 VI。
---

# 企业级 PPT 制作

以用户原话与原件为准。结论限定在已给的对象、期间和口径内。未提供不等于不存在，结果要有目标才能判断达成，比较要有双方，整体趋势保留反例。资料未给的年份、原因、出处、承诺不补写。结尾同样区分已定安排和建议，列出的事项未必是全部。只要求美化时保留原意。

`<SKILL_ROOT>` 为本文件所在目录。每个新任务使用独立 ASCII 路径 `workspace/<session_id>/`，多份成品分目录，保留输入原件。下文 `ppt` 指宿主同名工具（参数从子命令开始）；终端用 `python "<SKILL_ROOT>/scripts/byd_ppt.py"`，路径加双引号并用正斜杠。遇到 MissingDependency 优先使用已装依赖的托管 Python。示例中的文件名替换为会话内完整路径。

## 先选工作方式

- **局改已有稿件**。有图纸就用 `ppt patch list "deck" -p 2` 查对象 ID、边界与裁切，直接 patch，复用截图目录。可用 `-p 2,4,5` 同查多页。对象不存在时说明实际内容，请用户指认。局改直接导出当前图纸，重编旧蓝图会丢失修改。
- **优化旧稿**。先 `ppt convert "原稿.pptx" -o "source"`，查看转换损失、未解析页和原图。已有图纸直接复用，重新转换另选目录。保留内容时优先在副本上局改，重排受影响页。原生图表、表格、截图不能用示意图代替；仅提取内容可加 `--content-only`。
- **参考模板**。分清内容源和设计源。先 `ppt audit "模板.pptx" --outline`，看代表页，按需 convert 复用。对齐标题锚点、主体方向、比例、留白、装饰和层级。只指定颜色就只迁移颜色。多模板共用同一份事实，各自匹配页型；清除模板示例文案、数据、旧图、备注和署名。多材料或跨轮任务按需简记 `brief.md`，简单任务省略。
- **新建**。用户指定风格、参考或授权代选即可制作。用户要自己选或尚未定风格时，在答复中展示 [16 套主题墙](assets/themes/themes_picker.png)，推荐 1–2 套，与缺少的事实、对象、篇幅一次问清。推荐不等于选定。允许留空处标 [待补充]。只补了内容，须展示主题墙并结束本轮答复，等用户选定再制稿。参考图可用 `ppt style-dna "参考图.png"`。

不默认加部门署名、品牌或 Logo。仅明确要求时用 `brand_id` 和 `use_brand_logo: true`。中文用微软雅黑或思源黑体，英文数字用 Arial、Calibri 或 Segoe UI。文字、表格和图表保持原生可编辑。

## 按页设计

**设计入口是 `ppt example`。** 自主设计时，在写蓝图前用 `ppt example --query "主体 场景" -o choices.jpg`，可同次取色板、版式和字段，如 `ppt example asymmetric_3_7 --theme 2 --query "网关" --text "试点时延下降 32%" --spec cutout`。同稿沿用已取的主题和字段，只补查缺项。用 `read_image` 看 choices.jpg，按内容比较正文、分节和封面的用图机会。模板明确或纯数据稿可直接排版。看图失败就用文字候选。

`--text` 可重复传入当页原文要点，`slide_fragments` 展示这些要点与本题素材的可选组合，补全标题并核对口径。讲现场可用插图配要点，拆解物件可用透明主体配论据，分节可叠纹理与主体。按 `visual_options` 的 file 换图，画布用 src。related 只表示相关，fallback 仅作纹理参考。装饰图不能充当实证。

| 当前需求 | 可选路径 |
| --- | --- |
| 常规汇报、平行比较、查数 | 直接用宏。多指标并列用 `kpi_editorial_row`，逐项核对用 `table_three_line`，原生趋势图用 `chart_left_insights` |
| 关系复杂或有明确视觉主次 | 先选内容宏。一个核心数字配证据用 `hero`，同尺度前后对照用 `before_after`，跨部门交接用 `swimlane`。改变主次、方向用 `variant`；可移除的强调用 `effects`。去掉强调后仍须读懂事实 |
| 模板有明确锚点、特殊构图、流程分叉 | 自由画布可用 `chrome + layout + connectors` 或直接写 `elements`，图片写 `elementType: image` 和 `src`。同一页不要同时交给宏和自由画布 |

蓝图为 `theme_id` 和 `slides`，每页用独立 slug。长稿分段写，日期和含逗号的文本加引号。按需用 `ppt example 名称1 名称2` 批取完整样例，替换示例事实。`ppt example --spec 字段1 字段2` 定位语法。省略参数可列主题、品牌与版式。无 cutout 的 `cover_editorial` 是固定右侧色块。更多组合见 `references/design-choices.md`。

用户截图、代码与架构图用 `contain` 保全信息，照片裁切保护主体。按需 `ppt probe-media "图片目录"`。确需配图且无匹配时用 `text2img-drawer` 生成无字素材，失败即退回离线排版。

## 编译与核验

1. `ppt compile "blueprint.yaml" -o "deck"`，有 MD、TXT、CSV、PPTX 原件加 `--source "原文.md"`。导出前用 `review` 对读 `source_excerpts.claims` 的原文编号，复核未匹配数字、趋势反例和行动授权。查缺图、截断（`truncated_details`）和效果回退（`resolved_effects`）。缺依据的判断收窄到原文，集中修正后再编译。
2. `ppt export "deck" -o "成品.pptx" --verify "shots"` 一次完成硬检、预览和导出。保数可加 `--source "原稿.pptx"`。核对 source_review、chart_parts，日期和单位写法不同仍需对读原数。需要模板几何对照才用 `ppt audit "成品.pptx" --reference "模板.pptx" --pairs 1:1,3:5`。
3. `layout_verified` 表示版面核验，事实另核。两者通过即可交付文件和预览。手写坐标、模板仿写、关键截图或 ImageOcclusion 按需看成品预览。硬错误须修，其他影响理解的问题集中改一轮。局改用 patch 后直接导出。遇到 `StaleBlueprint` 先重编，有局改时另存目录保留原稿。同目录重编看 `changes` 的页码、前后文和 `same_deck_as_last_export`。已有核验稿可交付时，措辞偏好可保留原稿。辅助工具不可用时离线兜底，说明未核验范围。

## 局部修改

- `ppt patch text "deck" -p 3 --id action_title --text "新标题"`
- `ppt patch el "deck" -p 5 --id cover_banner --fit cover --fit-pos bottom`，也可用 `--bounds 48,110,400,300`、`--font-size 18`、`--fill "#123456"`。
- `ppt patch theme "deck" --theme 1` 换主题。品牌用 `--brand 品牌ID`，明确要求开启标志才加 `--brand-logo`。
- `ppt patch delete "deck" -p 4`，回滚用 `ppt patch rollback "deck" --rev 1`。回执 `unchanged` 表示图纸未变。
