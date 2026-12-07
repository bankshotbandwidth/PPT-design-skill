# PPTD v2 图纸语法与 14 套编辑级骨架宏速查

## 一、 坐标系与目录约定
- **画布尺寸**：`16:9` 固定 `[960, 540]`（`72 PPI` 下 `1px = 1pt = 12700 EMU`，与 PowerPoint 宽屏零误差对齐）。
- **目录自包含**：`deck.pptd` + `pages/01_cover.page ...` + `media/`，所有图片路径必须为相对路径（如 `media/cov_01.jpg`），严禁外网 HTTP URL。
- **主题引用**：颜色支持 `#RRGGBB`、`#RRGGBBAA` 或 `$primary` / `$accent` / `$bg` / `$surface` / `$text` / `$muted` / `$line` / `$darkBg` / `$darkText` / `$success` / `$danger`。

## 二、 7 大原子元素（`.page` 中 `elements[]`）
每个元素必填 `elementId`（页内唯一）、`elementType`、`bounds: [x, y, w, h]`：
1. `text`：`content: {text, style: "$body", fontSize, color, bold, lineHeight, align: [left|center|right, top|middle|bottom], wrap}`；`text` 支持 `<p> / <span> / <strong> / <em> / <u> / <ul> / <ol> / <li> / <a>` 富文本子集。
2. `shape`：`shapeName`（支持 177 种 OOXML 形状如 `rect / roundRect / ellipse / triangle / diamond / chevron / homePlate / rightArrow` 及 `custom` + `viewBox` + SVG `path`）、`adjustments`、`fill`（`solid / gradient / image`）、`border`、`shadow`。**注意：shape 不内嵌文字，文字用独立 `text` 元素叠加。**
3. `line`：`viewBox: [w, h]`、`points: "x1,y1 x2,y2"`、`curve: sharp|round|smooth`、`arrow: [null, stealth|arrow|diamond|oval]`、`border`。
4. `image`：`src: "media/xxx.jpg"`、`fit: {mode: cover|contain|fill}`、`crop`、`cropShape`。
5. `icon`：`iconName: "fas:microchip"`（内置 60+ 离线矢量办公图标，支持 `chart-line / target / microchip / server / database / layer-group / car / battery-full / industry / shield-halved / circle-check / triangle-exclamation / users / lightbulb / rocket / clock` 等）、`fill: {type: solid, color: "$primary"}`。
6. `table`：`columnWidths`（比例和为 1）、`rowHeights`（比例和为 1）、`style: "$threeLine"`、`rows: [[{text, rowSpan, colSpan, fill, border}]]`。
7. `chart`：`data: {cols: [...], rows: [[...]]}`、`series: [{type: bar|line|area|pie|radar|scatter|bubble|waterfall, name, encode: {x, y}, fill, stack}]`、`title`、`legend`。

## 三、 14 套去卡片化编辑级骨架宏（`blueprint.yaml` 快捷编译）
通过 `python scripts/byd_ppt.py compile blueprint.yaml -o deck_dir` 一键展开为标准 `.pptd v2`：
- `cover_editorial`：左侧 62% 巨型标题+核心状态条 + 右侧 38% 几何色块或分栏配图
- `cover_split_image`：整版出血 `16:9` 左留白封面图（自动加柔和左渐变护字层）+ 杂志大标题
- `toc_editorial`：左大字目录锚点 + 右细线编号目录
- `chapter_divider`：深色/纹理底 + `92pt` 章节巨型数字 + 标题
- `asymmetric_3_7`：左 30% 核心判断/大数字 + 竖细线 + 右 65% 细线编号论据
- `kpi_editorial_row`：3~4 列竖细线分隔大数字 KPI 看板 + 底部核心结论条
- `chart_left_insights`：左 58% 原生可编辑图表 + 右 38% 大数字锚点与 3 条洞察
- `two_col_compare`：顶粗线双栏对比（现状 vs 目标 / 方案A vs 方案B）
- `timeline_horizontal`：带箭头横向时间轴与 3~5 阶段里程碑
- `table_three_line`：极简咨询三线表 + 底部决策建议条
- `architecture_layers`：3~4 层直角系统架构框图 + 模块与流向箭头
- `image_left_points`：左 `4:3` 实证图片 + 右细线编号要点
- `quote_manifesto`：高张力定调金句 / 核心决策宣言页
- `closing_loop`：与封面呼应的行动清单闭环封底页
