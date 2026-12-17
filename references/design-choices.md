# 从读者要判断的事情出发

只看与当前页相关的行。先满足用户原文、品牌和模板要求。材料决定能说到哪一步。宏、变体、效果可以分别使用，熟悉字段时直接写蓝图。下表的名称可用 `ppt example 名称` 取一个可编译的样例，支持一次取多个。返回的 `blueprint` 包含整份示例配置，借用单页只取 `slides[0]`，替换业务事实、素材和 slug，保留本稿主题。

## 制稿前快速看图

[构图墙](../assets/themes/design_gallery.jpg) 用本地渲染器把 12 份 `ppt example` 的真实结果排在一张图上。图下名称可直接查询。比较同一张海岸照片的 `top_bottom_editorial`、`canvas` 和 `panorama`，看标题空间与裁切如何变化。透明主体可看 `cover_editorial`、`type_overlay`、`contour` 和 `callouts`。图中的示例数据与图片都要按任务替换。图片无法读取时仍可直接按名称查样例。

`ppt example split_overlay cover_editorial --query "设备 研发"` 同时返回两份蓝图与 `visual_options`。按标签和题意取舍，候选每类最多两张，空列表表示未命中，不会自动替换示例图片。支持只查索引时加 `--query`。

## 同一份材料，读者不同，排法不同

两轮各抽 1,000 张工单，首次人工回复平均耗时从 15 分钟缩至 9 分钟。只计工作时间，不计自动回复。

| 读者要做什么 | 可用方式 | 保留什么，省去什么 |
| --- | --- | --- |
| 审核计算 | `table_three_line` 或 `kpi_editorial_row` 并列 | 并排看原值、样本和口径。避免把 40% 做成独立于基数的结果 |
| 会上判断改善幅度 | `hero` 或 `before_after` | 40% 或两条等尺度的长度做主证据。保留 15、9、每轮样本和口径。没有分段数据就不拆原因 |
| 按指定模板复刻 | `layout` 或 `canvas` | 先找标题、主证据和口径的位置，再放同一组数据。若右侧是主区，可先试 `hero_right`；对不上就用原模板元素 |

同题对照见 `metric-evidence-example.yaml`。产品页的原版、换位、底板与自由版见 `product-showcase-example.yaml`。看数字时不要把底板当作新增证据，看产品时不默认垫色块。

## 选内容关系

| 读者想看 | 候选 | 换一种的信号 |
| --- | --- | --- |
| 快速把握规模、进展 | `kpi_editorial_row`、`progress_bars_board`、`pictogram_stats` | 有目标才画达成率，分母不明就列原数 |
| 变化、位次、前后用量 | `chart_left_insights`、`rank_change`、`before_after` | 趋势要有序列，排名用原名次；不同单位不共用比例尺 |
| 两个选项、决策条件 | `two_col_compare`、`matrix_2x2`、`table_three_line` | 没有两个独立判断维度就不做四象限。大量行列、条件和例外保留表格 |
| 复盘、里程碑、责任交接 | `improvement_chain`、`timeline_horizontal`、`swimlane` | 原因待查就保留调查状态。只有时间顺序用时间轴。并发、回路用自由连线 |
| 层级、归属、共同中心、闭环 | `architecture_layers`、`nested_architecture`、`hub_spoke`、`flywheel_cycle` | 同层归属不等于调用方向。只有逐级收窄或上下分级才用 `funnel_pyramid` |
| 看图理解 | `image_left_points`、`image_series`、`feature_image`、`image_detail` | 多图对应多段，单图看位置用 `callouts`，看证据细节用 `detail`。先看原图再选点，不猜坐标 |
| 主次、总览、原话 | `asymmetric_3_7`、`bento_asymmetric`、`quote_manifesto` | 重要性相同就等权排列。原话有出处才署名 |
| 建立主题、导航、分节、收束 | `cover_editorial`、`cover_split_image`、`toc_editorial`、`chapter_divider`、`closing_loop` | 短稿可直接开讲。没有下一步就不要虚构负责人或期限 |

## 把素材和版式连起来

`ppt media --recommend-deck --query "主体 场景"` 返回内置底图、章节图、透明主体、插图和图标。用返回的 `file` 短路径。标记 fallback 的图片只有风格或场景参考价值，核对主体是否合适。可以单查 `ppt media --category cutout --query "主体"`。配图不代表项目实物。

| 想突出什么 | 可编译示例 | 用法 |
| --- | --- | --- |
| 现场或环境 | `ppt example split_overlay top_bottom_editorial center_poster` | `cover_split_image` 的 `image` 接底图。全幅叠字、上下分区、居中海报各适合不同留白。需要 status_line 时用 split_overlay |
| 一个物件 | `ppt example cover_editorial contour` | 封面用 cutout 接透明 PNG，内页用 image 接同一主体。无图的 cover_editorial 固定右侧三分之一主题色块 |
| 同一主视觉贯穿 | `ppt example chapter_divider banner_echo` | 用 image 承接封面，章节也可用 classic_line 搭配 cutout。保留下一步行动时用 action_list |

主题、宏、变体和素材分别选择。可在同一套 slides 中穿插原生图表、画布和图解。单页要跨多个宏重新构图时，直接用原子元素或 layout，自行决定锚点。变体清单是可用参数，示例索引只列有现成样例的名称。

## 调整构图，最后决定是否加效果

- 想换主次或方向，试 `image_right`、`hero_right`。多组图文交替、主次分明或连续叙事分别看 `alternating`、`magazine`、`storyboard`。一张连续照片可用 `panorama`，关键信息不能落在缝里。
- 透明主体和短文字可看 `contour`，装饰大字在主体后用 `type_overlay`。要求读清的文字留在前景。层级概览可看 `isometric`，密集模块核对用平面。页面要经常换图、改结构时优先简单排法。
- 只想强调一个已有对象时，按角色用 `text_color`、`image_mask`、`image_fade`、`diagonal`、`breakout` 或 `number_backdrop`。先判断它能否让视线更快落到证据上。不确定就省略。检查编译回执是否真的生效。截图和数字证据避免遮挡或裁边。

## 交付前的一眼判断

在已有预览上缩小看标题与最强视觉信号，再放大查单位、来源和截图。若先看到的是装饰，降低装饰权重；如果上下页都在说同一结论，精简重复或让第二页承担核数任务。对模板页同时看原件与成品，先认构图再看色彩。仅在有风险时补看单页，不额外要求生成候选稿、评分表或设计说明。
