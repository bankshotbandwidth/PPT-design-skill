# BYD Enterprise PPT Maker Skill（V4.1）· 内部部署与桌面智能体集成指南

研发测试与离线制稿分开部署。要运行 1017，请拉取完整仓库，参阅 [新电脑启动说明](../README.md) 和 [模型配置](DeepSeek-1017-Eval.md)。仅安装以下部署包无法运行研发测试。

## 一、 环境依赖清单（纯内网离线可部署）
1. **操作系统**：Windows 10/11（默认自动复用系统自带 `Microsoft Edge`）或 macOS / Linux（自动复用 `Edge / Chrome`），**无需下载 200MB Chromium**。
2. **Python 环境**：Python `3.10+`，所需依赖包（内网 PyPI 镜像一键安装）：
   ```powershell
   pip install python-pptx pyyaml lxml Pillow playwright
   ```
3. **离线资产完整性检查**（已全部随发布包打包，零外网 CDN 依赖）：
   - `assets/curated_media/`：**154 张**离线无字精选视觉库（52 张 `16:9` 封面底图 + 22 张 `16:9` 章节柔焦纹理 + 32 张 `4:3` 实证图 + 48 款透明底 3D Cutout）+ `manifest.json`；
   - `assets/icons/`：**66 款**离线线性矢量图标（100% 原生 OOXML 矢量导出，零位图）；
   - `assets/themes/`：**16 套**大师级主题配置 + `themes_picker.png` 真实成品速览墙；
   - `assets/brands/`：集团及王朝、海洋、腾势、方程豹、仰望、弗迪 **7 大品牌**双底色矢量 SVG Logo（默认 Opt-In 关闭）；
   - `assets/fonts/`：已瘦身精简为 **2 款 Linux 无头兜底字体**（`12-MiSans.ttf` + `13-Noto-Sans-SC.ttf`，共 `4 MB`）；导出 `.pptx` 严格遵循企业标准字体白名单（中文 `微软雅黑 / 思源黑体`，英文数字 `Arial / Calibri / Segoe UI`）。

---

## 二、 内部 SkillHub 打包与桌面智能体接入

### 1. 构建干净的 SkillHub 上传包
运行内置打包脚本，自动排除 `tests/`、`docs/`、`examples/`、`workspace/`、`dist/`、`.git/`、`*.pptx` 及研发辅助脚本，并执行发版前安全特征正则自检：
```powershell
# 正式主干包 -> dist/byd-ppt-maker.zip
python package_skillhub.py

# V3 并行灰度包 -> dist/byd-ppt-maker-v3.zip（自动将包内 SKILL.md 的 name 改为 byd-ppt-maker-v3）
python package_skillhub.py --name byd-ppt-maker-v3
```

### 2. 桌面智能体接入与内置工具绑定
- 将解压后的 Skill 目录放入桌面智能体 Skill 目录（如 `~/.agents/skills/byd-ppt-maker`），`SKILL.md` 自动以自身所在目录作为 `SKILL_ROOT`。
- **内网工具绑定**（GitHub 源码与 `dist/*.zip` 已默认对齐内网环境，严禁混入本机测试工具名）：
  - **多模态视觉复查（按需点射）**：`read_image`（常规宏页走快车道免调用，仅用户截图或复杂自由画布单页点射，`Max Retry <= 1`）；
  - **可选实时文生图**：`text2img-drawer`（日常 95%+ 场景由 154 张离线库秒配，工具失败自动回退离线库不阻塞导出）。

---

## 三、 安全与 WPS 兼容性自检项
- **纯内网断网验证**：`scripts/shared/browser_engine.py` 在 Playwright 渲染层硬拦截（`abort()`）所有 `http://` 与 `https://` 外网请求，并在 `screenshot` JSON 回执中输出 `external_urls_blocked`。
- **WPS 所见即所得**：OOXML 导出显式清零 Office 默认隐式阴影（`<a:effectRef idx="0">` + 空 `<a:effectLst/>`），剥离雷达图/折线图默认 3D 立体样式（`<c:style val="2"/>`）并隐藏雷达径向杂乱刻度，确保跨电脑打开零跑版、零脏影。
- **数据不出内网**：所有图纸编译、DOM 测高、截图与 `.pptx` 导出 100% 在员工本地执行。

---

## 四、 上线前回归验收命令
```powershell
# 1. 全量单元测试与边界用例（11 组，含防 WPS 文件锁自动分目录）
python tests/test_unit_and_edge_cases.py

# 2. 核心 6 步端到端流水线测试
python tests/test_core_pipeline.py

# 3. 10 场景 OOXML 自动化审计（验证任意产出 .pptx）
python tests/eval/eval_ooxml_audit.py "<导出的.pptx或目录>"
```
全部返回 `0` 即满足内网上线与灰度验收条件。
