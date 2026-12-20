# 正文画布用法

在 slides 的单页中写 title、slug、chrome: true、elements。下列均是可单独放入 elements 的对象。坐标是左、上、宽、高，单位为磅。标题和页脚由主题提供。用好栅格与留白，布局服从证据。数字需与对应的对象、基准和单位一起读。

## 图像与动作

先看原件和短目录，透明主体保留比例。单张主体能解释关系时，可把动作沿主体轮廓排成一条阅读路径。选中其他素材时替换 src 与图位。自由定位的文字不会随图片移动。

```yaml
- elementId: subject
  elementType: image
  src: lib/cut_05_robot_arm
  fit: {mode: contain}
  bounds: [520, 126, 356, 340]
- elementId: action
  elementType: text
  bounds: [48, 190, 420, 64]
  content: {text: 先转向，再伸展, fontSize: 32, bold: true, color: "$primary"}
```

## 趋势和解释

一个图配一个有依据的观察。并排分图可按共同时间顺序读；若要查每个时间点的精确对应，考虑上下对齐。比例原值 0.32 用 ratio，原值 32 表示 32% 用 percent。每个图表保持独立数据，图名、单位与来源可用相邻文字。

```yaml
- elementId: trend
  elementType: chart
  bounds: [48, 165, 520, 264]
  legend: false
  data: {cols: [批次, 用时], rows: [[首轮, 15], [次轮, 9]]}
  series: [{type: bar, name: 用时（分钟）, encode: {x: 批次, y: 用时}}]
```

## 精确查数

列宽与行高各自的比例和为 1。为长文列留足宽度。明确异常需标出具体行列时，table_three_line 的 emphasis 也可用，见 pptd-spec.md。

```yaml
- elementId: detail
  elementType: table
  bounds: [48, 160, 840, 216]
  style: "$threeLine"
  columnWidths: [0.35, 0.65]
  rowHeights: [0.34, 0.33, 0.33]
  rows:
    - [{text: 批次}, {text: 平均用时（分钟）}]
    - [{text: 首轮}, {text: "15"}]
    - [{text: 次轮}, {text: "9"}]
```
