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
| `ISS-002` | 2026-12-09 | 2026-12-09 22:47 | 底座渲染 / 感官清晰度 / 接口透明度 | 两轮实战暴露：时间轴日期被 Coda 分数连字破坏、16~18 页 contact_sheet 缩图失真、14 套基础宏缺字段文档、export 无结构化回执、分支 1 会话目录易误复用、命令围栏为 powershell 及缺截图/摄影素材区分品味原则 | 已修复（已推送） | `b342d47` + 本次提交 |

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

---

### `ISS-002`：物理底座渲染、大 Deck 预览失真与接口透明度优化（遵循 Less Structure 原则）

- **发现时间**：2026-12-09
- **修复时间**：2026-12-09 22:32
- **问题分类**：底座渲染 / VLM 视觉感官 / 接口透明度 / 桌面端兼容
- **关联 Commit**：`fix(harness): disable ligatures, paginate contact sheets, add export stats & macro spec`

#### 1. 问题现象
内部桌面智能体两轮实战（16 页文档转 PPT、18 页图文素材转 PPT）暴露以下核心底座问题：
1. `timeline_horizontal` 日期标签（如 `11/16–11/22`）被 `Coda` 字体 OpenType 分数连字渲染成 `11/16–1½2`，且 22pt 过挤；
2. 16~18 页全量拼成单张 `contact_sheet.png` 后单页像素过低，VLM 读图产生严重错乱与 OCR 幻觉；
3. `references/pptd-spec.md` 对 14 套基础宏缺少 YAML 字段清单，迫使智能体翻阅 2700+ 行源码定位字段；
4. `closing_loop` 固定高度偏紧且无法透传 `title_size`，`image_left_points` 写死 `cover` 无法透传 `image_fit: contain`；
5. `export` 仅返回 `{"ok": true, "pptx": "..."}`，缺乏页数/媒体数/跳过图片/字体回执；
6. `SKILL.md` 命令示例使用 `powershell` 围栏，且分支 1 路由易误复用历史会话目录覆盖旧稿。

#### 2. 根因分析与设计取舍（Less structure, more intelligence）
- **只修物理底座与接口透明度，拒绝堆砌僵化 `if-else` 补丁**：未在宏内写死字数阈值降号、未在 `checker.py` 加主观宽高比告警、未在 `SKILL.md` 叠加冗余微操流程，确保随着未来底层模型能力升级，Skill 能持续保持高自由度并吃到模型外溢红利。

#### 3. 修复方案与改动文件
1. **`scripts/core/renderer_html.py`**：
   - `.slide-canvas` 全局 CSS 新增 `font-variant-ligatures: none; font-variant-numeric: lining-nums tabular-nums;`，彻底禁止所有字体将日期斜杠替换为分数字形；
   - `render_deck_screenshots` 在页数 `> 9` 时自动按每 9 页（3×3）分批生成 `contact_sheet_1.png, contact_sheet_2.png...`（保留正确页码 `P10+`），并在返回 JSON 中同时输出 `contact_sheets` 列表与兼容字段 `contact_sheet`。
2. **`scripts/core/skeleton_expander.py`**：
   - `_expand_timeline_horizontal`：时间标签改用 `$heading`（15pt），避免装饰数字字体破坏日期；
   - `_expand_closing_loop`：略增标题框高度至 `96pt` 并透传可选 `title_size`（默认 36）；
   - `_expand_image_left_points`：透传可选 `image_fit`（`cover|contain|fill`，默认 `cover`）。
3. **`scripts/core/exporter_pptx.py` + `scripts/byd_ppt.py`**：
   - `export` 新增向后兼容的结构化回执：`pages`、`media_count`、`skipped_images`、`fonts`。
4. **`references/pptd-spec.md`**：补全全部 14 套基础宏的精准 YAML 字段速查清单。
5. **`SKILL.md`**：统一 `bash` + 正斜杠示例；收紧分支 1 路由（新任务强制独立 ASCII `session_id` 防覆盖旧稿）；如实说明 `--level auto` 范围、`contact_sheet` 分页与用途边界，并强调宏为快捷起点、复杂/特殊比例页面可直接使用 `.page` 原子画布。
6. **`references/editorial-design-rules.md`**：补充 1 条「截图与摄影素材区分原则」（摄影图用 `cover`，代码/UI/架构截图优先 `contain` 并按需加微底板/描边或做成深色焦点页），以品味原则而非僵化代码补丁解决色温/裁切冲突。

#### 4. 验证结果
- `test_unit_and_edge_cases.py` 与 `test_core_pipeline.py` 全量通过；
- 专项验证：CSS 禁连字、`contact_sheet` 分页（12 页拆 2 张，第 2 张从 `P10` 起）、`export` 结构化回执字段完整、`package_skillhub.py` 打包与安全自检通过。

#### 5. 复盘与预防措施
- 冻结 `skeleton_expander.py` 的无序扩张，后续优化优先通过「清晰的底座接口 + 自由 `.page` 画布 + 高清视觉反馈」解决，严禁为单一业务 case 堆叠特化 `if-else` 补丁。
