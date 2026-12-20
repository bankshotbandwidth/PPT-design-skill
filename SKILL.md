---
name: byd-ppt-maker
license: Proprietary
description: 比亚迪集团桌面智能体企业级 PPT 制作、旧稿美化、模板迁移及局部修改。离线生成可编辑 PPTX，按题材选材，自主设计正文构图与图表。支持 16 套主题、自定义模板及按需品牌 VI。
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

**在排版前选材。** 新建、借风格、重新美化，先找最能帮读者认出业务的实物或场景，和能用图解释的正文。用 `ppt example quick --theme 2 --scenario plant,tech --query "行业对象 具体设备"`，换成已选主题、1–3 组和材料中的具体名词。catalog 返回短名单，相关示意不等于实物。无命中可去掉 --query 看分类。图文构图取决于外观时同次加 `-o choices.jpg`，用 read_image 看 contact_sheets。

分类有 tech 技术、plant 制造仓储、auto 汽车产品、biz 经营、world 出海能源、office 办公、learn 培训、clay 柔彩办公3D、fresh 清新、chapter 转场。图标有 icons 目标与验证、analysis 数据技术、factory 工业、team 团队。标注有 emphasis 箭头与重点、status 状态与编号、decor 装饰。补看一组用 `ppt media --category catalog --scenario office`。

多张附件用 `ppt probe-media "图片目录" -o originals.jpg` 一次查尺寸。需要看内容时用 read_image 看 contact_sheets，把原图放进成品。截图默认用 contain。要读代码、节点名或小字时，优先单图通栏，用标题讲结论。可另取局部放大，保留原图。图内有标题时避免复述，别把文件名、像素和设计说明当文案。

原件优先作证据，示意图不能作实证。封面和正文分开选。正文讲具体设备、场景或步骤时，从候选里找最能解释对象的一张图，先给主体留空间，再安排说明。必要时另查正文分类或图标。cut 是透明主体，ins 和 vec 是插图，mark 是标注，均可把 lib/… 写入自由画布的 src。图已讲清的内容不重复。查数、审批或找不到贴题图时，直接突出读数和关系。确需生图才用 text2img-drawer，失败退回原生排版。

### 自主设计正文

**先决定读者看完要明白什么，再安排视线顺序。** 每页选最能说清关系的表达，如图文、数据、比较、过程或单图展示。标题点明判断，第一眼看到最重要的数、图或动作，证据靠近它。正文左对齐，同级才等分，留白围绕重点。跨页统一基线、字体和颜色，比较页保持同构，阅读任务变化时换构图。避免反复堆卡片、平均放大所有数字或用空泛的结论条收尾。

- 让汇报用途决定哪个数值得放大。主数、单位、对照、解释可各自排版，主数按空间放大，单位靠近读数；同级指标保持等大。正文优先 16 磅以上，关键信息别挤成脚注。空间不足先删重复或重组。
- 先想要读趋势、比大小、看占比还是查明细，再选原生图表或表格。趋势对齐时间，异量纲可分图或明确分轴。图名含单位，标清来源与证据，保留缺测。用原生 chart 和 table，勿拼形状模拟数据图。表中异常按原文突出。
- 讲步骤可用一张主体图串起动作与实例，或用对齐、线条和图标引导阅读。截图通栏用 layout: {elementType: image, src: 原图.png}。要读细节时给原件足够空间。

**正文优先自己排。** 蓝图根为 theme_id、slides，每页有独立 slug。用 title、chrome: true 和 elements 自定位置与字号；规则行列可用 layout 省略 bounds，复杂关系可加 connectors。960×540 磅，常规单行标题下正文可从 [48,128] 排到 [912,478]，长标题看编译后的 bodyBounds。元素写法如下，按内容重新定尺寸，不照抄示例事实。

```yaml
- elementId: main
  elementType: text
  bounds: [48, 150, 360, 110]
  content: {text: "40%", fontSize: 76, bold: true, color: "$primary"}
```

图片用 elementType: image、src 和 fit: {mode: contain}；图标用 elementType: icon 和 iconName: "fas:clipboard-check"。图表、表格或图文组合按需查 references/body-canvas.md。恰好合适也可用现成宏，宏与自由画布分页写。quick 列出的宏是可选项。按需用 ppt example 名称 批查，更多构图见 references/design-choices.md。短稿一次写完，长稿分段追加。日期和含逗号的文本加引号。

- 封面优先从目录挑能看出行业或任务的场景图全幅叠字（cover_split_image，variant 为 split_overlay），或用 cover_editorial.cutout 放透明主体。场景图留白不足可选透明主体。长标题用双引号中的 `\n` 在词组间分行。无合适素材用 cover_editorial 全宽大字，dark 选深色渐变或浅色。章节用 chapter_divider，场景图、深色转场或大章号随内容选。
- 目录可用 toc_editorial，收束用 closing_loop 或 center_signoff。明确要求的版式优先。

## 核验后交付

1. 整稿写完再 `ppt compile "blueprint.yaml" -o "deck"`。有 MD、TXT、CSV、PPTX 原件可加 --source。导出前用 review、source_excerpts 核对原图与事实，not_in_draft 只查必须保留的数字。先处理 fix_before_export 和 truncated_details，核对 resolved_effects 与实际图位。light_body 是预计偏空，按内容选择突出重点、配图或合页。有意留白可保留。改蓝图须重编，看 changes 和变化页。
2. 首次就用最终文件名 `ppt export "deck" -o "主题名称.pptx" --verify "shots"`。已含硬检与预览，保数可加 --source。layout_status 为 ready 且内容无误，直接交付这个文件和预览。需要看图就用 read_image 看 preview.contact_sheets 或具体页，勿另做检查稿。
3. blocked 先修硬错，review 核对 review_pages，partial 或 unchecked 说明未验范围。sparse_body 是实测正文集中在中间窄带，flat_type 指字号层次弱，均为提示。核验后只为明确的事实错误、漏项或阅读障碍返工，有证据再改，合并修完再验。视觉复查最多两次。
4. 有局改时沿用图纸和预览目录。遇 StaleBlueprint 重编最新蓝图，有局改用独立目录。版本存疑用 `ppt audit "成品.pptx" --deck "deck"`。辅助工具失败时离线兜底并说明未核验范围。

## 局改示例

- `ppt patch text "deck" -p 3 --id action_title --text "新标题"`
- `ppt patch el "deck" -p 2 --id left_img --fit contain`，也可改 --bounds、--font-size 或 --fill
- `ppt patch theme "deck" --theme 1`。换品牌配色改用 --brand，明确要求开启标志才加 --brand-logo，随后直接导出
- `ppt patch delete "deck" -p 4`，回滚用 `ppt patch rollback "deck" --rev 1`
