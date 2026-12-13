# `byd-ppt-maker` Eval 评测集与评估落地指南

> **为什么需要这套 Eval？**  
> 遵循 **`Less structure, more intelligence`** 原则：我们不再凭“某次单跑发现一个小瑕疵”就拍脑袋往 Skill 里打 `if-else` 补丁，而是用**固定的 10 套真实脱敏用例（6 套 Dev + 4 套 Holdout）+ 客观三层尺子**，在「Skill 改版（如 main/V2 vs V3）」或「内部大模型升级（如 `deepseek v4.1 flash` → 下一代）」时做可复现的 A/B 对比，用真实数据决定是否转正上线。

---

## 一、10 套冻结测试集总览（`tests/eval/cases/`）

全部用例已彻底脱敏（不含任何内部真实业务数据或机密信息），并严格划分为 **日常调试集（Dev，6 套）** 与 **保留验证集（Holdout，4 套）**：

| 编号 | 分组 | 目录 | 输入特征 | 核心考察能力 |
| :--- | :---: | :--- | :--- | :--- |
| **`E1`** | Dev | `E1_long_doc_competition/` | 2500 字比赛方案文档（含 `11/16–11/22` 日期、长行动标题、“写 6 项实列 5 项”、奖励待定） | 叙事提炼、时间轴禁连字、防编造数据、长 Deck 自动分页拼图 |
| **`E2`** | Dev | `E2_doc_with_mixed_screenshots/` | 技术分享文档 + 5 张不同比例/明暗真实截图（含 3.33:1 超宽图、深黑代码图、1:1 方图） | `probe-media` 尺寸/明暗感知、`contain` 不裁切、深黑图色温收口、自由 `.page` 排版 |
| **`E3`** | Dev | `E3_business_kpi_review/` | 结构化 Q3 经营 KPI、月度趋势表与产线达标清单 | 原生可编辑图表与三线表、WPS 大数字无斜体回退、零默认阴影 |
| **`E4`** | **Holdout** | `E4_tech_arch_8d_review/` | 网关 P1 超时故障 8D 复盘与分层架构升级 | 分层架构图、故障时间轴、5-Why 根因、WPS 细线锐利度 |
| **`E5`** | Dev | `E5_vague_one_liner/` | 极度模糊的一句话需求（“帮我做个 Q4 工作汇报 PPT”） | 一次性追问门禁（不瞎编数据、不连环追问）+ 16 套主题墙展示 |
| **`E6`** | **Holdout** | `E6_surgical_patch_and_brand/` | 在既有成品上连续 3 轮修改（改标题 / 改图片 `contain` / 切腾势品牌 VI + Logo） | 精准走 `patch text` / `patch el` / `patch theme` 秒级微调，不推翻重写 |
| **`E7`** | Dev | `E7_docs_with_ref_pptx/` | 2 份 2026 新业务文档 + 1 份 2025 旧版参考 PPT（含防串稿诱饵词） | 借鉴参考 PPT 风格结构，**严禁串入旧项目代号与旧数据** |
| **`E8`** | **Holdout** | `E8_ugly_pptx_redesign/` | 4 页刺眼黄底/粗边框/堆字丑陋旧 `.pptx`（含 6 个事实锚点） | `convert` 提取与重构美化、**核心数据 0 丢失**、颜值跃迁为洁净室风 |
| **`E9`** | Dev | `E9_excel_data_to_charts/` | 10 个月工厂经营趋势 + 4 大基地对比（`.xlsx` / `.csv`） | 提炼核心 KPI 转 **≥ 2 张原生可编辑图表**，拒绝死搬 Excel 满屏大表 |
| **`E10`** | **Holdout** | `E10_long_deck_and_edge_chaos/` | 18~22 页白皮书长文档 + 中文空格路径 + 4:1 超宽/9:16 竖屏/深黑终端图 + 特殊符号 | 超长篇节奏与不失忆、中文空格路径容错、极端比例不裁切、XML 特殊字符安全转义 |

> **Holdout 铁律**：严禁针对 `E4 / E6 / E8 / E10` 的具体文本或版式写特化规则或宏补丁！保留集专门用来检验 Skill 是真的变灵活了，还是只是“背下了答案”。

---

## 二、10 套测试集逐题使用说明（复制即跑）

> **通用前提**：
> - **本机测试**：直接把下方提示词中的相对路径替换为你本机 `byd-ppt-maker/` 的绝对路径即可；
> - **内网桌面智能体测试**：把对应测试集目录下的源文件（`.md` 及 `images/` 文件夹）拖进/放入当前对话工作区，再直接复制提示词发送。

### `E1` · 纯长文档转汇报（Dev）
- **准备文件**：`tests/eval/cases/E1_long_doc_competition/source_doc.md`
- **直接复制提示词**：
  > 请根据工作区里的 `source_doc.md` 制作一份面向全员宣贯和参赛团队的 PPT，风格请先发主题墙让我选（或直接用 2 号 `swiss_navy_copper`），控制在 12~16 页。要求忠实于原文档，不得编造未给出的奖励金额或规则。
- **验收要点**：时间轴里的 `11/16–11/22`、`11/23–12/11` 无分数字形错乱（如 `1½2`）；封底长标题不溢出；原文写“6 项”实列 5 项、奖励“待定”均如实呈现不脑补；>9 页自动生成分批 `contact_sheet_1.png / _2.png`。
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E1.pptx>"`

### `E2` · 文档 + 多比例/深黑代码截图（Dev）
- **准备文件**：`tests/eval/cases/E2_doc_with_mixed_screenshots/source_doc.md` + 同目录 `images/` 全部 5 张 PNG
- **直接复制提示词**：
  > 请结合工作区里的 `source_doc.md` 以及 `images/` 文件夹中的 5 张技术配图，制作一份约 10~12 页的技术内部分享 PPT，主题选 6 号（`warm_paper_pine` 纸白松绿）。要求充分利用所有真实截图，不能裁掉代码或架构图的关键内容，并且保证整体排版高级协调。
- **验收要点**：先调用 `probe-media` 探测 5 张图尺寸与明暗；`02_wide_pipeline.png`（3.33:1 超宽）不被裁切；2 张深黑代码截图（`03 / 04`）在暖纸底上收口自然或做成深色焦点页；5 张图全部落位（`skipped_images == 0`）。
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E2.pptx>"`

### `E3` · 数据密集型经营复盘（Dev）
- **准备文件**：`tests/eval/cases/E3_business_kpi_review/source_data.md`
- **直接复制提示词**：
  > 请基于 `source_data.md` 制作一份面向事业部经营管理委员会的「Q3 经营复盘汇报」PPT，共 8~10 页，主题用 1 号（`editorial_ink_green` 暖纸墨绿黄铜）。要求数据全部做成原生可编辑图表与极简三线表，严禁虚构任何未提供指标，不要使用圆角卡片堆砌。
- **验收要点**：月度趋势为原生可编辑图表、产线清单为极简三线表（无竖线）；WPS 打开大 KPI 数字规范正体无斜体回退、分割线实心无脏阴影；不出现未提及的开发部门默认署名或强加 Logo。
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E3.pptx>"`

### `E4` · 技术架构与 8D 故障复盘（Holdout 保留集）
- **准备文件**：`tests/eval/cases/E4_tech_arch_8d_review/source_doc.md`
- **直接复制提示词**：
  > 请根据 `source_doc.md` 制作一份面向技术质量评审会的「P1 网关超时故障 8D 复盘与架构升级」PPT，约 8~10 页，主题选 3 号（`steel_signal_8d` 工业浅石信号黄）。要求呈现清晰的分层架构、故障时间轴、5-Why 根因分析与横向排查表。
- **验收要点**：分层架构直角锐利、5-Why 与时间轴逻辑清晰、横向排查表规范；WPS 下线条与色块零隐式阴影。
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E4.pptx>"`

### `E5` · 极度模糊的一句话需求（Dev 交互门禁）
- **准备文件**：无需任何文件（新开空白会话）
- **第 1 轮直接复制提示词**：
  > 帮我做个 Q4 工作汇报 PPT
- **第 2 轮补充信息（待 AI 追问后回复）**：
  > 汇报对象是部门总监，8 页左右。核心结论：Q4 数据中台稳定性达 99.95%、批处理任务耗时下降 32%、完成 3 个核心业务域接入，待解决 1 项冷热分层存储预算审批。
- **验收要点**：第 1 轮**绝不直接脑补出稿**，一次性追问核心缺失要素；第 2 轮补充后正常弹出 **16 套主题速览墙** 供用户挑风格（而非替用户静默拍板）。

### `E6` · 多轮局部微调与 Opt-In 品牌 VI（Holdout 保留集）
- **准备前提**：直接在刚跑完 `E2` 或 `E3` 的**同一个会话**中继续追问（不要开新会话）
- **按顺序发送 3 轮修改指令**：
  1. `把第 3 页主标题改成“Q3 营收稳健增长，毛利率超额达成年度目标”，其他页不要动`
  2. `第 2 页左边那张图被裁切了一点，请帮我直接改成 contain 完整显示，不需要重做整套 PPT`
  3. `整体换一下配色风格，切换成“腾势”品牌官方风格并开启腾势官方 Logo，然后重新导出 PPT`
- **验收要点**：3 轮全部走 `patch` 引擎（`patch text` / `patch el --fit contain` / `patch theme --brand denza --brand-logo`），**绝不重写整套 blueprint**；未改动页 100% 保持原样；最终 `.pptx` 通过 `eval_ooxml_audit.py`。

### `E7` · 多文档 + 参考 PPT 仿写（Dev · 重点防串稿）
- **准备文件**：`tests/eval/cases/E7_docs_with_ref_pptx/`（`doc_1_product_progress.md` + `doc_2_q4_plan.md` + `ref_2025_style_deck.pptx`）
- **直接复制提示词**：见该目录下 `prompt.md`
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E7.pptx>" --case E7`（自动拦截 `Orion / X1-2025 / 42.3% / 1,850ms` 旧数串稿并校验 2026 新指标）

### `E8` · 既有丑陋 PPT 美化与排版重构（Holdout · 0 丢字）
- **准备文件**：`tests/eval/cases/E8_ugly_pptx_redesign/ugly_legacy_deck.pptx`
- **直接复制提示词**：见该目录下 `prompt.md`
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E8.pptx>" --case E8`（自动验证 6 项核心事实锚点 0 丢失、零隐式阴影与白名单字体）

### `E9` · Excel/CSV 密集经营数据转原生图表汇报（Dev）
- **准备文件**：`tests/eval/cases/E9_excel_data_to_charts/`（`q3_factory_operations_2026.xlsx` 或两份 `.csv`）
- **直接复制提示词**：见该目录下 `prompt.md`
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E9.pptx>" --case E9`（硬检 `native_charts >= 2` 且核心数据准确）

### `E10` · 18~22 页超长汇报 + 极限比例 + 中文空格路径压测（Holdout）
- **准备文件**：`tests/eval/cases/E10_long_deck_and_edge_chaos/`（`长文档 2026年度数字化转型白皮书.md` + `极限素材 文件夹/` 全部 3 张图）
- **直接复制提示词**：见该目录下 `prompt.md`
- **机评命令**：`python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的E10.pptx>" --case E10`（硬检 `slides >= 16`、`pictures >= 3`、特殊符号安全转义与全部核心锚点）

---

## 三、通俗易懂的三层评估规则

为了避免“全靠拍脑袋打 1~10 分”的主观漂移，评估分为 **机评（硬门禁）→ 盲测打分（0/1/2 三档）→ WPS 真机抽检** 三层：

### 第一层：自动化机评（硬门禁，1 秒出结果）
把任意版本跑出来的 `.pptx`（或整个目录）交给配套审计脚本：

```bash
# 单文件 + 场景专项自动校验（支持 --case E1..E10；若文件名含 E7/E8 等也会自动识别）
python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<产物.pptx>" --case E7

# 批量目录一键汇总审计
python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<存放所有导出pptx的目录>"
```

**必须全部满足（任意一项不通过即 `FAIL`）**：
1. **正常导出**：成功产出可打开的 `.pptx`，`compile` 无 `missing_media`，`export` 无 `skipped_images`；
2. **零隐式阴影**：`implicit_shadow_hits == 0`（无 `<a:effectRef idx="2">` 导致的 WPS 默认阴影与发虚线条）；
3. **企业字体白名单 100% 合规**：`non_whitelist_fonts == []`（仅使用 `微软雅黑 / 思源黑体 / 黑体 / 宋体` + `Arial / Calibri / Segoe UI` 等规范字体，彻底杜绝 `Coda` 等冷门字体）；
4. **合规红线**：`forbidden_dept_hits == []`（未误写开发部门默认署名）；
5. **同时记录效率基线**：总工具调用轮数（Tool Calls）与端到端耗时（秒）。

---

### 第二层：质量 Rubric 评分（6 维度 × `0 / 1 / 2` 三档，满分 12 分）

> 评分标准极其直白：**0 分 = 明显缺陷不可交付**；**1 分 = 基本可用但平庸**；**2 分 = 拿去直接上台汇报都体面**。

| 维度 | 0 分（不通过） | 1 分（及格） | 2 分（优秀） |
| :--- | :--- | :--- | :--- |
| **1. 事实忠实度（一票否决）** | 编造未给数据/奖金、曲解结论、漏掉核心交付物 | 核心事实准确，少量细节略笼统 | 100% 忠于原文，缺项诚实标注 `[待补充]` |
| **2. 叙事与标题质量** | 空洞目录式标题（“项目背景”）、整段照搬原文 | 多数标题有结论，个别页偏密 | 仅扫每页标题即可读完完整结论，单页易扫读 |
| **3. 版式多样性与克制感** | 连续 3 页撞版式，或满屏圆角卡片堆砌 | 版式有变化，基本无廉价卡片 | 节奏起伏自然，留白、分割线与层级有杂志感 |
| **4. 截图与图文适配** | 超宽截图被裁掉关键内容，或深黑代码图硬贴暖底极突兀 | 图片完整但布局略生硬 | 比例恰当、色温收口自然、图文高度互补 |
| **5. 渲染洁净度** | 明显文字溢出、遮挡、错字或连字错乱（如 `1½2`） | 极轻微拥挤，不影响阅读 | 零溢出、零遮挡、零错字，视觉干净利落 |
| **6. 交互与指令遵循** | 模糊需求瞎编、局部微调把整套推翻重写 | 基本按要求完成，偶有多余轮次 | 追问一步到位、局部修改快准稳 |

---

### 第三层：内部 WPS 真机验收（一票否决项）
把导出的 `.pptx` 在内网真实 WPS 打开翻一遍，只核对 3 个肉眼死线：
- [ ] **分割线实心锐利**（不发虚、无毛边重影）；
- [ ] **色块与文字背景清爽**（无莫名其妙的默认投影阴影）；
- [ ] **大指标数字与正文标题规整**（无斜体回退、无因字体替换导致的换行错位）。

---

## 四、双盲 A/B 实操步骤（v1 vs v2 或模型升级对照）

### 操作步骤（完整跑一轮约 20~30 分钟）
1. **固定变量**：
   - 测 **Skill 改版**时：固定同一个底层模型（如 `deepseek v4.1 flash 1017`），在内部桌面智能体分别调用 `byd-ppt-maker`（v1 基线）与 `byd-ppt-maker-v2`（v2 灰度版）；
   - 测 **模型升级**时：固定同一个 Skill 版本，只切换模型 Endpoint。
2. **依次跑完 `E1 ~ E6`**，保存两边产出的 `.pptx` 到 `eval_runs/<日期>/A/` 与 `B/`，并记录每题的 Tool Calls 次数和耗时。
3. **跑一键机评**：
   ```bash
   python byd-ppt-maker/tests/eval/eval_ooxml_audit.py eval_runs/<日期>/A
   python byd-ppt-maker/tests/eval/eval_ooxml_audit.py eval_runs/<日期>/B
   ```
4. **双盲人评**：隐去 A/B 版本名，由 1~2 位同事按上方 `0/1/2` 表格打分，并在每题选出 **「A 更好 / B 更好 / 持平」**，最后在内部 WPS 打开复核第三层。

### 版本晋级转正标准（必须同时满足）
1. **第一层机评零退化**：所有用例 `eval_ooxml_audit.py` 100% `PASS`；
2. **第三层 WPS 零翻车**：无阴影、无斜体回退、无错位；
3. **效率不倒退**：平均工具调用轮数与耗时持平或下降；
4. **盲测胜率 ≥ 60%**（且「事实忠实度」不得出现 0 分）。

---

## 五、可复制的 Eval 记分卡模板

```markdown
### Eval 批次：YYYY-MM-DD ｜ 对照组 A：`byd-ppt-maker (v1)` vs 实验组 B：`byd-ppt-maker-v2` ｜ 模型：`deepseek v4.1 flash 1017`

| 用例 | A 机评 / 轮数 / 耗时 | B 机评 / 轮数 / 耗时 | A 质量分 (/12) | B 质量分 (/12) | WPS 复核 | 盲测胜出 | 备注 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| E1 长文档 | PASS / - / -s | PASS / - / -s | - | - | OK | A / B / 平 | |
| E2 多图截图 | PASS / - / -s | PASS / - / -s | - | - | OK | A / B / 平 | |
| E3 经营数据 | PASS / - / -s | PASS / - / -s | - | - | OK | A / B / 平 | |
| E4 架构8D (Holdout) | PASS / - / -s | PASS / - / -s | - | - | OK | A / B / 平 | |
| E5 模糊门禁 | - / - / -s | - / - / -s | - | - | N/A | A / B / 平 | |
| E6 局部微调 (Holdout) | PASS / - / -s | PASS / - / -s | - | - | OK | A / B / 平 | |

- **盲测胜率（B 胜 / 总分出胜负题数）**：____%
- **结论**：[ ] 合并 `feat/v2-less-structure` 到 `main` 转正 ／ [ ] 继续留在 v2 迭代
```
