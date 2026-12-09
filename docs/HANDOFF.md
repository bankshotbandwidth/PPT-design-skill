# BYD Enterprise PPT Maker Skill（`byd-ppt-maker`）项目交接文档（HANDOFF）

> **更新日期**：2026-12-10  
> **当前工作区路径**：`D:\04_个人\PPT制作skill\byd-ppt-maker`（独立 Git 仓库；根目录另有 `AGENTS.md` 及只读参考仓库 `ppt-master/`、`dsh-workbuddy-ppt/`）  
> **本机模拟测试安装路径**：`C:\Users\Administrator\.agents\skills\byd-ppt-maker`（已部署 v2 灰度版，仅在本地将工具替换为内置多模态 `read_file` + 即梦生图 MCP `seedream-5-5`，与仓库完全隔离）  
> **GitHub 仓库（公司内部 SkillHub 部署源）**：`https://github.com/bankshotbandwidth/PPT-design-skill`（工具绑定始终为内部 `multimodal_understanding` + `text2img-drawer`）

---

## 一、 双版本并行状态与分支总览（可直接内网 A/B 实测）

当前仓库采用 **v1 稳态基线 + v2 轻量灵活架构并行灰度** 策略，互不冲突：

| 版本 | Git 位置 | 最新 Commit | SkillHub 上传包 | Skill 名称 | 定位 |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **v1 稳态基线** | `main` / Tag `v1.0-stable` | `bca40d2` | `dist/byd-ppt-maker.zip`（`62.01 MB`） | `byd-ppt-maker` | 已修复安全扫描、渲染连字、分页拼图、WPS 去隐式阴影、企业字体白名单、`probe-media`/`media` CLI，已冻结 |
| **v2 并行灰度版** | `feat/v2-less-structure` | `24959e1` | `dist/byd-ppt-maker-v2.zip`（`51.47 MB`） | `byd-ppt-maker-v2` | 在 v1 基础上落地架构级减法（清 11 款死字体、`SKILL.md` 与场景速查瘦身）+ Harness 加法（`check` 带坐标字号、`compile` 媒体回执、`patch el`）+ 6 套脱敏 Eval |

---

## 二、 核心架构演进哲学（已固化至根目录 `AGENTS.md`）

针对内部桌面智能体（参考 DeerFlow 架构，主力模型 **`deepseek v4.1 flash 1017`**）并面向未来 6 个月模型外溢能力，确立 **「Less structure, more intelligence」** 演进原则：

1. **黄金判据**：准备改动前先问——*「6 个月后模型再强一档，这个问题会自己消失，还是依然存在？」*
   - 模型变强依然存在的（WPS 渲染失真、字体缺字、截图糊掉、接口不透明）→ **修物理底座（Better Harness）**；
   - 为今天模型短板打的 `if-else` / 宏特化补丁 / 强制微操清单 → **坚决克制**。
2. **做减法**：冻结 `skeleton_expander.py`（2,751 行）膨胀，明确宏只是快捷起点，复杂/多图/超宽截图页鼓励直接用 `.page` 7 大原子元素；保留 **16 套主题速览墙**用户选择权；砍掉 11 款冷门装饰字体（如 `Coda`、`得意黑`、`阿里妈妈数黑体` 等）与默认阴影/花哨特效；禁读 32KB `manifest.json`。
3. **做加法**：
   - **WPS 与预览 100% 所见即所得**：OOXML 显式清零 `<a:effectRef idx="0">` 与空 `<a:effectLst/>`、实线显式 `<a:prstDash val="solid"/>`；字体采用**企业标准白名单制**（中文：`微软雅黑 / 思源黑体 / 黑体 / 宋体`；英文数字：`Arial / Calibri / Segoe UI` 等）；HTML 渲染全局禁用 OpenType 分数连字（`font-variant-ligatures: none`）。
   - **补齐物理感官与显微工具**：`probe-media`（探测用户图片尺寸/宽高比/明暗）、`media`（按需检索 154 张离线图库）、超过 9 页自动分页的 `contact_sheet_1.png / _2.png`、`compile` / `export` 结构化回执、`check` 溢出附带 `[bounds, fontSize]`、`patch el` 单元素微调。
   - **Eval 驱动迭代**：用 6 套脱敏回归集 + 三层评估规则替代个案打补丁。

---

## 三、 当前完整工具链与核心资产（v2 状态）

1. **纯 Python 九合一 CLI（`scripts/byd_ppt.py`）**：
   - `probe-media`：探测本地用户图片分辨率、宽高比、横竖方向与明暗均值；
   - `media`：离线关键词/分类检索 154 张精选图库 Top-N（替代整读 32KB `manifest.json`）；
   - `compile`：编译 `blueprint.yaml` → `.pptd v2`，返回 `pages / theme_id / copied_media / missing_media`；
   - `check`：Layer 1 静态规范 + Layer 2 无头浏览器真实字形 DOM 检测（`TextOverflow` / `ChineseOrphanWrap` 附带当前 `bounds` 与 `fontSize`）；
   - `screenshot`：渲染 `@2x` 单页 PNG + ≤9 页单张 / >9 页自动每 9 页分页的 `contact_sheet_1.png, _2.png...`；
   - `export`：导出 100% 原生可编辑 `.pptx`（零隐式阴影、实心线条、企业字体白名单），返回 `pages / media_count / skipped_images / fonts`；
   - `convert`：既有 `.pptx` 反向解析为 `.pptd v2`；
   - `patch`：支持 `text` / `el`（改单元素 `bounds / fontSize / fit / fill`）/ `theme` / `delete` / `rollback`；
   - `style-dna`：离线提取参考图风格 DNA。
2. **精简离线资产**：
   - `assets/curated_media/`：154 张无字离线图库（52 封面 + 22 章节 + 32 实证 + 48 透明底 3D 主体）；
   - `assets/themes/`：16 套主题母版 + `themes_picker.png` 真实成品速览墙；
   - `assets/fonts/`：已精简至 2 款 Linux 无头兜底字体（`13-Noto-Sans-SC.ttf`、`12-MiSans.ttf`，共 4 MB）；
   - `assets/brands/`：7 大品牌 Opt-In 官方 VI；
   - `references/`：`editorial-design-rules.md`（含截图与摄影素材区分原则）、`pptd-spec.md`（补齐全部 14 套基础宏 + 6 套高阶宏字段速查）、`scenarios.md`（7 大场景单页合并速查表）。
3. **研发与评测配套文档（位于 `docs/` & `tests/`，打包 SkillHub 时自动排除）**：
   - 问题追踪与复盘日志：[docs/ISSUE_FIX_LOG.md](ISSUE_FIX_LOG.md)（已记录 `ISS-001` ~ `ISS-004`）；
   - Eval 评测集与三层评估手册：[docs/EVAL_GUIDE.md](EVAL_GUIDE.md) + `tests/eval/cases/E1~E6` + 一键机评脚本 `tests/eval/eval_ooxml_audit.py`；
   - 一键干净打包脚本：`package_skillhub.py`（支持 `--name byd-ppt-maker-v2` 并行灰度打包，自动排除 `examples/`、`tests/`、`workspace/`、`docs/`、`dist/`、`.git/`、`*.pptx` 及研发脚本，并内置安全特征自检）。

---

## 四、 常用验证、打包与 Eval 命令

```powershell
# 1. 单元测试与核心 6 步流水线测试
python byd-ppt-maker/tests/test_unit_and_edge_cases.py
python byd-ppt-maker/tests/test_core_pipeline.py

# 2. Eval 第一层自动化 OOXML 机评（1 秒检查阴影/字体白名单/原生元素/红线）
python byd-ppt-maker/tests/eval/eval_ooxml_audit.py "<导出的.pptx或目录>"

# 3. 构建 SkillHub 干净上传包（正式版 / v2 并行灰度版）
python byd-ppt-maker/package_skillhub.py
python byd-ppt-maker/package_skillhub.py --name byd-ppt-maker-v2
```

---

## 五、 本阶段核心提交记录（2026-12-09 ~ 2026-12-10）

| 分支 / Tag | Commit | 变更摘要 |
| :--- | :---: | :--- |
| `main` | `80f7aed` | **`ISS-001`**：修复 SkillHub 6 项代码安全扫描告警（补 `license`、路径边界校验、去未使用 `base64`/`make_qrcode.py`/`--disable-setuid-sandbox`），新增 `package_skillhub.py` |
| `main` | `8626a6d` | 新增 `docs/ISSUE_FIX_LOG.md` 持续追踪问题与复盘 |
| `main` | `b342d47` / `4ee0a46` | **`ISS-002`**：禁用 CSS 分数连字、>9 页自动分页 `contact_sheet`、`export` 结构化回执、补齐 14 套基础宏 YAML 字段速查、新增截图/摄影素材区分品味原则 |
| `main` (`v1.0-stable`) | `bca40d2` | **`ISS-003`**：OOXML 彻底清零 WPS 默认隐式阴影与虚线、企业标准字体白名单（彻底移除 `Coda` 等冷门字体）、新增 `probe-media` 与 `media` CLI；冻结为 `v1.0-stable` |
| `feat/v2-less-structure` | `a3ce157` | **`ISS-004`**：删 11 款冷门字体减重 10.5 MB、瘦身 `SKILL.md` 与 7 合 1 `scenarios.md`、`check` 带坐标字号、`compile` 媒体回执、新增 `patch el` 与 `--name` 并行灰度打包 |
| `feat/v2-less-structure` | `b78cfff` / `24959e1` | 新增 6 套脱敏 Eval 测试集（`E1~E6`）、一键 OOXML 机评脚本 `eval_ooxml_audit.py` 与含逐题复制即跑说明的 `docs/EVAL_GUIDE.md` |

---

## 六、 下一步交接建议

1. **立即实测对比**：在本机（已安装 v2 + `read_file` + `seedream-5-5`）及内网桌面智能体（同时上传 `v1.0-stable` 的 `byd-ppt-maker.zip` 与 `feat/v2-less-structure` 的 `byd-ppt-maker-v2.zip`）上，按 `docs/EVAL_GUIDE.md` 跑完 `E1 ~ E6` 做双盲 A/B 对比。
2. **达标转正**：当 v2 满足 `EVAL_GUIDE.md` 晋级红线（机评 100% PASS、WPS 零翻车、效率不倒退、盲测胜率 ≥ 60%），将 `feat/v2-less-structure` 合并至 `main` 并用 `python byd-ppt-maker/package_skillhub.py` 重新打出正式版 `dist/byd-ppt-maker.zip` 推送上线。
3. **持续坚守红线**：任何推送 GitHub 前必须①严格脱敏防泄密、②同步更新 `docs/ISSUE_FIX_LOG.md`、③重新打包干净 zip 并确认不将本机模拟工具（`read_file`/`seedream-5-5`）误推覆盖 GitHub 发行版。
