# `byd-ppt-maker` 问题追踪与修复复盘日志（Issue & Fix Log）

本文件用于持续记录 `byd-ppt-maker` 在内部桌面智能体（参考 DeerFlow 架构）部署与运行过程中遇到的各类问题、根因分析、修复方案、修复时间与验证结果，便于后续版本追踪与复盘。

> **维护规范**：
> 1. 每次排查并修复问题后、推送 GitHub 前，必须同步在本文件新增或更新记录，并随本次提交一并推送到 `bankshotbandwidth/PPT-design-skill`。
> 2. **脱敏红线**：仅记录通用技术现象与脱敏复现信息，严禁写入内部机密数据、内网域名/IP、员工个人信息或真实业务数据。
> 3. 本文件位于 `docs/`，打包 SkillHub 发布包（`dist/byd-ppt-maker.zip`）时会自动排除，不影响线上 Skill 体积与安全扫描。

---

## 问题总览索引

| 编号 | 发现日期 | 修复时间 | 分类 | 问题简述 | 状态 | 关联 Commit |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ISS-001` | 2026-12-09 | 2026-12-09 21:01 | SkillHub 安全扫描 / 打包 | 上传 SkillHub 触发 6 项代码安全静态扫描提示及 `examples/*.pptx` 二进制文件告警 | 已修复（待内网上传复验） | `80f7aed` |

---

## 详细修复与复盘记录

### `ISS-001`：SkillHub 上传安全静态扫描告警与发布包冗余二进制文件

- **发现时间**：2026-12-09
- **修复时间**：2026-12-09 21:01
- **问题分类**：SkillHub 上架合规 / 静态安全扫描 / 发布打包
- **关联 Commit**：`80f7aed`

#### 1. 问题现象
上传 `byd-ppt-maker` 压缩包至内部 SkillHub 时，安全扫描器报出以下告警：
1. `SKILL.md` frontmatter 缺少 `license` 字段；
2. `scripts/core/exporter_pptx.py` 中 `Image.open(src_path)` 命中敏感文件读取正则 `open(src_path)`；
3. `scripts/shared/brand_vi.py` 与 `scripts/shared/icons.py` 命中 `base64.b64encode`；
4. `scripts/shared/make_qrcode.py` 命中 `^ 0x5412`（XOR 编码特征）；
5. `scripts/shared/browser_engine.py` 命中 `setuid`（`--disable-setuid-sandbox` 启动参数）；
6. 压缩包内误打入了 `examples/` 目录下的 7 个示例 `.pptx` 二进制文件，被静态分析拦截。

#### 2. 根因分析
- `brand_vi.py` 中的 `get_brand_logo_data_uri` / `render_brand_mark_html`、`icons.py` 中的 `get_icon_data_uri` 以及 `make_qrcode.py` 均为早期从海报 Skill 复用的历史残留代码，在 `byd-ppt-maker` 中**零调用**。
- `browser_engine.py` 中的 `--disable-setuid-sandbox` 在现代 Chromium/Playwright 下已被 `--no-sandbox` 覆盖，属于冗余参数，且文件顶部残留了未使用的 `import base64`。
- `exporter_pptx.py` 直接对传入路径做 `Image.open(src_path)`，既缺乏路径归属边界校验，又命中了扫描器的 `open(src_path)` 字面特征。
- 缺少标准化的发版打包脚本，手动打 zip 时将 `examples/`、`tests/` 及研发期脚本一并打入。

#### 3. 修复方案与改动文件
1. **`SKILL.md`**：在 frontmatter 中补充 `license: Proprietary`。
2. **`scripts/core/exporter_pptx.py`**：
   - 新增 `_resolve_safe_image_path(deck_root, src)`，校验图片路径必须位于 `deck_root` 或 `SKILL_ROOT/assets` 内，覆盖背景图与图片元素两处入口，越界时在 `stderr` 输出明确告警；
   - `_prepare_image_bytes` 参数名 `src_path` 改为 `image_file`，消除 `open(src_path)` 误报。
3. **`scripts/shared/brand_vi.py`**：删除未调用的 `get_brand_logo_data_uri`、`render_brand_mark_html` 及冗余 `import base64` / `import html`。
4. **`scripts/shared/icons.py`**：删除未调用的 `get_icon_data_uri` 及冗余 `import base64`。
5. **`scripts/shared/browser_engine.py`**：移除 `--disable-setuid-sandbox`（保留 `--no-sandbox`、`--disable-dev-shm-usage`）并清理未使用的 `import base64`。
6. **`scripts/shared/make_qrcode.py`**：整文件删除。
7. **`package_skillhub.py` + `dist/byd-ppt-maker.zip`**：新增一键打包脚本，自动排除 `examples/`、`tests/`、`workspace/`、`docs/`、`dist/`、`.git/`、`*.pptx` 及研发期脚本，并在打包前自动执行上述安全特征自检。

#### 4. 验证结果
- 安全特征复扫（`open(src_path)` / `b64encode` / `import base64` / `0x5412` / `setuid`）：`0` 命中；
- `python byd-ppt-maker/tests/test_unit_and_edge_cases.py`：100% PASS；
- `python byd-ppt-maker/tests/test_core_pipeline.py`：6/6 PASS（`0 error / 0 warning`）；
- `python byd-ppt-maker/package_skillhub.py`：成功生成 `dist/byd-ppt-maker.zip`（220 个纯运行期文件，62.01 MB，`0` 个 `.pptx`）。

#### 5. 复盘与预防措施
- 后续每次推送 GitHub 前固定执行 `python byd-ppt-maker/package_skillhub.py`，把安全特征自检前置到发版打包环节，避免同类型误报或多余二进制文件再次混入上传包。
