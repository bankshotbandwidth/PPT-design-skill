# 从读者要判断的事情出发

只看与当前页相关的行。先满足用户原文、品牌和模板要求。材料决定能说到哪一步。宏、变体、效果可以分别使用，熟悉字段时直接写蓝图。下表的名称可用 `ppt example 名称` 取一个可编译的样例，支持一次取多个。返回的 `blueprint` 包含整份示例配置，借用单页只取 `slides[0]`，替换业务事实、素材和 slug，保留本稿主题。

## 制稿前快速看图

`ppt example quick --theme 2 --query "设备 研发" -o choices.jpg` 一次返回 29 个宏的用途、示例字段、常用弹性布局和本题素材。字段来自随包样例，方括号表示列表，花括号表示对象。需要具体值时把已有的宏名或变体名加在 quick 后。字段误拼看 suggestions，leaf_only 仅代表末级字段命中，完整定义用 --full。

参考稿只借风格时，`ppt audit "参考.pptx" --outline` 优先从中间页提取反复出现的标题样式。核对 design.sample_page 与原件后，将 design.blueprint 合入蓝图根，用户已指定的颜色与字体优先。母版继承、图片背景或对比度不足时可能只有位置和字号，也可能无 design。严格套模板要对照原件的版式与占位区。

自主设计可一次用 `ppt example --theme 2 --query "园区 光伏" -o choices.jpg`，返回当前主题实际色板、本题图片和可替换的内页片段。主题不限素材明暗。按图取舍，候选顺序不决定稿件样式。将 `slide_fragments` 中合适的一项补成单页，填入标题、要点和原文依据，换图只改对应的 image 或 cutout。需要完整样例时可在参数前加版式名。用 `ppt example --spec image_fit yAxisIndex` 只读相关字段。

[构图墙](../assets/themes/design_gallery.jpg) 用本地渲染器把 15 份 `ppt example` 的真实结果排在一张图上。图下名称可直接查询。比较同一张海岸照片的 `top_bottom_editorial`、`canvas` 和 `panorama`，看标题空间与裁切如何变化。透明主体可看 `cover_editorial`、`type_overlay`、`contour` 和 `callouts`。图中的示例数据与图片都要按任务替换。图片无法读取时仍可直接按名称查样例。

`ppt example split_overlay cover_editorial --query "设备 研发"` 同时返回两份蓝图与 `visual_options`。按标签和题意取舍，候选每类最多两张，空列表表示未命中，不会自动替换示例图片。用 `ppt example --query "园区 光伏" -o choices.jpg` 将构图和本题原图并排显示，省去完整索引。可选 `--tone dark` 筛选有色调标注的素材。用 `read_image` 比较主体方向和留白，按 C、D、I、T 编号取对应 file。direct 来自标签或英文标识词，related 来自相关词，fallback 仅供参考纹理。完全未命中时可以直接用纯排版。只写入新 JPG，失败时仍返回文字候选。

## 用本页材料看组合

例如 `ppt example image_right --theme 2 --query "园区 光伏" --text "屋顶光伏装机 4.8 MW" --text "储能尚在评审" --spec image_fit cutout -o choices.jpg`。传入 --text 和 -o 后，左侧试排最多三种候选并附纯排版，右侧按编号显示原始素材。试排标题使用检索词，成稿须另写。preview.mode 为 gallery 表示已降级为静态参考。--spec 每项默认最多取三处，附加 --full 取全部。版式名在前，字段名跟在 --spec 后，可分别省略。示例蓝图使用所选主题，仍含示例文案。`slide_fragments` 的正文要点原样取自 --text，短句试排可放入 heading，每次一页，最多五条。选择现场图可在 points 补短标题、用 image_caption 标“示意”。选择透明主体时，左侧 left_heading 写本页判断，右侧保留限制条件和数值。若需原生趋势图，直接保留图表，不拿装饰图替代。单句可借 feature_image 做视觉引入。

省略 --query 时可按 --text 原文取材，超过五条只返回候选和示例，不截取部分内容试排。

同目录重编的 changes 按页码对照前一版图纸，最多列 24 页、6 个样本，每页展示首处文本差异或其他改动。换序也会产生差异。重编的 review 默认省略未变化页，compile 加 --full 可恢复原有范围。原件核对仍使用完整范围。表格、图表和样式需查看相应页面。same_deck_as_last_export 比较当前整稿和最近导出的图纸指纹，含本地媒体，不代表交付文件仍在或事实已核实。

## 宏优先，复杂页先组合

普通附件只取事实和素材。用户明确要求沿用模板时，先用 audit 对照代表页上方文字区和主图，再复用对应对象。只借风格就保留字号、色彩和留白，优先用宏。原稿美化保留信息顺序，资料模式可重组。两者均按新稿选主题。

按本页的信息关系选宏和变体。超出容量可拆页，或用弹性布局。查 `ppt example bilingual_index layered_view` 看双语目录网格和独立分配高度的两栏。图片需看清细节时优先主图加局部放大。仅在确需定位时用 `elements`，原子元素的绝对坐标不会随标题移动。

## 用弹性布局安排主次

`ppt example decision` 用 `layout` 左列排两项已知事实，右侧大字保留一个待决问题。页面只用原生文字与一个深色面。明确字号会保留。横排同级文字框采用默认字号时，按最紧的一栏共同放大。`ppt example arch_canvas` 可取带连线的布局。`text_space` 给出较高且顶部对齐的文字框的实占高度 used、框高 height 和同页同类框数 fields，最多三页。需结合画面判断是否调整。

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

`ppt example --query "主体 场景" -o choices.jpg` 返回四类图及用法。用返回的 `file` 短路径。标记 fallback 的图片只有风格或场景参考价值，核对主体是否合适。可以单查 `ppt media --category cutout --query "主体"`。配图不代表项目实物。

| 想突出什么 | 可编译示例 | 用法 |
| --- | --- | --- |
| 现场或环境 | `ppt example split_overlay top_bottom_editorial center_poster` | `cover_split_image` 的 `image` 接底图。全幅叠字、上下分区、居中海报各适合不同留白。需要 status_line 时用 split_overlay |
| 一个物件 | `ppt example cover_editorial contour` | 封面用 cutout 接透明 PNG，内页用 image 接同一主体。无图的 cover_editorial 固定右侧三分之一主题色块 |
| 章节、内页、结束页 | `ppt example classic_line image_left banner_echo` | 章节用 image 铺纹理、cutout 放主体。正文图配要点，图片说明区分示意与实拍。结束页可用 image 呼应主题 |
| 同一主视觉贯穿 | `ppt example chapter_divider banner_echo` | 用 image 承接封面，章节也可用 classic_line 搭配 cutout。保留下一步行动时用 action_list |

同一张透明 PNG 可接 `asymmetric_3_7` 的 cutout，也可接 `image_left_points` 的 image 并用 `contour`。自由画布用 `{elementId: subject, elementType: image, src: cutouts_png/cut_07_green_energy.png, bounds: [520, 100, 380, 330], fit: {mode: contain}}`，在剩余区域排原生文字或图表。需要换图时只改路径和占位。示例见 `enterprise-compositions.yaml` 和 `product-showcase-example.yaml`。

主题、宏、变体和素材分别选择。可在同一套 slides 中穿插原生图表、画布和图解。单页需组合多种内容时优先用 layout，仅特殊部分自行定位。变体清单是可用参数，示例索引只列有现成样例的名称。

## 调整构图，最后决定是否加效果

- 想换主次或方向，试 `image_right`、`hero_right`。多组图文交替、主次分明或连续叙事分别看 `alternating`、`magazine`、`storyboard`。一张连续照片可用 `panorama`，关键信息不能落在缝里。
- 透明主体和短文字可看 `contour`，装饰大字在主体后用 `type_overlay`。要求读清的文字留在前景。层级概览可看 `isometric`，密集模块核对用平面。页面要经常换图、改结构时优先简单排法。
- 只想强调一个已有对象时，按角色用 `text_color`、`image_mask`、`image_fade`、`diagonal`、`breakout` 或 `number_backdrop`。先判断它能否让视线更快落到证据上。不确定就省略。检查编译回执是否真的生效。截图和数字证据避免遮挡或裁边。

## 交付前的一眼判断

在已有预览上缩小看标题与最强视觉信号，再放大查单位、来源和截图。若先看到的是装饰，降低装饰权重；如果上下页都在说同一结论，精简重复或让第二页承担核数任务。对模板页同时看原件与成品，先认构图再看色彩。仅在有风险时补看单页，不额外要求生成候选稿、评分表或设计说明。
