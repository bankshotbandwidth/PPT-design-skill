---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作、旧稿美化、模板迁移及局部修改。离线生成可编辑 PPTX，按页选择直接用宏、组合设计或自由画布。支持 16 套主题、自定义模板及按需品牌 VI。
---

# 企业级 PPT 制作

以用户原话与原件为准。结论限定在已给的对象、期间和口径内。未提供不等于不存在，结果要有目标才能判断达成，比较要有双方，整体趋势保留反例。资料未给的原因、出处、承诺不补写。结尾同样区分已定安排和建议，列出的事项未必是全部。只要求美化时保留原意。

`<SKILL_ROOT>` 为本文件所在目录。每个新任务使用独立 ASCII 路径 `workspace/<session_id>/`，多份成品分目录，保留输入原件。下文 `ppt` 指宿主同名工具（参数从子命令开始）；终端用 `python "<SKILL_ROOT>/scripts/byd_ppt.py"`，路径加双引号并用正斜杠。遇到 MissingDependency 优先使用已装依赖的托管 Python。示例中的文件名替换为会话内完整路径。

## 先选工作方式

- **局改已有稿件**。有图纸就用 `ppt patch list "deck" -p 2` 查对象 ID、边界与裁切，直接 patch，复用截图目录。可用 `-p 2,4,5` 同查多页。对象不存在时说明实际内容，请用户指认。局改直接导出当前图纸，重编旧蓝图会丢失修改。
- **优化旧稿**。先 `ppt convert "原稿.pptx" -o "source"`，查看转换损失、未解析页和原图。保留内容时优先在副本上局改，重排受影响页。原生图表、表格、截图不能用示意图代替；仅提取内容可加 `--content-only`。
- **参考模板**。分清内容源和设计源。先 `ppt audit "模板.pptx" --outline`，看代表页，按需 convert 复用。对齐标题锚点、主体方向、比例、留白、装饰和层级。只指定颜色就只迁移颜色。多模板共用同一份事实，各自匹配页型；清除模板示例文案、数据、旧图、备注和署名。多材料或跨轮任务按需简记 `brief.md`，简单任务省略。
- **新建**。用户指定风格、参考或授权代选即可制作。用户要自己选或尚未定风格时，在答复中展示 [16 套主题墙](assets/themes/themes_picker.png)，推荐 1–2 套，与缺少的事实、对象、篇幅一次问清。推荐不等于选定。允许留空处标 [待补充]。只补了内容，须展示主题墙并结束本轮答复，等用户选定再制稿。参考图可用 `ppt style-dna "参考图.png"`。

不默认加部门署名、品牌或 Logo。仅明确要求时用 `brand_id` 和 `use_brand_logo: true`。中文用微软雅黑或思源黑体，英文数字用 Arial、Calibri 或 Segoe UI。文字、表格和图表保持原生可编辑。

## 按页设计

**写蓝图前选构图。** 自主设计时先用 `read_image` 看 [12 种真实组合](assets/themes/design_gallery.jpg)，带上主题和读者，比较留白与证据位置。按图下英文名用 `ppt example 名称1 名称2 --query "主体 场景"` 一次取蓝图和本题可选底图、3D 素材。比较有场景、有主体、纯排版各自能解释什么，再选用或自由组合。示例事实不可沿用。已有明确模板可跳过，看图失败就直接按下表设计。

| 当前需求 | 可选路径 |
| --- | --- |
| 常规汇报、平行比较、查数 | 直接用宏。多指标并列用 `kpi_editorial_row`，逐项核对用 `table_three_line`，原生趋势图用 `chart_left_insights` |
| 关系复杂或有明确视觉主次 | 先选内容宏。一个核心数字配证据用 `hero`，同尺度前后对照用 `before_after`，跨部门交接用 `swimlane`。改变主次、方向用 `variant`；可移除的强调用 `effects`。去掉强调后仍须读懂事实 |
| 模板有明确锚点、特殊构图、流程分叉 | 自由画布可用 `chrome + layout + connectors` 或直接写 `elements`，图片写 `elementType: image` 和 `src`。同一页不要同时交给宏和自由画布 |

长稿按页分段写入。蓝图用 `theme_id` 和 `slides`，日期和行内带逗号的文本加引号。可逐页混排，核数页保持列序和单位。`ppt example` 列版式、主题和品牌，`ppt example --spec yAxisIndex` 查字段。详见 `references/pptd-spec.md` 和 `references/design-choices.md`。

`visual_options` 按宏和字段返回候选，取 `file` 短路径。底图可全幅、上下分区或居中叠字，透明主体也能放在内页。`cover_editorial` 留空 cutout 就是固定右侧色块。更多离线图用 `ppt media --recommend-deck --query "主体 场景"`。短稿可从数据开场。装饰图不能充当实证。

用户截图、代码与架构图用 `contain` 保全信息，照片裁切保护主体。按需 `ppt probe-media "图片目录"`。确需配图且无匹配时用 `text2img-drawer` 生成无字素材，失败即退回离线排版。

## 编译与核验

1. `ppt compile "blueprint.yaml" -o "deck"`。核对业务结论时用 `--source "原文.md"` 指向原件，支持 MD、TXT、CSV、PPTX。对读 `review` 和 `source_excerpts`。先看标题、表注和行动项里最强的判断，找不到原文或计算依据就收窄到事实。查断行、裁切、缺图与截断（`missing_media_details`、`truncated_details`）及变体效果回退（`resolved_variants`、`resolved_effects`）。
2. `ppt export "deck" -o "成品.pptx" --verify "shots"` 一次完成硬检、预览和最终导出。保数可加 `--source "原稿.pptx"`，按 `source_review` 核对遗漏、符号方向与单位，日期写法、单位位置不影响含义时保留。查明细直接 `ppt audit "成品.pptx" --source "原稿.pptx"`，模板可加 `--reference "模板.pptx" --pairs 1:1,3:5`。
3. 硬检通过、DOM 完整、预览齐全且事实已核对就交付该文件和预览。核数、看图复用成品，图表类型与数值轴位置见回执 chart_parts。相同图纸和条件无需重导。硬错误须修，其他问题集中精修最多一轮。export 只读 deck，改蓝图须先 compile，直接 patch 则不重编。参考仿写、手写坐标、关键截图或 ImageOcclusion 按需用 `read_image` 看联系表或对应页，只复看改动页。辅助工具不可用时离线兜底，说明未核验范围。制图过程不写入正文。

## 局部修改

- `ppt patch text "deck" -p 3 --id action_title --text "新标题"`
- `ppt patch el "deck" -p 5 --id cover_banner --fit cover --fit-pos bottom`，也可用 `--bounds 48,110,400,300`、`--font-size 18`、`--fill "#123456"`。
- `ppt patch theme "deck" --theme 1` 换主题。品牌用 `--brand 品牌ID`，明确要求开启标志才加 `--brand-logo`。
- `ppt patch delete "deck" -p 4`，回滚用 `ppt patch rollback "deck" --rev 1`。回执 `unchanged` 表示图纸未变。
