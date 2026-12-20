# 单智能体逐页设计

采用 MiniMax pptx-generator 的五类页面、同步逐页 JS、五色主题与 PptxGenJS 原生对象契约。在内网由固定入口组装，模型只写本次需要的页面。

## 文件

在会话根目录写一个 deck.json。下例演示格式。页数、意图、内容与构图取决于原材料。主题用 `ppt example --theme 1` 等查看。可以直接填原编号 1–16。

```json
{"schema":1,"route":"minimax-js","theme":1,"assets":{},
 "pages":[{"id":"s01","file":"slide-01.js","type":"content","uses":[],"intent":"本页结论","source":["原文位置"]}]}
```

每页在同目录写一个 JS。id 和文件名唯一，type 为 cover / toc / section / content / summary。第几页由清单顺序决定。每页只新增一张，不写组装脚本。标题、内容和页码由你排版，封面无需页码。最简示例：

```js
const {pageInfo, visualsFor} = require('byd-visuals')
const slideConfig = {...pageInfo('s01'), title:'标题'}
function createSlide(pres,theme) {
  const s=pres.addSlide()
  const v=visualsFor(s)
  s.background={color:theme.bg}
  s.addText(slideConfig.title,{x:.5,y:.35,w:9,h:.62,fontFace:'Microsoft YaHei',fontSize:25,bold:true,color:theme.primary,margin:0})
  // 放置本页证据
  return s
}
module.exports={slideConfig,createSlide}
```

封面 cover 和章节过渡 section 使用背景时先读 [自研视觉](v5-visuals.md)。用 `const c=v.backdrop(别名)` 自动确定方向，在返回的 c.x、c.y、c.w、c.h 范围内排字。仅蒙版跟随方向，文字由你的脚本定位。

## 设计尺度

画布 10 × 5.625 英寸。PptxGenJS 用磅，1 英寸为 72 磅。中文用 Microsoft YaHei 或思源黑体，数字用 Arial、Calibri 或 Segoe UI。数字与百分号、金额与单位放在同一行，优先用同一个原生文本框的富文本区分大小，勿让单位漂到别的数字旁。目标与差距直接跟随对应指标，方向用文字或正负号，已有风险或达成语义可辅以主题 danger、success。少写描述版式的说明或重复的副标题。主数可从 50–66 磅起试，目标和关键说明 13–16 磅，正文约 14–18 磅，图表重点读数约 12–15 磅。按视觉权重与字长调整。放不下先精简。中文每字可先按 1 个字号的宽度估算。标题和关键数字不用自动缩字。

主题色无井号，只用 theme.primary / secondary / accent / light / bg。扩展色从 visualsFor(s).palette 取 text、muted、line、danger、success、darkBg、darkText、darkAccent、chartPalette。读数注明时间与单位。对比页可同构，信息结构变化时切换节奏。避免表格里的异常只能靠读整行辨别。

## 原生接口

可用 s.addText(text,opts)、s.addShape('rect' 或 'line' 等,opts)、s.addTable(rows,opts)、s.addChart(type,[{name,labels,values}],opts)。也支持 pres.ShapeType、pres.ChartType。坐标 x,y,w,h 均为数字。图表类型如 'bar' 加 barDir:'col' 为竖柱，'line' 为折线。柱图的数轴从 0 开始，给最高读数预留顶部空间。标签可用 showValue:true、showSerName:false、dataLabelFontSize:13、dataLabelFontBold:true、dataLabelPosition:'outEnd' 或折线 't'、dataLabelFormatCode:'0.0'。百分数可用原始小数配 '0.0%'，或用百分值配带单位的图标题。避免重复放大百倍。设置 catAxisLabelFontSize、valAxisLabelFontSize，减少多余网格线。使用数据系列，不用图形冒充图表。

只允许导入 byd-visuals，无需 require('pptxgenjs')。仅同步代码。没有外部读写、网络、超链接、动效、任意媒体、自动分页和其他依赖。图片只用 visualsFor。用 write_file 的 old_text 改唯一一处或重写单页。
