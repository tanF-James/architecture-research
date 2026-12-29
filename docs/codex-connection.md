# 筑迹与 Codex 的连接实测

## 选择依据

当前以 Codex 对话作为入口，推荐固定查询直接调用模型上下文协议（Model Context Protocol，MCP）工具。需要逐站检索、核对图件和同步候选时保留调研技能（Skill），按需调用同一组工具。只有计划在筑迹界面里直接发起并控制 Codex 对话时，才需要再选择智能体客户端协议（Agent Client Protocol，ACP）或 Codex 应用服务器（App Server）。本次已跑通 ACP 适配器，安装包没有内嵌 Codex 聊天客户端。

- [Codex 对 MCP 的支持](https://developers.openai.com/codex/mcp)包括标准输入输出（stdio）工具。筑迹以只读工具起步，单独选择是否开放项目文档写入。
- [技能加载说明](https://developers.openai.com/codex/skills)解释了按需加载步骤的机制。现有 `atlas-research` 用于建筑专业网站的检索和投递，单纯查旧课题时可直接调用工具。
- [ACP 官方介绍](https://agentclientprotocol.com/overview/introduction)与[Codex 适配器说明](https://github.com/agentclientprotocol/codex-acp)描述了客户端如何启动会话。实测使用 `@agentclientprotocol/codex-acp@2.18.0`，它通过本机 Codex App Server 工作，会话里仍然使用相同的筑迹 MCP 工具。

## 可选连接

用 `codex mcp get case-atlas --json` 查看个人配置。已启用时无需重复添加。运行筑迹后，核对目标资料库的端口。当前项目用 8786，源码正式库用 8784，安装版独立资料库用 8788。工具只连指定的 `127.0.0.1` 端口，不会自动切库。请只在希望 Codex 读取该库的工作环境中接入。连接后，返回的项目名、课题名和短摘录可能进入模型上下文。工作台的离线设置不会关闭外部 Codex 会话。

## 跨项目对比和保存

本机的滨水博物馆在 8786 库。需要重新启动时，在仓库根目录运行 `python -X utf8 -B -m studio --demo --no-browser`。在这个项目里打开 Codex，使用 `$atlas-research` 检索既有研究，指定**保存目标**与**参考课题**。配置刚添加时，已有对话的工具列表可能需要新开对话才能更新。

例如「用 $atlas-research，从滨水博物馆的前广场与入馆出发，查湖滨宾馆的落客前庭与大堂。先给出两个方案，不保存。」确认后再要求「把对比分析保存到滨水博物馆，并给我项目成果页和本机路径」。

保存成功后，`view` 可在工作台定位这份成果，`location` 指向磁盘文件，`link` 用于下载副本。也可从侧栏「项目成果」打开文件夹。更换课题后，成果页显示该课题所属项目的全部成果。若保存中途断开，请先检查成果列表，重试会生成另一份。

从仓库根目录一次性测试精简查询，不修改设置。

```powershell
python -X utf8 -B -m studio.bridge --port 8786 --lookup "博物馆入口如何借鉴酒店前庭" --limit 3
```

如果选择在个人 Codex 中长期添加本机工具，可以在项目根目录运行以下命令。也可以在 Codex 的 MCP 设置里添加相同命令和参数。

```powershell
$python = (Get-Command python).Source
$bridge = (Resolve-Path -LiteralPath studio/bridge.py).Path
codex mcp add case-atlas -- $python -X utf8 -B $bridge --port 8786
```

使用安装版内置的 Python 时，命令路径为 `%LOCALAPPDATA%\Programs\CaseAtlas\runtime\python.exe`，参数为 `-X utf8 -B -m studio.bridge --port 8788`。若安装时沿用旧资料库，端口改用 8786。需要保存功能时，在桥接程序参数末尾加入 `--allow-save`，重新加载连接。移除长期连接可用 `codex mcp remove case-atlas`。

## 一次核对多个课题

用 `atlas_lookup` 列出课题后，已知编号时将 `topics` 和 `query` 一起传入。下面的占位编号应替换为本机实际返回的值。也可以只传 `topics` 查看各课题的正式案例。

```json
{"topics":["博物馆课题编号","宾馆课题编号"],"query":"前庭 落客 门厅 入口广场 开敞"}
```

在 PowerShell 中直接核对相同结果，无需调用模型。

```powershell
python -X utf8 -B -m studio.bridge --port 8786 --lookup "前庭 落客 门厅 入口广场 开敞" --topics "博物馆课题编号" "宾馆课题编号"
```

- 一次传入 1 至 4 个不同编号。`topics` 只与 `query` 同用，不与 `topic`、`offset` 或 `limit` 混用。编号有误时整次查询失败，不会放宽到其他项目。
- 各课题单独排序，结果按传入顺序排列。每项列出问题、正式案例总数 `saved`、前 30 个正式案例和课题链接。提供 `query` 时另附最多 3 条摘录。没有命中也保留课题，返回空的 `evidence`。
- 摘录可能是课题标题、资料题名、个人判断或待读图记录。只有各案资料都能支持的结论才可写成共同点。用 `items` 保存时，每条都要保留所属课题与正式案例的编号。
- 使用此前的安装版时，可继续按 `topic` 逐个查询。启用合并查询需同时更新工作台与桥接程序，并重新打开客户端会话。[两端的实测记录](agent-clients.md#双端实测)列出了同一对课题的结果。

| 工具 | 作用 | 边界 |
|---|---|---|
| `atlas_lookup` | 无参数分页列课题，传入 `topic` 看正式案例，传入 `query` 跨项目查证据 | 每轮默认 5 条，最多 10 条课题。按编号看课题时显示前 30 案。每个命中最多 3 段证据，每段最多 150 字加省略号，图片不进入对话 |
| `atlas_save_report` | 传入目标课题、模板和 1 至 12 个正式案例，向目标项目新增 Word 文件 | 仅显式开启后可调用。不能指定磁盘路径、修改或删除已有文件。重复生成会各存一份 |

试用指令可以写成「查找以前做过的酒店前庭与博物馆入口研究。只列三个有正式案例支持的做法，附原课题链接。待核实的内容单列。」确认案例后再要求「把这两个案例做成对比报告，保存到我指定的博物馆课题所属项目。」

## 本机对照实验

用两个虚构项目和公开案例组成隔离库。每组查询相同的两个课题编号，各开一个临时只读会话。要求返回项目、课题、首个正式案例三个名称。答案分别为梧桐巷庭院住宅、起居空间的分与合、罗比住宅，以及城际铁路南站、站前集散与入口识别、华盛顿联合车站。未发送真实项目或个人图纸。启动程序为 Codex CLI 0.180.0-alpha.5.1，模型 `gpt-6.3-astra`，低推理强度。实验比较的是两次短查询，未测大规模调研总成本。

下表为每题平均词元（Token）数，缓存已包含在总输入中，未缓存输入等于总输入减去缓存读取。耗时包含启动和工具调用，不是首字延迟。

| 路径 | 正确题数 | 总输入 | 缓存读取 | 未缓存输入 | 输出 | 秒 |
|---|---:|---:|---:|---:|---:|---:|
| 命令行（CLI）直接用 MCP | 2/2 | 34,258.5 | 29,620.5 | 4,638 | 93.5 | 14.45 |
| App Server 直接用 MCP | 2/2 | 41,266.5 | 27,309.5 | 13,957 | 104.5 | 11.75 |
| App Server 显式加载 Skill 并用 MCP 取数 | 2/2 | 36,973.5 | 30,799.5 | 6,174 | 100.5 | 10.45 |
| ACP 适配器启动 Codex 并用 MCP 取数 | 2/2 | 43,915.5 | 39,442 | 4,473.5 | 109 | 13.50 |
| Skill 调用本机脚本，执行服务不可用 | 0/2 | 59,161.5 | 53,400 | 5,761.5 | 220 | 20.45 |

[逐次记录](codex-benchmark.json)依次使用 `mcp`、`onlyMcp`、`skillMcp`、`acp`、`skill` 标识。命令行统计来自 [Codex 非交互模式](https://developers.openai.com/codex/noninteractive) 的 `turn.completed`。App Server 对照用 [skills/list、显式 skill 输入和 thread/tokenUsage/updated](https://developers.openai.com/codex/app-server)。ACP 采用 v1 协议，声明 `clientCapabilities.session.tokenUsage` 后按[适配器计数规则](https://github.com/agentclientprotocol/codex-acp/blob/v2.18.0/docs/token-usage.md)累加每次模型调用的 `token_usage`。两次 ACP 回答有额外的进度句，按三字段内容判对，未达到严格的单行输出要求。

最早一次命令行试连忽略了用户配置，MCP 和 Skill 各一次在 90 秒后超时，没有收到完整用量，未计入表内。改为使用本机现有登录配置、关闭子进程标准输入、固定模型后得到表内结果。Skill 纯脚本路径的嵌套 Windows 沙盒报告运行服务不可用，未放宽沙盒权限。直接在隔离库运行技能第一步的脚本能得到正确答案。另用 App Server 显式加载原 Skill 并以 MCP 取数时成功两次。失败记录包含重试，不能当作成功一次的成本。

**解读**　没有证据表明单独换成 ACP 就能稳定节省词元。App Server 加载 Skill 后，两道题分别比直接用 MCP 多 3,205 和少 11,791 个输入词元。模型调用次数、缓存热度、客户端提供的工具和指令均会变化。样本不足以外推固定节省比例，也不直接代表账单。

可重复控制的是返回内容。相同课题下，`studio.codex --demo --topic` 的完整简报与 `atlas_lookup` 返回的 UTF-8 正文，住宅为 1,159 与 361 字节，车站为 9,465 与 370 字节。后者省掉了候选列表、逐图外链和同步细节。这里比较字节，不把字节换算成词元。查历史研究先索引后展开；本地检索、导入和生成报告均可不调用模型。
