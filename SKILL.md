---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作、旧稿美化、模板迁移及局部修改。离线生成可编辑 PPTX，按页选择直接用宏、组合设计或自由画布。支持 16 套主题、自定义模板及按需品牌 VI。
---

# 企业级 PPT 制作

先弄清读者需要做什么决定、看懂什么变化或核对哪些信息。事实、计划、推断与建议分开写，保留对象、时间、基准、单位、例外和出处。没有依据的指标、因果、署名、个人贡献不补写。允许概括时用有证据的标题。只要求美化时保留原文。

`<SKILL_ROOT>` 为本文件所在目录。每个新任务使用独立 ASCII 路径 `workspace/<session_id>/`，多份成品分目录，保留输入原件。命令用 bash 和正斜杠，路径加双引号。下文 `ppt` 代表 `python "<SKILL_ROOT>/scripts/byd_ppt.py"`，执行时展开；遇到 MissingDependency 优先使用已装依赖的托管 Python。示例中的文件名替换为会话内完整路径。

## 先选工作方式

- **局改已有稿件**。有对应的 `.pptd` 就直接 patch，复用同一截图目录。整套重编优先换目录，确认应覆盖时才用 compile 的 `--force` 备份覆盖。
- **优化旧稿**。先 `ppt convert "原稿.pptx" -o "source"`，查看转换损失、未解析页和原图。保留内容时优先在副本上局改，重排受影响页。原生图表、表格、截图不能用示意图代替；仅提取内容可加 `--content-only`。
- **参考模板**。分清内容源和设计源。先 `ppt audit "模板.pptx" --outline`，看代表页，按需 convert 复用。对齐标题锚点、主体方向、比例、留白、装饰和层级。只指定颜色就只迁移颜色。多模板共用同一份事实，各自匹配页型；清除模板示例文案、数据、旧图、备注和署名。多材料或跨轮任务按需简记 `brief.md`，简单任务省略。
- **新建**。信息足够就推进。缺主题、关键事实或材料时一次问清必要信息，合并询问对象和篇幅，不连环追问。用户允许留空时标明 [待补充]。已有明确参考、风格或主题编号时直接沿用；用户授权代选时选最贴切的一套。其余未指定风格的新稿，简述建议结构，展示 `assets/themes/themes_picker.png` 的 16 套实际主题，推荐 1–2 个编号，等用户选编号或回复“用推荐的”。可提供参考图或指定品牌，参考图可用 `ppt style-dna "参考图.png"`。

不默认加部门署名、品牌或 Logo。仅明确要求时用 `brand_id` 和 `use_brand_logo: true`。中文用微软雅黑或思源黑体，英文数字用 Arial、Calibri 或 Segoe UI。文字、表格和图表保持原生可编辑。

## 按页设计

先确定最该看见的一条信息，再挑能支持它的材料。缩小看整套稿件，判断读者能否沿标题找到结论、依据和待决事项。连续核数保持列序、单位、边距和标题基线；阅读任务改变才换构图。现场讲解突出主次，独立阅读补齐上下文。不要为展示工具而轮换版式或强加效果。

| 当前需求 | 可选路径 |
| --- | --- |
| 常规汇报、平行比较、查数 | 直接用宏。多指标并列用 `kpi_editorial_row`，逐项核对用 `table_three_line`，原生趋势图用 `chart_left_insights` |
| 关系复杂或有明确视觉主次 | 先选内容宏。一个核心数字配证据用 `hero`，同尺度前后对照用 `before_after`，跨部门交接用 `swimlane`。改变主次、方向用 `variant`；可移除的强调用 `effects`。去掉强调后仍须读懂事实 |
| 模板有明确锚点、特殊构图、流程分叉 | 自由画布可用 `chrome + layout + connectors` 或直接写 `elements`，图片写 `elementType: image` 和 `src`。同一页不要同时交给宏和自由画布 |

熟悉字段直接写。拿不准如何表达时看 `references/design-choices.md`，只需字段时用 `ppt example before_after swimlane` 按名称一次取所需示例，替换示例事实。无需遍读样例库。叙事、视觉判断、完整字段分别查 `references/scenarios.md`、`references/editorial-design-rules.md`、`references/pptd-spec.md`。无需逐页交选型表。

优先保留用户证据图。截图、代码、架构图用 `contain` 保全信息，照片裁切保护主体。按需用 `ppt probe-media "图片目录"`。确需配图时先用 `ppt media --recommend-deck --scenario 01 --query "关键词"`（场景 01–07），也可用 `--category cutout --query "关键词"`，不读整份 manifest。无匹配且画面确有帮助时用 `text2img-drawer` 生成无字素材，失败退回离线素材或原生排版。已有鲜明模板构图、密集表格或关键证据时优先留给内容。

## 编译与核验

1. `ppt compile "blueprint.yaml" -o "deck"`。看实际的 `resolved_variants`、`resolved_effects`、`style_warnings`、`connector_warnings`、`truncated_details` 和 `missing_media_details`。缺图和事实截断须修正；明确要求的设计若回退，核实替代效果并说明。
2. 必跑 `ppt check "deck" --level auto --json`。优先修复溢出、遮挡、越界、低对比度及标题孤字。留白、均衡和节奏提示结合阅读任务判断。核对 `dom.status`、跳过页和未判定项。
3. `ppt screenshot "deck" -o "shots" --scale 2`，局改可加 `-p 1,3`。无设计参考、内置素材与宏或弹性布局、硬检通过且 DOM 完整的常规页，免视觉模型复查。多页重排、双模板和全局换主题先看 `overview_metrics`，必要时用 `read_image` 看联系表。对参考构图、手写坐标、复杂截图、未知图片、生成图、关键裁切和检查未覆盖的风险页，定向看 `shots/pages/page-N.png`。看第一焦点、证据与标题、可读性及参考偏差。精修最多一轮（Max Retry <= 1），仅重看改动页。辅助工具不可用时走离线兜底，说明未核验范围，不跳过硬错误。
4. `ppt export "deck" -o "output.pptx"` 后核对 `skipped_images`。旧稿用 `ppt audit "output.pptx" --source "原稿.pptx"`，模板可加 `--reference "模板.pptx" --pairs 1:1,3:5`。逐项区分数字、归属、预测和结果，命中率不能替代语义核对。按要求交付全部 PPTX、预览和必要说明，告知可继续局改。

## 局部修改

- `ppt patch text "deck" -p 3 --id action_title --text "新标题"`
- `ppt patch el "deck" -p 5 --id cover_banner --fit cover --fit-pos bottom`，也可调 bounds、fontSize、fill。
- `ppt patch theme "deck" --theme cleanroom_optical_silver`，全局改动后复查受影响页。
- `ppt patch delete "deck" -p 4`，回滚用 `ppt patch rollback "deck" --rev 1`。改变业务关系、重算比例或换图重定位时回到蓝图。
