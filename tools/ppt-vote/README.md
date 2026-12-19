# PPT 素材评选

[下载离线网页](https://raw.githubusercontent.com/bankshotbandwidth/PPT-design-skill/main/tools/ppt-vote/PPT素材评选.html) · [投票与统计说明](投票使用说明.txt)

下载并保存 `PPT素材评选.html`，用 Edge 或 Chrome 打开。单击素材可对照原图和幻灯片效果。点爱心投票，再点撤回。GitHub 的文件预览不能运行此网页。

## 汇总选票

- **离线文件**。参与者在网页导出选票，发起人在「投票统计」导入选票并导出 CSV。沿用原来的浏览器和文件位置可以保留本机记录。
- **组内共享**。发起人用 Node.js 18 或以上版本在本目录执行 `node vote.cjs --lan`，选择可信内网地址，向组内发送终端显示的完整链接。也可使用对应系统的启动脚本。仅在本机试用时运行 `node vote.cjs`。服务使用 HTTP，无账号认证，请勿公开房间链接或对公网开放。

共享模式的房间标识与投票数据保存在启动目录的 `votes.json`，与离线模式分开统计。请保留原有文件，避免新开房间。仅分享网页或链接，勿提交或转发选票、票库和统计文件。

## 同步图库

已生成的网页可以独立使用。需要更新素材时，在仓库根目录使用项目 Python 环境、Playwright、Edge 和 Node.js 执行以下命令。

```sh
python tools/ppt-vote/sync.py
```

生成器读取 Skill 的素材清单与图标注册表，沿用 `ids.json` 的顺序。新素材追加到末尾，同图图标别名合并。生成、导出与投票测试通过后同步本目录的网页、ID 清单和说明，示例 PPTX、内网启动包和测试产物保留在 `workspace/ppt-vote/`。生成时需保证本机回环端口 8946 可用于测试。

更新图库时请一并提交网页和 ID 清单。整个 `tools/` 目录排除在 SkillHub 部署包外。
