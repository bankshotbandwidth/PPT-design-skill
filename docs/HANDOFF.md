# BYD Enterprise PPT Maker Skill（`byd-ppt-maker`）项目交接文档（HANDOFF）

> **更新日期**：2026-12-13  
> **工作区路径**：`D:\04_个人\PPT制作skill\byd-ppt-maker`（独立 Git 仓库；上层工作区含 `AGENTS.md` 及只读参考仓库 `ppt-master/`、`dsh-workbuddy-ppt/`）  
> **GitHub 仓库（内部 SkillHub 部署源）**：`https://github.com/bankshotbandwidth/PPT-design-skill`（工具绑定始终保持内网 `read_image` + `text2img-drawer`）  
> **本机安装测试目录**：`C:\Users\Administrator\.agents\skills\byd-ppt-maker`（仅在本地适配为 `read_file` + `seedream-5-5`，与 GitHub 仓库严格隔离）

---

## 一、 当前版本分支与发布包总览

| 版本 | Git 位置 | 最新 Commit | SkillHub 上传包 | Skill 名称 | 定位与当前状态 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **V3 视觉与自由画布灰度版（当前研发分支）** | `feat/v3-visual-and-canvas` | `220cfbe`+ | `dist/byd-ppt-maker-v3.zip`（`50.90 MB`） | `byd-ppt-maker-v3` | **已完成全量 E1–E10 双版本 A/B 评测（V3 9 胜 1 平）及 `ISS-021 ~ ISS-023` 全部消缺**，当前保留在灰度分支供内网实测，暂未合并 `main` |
| **V2 正式版（当前主干）** | `main`（Tag `v2.0-stable`） | `94ea99a` | `dist/byd-ppt-maker.zip`（`50.87 MB`） | `byd-ppt-maker` | 线上稳定基线：10/10 机评 100% PASS，含 `ISS-004 ~ ISS-020` 全量瘦身与物理底座修复 |
| **V1 历史归档** | Tag `v1.0-archive` / `v1.0-stable` | `bca40d2` | （历史留底） | `byd-ppt-maker` | 旧版 `main` 冻结标签，便于随时回溯对比 |

---

## 二、 核心架构演进哲学（固化于根目录 `AGENTS.md`）

面向内部桌面智能体主力模型 **`deepseek v4.1 flash 1017`** 及未来 6 个月模型能力外溢，坚持 **「Less Structure, More Intelligence」**：
1. **做减法**：冻结宏膨胀，保持 `SKILL.md` 极简（仅 ~9 KB，V3 相比 V2 仅微增 ~300 字节）；砍掉冷门装饰字体（仅留 2 款 4 MB 兜底字体 + 企业白名单）；常规宏页机检 0 报错走快车道免 VLM 直出。
2. **做加法（Better Harness）**：夯实纯 Python 物理底座（原生 OOXML 矢量、自由画布弹性求解器、语义磁吸连线、135° 动态渐变令牌、WPS 雷达图去 3D 脏标记、双层真实字形硬检、客观 `probe-media` / `media` 物理感官）。

---

## 三、 V3 核心新增能力清单（`ISS-021 ~ ISS-023`）

1. **Phase 1 · 原生矢量与光学微质感（`ISS-021`）**：
   - 66 款离线图标全部升级为纯原生 OOXML `<a:custGeom>` 矢量形状（0 PNG、免浏览器截图、WPS 可直接改色）；
   - 多段正交折线与平滑贝塞尔曲线完整导出原生 `<a:custGeom>` + `<a:headEnd>/<a:tailEnd>` 箭头；
   - 深色封面/章节/封底升级 `135°` 原生微光渐变（`<p:cSld><p:bg><p:bgPr><a:gradFill>` 严格排在 `<p:spTree>` 之前，WPS 100% 正常渲染）；
   - KPI 数字与单位自动双字阶排印、大标题语义均衡防劈裂断行、`checker.py` 补齐双向 `ShapePiercingText` 细条穿字与 `TableOverflow` 表格撑爆检测。
2. **Phase 2 · 自由画布弹性求解器与数据叙事 2.0（`ISS-022`）**：
   - 新增 `scripts/core/layout_solver.py`：支持 `chrome: true` 自动继承页眉/页脚/`so_what`，递归求解 `row / col / grid / box` 与语义磁吸 `connectors`（正交/平滑/回环折线 + 避让标签 + Flash 友好的 `connector_warnings`）；
   - `renderer_html.py` 补齐 40+ OOXML 工程形状及雷达/散点/水平条/堆叠图预览；
   - `chart_builder.py` 新增原生 `target_line`（标题同排零遮挡胶囊）与 `growth_bridge` 增长桥；`table_three_line` 数值列自动右对齐。
3. **全量 E1–E10 A/B 对比实测与消缺（`ISS-023`）**：
   - 隔离跑通 `main` vs `v3` 全部 10 场景（20 份 `.pptx`）：双边 Layer-1 机审 10/10 PASS，V3 凭原生矢量（0→122）、架构拓扑与图表叙事取得 **9 胜 1 平**；
   - 修复实测暴露的 **P0 缺陷**：深色 135° 渐变改为动态令牌 `$darkBgLight / $darkBg / $darkBgDeep`，`patch theme` 自动联动渐变背景、`cover_scrim` 蒙版、存量旧稿迁移与深色渐变封面 Logo 选色；
   - 修复 WPS 雷达图残留 Office 2007 3D 红方块/蓝菱形与径向 `0..100` 刻度叠字（剥离 `style 18/118` -> `2`、显式注入扁平圆点 marker、隐藏径向刻度）；
   - 优化封面/章节全幅氛围底图与正文 3D 点睛分工（战略/汇报/大赛优先 `cover_split_image` + `chapter_divider(image=...)`，3D Cutout 回归内页 Bento / 3:7 / 封底），并修复 `cover_split_image` 深色模式 `$darkAccent` 对比度。

---

## 四、 常用验证、打包与文档入口

- **通俗工作原理与文件全景讲解**：[docs/SKILL_GUIDE.html](SKILL_GUIDE.html)（交互式离线网页） | [docs/SKILL_GUIDE.md](SKILL_GUIDE.md)
- **问题追踪日志**：[docs/ISSUE_FIX_LOG.md](ISSUE_FIX_LOG.md)（已记录 `ISS-001 ~ ISS-023`）
- **Eval 10 场景评测手册**：[docs/EVAL_GUIDE.md](EVAL_GUIDE.md) + `tests/eval/eval_ooxml_audit.py`

```powershell
# 1. 全量单测（11 组）与核心流水线测试（6 步）
python byd-ppt-maker/tests/test_unit_and_edge_cases.py
python byd-ppt-maker/tests/test_core_pipeline.py

# 2. Eval 第一层自动化 OOXML 审计
python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的.pptx或目录>"

# 3. 打包 V3 灰度包 / 正式包
python byd-ppt-maker/package_skillhub.py --name byd-ppt-maker-v3
python byd-ppt-maker/package_skillhub.py
```

---

## 五、 后续合入 `main` 前检查清单
1. 内网使用 `dist/byd-ppt-maker-v3.zip` 灰度实测满意后，将 `feat/v3-visual-and-canvas` 合并至 `main`；
2. 合入 `main` 后运行 `python byd-ppt-maker/package_skillhub.py` 更新正式包 `dist/byd-ppt-maker.zip`，清理临时灰度包 `dist/byd-ppt-maker-v3.zip`，并按 `AGENTS.md` 同步本机安装版（仅本地适配 `read_file` + `seedream-5-5`）。
