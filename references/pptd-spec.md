# PPTD v2 图纸语法与 20 套编辑级骨架/矢量信息图宏速查

> 覆盖全部 20 套宏 + 自由画布且可直接 `compile + check`（0 Error / 0 Warning）的完整范例集见 `references/blueprint-examples.yaml`，写蓝图前直接查阅即可，无需翻脚本源码。

## 一、 坐标系与目录约定
- **画布尺寸**：`16:9` 固定 `[960, 540]`（`72 PPI` 下 `1px = 1pt = 12700 EMU`，与 PowerPoint 宽屏零误差对齐）。
- **目录自包含与路径解析基准**：`deck.pptd` + `pages/01_cover.page ...` + `media/`，严禁外网 HTTP URL。
  - 在 `blueprint.yaml` 中填写图片路径按以下顺序解析：① **本地绝对路径**；② **相对于 `blueprint.yaml` 所在目录的相对路径**（如蓝图在 `workspace/s1/blueprint.yaml`，图在 `workspace/s1/images/a.png`，则写 `images/a.png`）；③ **`assets/curated_media/` 短路径**（如 `covers_16x9/cov_01_mgmt_01.jpg`、`cutouts_png/cut_02_battery.png`）。`compile` 自动拷贝至 `deck/media/`；**若存在缺失图片，`compile` 会直接返回 `ok: false`（退出码 `1`）并在 `missing_media_details` 列出实际检索过的路径**。
  - 在 `.page` 文件中，图片路径写 `media/xxx.jpg` 或 `media` CLI 返回的内置短路径（`check / screenshot / export` 自动回退解析内置图库）。
- **主题引用**：`theme_id` 支持主题名或速览墙编号 `1~16`（如 `"13"` 或 `vibrant_cobalt_coral`）；颜色支持 `#RRGGBB`、`#RRGGBBAA` 或 `$primary / $accent / $bg / $surface / $text / $muted / $line / $darkBg / $darkText / $darkMuted / $darkAccent / $success / $danger`；`fill` 支持 `alpha: 0.0~1.0`。

## 二、 7 大原子元素（`.page` 中 `elements[]`）
每个元素必填 `elementId`（页内唯一）、`elementType`、`bounds: [x, y, w, h]`，可选 `opacity`、`rotation`、`morphId`（导出为 PowerPoint `!!<morphId>` 平滑切换锚点）：
1. `text`：`content: {text, style: "$body", fontSize, color, bold, lineHeight, align: [left|center|right, top|middle|bottom], wrap}`；`text` 支持 `<p> / <br/> / <span> / <strong> / <em> / <u> / <ul> / <ol> / <li> / <a>` 富文本子集。
2. `shape`：`shapeName`（支持 177 种 OOXML 形状如 `rect / roundRect / ellipse / triangle / diamond / chevron / homePlate / rightArrow` 及 `custom` + `viewBox` + SVG `path`）、`adjustments`、`fill`（`solid` 含可选 `alpha` / `gradient` / `image`）、`border`、`shadow`。**注意：shape 不内嵌文字，文字用独立 `text` 元素叠加。**
3. `line`：`viewBox: [w, h]`、`points: "x1,y1 x2,y2"`、`curve: sharp|round|smooth`、`arrow: [null, stealth|arrow|diamond|oval]`、`border`。
4. `image`：`src: "media/xxx.jpg"`、`fit: {mode: cover|contain|fill, position: center|top|bottom|left|right|"50% 80%"}`（`position` 同时控制浏览器 `object-position` 与 PPTX 导出 Pillow 裁切锚点，兼容 `anchor` / `focalPoint` 别名）、`crop`、`cropShape: {shapeName: roundRect|ellipse|arch|pill}`。
5. `icon`：`iconName: "fas:microchip"`（内置 66 款离线矢量办公图标，支持 `chart-line / target / microchip / server / database / layer-group / car / battery-full / industry / shield-halved / circle-check / triangle-exclamation / users / lightbulb / rocket / clock / bolt / globe` 等）、`fill: {type: solid, color: "$primary"}`。
6. `table`：`columnWidths`（比例和为 1）、`rowHeights`（比例和为 1）、`style: "$threeLine"`、`rows: [[{text, rowSpan, colSpan, fill, border}]]`。
7. `chart`：`data: {cols: [...], rows: [[...]]}`、`series: [{type: bar|line|area|pie|radar|scatter|bubble|waterfall, name, encode: {x, y}, yAxisIndex: 0|1, fill, stack}]`、`title`、`legend`；
   - **聚焦高亮退灰**：`highlight_categories: ["Q4"]`、`highlight_color: "$accent"`、`dim_color: "#CBD5E1"`；
   - **复合双轴组合图（柱+线）**：同一图表混合 `bar`（主轴）与 `line`（`yAxisIndex: 1` 次轴），导出为原生 Excel 双轴图表；
   - **达标阈值线与顶部增长桥**：`target_line: {value: 98, label: "目标线 98%", color: "$danger"}`、`growth_bridge: {from: "Q1", to: "Q4", label: "+75% (1.75×)", color: "$accent"}`（自动预留顶部安全走廊防撞字）。

## 三、 20 套去卡片化编辑级骨架与原生矢量信息图宏（`blueprint.yaml`）
### 顶层全局开关（`blueprint.yaml`）
- `theme_id`：主题 ID 或 `1~16` 编号；
- `layout_profile`（可选）：整套门面版式气质（`classic | editorial | poster | split | showcase`，缺省自动沿用所选主题的默认气质，显式传单页 `variant` 优先，`compile` 回执透明返回 `resolved_variants`）；
- `auto_palette_from_cover: true`：自动从封面图提取 WCAG-AA 主色并派生整套色板；
- `style_reference: "<本地参考图路径>"`：仅从图片推导配色。参考 PPTX 用 `convert`，从回执查看实际颜色、图表与解析局限，按需查看相关页。`summary` 只列常用颜色与已识别的损失，`loss_count: 0` 不代表无损。转换预览可能与原稿有差异。
- 往新目录复制所选 `.page` 时，独立命名并更新 `.pptd` 的页面引用和所需媒体。仅带入本次需要的对象，核对图表数据、表格和备注；删除旧配图后，可直接在 `.page` 的 `image.src` / `background.src` 中填写 `media` CLI 返回的内置短路径（如 `cutouts_png/...`、`insets_4x3/...`、`covers_16x9/...`、`chapters_16x9/...`，`check / screenshot / export` 自动回退解析内置图库无需手拷），或添加 `icon` 元素（`iconName: "fas:*"`）。原页自带标题区时，自由页编译可设 `chrome: false`。
- `theme_override.colors` 按键覆盖，`theme_override.chartPalette` 用非空色值列表整体覆盖。显式覆盖优先于图片推色，已指定的对象颜色优先于主题。图表 `type: pie` 默认实心，环形图用 `innerRadius` 比例（如 0.55）。
- `morph: true`：整套开启 OOXML 原生平滑切换（也可单页写 `transition: morph`）；
- `brand_id` + `use_brand_logo: true`：Opt-In 启用 7 大品牌官方矢量 Logo。

### 单页通用增强字段（适用于大多数内容页宏）
- `tags: ["关键词1", "关键词2"]` 或 `badge: "已闭环"`：右上角无边框柔彩胶囊标签；
- `so_what: "一句话管理结论"`（可选 `so_what_label: "核心结论"`）：底部无边框微色差结论兜底条（适用于 `asymmetric_3_7 / two_col_compare / chart_left_insights / timeline_horizontal / table_three_line / architecture_layers / image_left_points / bento_asymmetric / kpi_editorial_row`，多行时向上扩展，正文空间不足时根据 `check` 结果调整版式或分页）。

### 14 套基础编辑级骨架宏（精确字段、容量上限与变体边界速查）
> 通用内容页均支持 `section / kicker / title / subtitle / source / notes / tags / badge`（**注**：封面、`chapter_divider`、`quote_manifesto`、`closing_loop` 不使用通用内容页眉，不消费 `section`）；以下列出各宏专属字段与硬上限（完整嵌套结构直接看 `references/blueprint-examples.yaml`）：
- `cover_split_image`：**战略汇报/方案评审/大赛策划/年度总结首选**；支持 3 种构图 `variant: split_overlay（默认蒙版）| top_bottom_editorial（上留白大字+下 864×274 宽横幅图）| center_poster（居中双框海报）`；字段：`title, subtitle, kicker, status_line(仅 split_overlay), image, image_position(top|center|bottom|"50% 80%"), variant, dark, title_size, org, author, date`（横幅构图如主体靠底/靠顶，传 `image_position: bottom / top` 保主体）
- `cover_editorial`：技术架构/硬件产品/数据看板可选；左 62% 巨型标题+状态条 + 右 38% 色块或 3D 透明主体展台（若传 `image` 自动转全幅封面）；字段：`title, subtitle, kicker, tag, status_line, image, image_position, cutout, dark, title_size, org, author, date`
- `toc_editorial`：目录页，支持 4 种构图 `variant: split_list（左锚点右列表）| grid_cards（2×2/2×3 顶线块阵）| columns（横向 3~5 栏，>5 项自动降级 grid_cards）| dark_split（左深实色+右章目，不消费 subtitle/tags/badge/source）`；字段：`toc_heading, toc_desc（grid_cards/columns 若已传 title/subtitle 则以 title/subtitle 为准）, variant, items: [{title, desc}]`（上限 6 项）
- `chapter_divider`：章节转折页，支持 4 种构图 `variant: classic_line（全幅暗罩大字，不消费 items）| split_panel（左深大数字+右白底标题及可选 items≤4，不消费 image）| center_minimal（居中双线大号，不消费 image/cutout/items）| bottom_band（上 960×344 纯净画幅+下深色通栏带，不消费 cutout/items）`；字段：`number, title, subtitle, image, image_position, cutout, items, variant`
- `asymmetric_3_7`：左 30% 核心判断/大数字（支持底部 3D 主体） + 右 65% 编号论据；字段：`left_metric, left_heading, left_body, cutout, points: [{tag, heading, body}]`（上限 5 条，`tag` 建议 2~4 字符短编号如 `01`）
- `kpi_editorial_row`：3~4 列大数字 KPI 看板（支持右上矢量图标） + 底部结论条；字段：`metrics: [{value, label, delta(可选), note, icon}]`（上限 4 项，`value` 自动分离数字与单位字号）、`pill_deltas, takeaway_label, takeaway`（或 `so_what`）
- `chart_left_insights`：左 58% 原生图表 + 右 38% 大数字锚点与洞察；字段：`chart: {data, series, title, legend, highlight_categories, target_line, growth_bridge}, callout_number, callout_label, insights: [str]`（上限 4 条）
- `two_col_compare`：顶粗线双栏对比（支持栏头矢量图标）；字段：`left: {title, icon, items: [{heading, body}]}, right: {title, icon, items: [{heading, body}]}`（每栏硬上限 5 条，建议 3~4 条最舒展）
- `timeline_horizontal`：阶段时间轴，支持 `variant: horizontal（横向箭头轴）| vertical_steps（纵向阶梯编号流，适合详述）`；字段：`variant, stages: [{time, title, desc, highlight}]`（上限 5 阶段）
- `table_three_line`：极简三线表 + 底部建议条；字段：`headers: [str], rows: [[str]], columnWidths: [float](和为 1.0), note`
- `architecture_layers`：3~4 层直角系统架构框图；字段：`layers: [{name, highlight, modules: [str | {name, desc}]}]`（上限 4 层、每层上限 5 模块）
- `image_left_points`：左图右细线编号要点；字段：`image, image_fit: cover|contain|fill, image_position: center|top|bottom|..., image_shape: arch|pill|roundRect|ellipse|cutout, image_frame: window, frame_title, image_caption, floating_badge: {value, label, color}, points: [{heading, body}]`（上限 5 条）
- `quote_manifesto`：高张力定调金句页（不消费 `section/kicker`）；字段：`quote, attribution, dark, font_size`
- `closing_loop`：收尾封底页（不消费 `section/kicker`），支持 3 种构图 `variant: action_list（深底行动清单，消费 next_steps≤3，不消费 image）| center_signoff（居中双框金句，不消费 next_steps）| banner_echo（上 960×316 宽幅图+下通栏 Q&A，不消费 next_steps，缺省自动复用封面图及其 image_position）`；字段：`title, title_size, subtitle, next_steps: [str], image, image_position, variant, dark, org, contact, date`

### 6 套高阶视觉与原生矢量信息图宏（100% 原生可编辑）
- `bento_asymmetric`：无边框非对称 Bento 拼图（仅主从结构使用，支持 `so_what`）；字段：`hero`（左竖主块，支持 `cutout` 3D 悬浮主体）+ `top_right`（右上横块）+ `bottom_left / bottom_right`（右下两小块，也可用 4 项 `tiles` 列表替代），每块支持 `{tag, icon, value, delta, title, body, tone: primary|accent|surface|dark}`（`value` 自动拆分数字与单位字号）
- `flywheel_cycle`：环形飞轮 / 闭环生态图（不支持 `so_what`）；字段：`center_title, center_sub, stages: [{title, desc}]`（3~5 段，上限 5）
- `funnel_pyramid`：漏斗转化 / 金字塔分层图（不支持 `so_what`）；字段：`variant: funnel|pyramid, layers: [{label, value, desc}]`（3~5 层，上限 5）
- `progress_bars_board`：细胶囊进度条 / 哑铃对比看板（不支持 `so_what`）；字段：`items: [{label, note, percent, value, status, highlight}]` 或 `{label, note, before, after, value, status}` 哑铃模式（上限 6 项）
- `pictogram_stats`：象形图标阵 / Waffle 图（不支持 `so_what`）；字段：`tag, icon(fas:*), total(5~25), active, value, headline, body, active_label, inactive_label, active_color, inactive_color`
- `matrix_2x2`：四象限气泡决策矩阵（不支持 `so_what`）；字段：`quadrants: [tl, tr, bl, br], x_label, y_label, items: [{name, x, y, size, color}]`（`x, y` 范围 `0~100`，`size` 范围 `1~5`，上限 10 个气泡）

## 四、 按表达需要选择三轨工具：快捷宏 / 弹性布局 / 自由画布

| 表达方式 | 写法入口 | 适合场景 | 优点与边界 |
| :--- | :--- | :--- | :--- |
| **快捷宏** | `macro: ...` | 常规封面、目录、KPI、对比、时间轴、三线表 | 写法最短、零坐标计算；构图相对固定 |
| **弹性布局 + 连线** | `chrome + layout + connectors` | 复合结构（如左流程图+右结论侧栏）、多泳道、非等宽分区 | 无需手算像素，支持磁吸正交箭头与原生图表/表格混排 |
| **自由画布** | `chrome + elements[]` | 需按真实数值比例构图、定制视觉锚点或打破常规分栏的核心页 | 自由度最高；需注意元素间距与可读字号，配合 `check` 校准 |

> 同一份虚构材料（合同审批提速）分别用**快捷宏 / 弹性布局 / 自由画布**写出的完整可编译三轨对照，见 `references/blueprint-examples.yaml` 末尾（第 22~24 页）。

### 弹性布局与语义连线速查
当 20 套宏无法精准表达复杂拓扑（如「左三层架构 + 右侧实时监控竖栏 + 跨层反馈闭环」或「左图表 + 右KPI/三线表复合看板」）时，**无需手算几十个像素坐标**，可在 `slides[]` 中直接组合 `chrome + layout + connectors`（编译期 100% 展开为标准 `.page` 原子元素，并可与原始 `elements[]` 自由混用）：
- **`chrome: true`**：自动继承全套统一的页眉（`section / title / subtitle / tags`）、页脚页码及可选 `so_what` 底部结论条，并自动把正文安全区 `[48, top_y, 864, body_h]` 交给 `layout`（带 `title/section` 的布局页默认开启。仅写 `elements` 的普通内容页在上下留空、未自绘标题时也会继承。绝对坐标不会自动平移。特殊构图可设 `chrome: false` 关闭并跳过标题位置提醒）。
- **`layout` 容器原语**（仅 3 种容器 + 1 种内容块，支持任意嵌套）：
  - `type: row | col | grid`：支持 `gap`、`padding`、`cols`（grid 专用）、子项权重 `flex` 或固定尺寸 `width` / `height`（pt）；容器也可带 `id / title / surface: card|surface|dark / accent_bar: top|left` 直接充当泳道或分层域；
  - `type: box`（缺省默认）：带 `id / shapeName / surface (card|surface|primary|accent|dark|none|transparent) / accent_bar / icon / badge / metric / title / body / items / align / valign (top|middle|bottom)` 的原生可编辑色块节点（窄列标题高度自适应折行，深色父容器下透明子块自动继承深色文字极性）；
  - **任意原子元素直通**：在 `children[]` 中直接写 `elementType: chart | table | image | shape | text`，自动接管求解后的 `[x, y, w, h]` 坐标并注册 `elementId` 供连线引用。
- **`connectors[]` 语义磁吸连线**：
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

- 图纸中的 `macro` 与 `layout / elements / connectors` 不混用。行内 `{...}` YAML 中含英文逗号（如 `1,248`）的文本必须加引号或改用块级写法，`compile` 会拦截空值异常键，并在 `style_warnings` 中提示宏或变体未消费的字段。布局容器用 `type: row | col | grid`，图片子项写 `{elementType: image, src: "原图.png", fit: {mode: contain}}`。误写成 `type: image` 会返回页码和从 0 开始的节点路径。常规路径相对蓝图解析，`media/` 指向目标文稿媒体目录。
- `convert` 默认保留可见普通母版及版式图形和常规嵌入背景图（加 `--content-only` 仅抽取 slide 正文/图/表并剥离母版装饰），自动丢弃完全在画布外的幽灵元素，跳过隐藏对象和上层样例占位符。零面积图片单独计数，提取多图时输出 `summary.media_index` 与带页码/文件名标签的 `media_contact_sheet.png`。无法读取的可见图片列入 `summary.image_issues`（前 20 条）及 `unresolved_pages`，不联网补图。转换成功只说明图纸生成，仍应回看缺项。不要直接覆盖原稿。
- `check --json` 保留静态错误。浏览器检查状态为 `complete / partial / unavailable / disabled`，`dom.checked / skipped / contrast_unknown` 均为页码。单页浏览器异常不阻断后续页面，未检查部分不视作通过。CLI 的 `elapsed_ms` 记录命令执行时间，不含 Python 启动、模型、排队或上传。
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
