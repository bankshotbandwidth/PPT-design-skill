# T10 本地验收记录

2026-12-17 · 以下为固定输入的引擎测试。另见 [百炼 1017 实测](DeepSeek-1017-Eval.md)，单独记录模型选型。

## 跨端比较

| 页码 | 样本 | V4 浏览器与办公软件差异 | 本轮差异 |
| --- | --- | ---: | ---: |
| 1 | long_cjk_title_wrap | 3.51% | 3.51% |
| 2 | dense_bottom_and_sowhat | 5.89% | 5.89% |
| 3 | mixed_cjk_latin_abbrevs | 7.46% | 7.46% |
| 4 | annotation_near_rule | 4.61% | 4.61% |
| 5 | multiline_table_numbers | 7.12% | 7.12% |
| 6 | extreme_aspect_image_crop | 3.86% | 3.86% |
| 7 | native_chart_and_legend | 8.41% | 8.41% |
| 8 | dark_bg_high_contrast | 4.84% | 4.84% |

8 页均触发差异提示。相同环境下对照 v4.0 标签，差异百分比逐页相同。LibreOffice 26.2.3.2 经 PDF 渲染，MuPDF 提示结构树异常，仍生成全部页面。WPS 未验证。

## 覆盖表

下表按原有 20 个入口和新增 20 项设计能力列出首个代表页，编号按各自示例文件计。8 份示例共 58 页，编译、静态检查、浏览器检查、截图与导出全数完成，0 错误、0 告警，未跳过图片。

| 编号 | 用途 | 字段或名称 | 示例 | 页码 |
| --- | --- | --- | --- | ---: |
| 旧01 | 原有宏 | `cover_split_image` | blueprint-examples.yaml | 1 |
| 旧02 | 原有宏 | `cover_editorial` | blueprint-examples.yaml | 2 |
| 旧03 | 原有宏 | `toc_editorial` | blueprint-examples.yaml | 3 |
| 旧04 | 原有宏 | `chapter_divider` | blueprint-examples.yaml | 4 |
| 旧05 | 原有宏 | `asymmetric_3_7` | blueprint-examples.yaml | 5 |
| 旧06 | 原有宏 | `kpi_editorial_row` | blueprint-examples.yaml | 6 |
| 旧07 | 原有宏 | `chart_left_insights` | blueprint-examples.yaml | 7 |
| 旧08 | 原有宏 | `two_col_compare` | blueprint-examples.yaml | 22 |
| 旧09 | 原有宏 | `timeline_horizontal` | blueprint-examples.yaml | 9 |
| 旧10 | 原有宏 | `table_three_line` | blueprint-examples.yaml | 10 |
| 旧11 | 原有宏 | `architecture_layers` | blueprint-examples.yaml | 11 |
| 旧12 | 原有宏 | `image_left_points` | blueprint-examples.yaml | 12 |
| 旧13 | 原有宏 | `bento_asymmetric` | blueprint-examples.yaml | 13 |
| 旧14 | 原有宏 | `flywheel_cycle` | blueprint-examples.yaml | 14 |
| 旧15 | 原有宏 | `funnel_pyramid` | blueprint-examples.yaml | 15 |
| 旧16 | 原有宏 | `progress_bars_board` | blueprint-examples.yaml | 16 |
| 旧17 | 原有宏 | `pictogram_stats` | blueprint-examples.yaml | 17 |
| 旧18 | 原有宏 | `matrix_2x2` | blueprint-examples.yaml | 18 |
| 旧19 | 原有宏 | `quote_manifesto` | blueprint-examples.yaml | 19 |
| 旧20 | 原有宏 | `closing_loop` | blueprint-examples.yaml | 21 |
| 新01 | 多点标注 | `callouts` | visual-features.yaml | 5 |
| 新02 | 核心数字与证据 | `hero` | metric-evidence-example.yaml | 2 |
| 新03 | 图文交错 | `alternating` | comparison-and-series.yaml | 2 |
| 新04 | 改造前后比例 | `before_after` | comparison-and-series.yaml | 1 |
| 新05 | 多阶段泳道 | `swimlane` | business-relations.yaml | 4 |
| 新06 | 中心辐射 | `hub_spoke` | business-relations.yaml | 3 |
| 新07 | 问题原因措施结果 | `improvement_chain` | business-relations.yaml | 1 |
| 新08 | 嵌套架构 | `nested_architecture` | business-relations.yaml | 5 |
| 新09 | 大字叠图 | `type_overlay` | visual-features.yaml | 3 |
| 新10 | 局部放大 | `detail` | visual-features.yaml | 6 |
| 新11 | 全景分窗 | `panorama` | visual-features.yaml | 1 |
| 新12 | 排名变化 | `rank_change` | business-relations.yaml | 2 |
| 新13 | 杂志排版 | `magazine` | comparison-and-series.yaml | 3 |
| 新14 | 数字背景 | `number_backdrop` | metric-evidence-example.yaml | 4 |
| 新15 | 图片渐隐 | `image_fade` | visual-features.yaml | 2 |
| 新16 | 斜切构图 | `diagonal` | visual-features.yaml | 4 |
| 新17 | 产品破框 | `breakout` | product-showcase-example.yaml | 3 |
| 新18 | 连续画幅 | `storyboard` | comparison-and-series.yaml | 4 |
| 新19 | 轮廓环绕 | `contour` | spatial-variants.yaml | 2 |
| 新20 | 等距分层 | `isometric` | spatial-variants.yaml | 4 |

## 性能与回退

24 页预热后各三轮。第一批总耗时中位数 6.043 秒，比 T08 高 5.76%，浏览器检查部分增加 11.95%。第二批为 5.694 秒，比 T08 低 0.36%。仅统计编译、检查和导出。38 页指纹均通过。七场景 39 页通过。

单页可以删除 effects 或 variant，复杂构图保留内容后换用已有入口。整版回退应在独立目录解出 v4.0 并保留原稿和在制文件。新宏和新字段需先转回兼容蓝图，旧版本不会自动理解它们。
