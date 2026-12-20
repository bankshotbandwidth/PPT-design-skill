# V5.0 第一阶段开发记录

基线为 v4.10 的 `69d6fb9`。本地独立工作树和 `dev/v5-phase1` 分支做开发，未发布。v4.10 稳定包摘要 `8f3d2b7a013bc297261c3cf321203b0f113369211d856441a799d46bc971ee6e`。本轮没有改变素材登记、品牌或投票 ID。

## 已实现

- V5 的逐页设计采用 [MiniMax pptx-generator](https://github.com/MiniMax-AI/skills/blob/main/skills/pptx-generator/SKILL.md) 的单页同步函数、五色主题和页面类型约定。DS 自己决定文字、层级、图表和坐标。自研编译入口只暴露支持的方法，按页收集原生绘制调用并交给 PptxGenJS。不是完整 Node 开发环境。没有改 DeerFlow 或模型。
- `ppt v5 doctor` 实际执行两页探针。`ppt v5 build deck.json -o 汇报.pptx --verify shots` 读取当前会话的清单与页脚本。已登记 JPG、PNG 可用，支持独立背景图、可编辑渐变、深浅底、左右方向和透明主体等比显示。保留 16 套主题。对照 `references/v5-design.md` 和 `references/v5-visuals.md`。
- 本机使用 macOS 的 sandbox-exec、Node 24.24.0 权限限制、独立只读快照、受限写目录及超时。只允许宿主预置的单个 NODE_PATH 与已核对的 PptxGenJS 4.0.1 入口。页面上下文只传递数据。检查 OOXML、内部关系、原图内容、渐变匹配、原生图表和工作簿。沙箱不可用时不直接执行模型代码。内网 Windows 或 Linux 仍缺经批准的适配器。
- 运行中仅测试三页新建任务。模板保真和旧稿分流留在原图纸工作流，未在本次 DS 重跑。透明 3D、复杂矢量、WPS 编辑、精确对比度、长稿和大规模盲评仍待后续验收。

## 真实运行

2026-12-20，单智能体 DeerFlow 2.3.0-dev，百炼 DeepSeek V4.1 Flash 1017，思考开启，最长 45 轮、900 秒，最多 2 次视觉请求。三次使用相同输入。题目指定三页目的，未指定照片 ID、主题、坐标或图表类型。

| 运行 | 有返回的模型请求 | 秒 | 成功导出 | 结果 |
| --- | ---: | ---: | ---: | --- |
| 初版 | 29 | 205.070 | 4 | 出稿。正负差距颜色丢失 |
| 修复后第一次 | 10 | 290.721 | 0 | 第 11 次请求断连，未写页 |
| 修复后独立重试 | 24 | 142.696 | 2 | 出稿。两项主数各 60 磅，差距各 19 磅，读数各 14 磅 |

两份实跑最终稿都选择 `lib/cov_03_qual_05` 和洁净室光学银灰。首轮一柱一线，修复后两张折线。两组各 6 个点按系列、月份、单位与原文和嵌入工作簿核对。副本使用 python-pptx 编辑两张图，保存与重开核对通过。单独保留了修复前后同一份输入脚本的离线重放，只有本地模块导入名随接口更新。见 ISS-032、162、198、199、200。不能把两轮构图差异全部归因于接口修复。

## 本机验证

1. 在隔离工作树配置预置 Python、Node 和受信 NODE_PATH，确保本地有 soffice、pdftoppm。`python scripts/byd_ppt.py v5 doctor`。无已支持的系统隔离能力时停用 V5。
2. `V5_MAC_TEST=1 python -m unittest tests.test_skillhub_scan tests.test_release_package tests.test_v5_phase1` 通过 22 项。`tests/test_unit_and_edge_cases.py`、`tests/test_core_pipeline.py`、`tests/run_e2e_7scenarios_benchmark.py` 均通过。后者是原图纸路线回归，会重新生成示例，宜在独立工作树运行。
3. `python tests/eval/v5_covers.py` 在本地工作区生成 24 对封面。短长标题、明暗蒙版、左右镜像均有样张。选择文字侧时若忽略主体位置，渐变可能遮住车身。未做人工盲评。
4. 真实调用使用安装了现有 DeerFlow 依赖的 Python 执行 `tests/eval/run_v5.py`。数据位于 `tests/eval/cases/v5-phase1.json`。沿用原评测器的已批准百炼地址与交互式凭据入口。会实际调用模型并计费。不要把凭据写到脚本、日志和包里。
5. 本地实验包按 `python package_skillhub.py --name byd-ppt-maker-v5-phase1` 生成，348 个文件已逐一核对，独立解压后两页探针、三页固定稿与预览验证通过。实验包移至本地 `workspace/phase1`。SHA-256 为 `de11c8437dcd006e18d7c2e82bae80f6d5f05c3394a6c3fc945751877dc2a368`。仅指当前归档文件。没有内部平台复扫结果，无正式部署承诺。

原始实跑产物保存在本机 `workspace/ds1017`，逐页对照在 `workspace/phase1/review/三页实跑.html`。这些内容均不随源码提交。

## 2026-12-21 封面与过渡页构图复测

为已有的 56 张封面与 26 张过渡页提供构图参考，避免模型只凭题材猜测标题适合放在哪一边。检索可见主体、推荐文字区及方向。编译时核对原图，按文字区的局部明暗设置原生渐变。导出检查用最终文本框，保留模型自行选边和调整位置的自由。新增或替换的底图缺少可靠标注时，估算纹理变化较少的区域并提示局限。详见 ISS-198。

### 三组真实生成与一次独立复测

在本机 DeerFlow 2.3.0-dev 单智能体下使用百炼 DeepSeek V4.1 Flash 1017。运行入口为 `python tests/eval/run_v5.py --scenario quality`，其余两组将参数换成 `learning` 或 `shipping`。使用 `tests/eval/cases/v5-composition.json` 中的虚构材料，指定图片意境及三页用途，未指定主题、素材 ID、坐标、文字方向或图表类型。

| 题目 | 有返回的模型请求 | 秒 | 成功导出 | 封面与章节页结果 |
| --- | ---: | ---: | ---: | --- |
| 焊装质量 | 14 | 88.961 | 1 | 两页均在左侧排字，车身与测量探针保留在右侧 |
| 新人培训 | 23 | 94.978 | 1 | 书本封面用左文，折纸过渡页换到右侧 |
| 海外交付 | 17 | 90.840 | 2 | 港口封面左文深底，过渡页用上方天空。首次出现越界提示，末稿已消除 |
| 海外交付同题独立复测 | 20 | 127.955 | 1 | 同图改浅底，船首保留，过渡页仍在天空排字 |

四份共 12 页，8 张封面与章节页的文字均未压到已标主体。逐项比对 4 张原生图表、嵌入工作簿与原文，12 个读数吻合，副本编辑、保存、重开通过。发运口径推断、脚注和章节重复见 ISS-189 与 ISS-193。样本量不足以证明审美偏好或普遍成功率。

### 对照与验证范围

- 三组首轮结束后，调整亮图配深色衬底的渐变曲线。用相同 JS 离线重放，8 页预览字节相同，只有深色港口封面变化。第 4 份使用新版独立生成，主动选用浅色，未覆盖新增的七停点深色渐变。
- `python tests/eval/v5_composition.py` 在本地生成 82 张短标题样片。80 张标有主体核心框、2 张为纯纹理，逐页复核渐变和文字区域。全部通过。样片仅覆盖固定短标题。
- `V5_MAC_TEST=1 python -m unittest tests.test_skillhub_scan tests.test_release_package tests.test_v5_phase1 tests.test_v5_composition tests.test_author_selection tests.test_run_1017` 通过 70 项。本地实验包 `python package_skillhub.py --name byd-ppt-maker-v5-composition` 共 350 个文件，独立解压、环境探针和港口稿重放通过。SHA-256 为 `96c6ca5742369fabd6de4c5d102549ed32d25293a2ef9ec800bd9247d0176fca`。
- 报告在本地 `workspace/composition/review/封面与过渡页实测.html`。未更换素材、未修改 V4.10。内网宿主适配、SkillHub 复扫、WPS 实机和长标题待验证。

## 2026-12-21 独立分支包

`dev/v5.0` 从 v4.10 分出，未合入主线。上文两个带后缀的 ZIP 是开发阶段本机实验包。分支的 [dist/byd-ppt-maker.zip](../dist/byd-ppt-maker.zip) 使用项目标准注册名，便于桌面智能体识别。与最新构图实验包对比，350 个文件只有 SKILL.md 的注册名变化，路径根目录与注册名对应。请使用独立环境。分支包摘要见[版本记录](RELEASE_NOTES.md)。
