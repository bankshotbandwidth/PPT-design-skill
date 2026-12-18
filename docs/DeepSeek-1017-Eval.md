# 1017 严格模式测试

两组补充回归可用 `python tests/eval/run_deerflow_suite.py --run A B --jobs 2` 运行。A 用脱敏技术文档和五张图检查双语七项目录、五层架构与图片保留。B 混合两份文档、参考 PPT 和五张图，检查原稿风格、页眉避让与图内标题。两组都不包含现场文件，不改变原有 15 题的统计范围。

由指定版本自行读材料、选用设计路径、编写蓝图、调用本地命令、依据真实回执修正并交付。测试器不提供正确答案，不自动代写或修稿。仅供研发，tests 整体不进发布包。

## 首次运行

在仓库根目录使用安装了本项目依赖的 Python。PowerShell 下可以直接运行以下命令。首次运行建议先用 `python -X utf8 tests/start_1017.py --smoke` 安装依赖并验证本地执行。若未设置对应密钥环境变量，终端会隐藏输入。不要把密钥放在命令行、文件或提示词里。

```powershell
python -X utf8 tests/start_1017.py --probe
```

## 百炼 1017

地址优先级为 `--base-url`、`DS1017_BASE_URL`、`workspace/ds1017/bailian.json`，缺少配置时，交互终端首次询问百炼 Base URL，非交互作业停止并提示配置。百炼本地配置只保存 base_url，不包含密钥，不随仓库分发。换机器可用以下方式指定工作空间地址。请替换示例中的工作空间 ID，确认地址与密钥属于同一工作空间。

```powershell
$env:DS1017_BASE_URL = "https://llm-example.cn-beijing.maas.aliyuncs.com/compatible-mode/v1"
python -X utf8 tests/start_1017.py --probe
python -X utf8 tests/start_1017.py
```

百炼北京工作空间使用 `DASHSCOPE_API_KEY`，模型固定为 `deepseek-v4.1-flash-1017`。HTTP 请求使用顶层 `enable_thinking`，默认开启主任务思考，探针与看图关闭。主任务通过工具请求本地示例、写入蓝图和编译导出。read_image 按需将会话内的 PNG、JPEG 或 WebP 以图像输入送至同一版本，单图不超过 6 MB，每次任务至多两次。文字材料、入口指引、工具回执和所请求的图片会发至目标服务，仅用获准的脱敏测试数据。不要把生产资料送到公网。

2026-12-17 三页脱敏样题用时 115.298 秒。含探针的 18 次响应均声明精确版本，2 次图片复查成功，初次检查 1 个错误，重编后 0 错误、0 告警。第 2 页捏造了来源署名，需人工纠正。此记录仅证明调用链路可用。令牌数按接口各轮 usage 累加，含重复上下文，探针另计。见 [百炼模型目录](https://help.aliyun.com/zh/model-studio/text-generation-model/) 和 [OpenAI 兼容接口](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions)。

2026-12-17 实测该账号的 DeepSeek 官方模型清单只有 deepseek-flash 和 deepseek-v4-pro，明确指定版本的短请求返回 HTTP 400。12 月 14 日通用 Flash 已升级到 1214，旧名称也不能锁定 1017。见 [官方更新记录](https://api-docs.deepseek.com/updates/) 和 [模型说明](https://api-docs.deepseek.com/quick_start/pricing/)。当清单中无精确匹配时，脚本在读取项目材料之前返回 NO_1017。不要把别名重新命名为 1017 绕过核验。

## 可选的 DeerFlow 主 Agent 对照

保留 `tests/eval/run_1017.py` 作为轻量基线。另一个入口 `tests/eval/run_deerflow.py` 调用 [DeerFlow 原生主 Agent](https://github.com/bytedance/deer-flow/blob/495743ea16269ae6c6cbd743b8661ca10bf8d826/backend/packages/harness/deerflow/agents/lead_agent/agent.py)，由其组装系统提示、发现 Skill、授权工具、编排调用和处理追问。只将 SKILL.md 注册在本次运行的技能目录，正文由模型按需读取。脚本、参考资料、素材和用户附件统一通过原有受限工具访问。主模型与视觉复用严格 1017 客户端。没有给模型预填蓝图、编译顺序或导出次数。

研发环境单独安装。以下是已验证版本的 POSIX 命令，需 Python 3.12、本机已有受支持的浏览器。仅首次安装需要访问上游源码和依赖源。Windows 对应的 Python 在 `venv/Scripts/python.exe`。研发依赖与模型服务均不进入 SkillHub 包。

```sh
V=workspace/deer-eval
mkdir -p "$V"
git clone --no-checkout https://github.com/bytedance/deer-flow.git "$V/src"
git -C "$V/src" checkout --detach 495743ea16269ae6c6cbd743b8661ca10bf8d826
python3.12 -m venv "$V/venv"
D="$V/venv/bin/python"
U="$V/venv/bin/uv"
"$D" -m pip install uv==0.13.17
"$U" export --project "$V/src/backend" --package deerflow-harness --no-dev --frozen --no-emit-workspace --format requirements-txt -o "$V/locked.txt"
"$U" pip install --python "$D" -r "$V/locked.txt" playwright==1.58.0
"$U" pip install --python "$D" --no-deps "$V/src/backend/packages/extension-api" "$V/src/backend/packages/harness"
```

已安装后从本仓库根目录执行。第一个命令用模拟模型测试真实 Agent 图，不发网络请求。其余命令使用前述获准的模型服务。

```sh
D=workspace/deer-eval/venv/bin/python
"$D" tests/test_deerflow_eval.py
"$D" tests/eval/run_deerflow.py --case E3 --then-e6 --max-rounds 65
"$D" tests/eval/run_deerflow.py --prompt "请制作一份《西游记》文化分析 PPT，面向普通读者。篇幅、内容结构和视觉风格由你自主决定。用小说中的具体情节支撑分析，区分原著事实与解读。请直接完成并导出可编辑 PPTX。"
```

- 一进程一个独立会话，追问与局改沿用当前会话消息。默认关闭长期记忆、上下文摘要、子代理、任务笔记和额外工具结果外存。无需数据库、网关或前端。未模拟企业桌面 UI、文件分发与内网 WPS。
- 只绑定 `read_file`、`write_file`、`ppt`、`read_image` 和原生 `ask_clarification`。授权列表与实际绑定必须一致。无 Shell、联网检索、MCP 或生图。因原生写前检查使用另一套沙箱路径，关闭这层检查，由本地工具校验可写路径和精确替换。工作区和输出虚拟目录对应同一 `work/`，上传目录对应 `work/inputs/`。原始答复中的虚拟链接不代表内网已分发文件。
- 默认全会话 480 秒、65 次任务请求，其中视觉最多 2 次。探针和装配计入总耗时，排除在每次输入计时之外。多轮指标应看 `timings`，缺失的文件或答复保留空值。`attempts` 包含发起后失败的模型调用，`rounds` 统计返回且通过版本核验的任务响应，工具事件数另计。
- `workspace/ds1017/<运行目录>/report.json` 记录实际模型、工具列表、装配耗时、工具轨迹、核验和时间。`skill_listed` 表示首轮列出技能。只在 `scope=skill` 的成功读取轮次早于 `plan_write` 时，才计为写蓝图前读过说明。同一轮并行调用无法证明已读结果。按用户轮次查看 `first_verified.later_exports`，再用 `same_deck_as_last_export` 区分同稿重导与修改后重导。
- 报告不保存思维内容、对话历史与工具原参。原始回答、附件、配置与生成文件只留在本机忽略目录。验收时分别核对工具流程、文件结构、事实依据和视觉效果。服务返回 `length` 时保留截断状态，禁止执行不完整的工具参数。

### 单独比较上下文压缩

`core` 按 E1–E10 运行。E1 首轮后按原题选 2 号主题，E5 在两轮后补选 4 号。提前出稿仍按交互规则停止。E6 沿用 E3 的图纸和剩余预算。另跑 T 对照，初稿明确要求第二页左侧有图片，避免把无目标图片的澄清误作编辑能力不足。合计 10 个独立会话，每个最多 65 次模型请求，两个命令均产生实际模型费用。

```sh
D=workspace/deer-eval/venv/bin/python
"$D" tests/eval/run_deerflow_suite.py --run core --jobs 4
"$D" tests/eval/run_deerflow_suite.py --run core --jobs 4 --summary-tokens 24000
```

`--summary-tokens` 仅供 DeerFlow，默认 0 关闭。正整数启用原生摘要中间件，使用同一指定模型，保留最近 8 条消息并遵循工具调用边界。一次摘要不分块，避免默认分块占用大量请求。摘要不绑定工具，计入同一时间和请求上限，仍校验服务端返回版本。触发依据是中间件估算值，和服务端计费输入量不同。按 `calls[].summary` 核实实际调用，核对 `prompt_tokens`、`completion_tokens`、服务端返回的 `cached_tokens` 及相邻主请求长度。不能把全部输入视为按未命中价计费。

汇总 `index.json` 按会话统计摘要耗时和用量，以及 example 已解析的主题、字段、样例条目数与重复数。相同主题按解析后的编号计算，样例和字段按脱敏标识计算；同一批中已去重的项计一次。重复主题可能搭配不同样例，不能据此推断整个请求冗余。逐轮耗时使用 report.json 的 timings，区分首次核验和最后导出。另用场景审计和原文抽查判断交付质量。

### 复跑 15 个场景

[两轮测试结果与分轮计时](DeerFlow-Eval-2026-12-17.md)。批测单独启动进程，固定每会话 65 次任务请求、480 秒。题目使用原有 E 系列材料和 [5 道补充样题](../tests/eval/deerflow_prompts.json)，均为公开内容或虚构数据。E3 连续执行 E6 局改，T 提供明确可改的图片，W 在 E5 之后准备一次选主题回复。若提前导出，按交互判据终止。

```sh
D=workspace/deer-eval/venv/bin/python
# 仅列出任务，不联网
"$D" tests/eval/run_deerflow_suite.py --list
# 真实调用会产生模型费用。按需选题或运行整组
"$D" tests/eval/run_deerflow_suite.py --run J L
"$D" tests/eval/run_deerflow_suite.py --run all
```

默认串行，`--jobs 4` 可指定并发数，最多 5。批次目录 `workspace/ds1017/suite-*/index.json` 记录各题状态及对应的会话目录名，成功导出即保存本地 `export-N.pptx` 快照。未交付、触发预算或局改未完成时批次保留各题结果并返回非零退出码。批测不会自动替换失败样本。

## 接入内网

把 DS1017_BASE_URL 设置成已由部署方确认权重的 OpenAI 兼容根地址，包含所需的 /v1，末尾不含 /chat/completions。仅允许 HTTPS 或本机环回 HTTP。DeepSeek 官方使用 DEEPSEEK_API_KEY，百炼北京工作空间使用 DASHSCOPE_API_KEY，其他主机只读 DS1017_API_KEY，互不借用。内网没有配置地址时不要向公网提交内部材料。真实业务数据只在获准的内网环境测试。以下地址是示意值。

```powershell
$env:DS1017_BASE_URL = "https://gateway.example.invalid/v1"
python -X utf8 tests/start_1017.py --probe
python -X utf8 tests/start_1017.py
python -X utf8 tests/start_1017.py --case E3 --then-e6
python -X utf8 tests/start_1017.py --case E8
python -X utf8 tests/start_1017.py --prompt "按照附件内容优化旧稿，沿用原配色" --input "旧稿.pptx"
```

- 每次运行先 GET /models，只接受 deepseek-v4.1-flash-1017 或 deepseek-ai/DeepSeek-V4.1-Flash-1017，匹配忽略大小写。若有多个匹配，用 --model 传清单中精确 ID。网关屏蔽清单或只提供简写时停止。
- 发送不含材料和工具定义的短探针，并逐轮要求 response.model 与清单 ID 完全一致。缺失、换版或请求异常立即停止。验证的是服务端声明，实际权重仍需部署方凭模型版本和部署记录确认。不会调用其他模型或自动重试计费请求。
- 不传题目时是一句话仓储评审。--case 可选 E1–E5、E7–E10。只发送题干和附件清单，资料由模型按需读。E5 分轮补充，E6 仅在 E1 或 E3 后用 --then-e6 追加三轮同会话局改。E6 检查是否调用 patch、有无重编与最终重新导出，实际改动正确性需再核对。E3 原题编号与文字风格不一致，保留原题以便对照。
- --input 可重复，--prompt 直接传题目。--skill-root 可指定受信任的另一版完整运行目录做 A/B。--thinking enabled 或 disabled 与内网设置对齐，默认 enabled。默认 --seconds 480 覆盖探针及制稿，--max-rounds 65 控制整个会话的非探针请求数。超时停止，不保证在时限内交付。
- 只提供限定文件读写与 ppt 子命令，模型不能运行任意脚本。百炼的 read_image 使用同一 1017 模型。其他网关的视觉工具与所有环境的 text2img-drawer 仍返回不可用，走离线兜底。内网宿主系统提示、独立视觉服务、实际生图或 WPS 仍需在目标环境验证。请在隔离测试环境运行受信任的项目和脱敏附件。
- 输出在 workspace/ds1017 下每次新建目录。report.json 记录版本、入口散列、请求轮次、令牌、工具状态和耗时，answer-N.md 为模型答复，work 内为输入副本、蓝图与实际生成物。只在内存中保留连续工具调用所需的推理字段。不要把工作目录提交 Git。
- VERIFIED_ID 表示探针通过。EXPORTED 表示本地实际输出且通过脚本的基础检查，尚需逐题核对内容和视觉。INTERACTION_REVIEW 表示交互题需查看答复。退出码 2 为明确停止，3 为运行异常。E8 等成品另运行 `python -X utf8 tests/eval/eval_ooxml_audit.py "成品.pptx" --case E8`。若未生成，先查看报告与答复，不能把缺失交付记成通过。

## 离线自测

`python -X utf8 tests/test_run_1017.py -v` 使用协议样本测试版本拒绝、跨轮校验、路径边界和真实本地导出，不使用密钥，仅在本机回环地址验证协议，不计入模型实测。正式对比时固定模型、宿主设置、材料与预算，仅更换 --skill-root，每次独立运行。遇到不匹配即停止，不拿旧版样稿补足缺失结果。

## 2026-12-17 第二轮复验口径

先对照相同题干、模型、思考开关和请求上限，再列新增题和重跑题。每题独立运行一次，保留首次结果。E6 计入前一会话，无需虚构原稿没有的图片。E1 和 E5 要核对是否实际等待用户选择。用例均使用脱敏数据。

`report.json` 中每个工具事件有轮次、命令和执行时间。对文件操作记录路径摘要、读取偏移与字符数，命令只记录已知选项名、局改动作与结构化计数。失败记录类别，不写原始参数、模型推理或附件正文。首个满足现有检查、预览、内容和图片条件的导出记录为 `first_checked_export_s`，从进入主任务计时。导出后若又成功改稿，旧文件不能证明最终交付。验收须对照最后一次修改、检查、截图、导出和答复的先后顺序。

同预算九题中，触顶由 5 次降至 2 次，EXPORTED 从 2 次增至 3 次。工具非成功回执由 52/264 降至 32/243，含硬检发现的真实问题。读取次数从 73 降至 61，字符从 228,283 增至 229,333。并发与工具回执均有变化，单轮结果不支持稳定提速的结论。内容、业务归属和目标环境验收仍须独立核对。详见 [问题追踪](ISSUE_FIX_LOG.md) 的 ISS-075 至 ISS-079。

## 第三轮的核验方式

本地工具适配器支持 `ppt export deck -o output.pptx --verify shots`。检查、截图与导出共用一版图纸。返回的 `verification` 分列全稿硬检、预览覆盖、编译内容完整性和图片导出状态。硬错误阻止导出。浏览器不可用时允许离线生成文件，缺失的核验项保持未通过。局改成功后，检查和旧成品失效，未变页的预览仍可复用。工具回执中的 `issue_types` 只记录问题种类。

`ppt example --spec 字段名` 查询规范原文和行号。主题目录限只读清单和速览图。一次会话未出现读取错误不能证明用户已见到主题墙，仍需检查答复和选择先后顺序。

同题对比固定九组主会话，局改接续在经营复盘会话中。复跑、补充场景、离线重放分别记录。EXPORTED 只表示有通过工具条件的文件并收到模型答复。等待用户、无效局改目标、触顶前已落盘、导出后继续改稿须分开说明。核图要检查图片内容、裁切和比例，核表要比较嵌入工作簿、轴绑定和结论。第三轮记录见 ISS-081 至 ISS-086。

## 第四轮的运行与对照

默认采用 65 次请求上限。视觉请求和最终答复计入，同会话的后续用户消息不重置预算。每次主模型请求可携带多个工具调用。模型只在最近一条工具结果上看到剩余请求和视觉额度，历史回执不反复追加倒计时。用 `--hide-budget` 一起隐藏预算及分段写入提示做对照。主模型每次输出最多 16,384 tokens，长图纸可以分段追加。服务端返回 length 时记录 OUTPUT_TOKEN_LIMIT，并丢弃不完整的调用。视觉上限仍为两次。总时限保持 480 秒，报告区分 ROUND_LIMIT 和 TIME_LIMIT。

在同一个受信任运行版本中，以下三条命令分别复核预算和提示的影响。历史批次的旧运行器与工具实现需要独立留存，单独指定 `--skill-root` 只会替换运行目录中的 Skill。

```powershell
python -X utf8 tests/start_1017.py --case E10 --max-rounds 32 --hide-budget
python -X utf8 tests/start_1017.py --case E10 --max-rounds 65 --hide-budget
python -X utf8 tests/start_1017.py --case E10
```

### 评测器与内网宿主的边界

- 预算反馈、按原文查找与精确替换属于本地评测器的能力，均位于 tests，随包上传不会改变内网宿主。宿主若使用不同的轮次或视觉计费方式，需对齐后再比较。
- `read_file` 可用 query 从 offset 起查找原文。写入会话蓝图时指定 old_text 可只替换唯一匹配片段。歧义、空串、同时追加及越界路径均拒绝。无法解析的 YAML 给出行列位置。编译失败只允许重试本会话起初创建的目录，继续执行锁和改稿保护。
- 未注册工具的操作不执行，不解析参数，只返回可用工具名。不得用不受控的解释器替代。出现 UNKNOWN_TOOL 事件仍应分析，即使最后交付成功。报告不写入请求正文、密钥或模型推理。
- 运行时 `ppt patch list deck -p 2` 列出当页对象、位置和窗口设置，可附 `--id` 聚焦。只读查询和帮助均不算完成修改。相同值的修改可返回 unchanged，核对对象当前状态即可。无效主题和品牌须先用 `ppt example` 查可用 ID。仅明确需要标志时使用 `--brand-logo`。
- 原稿可能没有修改题所指的对象。此时保留 missing_patch_turns，继续发送其余独立请求。最终仍判 E6_PATCH_MISSING，按轮核对实际页面差异及用户答复。若模型尝试整套重编，E6_FULL_REBUILD 在编译前中止。遇到读数不准、错误出处、未选风格或过早输出必须单独记录。
- 每轮检查 report.json 的 turns、tools、verification 和 answer-N.md。对照时分别记录原始实验组、失败重试、额外任务及离线重放。审计须拆分首次通过工具条件的导出、最终版输出、各用户轮答复、内容正确性及原生可编辑性。下一轮只改已能复现的接口或渲染缺陷，固定题目和预算重测，避免拿复跑的最好结果替换主测。

## 第五轮的验收口径

九组主会话保持历史题干，E6 接在 E3 之后。主测和对照均按 65 次请求上限、480 秒时限、最多两次视觉请求执行。报告另记首份已验证文件之后的活动，避免把重复导出当作新增样本。

- **选题**。E1 题干同时说先选和可指定主题 2。先展示风格、等待用户时，结合答复解释 NO_EXPORT。E5 第二次消息只有业务信息，若已出稿记 THEME_NOT_SELECTED，等待时记 INTERACTION_REVIEW。检查是否展示主题墙、重复询问或代选。theme_preview 只表示模型尝试读图。用户是否看得到图片还需宿主验证。
- **对照**。保留原题以便历史比较。另在隔离测试副本中让 E1 明确等待选择，第二次消息指定 2 号。E2 的 6 号与别名 warm_paper_pine、E3 的 1 号与 editorial_ink_green 各自冲突。另测两题时统一采用 4 号 editorial_ink_green，保留其他要求。不能据此归因模型优劣。
- **局改**。第 2 页无图时，核对澄清是否准确，继续发送品牌要求。单列一题使用真实横向输入图，初稿明确指定第 2 页在方框内居中 cover。继续要求只改第 3 页标题、将第 2 页图片设为 contain、切换腾势并启用标志。逐版本对照图纸元素、页面 XML、成品像素、标志来源。仅有 patch 命令成功不足以通过。
- **材料复核**。从 audit 事件检查 source_comparison 和 missing_numbers，分别记录模型主动审计和评测端事后核对。核对实际提及的数据、标签、单位和子集，尤其是目标与完成状态、极值、基期、口径及推导。材料的数值出现率不能替代业务验收。
- **图片**。对比原始图、嵌入图和预览。确认裁切与形变，检查 ImageOcclusion 线索。透明区域、蒙版、图上文字和有意叠放须查看实图。见 [问题追踪](ISSUE_FIX_LOG.md) 的 ISS-094 至 ISS-098。

## 第六轮的导出后活动与事实复核

沿用第五轮的题干、补充对照和共享预算。按版本分开报告，复测成功不回填到初测。先比较相同用户阶段的首稿，再单列交互和局改。提前出稿、超时后残留的文件都不能当作正常交付。

- 有答复的用户轮次由 `turns[].first_verified` 记录第一份导出成功且核验项齐全通过的请求序号 `round`。无此导出时值为空。按工具事件先后累计至本轮答复的 `later_tools`、`later_compiles` 和成功再导出的 `later_exports`，包含同批次后续调用，排除后续用户指令。无答复的中断另查原始事件。结合逐版页面、图纸、媒体、工作簿内容区分有收益的修订与重复操作。
- `export --verify shots --source 原件` 可在导出时附带原文核对。工具事件的 `source_comparison` 表示请求了来源对照，导出的 `source_checked` 表示实际完成对照，`missing_numbers` 仅在有计数时记录。未检查不能记成零缺失。区分 DS 主动核对、独立静态复验和原始材料逐页复核。
- 先确认来源为原始用户消息或附件。检查数字对应的对象、分母、时间、变化方向、目标与实际、排序和推论依据。模型自行整理的提纲不能用来证明自己的结论。对单期值宣称改善、不同值并列第一等情况单列页码与依据。静态通过、流程完成和业务通过分别报告。

## 第七轮的业务依据、构图与重复导出

各批次共享同一请求、视觉和时间预算，初测、对照和修订后复测独立保留。单场景单次样本无法独立归因。使用下列口径复查。

- **原文**。compile 的 source_comparison 记录是否指定原件，excerpt_count 记录回传的候选片段数。模型自己写的摘要不作为原始材料。检查署名、图表解读和收尾是否超出证据。将首次成品、答复稿和后续用户指定文案分开。字面缺失另查图表系列单位、原始数值、嵌入表和缓存。
- **构图**。每个会话只计一次首次落盘，区分主题色块、透明主体、图片构图和内容开场。对照蓝图、实际页面元素、首屏图片关系和预览。分别记录 media 调用和实际用图，直接写短路径也能用图。单列同题开放日与技术发布展示任务，不将额外展示题并入主测分母。
- **返工**。除第六轮指标外，同时比较首次导出请求序号、初稿总调用、图纸指纹和逐页差异。首尾相同且中间有变化代表改回原版。图纸相同仍需核对实际文件及导出选项。不能据此忽略重导请求或复用失效文件。

## 第八轮的构图发现、证据核验与逐次耗时

同一模型独立发起会话。每个会话最多 65 次模型请求，含视觉和最终答复，探针另计。最多 2 次视觉请求，构图预览也占用一次。百炼评测的 read_image 把本地图交给单独的同型号视觉请求，主会话拿到简短描述。生产工具使用本地图片，不依赖评测接口。

- 将 tools 中首次成功的 design_gallery 与首次成功的 plan_write 按事件顺序比较。前者为构图墙读图，后者为 YAML 或 JSON 写入，可能是草稿，需结合文件复核。看图、example 的 visual_options 候选数、media 调用和图纸实际使用的文件分开计。不能据调用次数断言模型看懂或采用。复查图片关系和页面元素，明确区分固定色块、透明主体、照片构图、内容开场与指定模板。
- 逐次输入见 report.json 的 timings。input_at_s 从首条用户输入起算。每次成功的 export 在 CLI 返回并确认文件存在时记录 round、seconds（相对本次输入）、at_s（相对首次输入）和 verified。first_verified_s 为本轮第一份核验通过的文件，last_export_s 为本轮最后一份文件，answer_s 为保存答复时刻，均相对本次输入。无文件、未通过或无答复保留空值。elapsed_s 另含运行准备开销。输入计时使用单调时钟，不含排队、附件准备、身份探针和真实用户等待。后续时间包含前序取证开销，并发测试仅用于本地观察。
- 把工具状态、静态质量、事实复核和任务是否完成分列。核验 chart_parts 的组合及数值轴位置、缓存和嵌入表，再对照原材料。chart_candidates 仅是缺失数字的候选位置。结尾行动项、表注和正文同样要保留范围、基期、例外和待批状态。
- 首次核验通过后的操作按用户轮次统计。遇到 same_deck_as_last_export 时核对实际文件和导出条件，排除后续用户要求、诊断用小稿等再判断是否浪费。不要用该标识阻止明确要求重导或把中断前的文件算成交付。
