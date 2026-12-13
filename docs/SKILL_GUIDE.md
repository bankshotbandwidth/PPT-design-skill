# 一篇文章看懂 `byd-ppt-maker`（V3）：企业级 PPT 制作 Skill 通俗工作原理与文件全景图

> **面向读者**：业务同事、产品经理、AI 研发与运维同学。  
> **配套交互演示**：推荐直接用浏览器双击打开同目录的离线可视化网页 **[`docs/SKILL_GUIDE.html`](SKILL_GUIDE.html)**（100% 纯内网离线可运行，支持**一步步点击演示整个 PPT 生产流程、交互式一键切换动态渐变主题、以及点击查看每一个 Skill 文件的具体作用**）。

---

## 一、 一句话看懂核心原理：为什么它做出的 PPT 既高级、又不炸版、还能在 WPS 里直接改？

普通 AI 做 PPT 往往会掉进两个坑：
- **坑 A（让 AI 直接写代码生成 PPT）**：模型既要构思内容又要心算几十个文本框像素坐标，经常文字撑爆、图形盖字、WPS 打开全是丑陋的默认阴影和 3D 红方块；
- **坑 B（先画 HTML 网页再整页截图贴进 PPT）**：截图看着顺眼，但发给领导打开是一张**拍扁的死图**，想改一个数字、换一个配色根本改不了！

**`byd-ppt-maker` V3 采用「建筑图纸（`.pptd v2`）+ 双轨生成（20 套宏 + 自由画布求解器）+ 双层硬检质量门 + 纯 Python 原生施工队」架构**：

| 现实角色类比 | 在 `byd-ppt-maker` 里是谁？ | 负责什么？ |
| :--- | :--- | :--- |
| **建筑总设计师** | **企业内部大模型** | 读懂你的文档、提炼结论型标题、挑选风格、编写轻量 `blueprint.yaml` 或自由画布 `layout + connectors` |
| **设计院规范与素材库** | `SKILL.md` + `references/` + `assets/`（16 套主题、154 张离线图库、66 款原生矢量图标） | 管**“审美底线与素材分工”**：封面/章节优先全幅氛围底图，内页用 3D Cutout 与矢量图标点睛，杜绝圆角卡片堆砌 |
| **自动排版制图师** | `skeleton_expander.py` + `layout_solver.py` | 管**“零坐标心算”**：把宏和自由画布容器自动算成精确坐标，磁吸规划正交/平滑/回环连接线 |
| **工程质检监理** | `checker.py` + `renderer_html.py` + 本机 Edge | 管**“对不对”**：1:1 真实字形测高，精准拦截文字溢出、撞车、单字寡行、细条穿字、表格撑爆与低对比度 |
| **审美总监（按需点射）** | `screenshot` + 内部多模态模型 `read_image` | 管**“快慢分流”**：常规宏页机检通过直接极速导出（省 30s）；含用户截图或复杂自由页才单页点射看图精修 |
| **精装施工队** | `exporter_pptx.py` + `shape_ooxml.py` + `chart_builder.py` | 管**“WPS 100% 所见即所得”**：纯 Python 生成原生 `.pptx`，零隐式阴影、企业字体白名单、纯矢量图标、扁平无 3D 脏标记雷达图 |

---

## 二、 完整工作流程图（V3 五步双闭环 + 快慢分流）

```mermaid
flowchart TD
    U["用户需求\n(一句话 / 长文档 / 截图 / Excel / 旧PPT)"] --> S1["第 1 步：意图路由与门禁\n(SKILL.md)"]

    S1 -->|"需求太模糊（缺主题/材料）"| ASK["一次性追问核心缺失项\n补齐后再走风格路由"]
    S1 -->|"信息齐全·未提风格偏好"| WALL["展示 16 套成品主题速览墙\n附推荐编号供用户选 1~16"]
    S1 -->|"信息齐全·已提风格词(如蓝色科技风)"| S2["第 2 步：自动匹配最相似主题\n+ 探测素材与编排图纸\nprobe-media / media --recommend-deck"]
    S1 -->|"上传既有 .pptx"| CONV["convert (converter_pptx.py)\n逆向拆解为 .pptd + media/"]
    S1 -->|"局部修改已有稿"| PATCH["patch (patch_deck.py)\n锁死未改页，<1.5s 秒改/换主题/加VI"]

    ASK --> WALL
    WALL --> S2
    CONV --> S2

    S2 --> COMP["compile (skeleton_expander.py + layout_solver.py)\n常规页用 20 套宏 | 复杂拓扑用 chrome+layout+connectors"]

    COMP --> CHK["第 3 步：双层机器硬检 (checker.py + renderer_html.py)\n① 静态语法/令牌/图表校验 (--level auto 自动纠偏)\n② 本机 Edge 真实字形测高：防溢出/撞车/寡字/穿字/表格撑爆"]
    CHK -->|"发现误差（附精确 bounds/fontSize）"| COMP

    CHK -->|"0 Error 通过"| SHOT["第 4 步：渲染预览与快慢分流 (screenshot)"]
    SHOT -->|"快车道：纯内置宏+离线图库"| EXP["第 5 步：100% 原生 .pptx 导出\n(exporter_pptx.py + shape_ooxml.py + chart_builder.py)"]
    SHOT -->|"慢车道：含用户截图/复杂自由页"| VLM["单页点射 read_image 复查 (Max Retry ≤ 1)"]
    VLM --> EXP
    PATCH --> EXP
```

---

## 三、 Skill 全景文件地图：每个文件到底发挥什么作用？

想彻底搞懂这个 Skill 是怎么运转的，看下面这张**逐文件职责总表**就够了：

### 1. 大脑指令与审美规范层（告诉大模型“怎么做、什么好看”）

| 文件路径 | 通俗类比 | 在哪一步出场 | 具体职责 |
| :--- | :--- | :---: | :--- |
| **`SKILL.md`** | **总指挥手册** | 全程第 1~5 步 | 大模型最先读取的核心指令：定义 9 大 CLI 命令、绝对红线、5 步执行流、快慢分流规则与封面/章节全幅底图分工 |
| **`references/editorial-design-rules.md`** | **审美红线规范** | 第 2 步设计图纸 | 规定反圆角卡片堆砌、瑞士 12 列不对称构图、金融三线表、封面/章节全幅底图与内页 3D 点睛分工、截图与摄影图区分原则 |
| **`references/pptd-spec.md`** | **施工图语法字典** | 第 2 步编写蓝图 | 速查 20 套骨架宏字段（含 `cover_split_image`、`chapter_divider`、`bento_asymmetric` 等）以及 V3 第四章 `chrome + layout + connectors` 自由画布写法 |
| **`references/scenarios.md`** | **7 大场景剧本** | 第 2 步定结构 | 合并速查比亚迪 7 大高频办公场景（管理汇报/研发架构/品质 8D/商务企划/经营决策/内部培训/品牌发布）的推荐主题与叙事骨架 |

### 2. 纯 Python 九合一核心引擎（`scripts/byd_ppt.py` + `scripts/core/`）

| 文件路径 | 通俗类比 | 在哪一步出场 | 具体职责 |
| :--- | :--- | :---: | :--- |
| **`scripts/byd_ppt.py`** | **统一总控台 CLI** | 全程 | 提供 9 个离线子命令：`probe-media` / `media` / `compile` / `check` / `screenshot` / `export` / `convert` / `patch` / `style-dna` |
| **`scripts/core/skeleton_expander.py`** | **骨架宏展开器** | 第 2 步 `compile` | 把高层语义 `blueprint.yaml` 编译为标准 `.pptd v2` 原子文件；生成 `$darkBgLight/$darkBg/$darkBgDeep` 动态 135° 渐变背景、KPI 数字/单位双字阶、大标题语义防劈裂断行与数值列右对齐三线表 |
| **`scripts/core/layout_solver.py`** | **V3 自由画布求解器** | 第 2 步 `compile` | 遇到复杂多层泳道/侧边栏架构或复合看板时，自动求解 `chrome: true` + `row/col/grid/box` 弹性坐标，并计算 `connectors` 磁吸正交/平滑/回环连线与避让标签，彻底免去手算坐标 |
| **`scripts/core/schema.py`** | **图纸法务质检** | 第 2~3 步 | 校验 `.pptd` / `.page` 合法性、解析 `$primary` / `$darkBgLight` 等主题颜色令牌、计算 WCAG 对比度，并在 `--level auto` 时自动纠偏数值类型 |
| **`scripts/core/renderer_html.py`** | **1:1 镜像渲染器** | 第 3~4 步 | 将 `.pptd` 像素级还原为纯离线 HTML/SVG（覆盖 40+ 预设形状、多段折线、双轴图、雷达图、目标线与增长桥），供无头 Edge 测高和 `@2x` 截图 |
| **`scripts/core/checker.py`** | **双层质检监理** | 第 3 步 `check` | 结合静态规则 + 无头 Edge 真实字体 DOM 测量，拦截文字溢出（附 `bounds`/`fontSize`）、重叠撞车、单字/双字寡行、低对比度、细条穿字（`ShapePiercingText`）、表格撑爆（`TableOverflow`）、页面空洞与连续同构节奏告警 |
| **`scripts/core/exporter_pptx.py`** | **原生 PPT 总装厂** | 第 5 步 `export` | 纯 Python 逐页组装 100% 原生可编辑 `.pptx`：强制企业标准字体白名单、严格按 `<p:cSld><p:bg>` 顺序写入原生渐变背景、将 66 款图标导出为纯矢量零位图，返回结构化验收回执 |
| **`scripts/core/shape_ooxml.py`** | **底层矢量精雕师** | 第 5 步 `export` | 操作底层 OOXML XML：清零 Office/WPS 默认隐式阴影（`<a:effectRef idx="0">` + 空 `<a:effectLst/>`）、绘制 177 种原生形状、100× 亚像素自定义 SVG 与多段正交折线/平滑贝塞尔箭头、三线表独立单边细线 |
| **`scripts/core/chart_builder.py`** | **双轨原生图表引擎** | 第 5 步 `export` | 生成带内嵌 Excel 数据的原生柱/线/双轴/饼/雷达/散点图，以及原生矢量瀑布图；支持聚焦高亮退灰、`target_line` 目标线、`growth_bridge` 增长桥；剥离 WPS 默认 3D 立体样式并注入扁平圆点标记与隐藏雷达径向杂乱刻度 |
| **`scripts/core/converter_pptx.py`** | **旧 PPT 逆向拆解器** | 第 1 步 `convert` | 把员工上传的既有 `.pptx` 模板逆向还原为 `.pptd v2` 图纸与 `media/` 图片，便于看懂原风格后保真续写或 0 丢字重构美化 |
| **`scripts/core/patch_deck.py`** | **秒级局部手术刀** | 第 5 步 `patch` | 在不重写整套图纸的前提下，支持单页改字（`patch text`）、单元素改坐标/字号/裁切模式（`patch el`）、一键切主题与品牌 VI（`patch theme`，自动联动更新动态渐变背景、`cover_scrim` 蒙版与深浅底 Logo）及快照回滚 |

### 3. 离线公共能力模块（`scripts/shared/`）

| 文件路径 | 通俗类比 | 具体职责 |
| :--- | :--- | :--- |
| **`scripts/shared/media_tools.py`** | **素材侦察与配图官** | 实现 `probe-media`（探测用户本地图片分辨率、宽高比、横竖向与明暗）与 `media --recommend-deck`（内置业务同义词与 `precision/editorial/friendly` 画风分层评分，0 空载秒配整套封面/章节/3D/图标） |
| **`scripts/shared/icons.py`** | **矢量图标仓库管理员** | 管理 66 款离线线性矢量图标，直接输出标准 SVG 路径供预览与原生 OOXML 导出（彻底告别图标转 PNG 模糊） |
| **`scripts/shared/browser_engine.py`** | **离线浏览器驱动** | 自动复用员工本机 Microsoft Edge / Chrome，硬拦截（`abort`）所有 `http://` / `https://` 外网请求，保障纯内网安全 |
| **`scripts/shared/brand_vi.py`** | **7 大品牌 VI 管家** | 管理集团及王朝、海洋、腾势、方程豹、仰望、弗迪 7 大品牌 Opt-In 标准色板与双底色矢量 SVG Logo，按真实 `viewBox` 比例精确右对齐封面右上角 |
| **`scripts/shared/color_extractor.py`** | **离线取色师** | 支持 `style-dna` 与 `auto_palette_from_cover`，离线从参考图或封面图提取主色并派生符合 WCAG-AA 对比度的整套主题色板 |

### 4. 纯离线资产库与质量护栏（`assets/` + `tests/` + `package_skillhub.py`）

| 目录 / 文件 | 规模与内容 | 具体职责 |
| :--- | :--- | :--- |
| **`assets/curated_media/`** | **154 张**无字高清图库 | 52 张 `16:9` 封面底图 + 22 张 `16:9` 章节柔焦纹理 + 32 张 `4:3` 实证配图 + 48 款透明底 3D Cutout |
| **`assets/themes/`** | **16 套**大师主题 + 速览墙 | 含 16 套主题色板配置与 `themes_picker.png` 真实成品速览墙，供用户 0 秒选编号 |
| **`assets/icons/`** | **66 款**离线线性矢量图标 | 覆盖芯片、服务器、电池、趋势、告警、盾牌等高频办公符号，100% 原生矢量导出 |
| **`assets/brands/`** | **7 大品牌**官方 VI | 双底色 SVG Logo，默认关闭（Opt-In），仅在用户指定时开启 |
| **`assets/fonts/`** | **2 款**兜底字体（仅 4 MB） | `12-MiSans.ttf` + `13-Noto-Sans-SC.ttf`，用于 Linux 无头渲染兜底；导出严格遵循企业白名单（`微软雅黑 / 思源黑体 / Arial / Calibri / Segoe UI`） |
| **`package_skillhub.py`** | 发版打包与安全门禁 | 一键生成干净的内部上传 zip（自动排除 `tests/docs/workspace/examples/*.pptx` 并做安全特征正则自检，支持 `--name` 灰度命名） |
| **`tests/`** | 单测 + 流水线 + 10 场景 Eval | `test_unit_and_edge_cases.py`（11 组单测）、`test_core_pipeline.py`（6 步端到端）、`tests/eval/cases/E1~E10` 与 `eval_ooxml_audit.py` 一键机评 |

---

## 四、 V3 相比早期版本最直观的 5 大进化

1. **封面与章节回归“电影感全幅底图”，3D 回归内页点睛**：不再千篇一律“纯色背景 + 右边摆一个 3D 物件”；战略/方案/年度汇报优先用 `cover_split_image`（`covers_16x9`）与 `chapter_divider`（`chapters_16x9` 柔焦光影底图），3D 透明主体点睛 Bento / 3:7 / 封底，层次立竿见影。
2. **自由画布 `layout_solver` + 语义磁吸连线**：画复杂四层架构、跨层监控闭环或左图右表复合看板时，模型只需声明 `row / col / grid` 与 `from: "A@right", to: "B@left"`，坐标和正交/回环折线全由代码精确求解。
3. **100% 纯原生 OOXML 矢量图标与多段折线**：66 款图标与复杂连线彻底告别 PNG 位图，WPS 内放大 400% 依然锐利，且能直接一键换色。
4. **图表叙事 2.0 + WPS 雷达图扁平精修**：原生支持 `target_line` 目标虚线（标题同排零遮挡胶囊）与 `growth_bridge` 增长桥；彻底剥离 WPS 雷达图默认 3D 蓝菱形/红方块与杂乱径向 `0..100` 刻度叠字。
5. **135° 动态渐变背景 + `patch theme` 全套无损联动**：深色页渐变绑定 `$darkBgLight / $darkBg / $darkBgDeep` 动态令牌，后续一键切换腾势/海洋等主题时，封面、章节、封底与蒙版 100% 同步换色不留旧色块。

---

## 五、 常见问题速查（FAQ）

1. **Q：只说一句“帮我做个 Q4 汇报 PPT”，它会胡编数据吗？**  
   **A**：不会。极模糊需求会触发**一次性追问门禁**（问清主题、要点/材料、受众与页数），不连环追问、不编造数据；信息缺失但要求先出框架时，统一显式标注 `[待补充]`。
2. **Q：每套 PPT 都要等视觉模型慢慢审图吗？**  
   **A**：不需要。V3 采用**快慢分流**：纯内置宏 + 离线图库且 `check` 0 报错时走极速快车道直接导出（省 25~40 秒）；只有嵌入了用户未知截图或手写了复杂自由画布时，才对对应单页点射调用 `read_image`（最多精修 1 轮）。
3. **Q：交付后只想改 1 页标题、换 1 张图裁切方式或切个腾势风格，需要整套重做吗？**  
   **A**：不需要。直接走 `patch` 引擎（`patch text` / `patch el` / `patch theme`），其余未改页 100% 锁定不动，`< 1.5 秒` 无损重导出。
