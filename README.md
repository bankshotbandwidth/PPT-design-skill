# BYD Enterprise PPT Maker Skill（`byd-ppt-maker`）

> **新手同事与内部部署同学推荐先看**：
> - **7 大场景成品 PPT 作品集（含原生 `.pptx` 下载与高清全览拼图）**：[examples/README.md](examples/README.md)
> - **通俗易懂工作原理讲解文档（Markdown + Mermaid 流程图）**：[docs/SKILL_GUIDE.md](docs/SKILL_GUIDE.md)
> - **离线交互式通俗讲解网页（双击浏览器直开，100% 纯内网可用）**：[docs/SKILL_GUIDE.html](docs/SKILL_GUIDE.html)
> - **企业内网部署与桌面智能体集成清单**：[docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
> - **核心 Agent 指令入口**：[SKILL.md](SKILL.md)

面向企业内部桌面智能体打造的**纯内网离线企业级 PPT 制作 Skill**，深度融合 **`kimi-slides` 的 `.pptd v2` 结构化图纸路线** 与 **现有海报 Skill 的双闭环工程底座**：
- **100% 原生可编辑 `.pptx`**：不走“HTML 截图贴死图”的捷径，纯 Python 自研 OOXML 导出引擎，交付物在 **WPS 与 Microsoft PowerPoint** 中文字、177 种几何形状、自定义矢量路径、线条箭头、三线表与 Excel 数据图表**全部原生可编辑**；
- **杂志级反套路审美**：彻底消灭圆角矩形卡片堆砌与呆板三等分 AI 味，内置 **16 套大师级主题母版**（含 4 套高明度活力主题）、**20 套去卡片化瑞士栅格骨架与原生矢量信息图宏**（含 Apple Bento、飞轮、漏斗、进度条、象形阵、四象限）、**152 张离线无字精选视觉库**（50 张 `16:9` 左留白封面 + 22 张章节过渡纹理 + 32 张 `4:3` 实证配图 + 48 款透明底 3D 悬浮主体）与 **13 款压缩内置免费商用字体**；
- **双回喂质量闭环**：`byd_ppt.py check`（静态 Schema/图表校验 + 本机 Edge 真实字形溢出与中文单字寡行硬检） + `screenshot`（`@2x` 渲染 + 九宫格全览拼图供内部 `multimodal_understanding` 视觉终检），每次交付均过验收门；
- **已有 `.pptx` 模板逆向编辑 & 单页秒级 Patch**：内置 `convert`（将员工上传的既有 `.pptx` 逆向解析为 `.pptd + media/`）与 `patch`（改单页字/换主题/加 7 大品牌官方 Logo/回滚，`< 1.5s` 重出）。

---

## 核心能力一览

| 维度 | 核心实现 |
| :--- | :--- |
| **7 大比亚迪办公场景** | 经营管理汇报、技术架构与研发评审、**品质安全与 8D 复盘**、商务合作与立项提案、市场分析与经营决策、内部培训课件、品牌与产品技术发布 |
| **模糊需求防跑偏** | 极模糊输入走**一次性精简追问门禁**（绝不脑补数据）+ 0 秒展示 `assets/themes/themes_picker.png` 选风格 |
| **纯 Python 7 大子命令** | `compile`（宏展开）、`check`（双层硬检 + `--level auto`）、`screenshot`（九宫格拼图）、`export`（原生 `.pptx` + Morph）、`convert`（`.pptx → .pptd`）、`patch`（单页秒改与回滚）、`style-dna`（离线参考图风格 DNA 提取） |
| **Opt-In 7 大品牌 VI** | 复用集团及王朝、海洋、腾势、方程豹、仰望、弗迪 7 大品牌双底色矢量 Logo 与标准色板；默认中立去部门化，严禁硬编码署名 |
| **纯内网 0 外网依赖** | 自动复用员工本机 Microsoft Edge / Chrome，拦截一切外网 HTTP/HTTPS 请求，字体/图标/底图/二维码 100% 本地自包含 |

---

## 快速使用与一键验证

```powershell
# 1. 安装唯一额外依赖（其余 pyyaml / lxml / Pillow / playwright 均与海报 Skill 共用）
pip install python-pptx

# 2. 一键运行全量单元测试与 7 大场景黄金评测集（约 45 秒产出全部 7 份原生 .pptx 与预览拼图）
python tests/test_core_pipeline.py
python tests/test_unit_and_edge_cases.py
python tests/run_e2e_7scenarios_benchmark.py
```

### CLI 常用命令速查
```powershell
python scripts/byd_ppt.py compile blueprint.yaml -o workspace/demo/deck
python scripts/byd_ppt.py check workspace/demo/deck --level auto --json
python scripts/byd_ppt.py screenshot workspace/demo/deck -o workspace/demo/shots --scale 2
python scripts/byd_ppt.py export workspace/demo/deck -o workspace/demo/output.pptx
python scripts/byd_ppt.py convert uploaded_template.pptx -o workspace/demo/imported
python scripts/byd_ppt.py patch text workspace/demo/deck -p 3 --id action_title --text "新标题"
python scripts/byd_ppt.py patch theme workspace/demo/deck --theme editorial_ink_green --brand byd --brand-logo
```
