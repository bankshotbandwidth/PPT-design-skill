---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作、旧稿美化、模板迁移及局部修改。离线生成可编辑 PPTX，按页选择直接用宏、组合设计或自由画布。支持 16 套主题、自定义模板及按需品牌 VI。
---

# 企业级 PPT 制作

以用户原话与原件为准。保留范围、单位、口径、趋势反例和未决项。有目标才说达成，有双方才比较。不猜年份、原因、承诺或出处。建议与决定分清。只美化时保留原意。

`ppt` 指宿主工具，终端用 `python "<SKILL_ROOT>/scripts/byd_ppt.py"`。`<SKILL_ROOT>` 为本文件所在目录。每次新建独立 `workspace/<session_id>/`，保留原件，路径用双引号、正斜杠和实际会话路径。缺依赖优先用托管 Python。

## 从任务出发

- 新建先看用户是否已定风格、给了参考或授权代选。都没有，或用户要自己选，就展示 [16 套主题墙](assets/themes/themes_picker.png)，一次问清缺的材料、读者、篇幅与风格，等待选择。只补了内容仍需展示主题墙并结束本轮。推荐不代表用户已选择。允许留空处标 [待补充]。
- 局改已有图纸直接 `ppt patch list "deck" -p 2,3` 查对象，再 patch 并导出。找不到对象请用户指认。局改只动图纸，不写回原蓝图。
- 优化旧稿先 `ppt convert "原稿.pptx" -o "source"` 看损失、未解析页和原图，已有图纸优先复用。重转另选目录。保留原生图表、表格、截图。只提内容可加 --content-only。
- 仿模板先 `ppt audit "模板.pptx" --outline` 看代表页，按需 convert。参考图用 `ppt style-dna "参考图.png"`。分开设计源与内容源，对齐标题锚点、比例、图文方向和留白。清除模板示例、署名和备注。多份成品分目录。几何对照可用 `ppt audit "成品.pptx" --reference "模板.pptx" --pairs 1:1,3:5`。

不默认署名或加品牌。仅明确要求时用 brand_id 和 use_brand_logo: true。中文用微软雅黑或思源黑体，英文数字用 Arial、Calibri 或 Segoe UI。文字、图表、表格保持原生可编辑。

## 设计与写稿

**自主设计时，在写蓝图前用 `ppt example --query "主体 场景" -o choices.jpg`，用 `read_image` 看构图与本题素材。** 可同次批取版式、主题和语法，如 `ppt example image_right hero --theme 2 --query "光伏 车间" --spec image_fit`。加 --text 原文要点与 -o 可看本页试排。资料够用就写，只补查缺项。纯数据或明确模板可直排。

先看正文哪些页值得展示现场、产品或部位。现场图配要点，透明主体配论据，章节可用纹理。visual_options 取 file，slide_fragments 可直接改写，替换示例事实。related 核对主体，fallback 只参考纹理。示意图不能作实证。原图用 `ppt probe-media "图片目录"`，截图用 contain 保全。确需配图且无匹配才用 text2img-drawer，失败退回原生排版。

**一页一个视觉重心。** 让读者一眼找到主数字、对比或待决事项。并列才等分，留白围绕重点。标题基线统一，比较页保持同构，转场换节奏。标题讲清了就省掉重复结论条。

蓝图用 theme_id 和 slides，每页独立 slug。宏名写 macro。短稿一次写完，长稿分段追加。日期和含逗号的文本加引号。
- 封面场景用 cover_split_image.image，透明主体用 cover_editorial.cutout。后者无图时右侧纯色。
- 重点用 hero，趋势用 chart_left_insights，查数用 table_three_line，前后对照用 before_after，交接用 swimlane。variant 换主次方向。空参数 `ppt example` 查索引。
- 特殊构图用 chrome + layout + connectors 或 elements，图片写 elementType 和 src。宏与自由画布分开。`ppt example decision arch_canvas` 看主次和连线，细节见 references/design-choices.md。

## 核验后交付

1. `ppt compile "blueprint.yaml" -o "deck"`，有 MD、TXT、CSV、PPTX 原件加 --source。用 review 与 source_excerpts 对读数字、范围和授权，查漏图、truncated_details 截断与 resolved_effects 回退，合并修改。同目录重编看 changes 和变化页。
2. `ppt export "deck" -o "成品.pptx" --verify "shots"` 一次硬检、预览、导出，无需再跑 check。保数加 --source 核数字与图表。layout_verified 只表示版面核验，事实也通过就交付文件与预览。text_space 是实测留白，有意保留即可。
3. 硬错须修。仅对关键截图、复杂构图或疑似遮挡看预览，最多两次，影响理解的问题集中改一轮。沿用图纸和预览目录。遇 StaleBlueprint 重编最新蓝图，有局改用独立目录。辅助工具失败时离线兜底并说明未核验范围。

## 局改示例

- `ppt patch text "deck" -p 3 --id action_title --text "新标题"`
- `ppt patch el "deck" -p 2 --id left_img --fit contain`，也可改 --bounds、--font-size 或 --fill
- `ppt patch theme "deck" --theme 1`，指定品牌改用 --brand，明确要求开启标志才加 --brand-logo
- `ppt patch delete "deck" -p 4`，回滚用 `ppt patch rollback "deck" --rev 1`
