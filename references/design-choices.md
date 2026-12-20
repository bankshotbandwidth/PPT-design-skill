# 按读者要做的判断选版

先满足用户原文、品牌和模板要求。下表的名称都能用 `ppt example 名称` 批查。借一页只取返回的 `blueprint.slides[0]`，替换示例事实、素材和 slug，保留本稿主题。

## 先用原件

- 文档和附件默认提供内容。多图用 `ppt probe-media "图片目录" -o originals.jpg` 出编号联络图，每张至多 9 幅。用 read_image 按 images 顺序看，蓝图填原件路径。输出放到原图目录外，用新文件名。
- 参考 PPT 用 `ppt audit "参考.pptx" --outline`。套模板核对原页几何，只借风格则核对 design.sample_page 并合入 design.blueprint，保留字号、配色与留白。用户指定优先。重新美化保留原信息顺序，仅作资料可重组，两者均按新稿选主题。
- `ppt example quick --theme 2` 查版式和素材分类。也可单独用 `ppt media --category catalog`。从整套稿子挑需要表达具体概念的页，批量查看相关分类，如 `ppt media --category catalog --scenario biz,plant,status`。作者自己选图，未选的分类不会混入结果。
- 返回键就是蓝图引用。cov、ch 为封面与转场，ins 和 vec 为插图，cut 为透明主体，mark 为辅助标注。要核对相近候选时可用 `ppt media --id lib/vec_library,lib/cut_34_database,fas:clipboard-check -o picks.jpg`，返回路径及按顺序排列的缩略图。无需看图时直接写蓝图。
- 一个主张配证据可用 `image_left_points` 加 `image: lib/vec_library`、`image_fit: contain`。同级短句可在 grid 的各个子项写 `{title: 核对, body: 对照原始记录, icon: "fas:clipboard-check"}`。大图表或真实截图已经能讲清时，不补装饰。
- `review.pages[].light_body` 为编译估计。核验的 `sparse_body` 给出正文首末行跨度、上下留白占正文高度的百分比。flat_type 只代表字号接近。检查是否值得合页或补视觉依据，勿因提示强行配图或重导。

## 按阅读任务查构图

用 `ppt example cases` 查短目录，后加关键词如“分图”“表格”“培训”。用 `ppt example cases 审批 --theme 2 -o options.jpg` 看当前主题实图。再用 `ppt example approval_top approval_side` 批查一页蓝图。示例均为虚构，用原件替换全部标签和数字。

| 读者先找什么 | 选哪种构图 | 什么时候换 |
| --- | --- | --- |
| 两项指标分别差多少 | `goal_pair` | 只盯一个差距用 `gap_focus`。无目标用普通横排 |
| 两项趋势各怎么变 | `chart_pair` | 同时点上下查用 `chart_stack`。一种量纲多期读数用 `chart_wide` |
| 哪个对象异常 | `table_brief` | 读者需要先了解单个数字的含义且表格较窄用 `table_side`。密表直接用原表加 emphasis |
| 要不要批准 | `approval_top` | 需要依次跟进节点用 `approval_side`。未给审批事项时保留行动清单 |
| 怎么操作 | `image_steps` | 围绕一个主体说明用 `image_center`。三图主次明确用 `image_lead` |

相邻两页若同为趋势对照，可沿用同一构图和单位。若从看趋势转为找异常或做决策，就改变读者第一眼看到的内容。不要为轮换版式擅自改变主次或补填事实。

## 同一批材料可以怎么讲

两轮各抽 1,000 张工单，首次人工回复平均耗时从 15 分钟缩至 9 分钟。只计工作时间，排除自动回复。

- 审核计算时并列原值、样本和口径。上会判断改善幅度时让 40% 做主角，用两条等尺度的长度保留基数。没有分段数据就不拆原因。
- 复刻指定模板先找标题、主证据和口径的位置。主数字居左或居右可看 `hero_left`、`hero_right`。几何不符时用模板原对象。对照见 `metric-evidence-example.yaml`、`same_material_layout`。

## 选内容关系

| 读者想看 | 候选 | 排版判断 |
| --- | --- | --- |
| 规模、进展 | `kpi_editorial_row`、`hero`、`progress_bars_board`、`pictogram_stats` | 两项都要对目标时只填 metrics，等大、同序。唯一主指标才放 hero，佐证放 metrics。分母不明列原数 |
| 变化、位次、前后用量 | `chart_left_insights`、`rank_change`、`before_after` | 趋势用原生图表，保留原名次。不同单位优先分图，必要时分轴 |
| 两个选项、决策条件 | `two_col_compare`、`columns`、`matrix_2x2`、`table_three_line` | 四象限需要两个独立维度。条件和例外多就保留表格 |
| 复盘、里程碑、交接 | `improvement_chain`、`timeline_horizontal`、`horizontal`、`swimlane` | 只有先后关系用时间轴，责任交接用泳道。原因待查就保留调查状态 |
| 层级、归属、闭环 | `architecture_layers`、`nested_architecture`、`hub_spoke`、`flywheel_cycle` | 同层归属不等于调用方向。逐级收窄或上下分级才用 `funnel_pyramid`、`funnel` |
| 看图理解 | `image_left_points`、`image_series`、`feature_image`、`image_detail` | 时间、步骤用 storyboard 同向读，平行展示可用 alternating。单图标位置用 `callouts`，看证据细节用 `detail`。先看原图再选点 |
| 主次、总览、原话 | `asymmetric_3_7`、`bento_asymmetric`、`quote_manifesto` | 同等重要才等分。原话有出处才署名 |
| 导航、分节、收束 | `toc_editorial`、`chapter_divider`、`closing_loop` | 短稿可直接开讲。没有下一步就别虚构负责人或期限 |

关系或容量超出宏时用 `layout`。双语目录、四条原则配五层架构看 `bilingual_index`、`layered_view`。两个事实配待决问题看 `decision`。连线看 `arch_canvas`。明确字号会保留，同级文字按最紧一栏共同放大。只有需要精确定位时用 `canvas`，绝对坐标不会随标题移动。

## 封面、章节和收尾

- 能点明主题且留有文字空间的场景图优先用 `split_overlay`。产品或角色的透明 PNG 用 `cover_editorial.cutout`。两者都不贴题时用同一宏只写标题和必要信息。浅色主题下 `dark: false` 用淡色底，`dark: true` 与深色金句页共用渐变。不要拿无关图填空。
- 章节有场景用 `bottom_band`，深色转场用 `classic_line`，章号和导览用 `split_panel`。短稿可省略章节。
- 总结保留结论、依据和适用条件。主次分明用 `asymmetric_3_7`，主指标和佐证用 `hero`，同级观点用弹性行列。
- 分享可以一句核心观点落幕，用 `quote_manifesto`。要呼应封面照片用 `banner_echo`，简洁致谢用 `center_signoff`。有明确下一步则直接用 `action_list` 结束。无需把总结、金句、致谢各做一页。用户指定的末页和原模板优先。

## 让图片承担信息

- 现场或环境用 `cover_split_image` 的 image。全幅叠字、上下分区、居中海报对照 `split_overlay`、`top_bottom_editorial`、`center_poster`。根据主体位置选留白。需要 status_line 时用 split_overlay。
- 透明主体放 `cover_editorial` 的 cutout，内页可用 image 配 `contour`。装饰大字置于主体后看 `type_overlay`。章节和结尾可用 `classic_line`、`bottom_band`、`banner_echo` 呼应封面。产品对照见 `product-showcase-example.yaml`。
- 图文主次对照 `image_left`、`image_right`。多组图文交替、主次分明、连续叙事分别看 `alternating`、`magazine`、`storyboard`。连续照片看 `panorama`，关键信息避开接缝。层级概览可用 `isometric`，密集模块用平面。
- 强调已有对象才加 `text_color`、`image_mask`、`image_fade`、`diagonal`、`breakout` 或 `number_backdrop`。避免遮挡或裁切截图、数字证据。检查 resolved_effects。

## 兼容关键词试排与复查

`ppt example image_right --theme 2 --query "园区 光伏" --text "屋顶光伏装机 4.8 MW" --text "储能尚在评审" --spec image_fit cutout -o choices.jpg`。版式名在前，--spec 后跟字段，默认各取三处，--full 展开。--text 每次一页，超过五条只给候选与示例。省略 --query 可按原文检索。试排标题另写，slide_fragments 保留原文。

用 read_image 按编号对照 visual_options 的 file。direct 是标签或标识词命中，related 要核对主体，fallback 只参考纹理。示意图不作实证。可用 --tone dark 筛选或 `ppt media --category cutout --query "主体"` 单查。preview.mode 为 gallery 时仅有[静态构图墙](../assets/themes/design_gallery.jpg)。无匹配可纯排版。

同目录重编先看 changes，换序也会产生差异。review 略去未变化页，--full 恢复。same_deck_as_last_export 仅比较图纸和媒体。text_space 标出文字框实占高度。已有预览上缩小看标题和重心，放大查单位、来源和截图。参考稿先对照构图再核对颜色。
