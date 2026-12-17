# 1017 严格模式测试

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
- --input 可重复，--prompt 直接传题目。--skill-root 可指定受信任的另一版完整运行目录做 A/B。--thinking enabled 或 disabled 与内网设置对齐，默认 enabled。默认 --seconds 480 覆盖探针及制稿，--max-rounds 32 控制非探针请求数。超时停止，不保证在时限内交付。
- 只提供限定文件读写与 ppt 子命令，模型不能运行任意脚本。百炼的 read_image 使用同一 1017 模型。其他网关的视觉工具与所有环境的 text2img-drawer 仍返回不可用，走离线兜底。内网宿主系统提示、独立视觉服务、实际生图或 WPS 仍需在目标环境验证。请在隔离测试环境运行受信任的项目和脱敏附件。
- 输出在 workspace/ds1017 下每次新建目录。report.json 记录版本、入口散列、请求轮次、令牌、工具状态和耗时，answer-N.md 为模型答复，work 内为输入副本、蓝图与实际生成物。只在内存中保留连续工具调用所需的推理字段。不要把工作目录提交 Git。
- VERIFIED_ID 表示探针通过。EXPORTED 表示本地实际输出且通过脚本的基础检查，尚需逐题核对内容和视觉。INTERACTION_REVIEW 表示交互题需查看答复。退出码 2 为明确停止，3 为运行异常。E8 等成品另运行 `python -X utf8 tests/eval/eval_ooxml_audit.py "成品.pptx" --case E8`。若未生成，先查看报告与答复，不能把缺失交付记成通过。

## 离线自测

`python -X utf8 tests/test_run_1017.py -v` 使用协议样本测试版本拒绝、跨轮校验、路径边界和真实本地导出，不使用密钥，仅在本机回环地址验证协议，不计入模型实测。正式对比时固定模型、宿主设置、材料与预算，仅更换 --skill-root，每次独立运行。遇到不匹配即停止，不拿旧版样稿补足缺失结果。
