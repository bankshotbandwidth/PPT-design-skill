# PPTD v2 图纸语法与 29 套编辑级骨架/矢量信息图宏速查

> 原有 20 套宏与自由画布见 `references/blueprint-examples.yaml`。比例对比与三种多图排版见 `references/comparison-and-series.yaml`。主视觉与局部讲解见 `references/visual-features.yaml`。业务关系与流程见 `references/business-relations.yaml`。轮廓环绕与等距分层对照见 `references/spatial-variants.yaml`。五份都可直接编译。

## 一、 坐标系与目录约定
- **画布尺寸**：`16:9` 固定 `[960, 540]`（`72 PPI` 下 `1px = 1pt = 12700 EMU`，与 PowerPoint 宽屏零误差对齐）。
- **目录自包含与路径解析基准**：`deck.pptd` + `pages/01_cover.page ...` + `media/`，严禁外网 HTTP URL。
  - 蓝图可直接引用短目录 ID。用 `media --category catalog --scenario tech,icons`，把 `lib/vec_library` 等放入 image、cutout 或 src，编译时按内置清单复制原件。图标用 `icon: "fas:file-lines"`，原子图标用 iconName。手写 .page 使用实际路径，可由 `media --id lib/vec_library` 查到。
  - 在 `blueprint.yaml` 中填写图片路径按以下顺序解析：① **本地绝对路径**；② **相对于 `blueprint.yaml` 所在目录的相对路径**（如蓝图在 `workspace/s1/blueprint.yaml`，图在 `workspace/s1/images/a.png`，则写 `images/a.png`）；③ **`assets/curated_media/` 短路径**（如 `covers_16x9/cov_01_mgmt_01.jpg`、`cutouts_png/cut_02_battery.png`）。`compile` 自动拷贝至 `deck/media/`；**若存在缺失图片，`compile` 会直接返回 `ok: false`（退出码 `1`）并在 `missing_media_details` 列出实际检索过的路径**。
  - 蓝图里的 `media/a.png` 同样从蓝图目录取图，源图缺失时不会用旧输出目录的同名文件代替。编译先暂存图纸与图片，缺图或页面错误时保留上一版。直接调用 Python 的编译函数遇到缺图会抛出 `MissingMedia`，可从传入的 report 读取缺图详情。
  - 导出回执 `blueprint_status` 表示蓝图文件内容与编译时一致（current）、源文件已不在原处（detached），或旧图纸、转换稿等没有蓝图指纹（untracked）。后两种仍可导出自包含图纸。蓝图变化会返回 `StaleBlueprint` 并保留已有成品。局改与蓝图同时修改时，先保留局改稿，在独立目录编译新蓝图再合并。只替换了外部图片时也应重新编译。
  - 在 `.page` 文件中，图片路径写 `media/xxx.jpg` 或 `media` CLI 返回的内置短路径（`check / screenshot / export` 自动回退解析内置图库）。
- **主题引用**：`theme_id` 支持主题名或速览墙编号 `1~16`（如 `"13"` 或 `vibrant_cobalt_coral`）；颜色支持 `#RRGGBB`、`#RRGGBBAA` 或 `$primary / $accent / $bg / $surface / $text / $muted / $line / $darkBg / $darkText / $darkMuted / $darkAccent / $success / $danger`；`fill` 支持 `alpha: 0.0~1.0`。

## 二、 7 大原子元素（`.page` 中 `elements[]`）
每个元素必填 `elementId`（页内唯一）、`elementType`、`bounds: [x, y, w, h]`，可选 `opacity`、`rotation`、`morphId`（导出为 PowerPoint `!!<morphId>` 平滑切换锚点）：
1. `text`：`content: {text, style: "$body", fontSize, color, bold, lineHeight, align: [left|center|right, top|middle|bottom], wrap}`；`text` 支持 `<p> / <br/> / <span> / <strong> / <em> / <u> / <ul> / <ol> / <li> / <a>` 富文本子集。
2. `shape`：`shapeName`（支持 177 种 OOXML 形状如 `rect / roundRect / ellipse / triangle / diamond / chevron / homePlate / rightArrow` 及 `custom` + `viewBox` + SVG `path`）、`adjustments`、`fill`（`solid` 含可选 `alpha` / `gradient` / `image`）、`border`、`shadow`。图片填充可写 `fill: {type: image, src: media/photo.png, fit: {mode: cover, position: right}}`，支持 cover、contain、fill 和裁切锚点。导出保留可编辑形状，按当前窗口处理填充图。形状上的文字用独立 `text` 元素叠加。
3. `line`：`viewBox: [w, h]`、`points: "x1,y1 x2,y2"`、`curve: sharp|round|smooth`、`arrow: [null, stealth|arrow|diamond|oval]`、`border`。
4. `image`：`src: "media/xxx.jpg"`、`fit: {mode: cover|contain|fill, position: center|top|bottom|left|right|"50% 80%"}`（`position` 同时控制浏览器 `object-position` 与 PPTX 导出 Pillow 裁切锚点，兼容 `anchor` / `focalPoint` 别名）、`crop`、`cropShape: {shapeName: roundRect|ellipse|arch|pill}`。
   办公插画可按用途检索，如 `media --category inset --query 项目验收`，或用 `media --category inset --query 矢量插画 --top 18` 浏览全集。原版 `insets_4x3/vec_*.svg` 作为独立图片使用 `fit: {mode: contain}`，不加蒙版、裁剪、旋转、描边、透明度或阴影时，导出为可取消组合的矢量形状。外部 SVG 保留原有渲染方式。
   正文辅助素材用 `media --category marks --query 章节编号03` 或按箭头、荧光笔、便签、引号、状态、前后对比、光晕等检索。结果的 `size` 是原始宽高。示例 `{elementId: status, elementType: image, src: marks/mark_active.svg, bounds: [720, 180, 120, 42], fit: {mode: contain}}`。沿用上面的原件与无特效条件，导出可编辑形状组，数字、状态等文字独立可改。先放荧光笔、纸纹或光晕，再放正文。素材箭头为静态图形，需随节点移动时使用原生连接线。
5. `icon`：`iconName: "fas:microchip"`（内置 90 款离线矢量办公图标，支持 `chart-line / target / microchip / server / database / layer-group / car / battery-full / industry / shield-halved / circle-check / triangle-exclamation / users / lightbulb / rocket / clock / bolt / globe` 等）、`fill: {type: solid, color: "$primary"}`。
   日常办公可用 `office-folder / meeting-notes / pin-note / review-board / workshop / mail-send / team-chat / announcement / deadline / learning / tea-break / sprout`。
   质检与改善可用 `vision-scan / caliper / trace-code / root-cause / rework / conveyor`，仓储与交付可用 `warehouse / pallet / mobile-robot / freight-truck / cargo-ship / delivery-check`。使用 `iconName: "fas:vision-scan"` 等名称保留原生可编辑矢量。
6. `table`：`columnWidths`（比例和为 1）、`rowHeights`（比例和为 1）、`style: "$threeLine"`、`rows: [[{text, rowSpan, colSpan, fill, border}]]`。
7. `chart`：`data: {cols: [...], rows: [[...]]}`、`series: [{type: bar|line|area|pie|radar|scatter|bubble|waterfall, name, encode: {x, y}, yAxisIndex: 0|1, fill, stack}]`、`title`、`legend`；
   - **聚焦高亮退灰**：`highlight_categories: ["Q4"]`、`highlight_color: "$accent"`、`dim_color: "#CBD5E1"`；
   - **复合双轴组合图（柱+线）**：同一图表混合 `bar`（主轴）与 `line`（`yAxisIndex: 1` 次轴），导出为原生 Excel 双轴图表；
   - 右轴系列可设 `valueFormat`，同轴共用。`number` 为普通数值，`percent` 使 99.1 显示为 99.1%，`ratio` 使 0.991 显示为 99.1%。省略时只看系列名或对应列名是否写明百分号，有则按 percent，其余按 number。底表保留原值。
   - **达标阈值线与顶部增长桥**：`target_line: {value: 98, label: "目标线 98%", color: "$danger"}`、`growth_bridge: {from: "Q1", to: "Q4", label: "+75% (1.75×)", color: "$accent"}`（自动预留顶部安全走廊防撞字）。柱线双轴图中，主轴目标须在 `target_line` 内显式写 `yAxisIndex: 0`。次轴目标用一列恒定值及 `yAxisIndex: 1` 的原生折线，随数据轴缩放，省略 `target_line`。

## 三、 29 套去卡片化编辑级骨架与原生矢量信息图宏（`blueprint.yaml`）
### 顶层全局开关（`blueprint.yaml`）
- `theme_id`：主题 ID 或 `1~16` 编号；
- `layout_profile`（可选）：整套门面版式气质（`classic | editorial | poster | split | showcase`，缺省自动沿用所选主题的默认气质，显式传单页 `variant` 优先，`compile` 回执透明返回 `resolved_variants`）；
- `auto_palette_from_cover: true`：自动从封面图提取 WCAG-AA 主色并派生整套色板；
- `style_reference: "<本地参考图路径>"`：仅从图片推导配色。参考 PPTX 用 `convert`，从回执查看实际颜色、图表与解析局限，按需查看相关页。`summary` 只列常用颜色与已识别的损失，`loss_count: 0` 不代表无损。转换预览可能与原稿有差异。
- 往新目录复制所选 `.page` 时，独立命名并更新 `.pptd` 的页面引用和所需媒体。仅带入本次需要的对象，核对图表数据、表格和备注；删除旧配图后，可直接在 `.page` 的 `image.src` / `background.src` 中填写 `media` CLI 返回的内置短路径（如 `cutouts_png/...`、`insets_4x3/...`、`covers_16x9/...`、`chapters_16x9/...`，`check / screenshot / export` 自动回退解析内置图库无需手拷），或添加 `icon` 元素（`iconName: "fas:*"`）。原页自带标题区时，自由页编译可设 `chrome: false`。
- `theme_override.colors` 按键覆盖，`theme_override.chartPalette` 用非空色值列表整体覆盖。显式覆盖优先于图片推色，已指定的对象颜色优先于主题。图表 `type: pie` 默认实心，环形图用 `innerRadius` 比例（如 0.55）。
- `morph: true`：整套开启 OOXML 原生平滑切换（也可单页写 `transition: morph`）；
- `brand_id` + `use_brand_logo: true`：Opt-In 启用 7 大品牌官方矢量 Logo。
- 已有图纸换品牌配色用 `ppt patch theme "deck" --brand 品牌名`。保留原版式 themeId，按明暗模式更新主题色，手工指定的颜色不变。同时给 --theme 时以该主题配色为准。仅明确需要标志时加 --brand-logo。随后直接核验导出当前图纸。

### 宏的可选效果（蓝图字段 `effects`）

逐页选择。直接使用宏时可省略 `variant` 和 `effects`，两者也能单独使用。版式确定后，效果按实际页面上的主体角色匹配，保留元素位置和顺序。自由画布继续直接设置元素属性。同材料四页示例见 `references/design-effects-example.yaml`。

```yaml
macro: cover_split_image
title: 海岸线上的风与光
image: insets_4x3/ins_07.jpg
variant: top_bottom_editorial
effects:
  - {type: text_color, target: title, color: "$primary"}
  - {type: image_mask, target: main_image, shape: pill}
```

- `text_color` 可指定 `title`、`subtitle`、`kicker`、`main_metric`，需有唯一对应文本框。用当前主题色（例如 `"$primary"`）可随主题切换，固定色用带引号的 `"#RRGGBB"`。确认背景对比度，富文本内的显式配色优先。
- `number_backdrop` 仅作用于 `main_metric`。从已排版的主数字复制原值、正负号和单位，作为同一区域的浅色背景。只可选配 `color`，默认 `"$accent"`。缺少主数字、数字过长或额外传入数值时跳过并反馈。局改 `patch text` 请改 `kpi_hero_value`，背景会同步更新或在空间不足时移除。导出的 PPTX 中两者是独立文本框，手改时需同步核对。
- `image_mask` 作用于 `main_image`，形状选 `arch`、`ellipse`、`pill`、`roundRect`。只用于允许裁边的独立主图（`cover` 填充）。保留原有形状、窗口截图和 `contain` 图，背景图和标志不参与匹配。导出沿用透明图片裁切，原始素材保留在稿件媒体目录。截图、文字和边缘有重要信息时避免蒙版。
- `breakout` 作用于 `image_left_points` 的 `main_image`。用于带透明背景的独立产品图，外部透明 PNG 请显式指定 `image_shape: cutout`。按产品可见轮廓的包围盒计算独立底板，保留原图、图注和文字。普通照片、窗口截图和无有效透明区域的素材会跳过彩色破框并在回执中说明。未指定效果时沿用原布局，`backdrop: none` 可移除原有浅色底板。
- 省略、`null` 和 `[]` 沿用旧路径。非空时检查 `compile.resolved_effects`，其中 `page` 从 1 计，`index` 从 0 计，`status` 为 `applied` 或 `skipped`。同类效果同一目标以首个成功项为准。未知选项、找不到唯一目标或在自由页请求效果时，跳过该项并在 `reason` 和 `style_warnings` 说明原因。缺图、内容冲突及无效 YAML 仍按原规则处理。

### 单页通用增强字段（适用于大多数内容页宏）
- `notes: "完整口播逐字稿..."`：每页演讲备注（所有宏、弹性布局和自由画布均支持），导出时按换行分段写入 `.pptx` 演讲者备注区（WPS / PowerPoint 演讲者视图原生可见）。默认每页按约 150–250 字写完整口播稿（含逻辑展开与翻页过渡），`compile` 会在 `review.notes_coverage` 和 `review.missing_notes` 中回执覆盖率，后续可用 `ppt patch notes "deck" -p N --text "..."` 单页微调；
- `tags: ["关键词1", "关键词2"]` 或 `badge: "已闭环"`：右上角无边框柔彩胶囊标签；
- `so_what: "一句话管理结论"`（可选 `so_what_label: "核心结论"`）：底部无边框微色差结论兜底条（适用于 `asymmetric_3_7 / two_col_compare / before_after / image_series / chart_left_insights / timeline_horizontal / table_three_line / architecture_layers / image_left_points / bento_asymmetric / kpi_editorial_row`，多行时向上扩展，正文空间不足时根据 `check` 结果调整版式或分页）。

### 14 套基础编辑级骨架宏（精确字段、容量上限与变体边界速查）
> 通用内容页均支持 `section / kicker / title / subtitle / source / notes / tags / badge`（**注**：封面、`chapter_divider`、`quote_manifesto`、`closing_loop` 不使用通用内容页眉，不消费 `section`）；以下列出各宏专属字段与硬上限（完整嵌套结构直接看 `references/blueprint-examples.yaml`）：
- `cover_split_image`：**战略汇报/方案评审/大赛策划/年度总结首选**；支持 3 种构图 `variant: split_overlay（默认蒙版）| top_bottom_editorial（上留白大字+下 864×274 宽横幅图）| center_poster（居中双框海报）`；字段：`title, subtitle, kicker, status_line(仅 split_overlay), image, image_position(top|center|bottom|"50% 80%"), variant, dark, title_size, org, author, date`（横幅构图如主体靠底/靠顶，传 `image_position: bottom / top` 保主体）
- `cover_editorial`：无图用全宽标题，默认跟随主题明暗。浅色主题可用 `dark: false` 选淡底，`dark: true` 选深色渐变。透明主体用 `cutout` 完整置于右侧，场景用 `image` 全幅叠字，二选一；字段：`title, subtitle, kicker, tag, status_line, image, image_position, cutout, dark, title_size, org, author, date`
- `toc_editorial`：目录页，支持 4 种构图 `variant: split_list（左锚点右列表）| grid_cards（2×2/2×3 顶线块阵）| columns（横向 3~5 栏，>5 项自动降级 grid_cards）| dark_split（左深实色+右章目，不消费 subtitle/tags/badge/source）`；字段：`toc_heading, toc_desc（grid_cards/columns 若已传 title/subtitle 则以 title/subtitle 为准）, variant, items: [{title, desc}]`（上限 6 项）
- `chapter_divider`：章节转折页，支持 4 种构图 `variant: classic_line（全幅暗罩大字，不消费 items）| split_panel（左深大数字+右白底标题及可选 items≤4，左栏可放 image，右栏 items 与 cutout 二选一）| center_minimal（居中双线大号，不消费 image/cutout/items）| bottom_band（上 960×344 纯净画幅+下深色通栏带，不消费 cutout/items）`；字段：`number, title, subtitle, image, image_position, cutout, items, variant`
**正文变体**　保留宏名，在同层写 `variant`。用 `ppt example cases` 检索，`ppt example 变体名` 取完整样例。新变体的主体字段按下表替换原组合，支持原页眉和一个 so_what。正文放不下用弹性布局或拆页。

- `kpi_editorial_row` 的 `goal_pair` 写两项 `metrics: [{label, value, target, gap, note}]`，note 选填。target 含目标前缀，gap 写差距与方向。明确的异常项可加 `tone: alert`，省略时保留主题主色。`gap_focus` 把第一项 gap 放大，label 说明差距方向，value 与 target 交代实际和目标，可追加一项次要对照。各值含单位，保留 0。没有基准时用原宏。
- `chart_left_insights` 的 `chart_pair` 或 `chart_stack` 用 `charts` 数组放两个完整原生图表配置，各带 title、data 和 series，标题写明单位。上下对照须核对时间顺序。单图 `chart_wide` 用 chart 与至多三条 insights。图名用可编辑文字，各图独立数据源。
- `table_three_line` 任何构图都可加 `emphasis: [{row: 订单查询, column: 风险等级, tone: alert}]`。row 取唯一首列原文，column 取唯一表头。alert 突出已知异常，watch 留意，focus 中性强调。点名行以显式标注为准，未指定行保留明确状态词规则。重名或找不到时提示修正，不按行号猜测。`table_brief` 上方或 `table_side` 侧面另给 `focus: {label, value, note}`，value、note 可省。表格保持原顺序。
- `asymmetric_3_7` 的 `approval_top` 和 `approval_side` 写 `approval: {label, value, note}` 与 `actions: [{action, owner, due, target}]`。前者 1–5 项，后者 1–4 项，可带 cutout。仅 label 和 action 必填，未知信息省略。批准前明确写待批。
- `image_left_points` 的 `image_steps` 用一张 image 与 2–4 项 `points: [{heading, body}]`。`image_center` 用 2 或 4 项，按左上、右上、左下、右下读。`image_series` 的 `image_lead` 用三项 `items: [{image, heading, body}]`，第一张主图。正文可省，默认 contain，有意裁边的照片才用 image_fit 为 cover。

**经典构图**

- `asymmetric_3_7`：左 30% 核心判断/大数字（支持底部 3D 主体） + 右 65% 编号论据；字段：`left_metric, left_heading, left_body, cutout, points: [{tag, heading, body}]`（上限 5 条，`tag` 建议 2~4 字符短编号如 `01`）
- `kpi_editorial_row` 支持 1–4 项 `metrics: [{value, label, delta, note, icon}]`，以及 `takeaway_label, takeaway`（或 `so_what`）和 `source`。同级读数横排，共用能放下最长项的字号。目标和差距写在各自 note，变化写 delta，可用 `pill_deltas`。增减本身不代表好坏。有一个明确结论时才加 `hero: {value, label, note}`，每条证据放回各自的 `metrics` 项，变化量用普通文字。主数字默认居左，可选 `variant: hero_right` 或 `hero_left`。没有 `hero` 时保留并列排版，不会自动提升第一项。

主数字须提供 `value` 和 `label`，`note` 可省略。将正负号、小数位和单位写入带引号的原值，区分百分比与百分点。核对分母、基期、统计口径和来源，程序不推算主数字。数字背景只用于需要强调的短数值。完整同材料对照见 `references/metric-evidence-example.yaml`。

```yaml
macro: kpi_editorial_row
title: 服务台平均首次响应时间缩短了 40%
hero: {value: "40%", label: 平均首次响应时间降幅, note: 第二轮与首轮相比}
metrics:
  - {value: "15 分钟", label: 首轮平均时长, note: "抽取首轮 1,000 张工单。"}
  - {value: "9 分钟", label: 第二轮平均时长, note: "同一服务台再抽取 1,000 张工单。"}
takeaway_label: 统计口径
takeaway: 从提交工单到首次人工回复，只计算工作时间，自动回复不计入。
source: 模拟数据
effects:
  - {type: number_backdrop, target: main_metric}
```
- `chart_left_insights`：左 58% 原生图表 + 右 38% 大数字锚点与洞察；字段：`chart: {data, series, title, legend, highlight_categories, target_line, growth_bridge}, callout_number, callout_label, insights: [str]`（上限 4 条）
- `two_col_compare`：顶粗线双栏对比（支持栏头矢量图标）；字段：`left: {title, icon, items: [{heading, body}]}, right: {title, icon, items: [{heading, body}]}`（每栏硬上限 5 条，建议 3~4 条最舒展）
- `before_after` 用共同零点和比例尺展示一项指标的前后变化。声明一个 `unit`，在 `items` 中给出 1–4 个可相加的组成部分，每项写 `label, before, after`。可用 `before_label, after_label` 自定义两行名称。仅接受非负数和同一计量单位。并行工序、不同量纲、不可相加的均值不要堆叠。零基数不算变化率，百分比只比一项并说明相差多少个百分点。原值有变时改蓝图并重新编译，让图形长度、总数和差值同步更新。
- `image_series` 将 2–4 组 `items` 按输入顺序与图注配对。每项给出 `image, heading`，可选 `tag, body, image_fit, image_position`。图与正文作为一组移动。默认 `contain` 保留完整图片。允许裁边的照片可用 `image_fit: cover`，局部特写可指定 `image_position`。图文过长时拆页。多张独立图按时间叙事用 `storyboard`，不要把一张全景图重复填入多个画幅。

| variant | 选择依据 |
| --- | --- |
| `alternating`（默认） | 同等重要的多组图文，按列交替上下位置 |
| `magazine` | 第一项是主图，其余补充细节。不要用图像大小推断业务权重 |
| `storyboard` | 多张图组成连续画幅，按输入次序从左到右。时间标签加引号，深色可选 `dark: true` |

```yaml
macro: before_after
title: 审批与归档合计减少 4.8 天
unit: 天
items:
  - {label: 审批, before: 5, after: 1}
  - {label: 归档, before: 1, after: 0.2}
```

```yaml
macro: image_series
variant: alternating
title: 装配前后分别需要核对什么
items:
  - {image: insets_4x3/ins_09.jpg, heading: 复测尺寸, body: 对照图纸记录偏差。}
  - {image: insets_4x3/ins_02.jpg, heading: 核对批次, body: 核对装配记录与成品编号。}
```
- `timeline_horizontal`：阶段时间轴，支持 `variant: horizontal（横向箭头轴）| vertical_steps（纵向阶梯编号流，适合详述）`；字段：`variant, stages: [{time, title, desc, highlight}]`（上限 5 阶段）
- `table_three_line`：极简三线表 + 底部建议条；字段：`headers: [str], rows: [[str]], columnWidths: [float](和为 1.0), note`
  - 表头用“状态”或“达成状态”等以“状态”结尾的名称。仅有一列状态时，常见明确结果会自动区分。达标用绿色，滞后突出对象名与状态底色，爬坡中用琥珀色。保留原词，未提供状态时不要猜测。
- `architecture_layers` 默认使用平面分层，可选 `variant: isometric`。字段为 `layers: [{name, highlight, modules: [str | {name, detail}]}]`。说明统一写 `detail`，只有显式指定变体时才兼容 `desc`（上限 4 层、每层上限 5 模块）
- `image_left_points` 按 `variant: image_left`（默认）或 `image_right` 选择主图位置，透明主体还可用 `contour`。用户提供的普通主图默认完整显示，图库照片保留原来构图。照片需要铺满时写 `image_fit: cover`，指定形状遮罩仍默认铺满。图片、窗口、图注和角标共同换位，保留图片方向。字段包括 `image, image_fit: cover|contain|fill, image_position: center|top|bottom|..., image_shape: arch|pill|roundRect|ellipse|cutout, image_frame: window, frame_title, image_caption, floating_badge: {value, label, color}, points: [{heading, body}]`（上限 5 条）。底板可选 `rectangle`（默认）、`circle` 或 `none`。前两者可配 `color`，省略时取主题主色。对照样例见 `references/product-showcase-example.yaml`。

```yaml
macro: image_left_points
variant: image_right
title: 一体化电驱总成
image: cutouts_png/cut_28_e_motor.png
image_shape: cutout
points:
  - {heading: 电机, body: 左侧剖面展示绕组与转轴的位置。}
  - {heading: 减速器, body: 右侧为减速器壳体。}
effects:
  - {type: breakout, target: main_image, backdrop: circle, color: "$accent"}
```
- `quote_manifesto`：高张力定调金句页（不消费 `section/kicker`）；字段：`quote, attribution, dark, font_size`
- `closing_loop`：收尾封底页（不消费 `section/kicker`），支持 3 种构图 `variant: action_list（深底行动清单，消费 next_steps≤3，不消费 image）| center_signoff（简洁居中致谢，可指定背景图，不消费 next_steps）| banner_echo（上 960×316 宽幅图，下面放原文，不消费 next_steps，缺省自动复用封面图及其 image_position）`；字段：`title, title_size, subtitle, next_steps: [str], image, image_position, variant, dark, org, contact, date`

### 6 套高阶视觉与原生矢量信息图宏（100% 原生可编辑）
- `bento_asymmetric`：无边框非对称 Bento 拼图（仅主从结构使用，支持 `so_what`）；字段：`hero`（左竖主块，支持 `cutout` 3D 悬浮主体）+ `top_right`（右上横块）+ `bottom_left / bottom_right`（右下两小块，也可用 4 项 `tiles` 列表替代），每块支持 `{tag, icon, value, delta, title, body, tone: primary|accent|surface|dark}`（`value` 自动拆分数字与单位字号）
- `flywheel_cycle`：环形飞轮 / 闭环生态图（不支持 `so_what`）；字段：`center_title, center_sub, stages: [{title, desc}]`（3~5 段，上限 5）
- `funnel_pyramid`：漏斗转化 / 金字塔分层图（不支持 `so_what`）；字段：`variant: funnel|pyramid, layers: [{label, value, desc}]`（3~5 层，上限 5）
- `progress_bars_board`：细胶囊进度条 / 哑铃对比看板（不支持 `so_what`）；字段：`items: [{label, note, percent, value, status, highlight}]` 或 `{label, note, before, after, value, status}` 哑铃模式（上限 6 项）
- `pictogram_stats`：象形图标阵 / Waffle 图（不支持 `so_what`）；字段：`tag, icon(fas:*), total(5~25), active, value, headline, body, active_label, inactive_label, active_color, inactive_color`
- `matrix_2x2`：四象限气泡决策矩阵（不支持 `so_what`）；字段：`quadrants: [tl, tr, bl, br], x_label, y_label, items: [{name, x, y, size, color}]`（`x, y` 范围 `0~100`，`size` 范围 `1~5`，上限 10 个气泡）

### 主视觉与局部讲解

六页可编译示例见 `references/visual-features.yaml`。两种入口都需要 `image` 与 `title`，可选 `kicker, subtitle, source, dark`。

- `feature_image` 默认 `split`，适合章节、产品引入和一张大图配短标题。可加短编号 `display`。照片可用 `image_position` 指定重点位置。用 `variant: panorama` 将一张照片按同一比例分成三个连续窗口，避免将人脸、文字放在缝隙上。三张不同照片改用 `image_series`。
- `variant: type_overlay` 需要装饰短词 `display` 和透明主体图。正式标题单独排在下方，装饰字可部分遮挡。普通实底照片改为字图上下排列，编译时提示。不要在装饰字中放唯一的事实或数字。
- `effects` 可写 `[{type: image_fade, target: main_image}]` 或 `[{type: diagonal, target: main_image, color: "$accent"}]`。两者面向纯色背景上的矩形主图，支持 `feature_image` 的 `split` 和 `image_left_points` 的左右两种 `cover` 布局。渐隐自动匹配底色，斜切可选强调色。与 `image_mask` 冲突时仅保留第一个可执行的效果。截图窗框、透明抠图、分窗、标注和放大图不应用这两种效果。
- `image_detail` 保留整张原图。先看原图，按左上角为原点、向右下递增的 0–1 比例给出目标。坐标包含透明边距。多点说明用 1–6 个 `callouts`，按横坐标分侧、纵坐标排序，可用 `side: left` 或 `right` 调整。需要局部证据时改用一个 `detail`，区域为 `[左, 上, 宽, 高]`。宽高均须大于原图的 2%，选区应小到能实际放大。两种写法互斥。每项需要短标题 `heading`，说明 `body` 可省。
- 位置无法确认时用整图配文字。换素材后重新看图、选点并编译，复核指向、交叉、缝隙和小图清晰度。PPTX 的图、线、文字可分别编辑，手动换图不会自动重新定位。

```yaml
macro: image_detail
title: 前灯外侧的转角
image: insets_4x3/ins_15.jpg
detail: {region: [0.55, 0.263, 0.195, 0.198], heading: 灯带转角}
# 如需多点说明，去掉 detail，换成下面的写法
# callouts:
#   - {at: [0.68, 0.39], heading: 灯带上扬}
```

### 业务关系与流程

五种关系图共用标题、出处、主题和可编辑图形。完整示例见 `references/business-relations.yaml`。先判断原材料实际支持的关系，再选图形。字段容纳不下时按回执拆页，保留事实。

| 入口 | 适用场景与最少字段 |
| --- | --- |
| `improvement_chain` | 已确认因果与结果的复盘。分别给出 `problem, cause, action, result`，各含 `heading` 和可选 `body`。有证据时可加 `outcome: {value, heading, body}`，说明可省。数值及口径由材料提供 |
| `rank_change` | 两期同名单，给出 `focus` 项目名、2–8 个 `items: [{label, before, after}]`，可选 `before_label, after_label`。名次为正整数，可并列，直接写原始名次。连线与升降幅度自动计算。不同名单、排名太密或需要展示原始分值时可用表格 |
| `hub_spoke` | 3–8 项共享一个中心，给出 `center_title`、可选 `center_sub` 和 `items: [{heading, body}]`，说明可省。按左右两侧分别从上到下排列。线条表示关联，无先后或循环含义 |
| `swimlane` | 2–5 个责任方 `lanes`，按时间给出 2–7 个 `stages: [{label, lane, task}]`。每阶段一个任务，`lane` 需与责任方同名。允许同一方连续处理或稍后接回。分支、并行与回路用自由画布和语义连线 |
| `nested_architecture` | 用 `platform` 命名平台，`channels` 列 1–5 个入口，`groups` 为 1–3 个服务组，每组 1–4 个子模块。公共底座 `foundation` 和可选的跨层能力 `governance` 各 1–6 项。组、底座、跨层能力都写 `{heading, items: [名称, ...]}`。嵌套表示归属，明确调用方向时另用连接线 |

```yaml
macro: swimlane
title: 采购部门比选后，由需求部门确认规格
lanes: [需求部门, 采购部门]
stages:
  - {label: 申请, lane: 需求部门, task: 提交需求}
  - {label: 比选, lane: 采购部门, task: 核对报价}
  - {label: 确认, lane: 需求部门, task: 确认规格}
```

改名次、交接关系或模块归属时修改蓝图并重新编译。导出后的文字、图形和线条可逐个编辑，手改文本不会重算关系。

### 轮廓环绕与等距分层

同材料的普通版和变体见 `references/spatial-variants.yaml`。仅按需填写 `variant`，原有内容字段和次序不变，删除该字段即可恢复常规布局。

- `image_left_points` 可选 `variant: contour`。适合一张透明背景的产品图配短标题和 2–5 条说明。给出 `image` 与 `points: [{heading, body}]`，可加短图注。引擎沿可见像素的外缘排列整块文字，保留编号。需要精确指出零件位置时用 `image_detail`。照片、带透明边的实底图、截图框、角标、指定裁切、长文案及底部结论条更适合普通图文。
- `architecture_layers` 可选 `variant: isometric`。适合解释 2–4 个上下层级。按从上到下的顺序给出各层 `name` 和 1–5 个 `modules`，可用 `highlight: true` 指定重点层。右侧水平标注层名、模块与短说明，层板纹理不表示数量。密集模块对照用 `flat`，含子模块归属和跨层治理用 `nested_architecture`，调用顺序与依赖方向另画连线。
- 对照编译回执中的 `resolved_variants` 和 `style_warnings`。轮廓不可靠、空间不足时分别回到 `image_left` 或 `flat`。缺失文件、空白素材和超出整页容量的问题仍需修正。换图或增减层级后重新编译，检查轮廓边缘、文字间距、层级顺序和实际导出图。图片与文本、层板与标注均可单独编辑，直接在 PPTX 换图不会重新排版。

## 四、 按表达需要选择三轨工具：快捷宏 / 弹性布局 / 自由画布

| 表达方式 | 写法入口 | 适合场景 | 优点与边界 |
| :--- | :--- | :--- | :--- |
| **快捷宏** | `macro: ...` | 常规封面、目录、KPI、对比、时间轴、三线表 | 写法最短、零坐标计算；构图相对固定 |
| **弹性布局 + 连线** | `chrome + layout + connectors` | 复合结构（如左流程图+右结论侧栏）、多泳道、非等宽分区 | 无需手算像素，支持磁吸正交箭头与原生图表/表格混排 |
| **自由画布** | `chrome + elements[]` | 需按真实数值比例构图、定制视觉锚点或打破常规分栏的核心页 | 自由度最高；需注意元素间距与可读字号，配合 `check` 校准 |

> 同一份虚构材料（合同审批提速）分别用**快捷宏 / 弹性布局 / 自由画布**写出的完整可编译三轨对照，见 `references/blueprint-examples.yaml` 末尾（第 22~24 页）。

### 弹性布局与语义连线速查
当已有宏无法精准表达复杂拓扑（如「左三层架构 + 右侧实时监控竖栏 + 跨层反馈闭环」或「左图表 + 右KPI/三线表复合看板」）时，**无需手算几十个像素坐标**，可在 `slides[]` 中直接组合 `chrome + layout + connectors`（编译期 100% 展开为标准 `.page` 原子元素，并可与原始 `elements[]` 自由混用）：
- **`chrome: true`**：自动继承全套统一的页眉（`section / title / subtitle / tags`）、页脚页码及可选 `so_what` 底部结论条，并自动把正文安全区 `[48, top_y, 864, body_h]` 交给 `layout`（带 `title/section` 的布局页默认开启。仅写 `elements` 的普通内容页在上下留空、未自绘标题时也会继承。绝对坐标不会自动平移。特殊构图可设 `chrome: false` 关闭并跳过标题位置提醒）。
- 省略根 `bounds` 时，标题折行会自动下推正文。有单行副标题时正文通常从 128 pt 开始。显式坐标须避开实际页眉线、结论和页脚。编译后的 `bodyBounds` 是正文可用区，`layoutBounds` 是分配给子项的空间。局改超出槽位请调整布局后重编。
- 普通文字块默认透明。短句（1–2 句）的 2×2、3 列或 4 列并列优先保持透明无框，避免给短句套 `surface: card` 造成大白框空洞；对无连线的纯文字带框卡片行或网格，布局引擎会自动提升可读字号并按全组最高内容收紧卡片高度，不再机械拉满整页高度。已有 `.page` 与带 `metric` / `connectors` 的节点保持原样。同组文字按可用空间统一字号，指定字号、权重及高度优先。七项目录和五层说明见 `flexible-layouts.yaml`。
- **`layout` 容器原语**（仅 3 种容器 + 1 种内容块，支持任意嵌套）：
  - `type: row | col | grid`：支持 `gap`、`padding`、`cols`（grid 专用）、子项权重 `flex` 或固定尺寸 `width` / `height`（pt）；容器也可带 `id / title / surface: card|surface|dark / accent_bar: top|left` 直接充当泳道或分层域；
  - `type: box`（缺省默认）：带 `id / shapeName / surface (card|surface|primary|accent|dark|none|transparent) / accent_bar / icon / badge / metric / title / body / items / align / valign (top|middle|bottom)` 的原生可编辑色块节点（窄列标题高度自适应折行，深色父容器下透明子块自动继承深色文字极性）；
  - **任意原子元素直通**：在 `children[]` 中直接写 `elementType: chart | table | image | shape | text`，自动接管求解后的 `[x, y, w, h]` 坐标并注册 `elementId` 供连线引用。
- **`connectors[]` 语义磁吸连线**：
  - 相邻弹性行列会为带文字的对向连线预留间距。固定尺寸、网格和绕行请自行留足标注位置。文字块的 `valign` 作用于标题和正文组成的整体。
  - `from: "nodeA.right"`、`to: "nodeB.left"`（省略 `.方位` 时自动选最近边；支持 `top / bottom / left / right`）；
  - `route: orthogonal`（默认自动避让 Z/L 折线）`| straight | smooth | loop_bottom | loop_top | loop_right | loop_left`；
  - 可选 `color / style: solid|dash|dot / width / arrow: [null, stealth] / label: "流转说明"`（自动在线段中点生成白底胶囊标注，导出为 100% 原生 OOXML `<a:custGeom>` 矢量折线）。

**最小可照抄范例（嵌套 ≤ 2 层，直接贴进 `slides[]`）：**
```yaml
- slug: custom_arch
  chrome: true
  section: "01 · 系统架构"
  title: "端云协同闭环架构与实时风控侧栏"
  so_what: "左侧分层计算与右侧实时监控通过正交箭头闭环联动。"
  notes: |
    接下来我们看这套方案的核心架构。画面左侧把计算分成上下两层，底座是实时时序湖仓，往上给应用编排层持续供给特征，这样排产调度和异常处理可以解耦迭代。
    右侧独立放了全链路监控中心，承接编排层的实时遥测数据，把分钟级告警定位和 99.98% 的可用性稳住。下面我们结合具体指标看落地收益。
  layout:
    type: row
    gap: 20
    children:
      - type: col
        flex: 3
        gap: 12
        children:
          - {id: app, surface: card, accent_bar: top, icon: "fas:microchip", title: "应用编排层", body: "实时排产与异常响应"}
          - {id: data, surface: card, shapeName: can, title: "实时时序湖仓", align: center}
      - {id: monitor, width: 220, surface: surface, accent_bar: left, metric: "99.98%", title: "全链路监控中心", body: "分钟级告警定位"}
  connectors:
    - {from: "data.top", to: "app.bottom", route: orthogonal, label: "特征供给"}
    - {from: "app.right", to: "monitor.left", route: orthogonal, style: dash, label: "实时遥测"}
```

## 转换、核验与增量预览

- `compile --source` 对 MD、TXT、CSV 原文可返回 source_excerpts.not_in_draft，按行列出最多八个未在图纸文字、表格单元格或图表原值中找到的数字。先核对必须保留的内容。图内文字、单位转换、不同写法需要人工判断。超过回读范围的长稿省略此提示。review.fix_before_export 给出越出表格网格的行列。最终导出仍独立检查成品。

- 借风格用 `audit 参考稿.pptx --outline`。design.title_per_mille 为标题框相对画布的千分比，title_pt_960 为标准宽度下的字号。可用时 design.blueprint 提供 theme_id 和 theme_override。textStyles 按样式内的字段覆盖，只改字号会保留字族、行高和字重。
- 弹性页单图可用 `layout: {elementType: image, src: 图.png, caption: 说明}`。默认 contain，图注是原生可编辑文字。单图页标题较短且没有手动定位时可并排显示栏目与标题。高度受限时短图注可占用空闲的 footer_left。已有页脚、长图注或宽幅图保持随图排版。并排无框文字列在各项均放得下时共用行距，自定高度和权重优先。
- layout_status 的 ready 表示机器版面核验完成。review 时看 review_pages，partial 与 unchecked 分别表示核验不完整与未核验，blocked 表示导出失败。事实比对看独立的 source_review。mixed_space 指图文正文区某一侧较大的空白带，empty_pct 按该方向尺寸计算；hollow_cards 指带框卡片内文字占比偏低、下方空白过大（短要点建议去掉 `surface: card` 改无框行列或调整构图）。与 text_space、image_scale 一样，仅供观察。

- 图纸中的 `macro` 与 `layout / elements / connectors` 不混用。行内 `{...}` YAML 中含英文逗号（如 `1,248`）的文本必须加引号或改用块级写法，`compile` 会拦截空值异常键，并在 `style_warnings` 中提示宏或变体未消费的字段。布局容器用 `type: row | col | grid`，图片子项写 `{elementType: image, src: "原图.png", fit: {mode: contain}}`。误写成 `type: image` 会返回页码和从 0 开始的节点路径。常规路径相对蓝图解析，`media/` 指向目标文稿媒体目录。
- `convert` 默认保留可见普通母版及版式图形和常规嵌入背景图（加 `--content-only` 仅抽取 slide 正文/图/表并剥离母版装饰），自动丢弃完全在画布外的幽灵元素，跳过隐藏对象和上层样例占位符。零面积图片单独计数，提取多图时输出 `summary.media_index` 与带页码/文件名标签的 `media_contact_sheet.png`。无法读取的可见图片列入 `summary.image_issues`（前 20 条）及 `unresolved_pages`，不联网补图。转换成功只说明图纸生成，仍应回看缺项。不要直接覆盖原稿。
- 已有图纸的目录会拒绝重复 `convert`，返回 `PatchedDeckConflict`。优先复用原图纸或换目录。确认替换时可用 `convert 原稿.pptx -o source --force`，回执 `summary.overwrite_backup_rev` 给出备份号。外部文件中的平铺或额外裁切会在转换损失中注明。
- `patch rollback source --rev 2` 恢复该版本的入口、页面、图片及蓝图来源，保留递增的图纸版本号。旧快照缺少来源时按 untracked 处理。回滚不改写蓝图文件，若它已变化，导出会提示 StaleBlueprint。
- `compile` 的 `page_layouts` 按页列出宏或布局路径。核验导出遇到宏截断会停止，按 `truncated_details` 拆页或用布局完整保留后再编译。
- 交付用 `export deck -o 成品.pptx --verify shots`。仅普通导出为 unchecked。回执含 pptx_sha256，`audit 成品.pptx --deck deck` 用最近回执核对图纸和成品，查看 delivery.layout_verified。该值只覆盖版面核验。图片缩小提示 image_scale 给出 contain 图片实际显示宽高（pt）及相对原图的缩放百分数，结合图内文字按需放大。
- `audit` 的 regions_per_mille 给出上部宽文本和主要非整页图片的候选位置，顺序为左、上、宽、高，各占画布对应维度的千分比。按代表页判断是否合用。
- 普通 `export` 和 `export --verify` 都检查页面完整性、引用图片和保存后的实际页数。缺页、零页、图片引用失效时保留既有成品。不能用 `patch delete` 删除最后一页。
- `check --json` 保留静态错误。浏览器检查状态为 `complete / partial / unavailable / disabled`，`dom.checked / skipped / contrast_unknown` 均为页码。单页浏览器异常不阻断后续页面，未检查部分不视作通过。CLI 的 `elapsed_ms` 记录命令执行时间，不含 Python 启动、模型、排队或上传。
- `patch list deck -p 1,3,5` 只读查询最多四页，按传入顺序去重，结果在 pages。可加 --id 只取相同对象。写入操作仍只接受单页。整套重编优先换目录，确认覆盖才用 compile --force 备份后重编。
- 编译与导出回执中的 deck_fingerprint 来自图纸、页文件及引用的本地媒体。相同指纹便于判断是否重复制作，不能证明旧文件仍在、导出选项相同或视觉核验通过。没有状态文件的图纸可能无指纹。
- `compile` 的 `review.pages` 抽取前 24 页中可识别的标题、副标题、封面状态、署名或页脚、图表解读（最多 4 条）、结论和图片，省略无匹配对象的页。标题和结论为 [元素 ID, 原文片段]，保留实际换行，最多 96 字。图片为 [元素 ID, fit 模式, 是否有 crop 配置]，每页最多 4 个。剩余页数和图片数见 remaining 和 more_images。要查具体对象时再用 patch list。
- `compile blueprint.yaml -o deck --source 原文.md` 额外返回 source_excerpts，支持 UTF-8 MD、TXT、CSV 和 PPTX。by_page 按输出页引用 quotes 中的片段编号。R 表示原文行或 CSV 记录，P 表示原稿页。按本页文本数字和词片段重合检索，每页最多 4 处，全稿最多 24 处，每处最多 120 字。符号、单位、列头、上下文、图表或图片中的信息需回看原件。无命中不说明原文不存在，命中也不证明结论。unavailable 表示未能检索，不阻断编译。原件放在输出目录外。
- `export deck -o 成品.pptx --verify shots --source 原稿.pptx` 在成功导出后可选核数，也接受 UTF-8 MD、TXT、CSV。source_review 的 compared 仅表示完成比对。number_coverage 提供至多 8 项缺失线索，原稿为 PPTX 时另有归属疑点计数与不可读取对象数。unavailable 表示未能核对，已生成的文件保留。需要明细可对该文件直接 audit，无需为核数重新导出。提炼摘要时按任务判断应保留的范围，不为追求覆盖率添加无关数字。
- `audit 成品.pptx --source 原文.md` 也接受 UTF-8 TXT、CSV。`content.number_coverage.missing_rows` 为从 1 开始的行号（CSV 为记录序号，含表头），对应未逐字匹配的关键数值。chart_candidates 给出图表缓存值与系列单位线索，须核对页码、系列、类别及比例尺，仍保留未匹配记录。different_sign_candidates 提示符号不同的同量值及所在成品页，保留未匹配状态。正号和尾零按等值处理，图表单位、量纲、负号、日期及指标归属另核。PPTX 原稿中同值的文字标签改写或拆分会标为 `label_unverified`，仍需核对上下文。以上均只提供线索。
- `ImageOcclusion` 提示后绘制的不透明色块与 contain 图像的实际显示矩形相交，已扣除等比留白。按元素 ID 查看预览，确认遮挡意图。透明像素、蒙版、旋转、文字和复杂路径未做逐像素核验。
- `audit 成品.pptx --source 原稿.pptx` 对照原生文本段落、表格单元格、图表缓存、嵌入图片的出现次数以及关键数字覆盖率（`number_coverage`）。先同页再跨页核对。查看 `unmatched`、`moved`、`similar_images`、`number_coverage` 和 `unreadable_source/output`。图片重编码后优先同页匹配并标明 `same_page`。改写、拆段、裁切和授权删减需按用户要求核实。加 `--outline` 或单文件 `audit 成品.pptx` 可直接输出每页文本大纲与关键数字。明细各前 20 条，不把媒体目录文件数当作完整性标准。
- `audit 参考.pptx` 查看对象分布和锚点。`audit 成品.pptx --reference 参考.pptx --pairs 1:1,3:5` 的页码为成品:模板，从 1 开始。未传 pairs 默认按相同页码比较共同部分，默认展示前 10 对并在 `pairs_truncated / omitted_pairs` 标明省略页；显式传入 `--pairs` 或加 `--full`（或 `--limit 0`）时返回全部明细（含 `unmatched / missing / anchors` 全量）。`reference.template_residue` 自动检测成品中残留的模板样例文字、备注与 `slide` 层旧图（自动排除 `--source` 原稿已有内容）。坐标按画布千分比给出，字号仅统计显式设置值。几何相同不代表视觉一致，差异也不自动构成错误。可同时指定内容源与参考模板，`ok` 只表示命令执行成功。
- `screenshot` 在同一会话的输出目录复用未变页面。图片、主题、缩放、页面内容或预览文件变化时重新生成，系统字体或环境更新后用 `--refresh`。传 `-p 2,4-5` 查看局部页时默认不覆盖全套 `contact_sheet.png`。核对最终 PPTX 仍应以实际办公软件呈现为准。

### 复杂任务轻量需求记录（`brief.md`，按需）

仅在**多份材料承担不同角色、双模板/多版本同时交付、严格保留原文加多项禁止项，或可能跨轮接力修改**时，在 `workspace/<session_id>/brief.md` 写一份 10~15 行任务备忘（**一句话新建或单点改字不写**；只记用户明确提出的约束，不重复誊写原文，也不替自己规定每页宏或构图）：

```markdown
# 任务边界（仅过程核对，不进入成品）
- 内容来源：source_deck.pptx（保留全部业务事实、原始数据与核心截图，允许整理层级不改数字）
- 设计来源：A 版参照 template_a.pptx（独立目录 deck_a/）；B 版参照 template_b.pptx（独立目录 deck_b/）
- 交付约定：分别输出 output/方案A.pptx 与 output/方案B.pptx（100% 原生可编辑）
- 禁止事项：不混入模板示例数据/旧图/旧署名，不新增未指定的品牌 Logo
- 后续变更：（如用户中途仅改 B 版，在此补记 1 行作用范围）
```

**三个轻量核对点**：① **开工时**分清内容源/设计源落盘（有歧义一次确认）；② **切换版本时**回看目录与隔离边界，避免 A 版增补串入 B 版；③ **交付前**配合 `audit` 逐项核对份数、内容保真与禁止项，未核实处如实说明。

### 截图清晰度

普通 RGB 或 RGBA PNG 用 `fit: {mode: contain}` 时，导出器按实际显示区域放置原图，保留源像素。带边框、旋转、蒙版、裁剪、动画或特殊元数据的图片仍走原渲染路径。原分辨率便于放大查看，放映时仍需保证图上文字足够大。
