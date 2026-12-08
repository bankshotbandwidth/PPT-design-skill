# BYD Enterprise PPT Maker Skill · 内部部署与桌面智能体集成指南

## 一、 环境依赖清单（纯内网离线可部署）
1. **操作系统**：Windows 10/11（默认自动复用系统自带 `Microsoft Edge`）或 macOS（自动复用 `Edge / Chrome`），**无需下载 200MB Chromium**。
2. **Python 环境**：Python `3.10+`，所需依赖包（内网 PyPI 镜像一键安装）：
   ```powershell
   pip install python-pptx pyyaml lxml Pillow playwright
   ```
3. **离线资产完整性检查**（已全部随仓库打包，零外网 CDN 依赖）：
   - `assets/fonts/`：13 款压缩子集化免费商用开源 `.ttf` 字体（总大小 `21.8 MB`，完整保留 GB2312 6,763 常用汉字与 BYD 业务术语）；
   - `assets/curated_media/`：104 张离线无字精选视觉库（50 张 `16:9` 封面 + 22 张章节过渡图 + 32 张 `4:3` 实证图，涵盖科技商务、清亮温暖与清新插画三大风格）+ `manifest.json` + 5 张速览墙；
   - `assets/brands/`：集团及王朝、海洋、腾势、方程豹、仰望、弗迪 7 大品牌双底色矢量 SVG Logo；
   - `assets/themes/`：12 套大师级主题配置 + `themes_picker.png`。

## 二、 桌面智能体宿主集成（仅需修改 2 处）
1. **拷贝 Skill 目录**：将整个 `byd-ppt-maker/` 目录放入桌面智能体 Skill 扫描目录（如 `~/.agents/skills/byd-ppt-maker`）。
2. **替换 `SKILL.md` 中的宿主工具占位符**：
   - `SKILL_ROOT`：改为客户端实际部署路径；
   - `{{TOOL_VLM_INSPECT}}` → 替换为内部多模态视觉理解工具名（如 `Qwen-VL` / `read_file`）；
   - `{{TOOL_IMAGE_GENERATE}}` → 替换为内部文生图工具名（如 `Qwen-Image 2.1` / `seedream`，日常 95% 场景直接命中 64 张离线精选库，0 生图等待）。

## 三、 安全与合规自检项
- **纯内网断网验证**：`scripts/shared/browser_engine.py` 在 Playwright 渲染层默认拦截 `abort()` 所有 `http://` 与 `https://` 外网请求，并在 `screenshot` JSON 报告中输出 `external_urls_blocked` 字段。
- **跨电脑打开零跑版**：`export` 默认启用系统安全字栈映射（`微软雅黑 + Arial`），确保导出的 `.pptx` 发给任何未安装自定义字体的领导/同事电脑打开均不跑版；如需保留展示字名可加 `--keep-custom-fonts`。
- **数据不出内网**：所有图纸编译、DOM 测高、截图与 `.pptx` 打包 100% 在员工本地执行。

## 四、 上线前回归验收命令
```powershell
python tests/test_core_pipeline.py
python tests/test_unit_and_edge_cases.py
python tests/run_e2e_7scenarios_benchmark.py
```
全部返回 `0` 且 `tests/benchmark_report.json` 中 `all_passed: true` 即满足上线条件。
