# BYD Enterprise PPT Maker Skill（`byd-ppt-maker` · V3）

> **新手同事、产品经理与内部部署同学推荐入口**：
> - **交互式可视化工作原理演示网页（双击浏览器直开，100% 纯内网离线，可点击演示全流程与查看每个文件作用）**：[docs/SKILL_GUIDE.html](docs/SKILL_GUIDE.html)
> - **通俗易懂图文讲解文档（Markdown + Mermaid 流程图 + 全景文件职责表）**：[docs/SKILL_GUIDE.md](docs/SKILL_GUIDE.md)
> - **7 大场景成品 PPT 作品集（含原生 `.pptx` 下载与预览拼图）**：[examples/README.md](examples/README.md)
> - **企业内网部署与桌面智能体集成清单**：[docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
> - **核心 Agent 指令入口**：[SKILL.md](SKILL.md)

面向比亚迪内部桌面智能体打造的**纯内网离线企业级 PPT 制作 Skill（V3 视觉与自由画布架构）**，坚持 **「Less Structure, More Intelligence」** 哲学——常规页由 20 套反卡片化骨架宏极速生成，复杂拓扑与复合看板交由 V3 自由画布弹性求解器（`chrome + layout + connectors`）零手算坐标完成，并通过双层真实字形质检输出 **WPS / PowerPoint 100% 原生可编辑 `.pptx`**：

- **100% 原生可编辑 `.pptx`（WPS 零失真）**：纯 Python 自研 OOXML 导出引擎，显式清零 Office 默认隐式阴影（`<a:effectRef idx="0">`），企业标准字体白名单（`微软雅黑 / 思源黑体` + `Arial / Calibri / Segoe UI`），66 款图标与多段正交/平滑连接线 100% 原生 `<a:custGeom>` 矢量导出（`0` 位图），原生 Excel 图表支持 `target_line` 目标线、`growth_bridge` 增长桥与扁平无 3D 脏标记雷达图。
- **高级电影感与工业层次兼具**：内置 **16 套大师级主题母版与真实成品速览墙**、**20 套去圆角卡片化骨架宏 + V3 自由画布求解器**、**154 张离线无字精选视觉库**（52 张 `16:9` 封面底图 + 22 张章节柔焦纹理 + 32 张 `4:3` 实证图 + 48 款透明底 3D Cutout）——**封面与章节转折页优先选用全幅质感底图，3D 透明主体重点点睛正文 Bento / 3:7 / 封底**，深色页自带动态令牌 `135°` 原生渐变背景。
- **双层硬检 + 快慢分流交付**：`check`（Layer 1 静态规范 + Layer 2 本机无头 Edge 真实字形测高/重叠/寡字/穿字/表格撑爆/对比度硬检）+ `screenshot`（`@2x` 单页与 >9 页自动分页九宫格）；常规宏页机检 0 报错走**极速快车道直出**（省 25~40s），仅用户截图或复杂自由页按需单页点射 `read_image`。
- **逆向复用、保真审计 & 秒级无损微调**：内置 `convert`（既有 `.pptx` 逆向转 `.pptd`，支持 `--content-only` 剥离母版装饰并自动生成 `media_contact_sheet.png`）、`audit`（只读核对大纲、数字覆盖率与模板几何锚点）与 `patch`（单页改字 / 改单元素坐标与裁切 / 一键切主题与 7 大品牌官方 VI，`< 1.5s` 重出）。

---

## 核心能力与 10 大离线子命令一览

| 维度 | V3 核心实现 |
| :--- | :--- |
| **7 大高频办公场景** | 经营管理汇报、技术架构与研发评审、**品质安全与 8D 复盘**、商务合作与立项提案、市场分析与经营决策、内部培训课件、品牌与产品技术发布 |
| **模糊需求防跑偏** | 极模糊输入走**一次性精简追问门禁**（严禁脑补数据）+ 0 秒展示 `assets/themes/themes_picker.png`（16 套主题速览墙）选编号 |
| **纯 Python 10 大子命令** | `probe-media`（用户图尺寸/比例/明暗探测）、`media`（154 张图库语义/画风分层推荐）、`compile`（20 套宏 + V3 `layout/connectors` 求解）、`check`（双层硬检 + `--level auto`）、`screenshot`（自动分页拼图 + 增量缓存）、`export`（原生 `.pptx`）、`audit`（内容/数字/模板几何只读审计）、`convert`（`.pptx → .pptd`，支持 `--content-only`）、`patch`（`text/el/theme/delete/rollback`）、`style-dna`（离线参考图配色提取） |
| **Opt-In 7 大品牌 VI** | 支持集团及王朝、海洋、腾势、方程豹、仰望、弗迪 7 大品牌双底色矢量 Logo 与标准色板；默认中立去部门化，仅按需开启 |
| **纯内网 0 外网依赖** | 自动复用本机 Microsoft Edge / Chrome 并硬拦截一切外网请求；字体库已精简至 2 款 `4 MB` 兜底字体 + 企业标准白名单 |

---

## 快速验证与 CLI 速查

```powershell
# 1. 安装运行依赖（裸机环境全量安装；已有桌面环境可按 CLI 缺失提示补装）
pip install python-pptx pyyaml lxml Pillow playwright

# 2. 运行全量单元测试（15 组）与核心流水线测试（6 步）
python tests/test_unit_and_edge_cases.py
python tests/test_core_pipeline.py

# 3. 打包干净的内部 SkillHub 上传包（自动排除 tests/docs/workspace 并执行安全扫描）
python package_skillhub.py --name byd-ppt-maker-v3
```

### 常用 CLI 命令
```powershell
python scripts/byd_ppt.py probe-media workspace/user_images
python scripts/byd_ppt.py media --recommend-deck --scenario 01 --query "经营复盘 算力"
python scripts/byd_ppt.py compile blueprint.yaml -o workspace/demo/deck
python scripts/byd_ppt.py check workspace/demo/deck --level auto --json
python scripts/byd_ppt.py screenshot workspace/demo/deck -o workspace/demo/shots --scale 2
python scripts/byd_ppt.py export workspace/demo/deck -o workspace/demo/output.pptx
python scripts/byd_ppt.py audit workspace/demo/output.pptx --source old.pptx --reference tpl.pptx --pairs 1:1,3:5
python scripts/byd_ppt.py convert uploaded_template.pptx -o workspace/demo/imported --content-only
python scripts/byd_ppt.py style-dna reference_cover.png
python scripts/byd_ppt.py patch text workspace/demo/deck -p 3 --id action_title --text "新标题"
python scripts/byd_ppt.py patch el workspace/demo/deck -p 1 --id cover_banner --fit cover --fit-pos bottom
python scripts/byd_ppt.py patch theme workspace/demo/deck --theme denza_executive_navy --brand denza --brand-logo
```
