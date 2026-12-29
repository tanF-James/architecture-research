# 从本机客户端查询筑迹并保存报告

[Codex](codex-connection.md)、[DeepSeek Harness](#deepseek-harness) 和其他兼容客户端共用[筑迹桥接程序](../studio/bridge.py)。模型上下文协议（Model Context Protocol，MCP）工具通过标准输入输出（stdio）连接，再由桥接程序请求本机工作台。客户端负责账号、模型和费用。筑迹只负责查询指定资料库并按授权保存文件。

## 先选资料库

在源码仓库根目录打开一个终端，运行示例库。已在使用对应工作台时，直接核对浏览器地址栏的端口即可。

```powershell
python -X utf8 -B -m studio --demo --no-browser
```

| 资料库 | 常用端口 |
| --- | --- |
| 源码示例库，或 Windows 安装版沿用的旧库 | 8786 |
| 源码个人库 | 8784 |
| Windows 安装版独立库 | 8788 |
| Windows 安装版独立演示库 | 8789 |

另开终端，在同一仓库运行下列命令。它会在 `output/connections/8786-readonly/` 生成包含本机绝对路径的配置，并通过桥接程序查询一次。`--check` 验证工作台和工具权限，不调用模型、不保存报告，也不检验账号是否有效。换库时更改端口，移动源码或更换 Python 环境后重新生成配置。

```powershell
python -X utf8 -B -m studio.connect --port 8786 --check
```

## Codex

按[连接步骤](codex-connection.md#可选连接)查看或添加 `case-atlas`。从项目根目录打开新会话，使用 [`$atlas-research`](../.agents/skills/atlas-research/SKILL.md) 核对课题与证据。已有连接时先查看当前端口和 `--allow-save`，无需再注册第二次。

## Claude Code

- 从仓库根目录启动 Claude Code。项目级 [`.mcp.json`](../.mcp.json) 使用 `python` 和相对路径，连接 8786，只读。首次使用请核对本机命令后批准 `case-atlas`。用 `/mcp` 检查连接。仓库中的 [`/atlas-research`](../.claude/skills/atlas-research/SKILL.md) 会引导客户端读取[同一份调研流程](../.agents/skills/atlas-research/SKILL.md)。
- 如果扩展找不到 Python，或需要不同端口，可以在 Claude Code 命令行中指定生成的配置。下面命令只为该次会话加载所选 MCP 配置，其他自定义 MCP 服务不会一起加载。日常使用不需要额外注册同名服务。

```powershell
claude --strict-mcp-config --mcp-config ./output/connections/8786-readonly/claude.json
```

Claude Code 的[项目配置和授权](https://code.claude.com/docs/en/mcp)与[项目技能](https://code.claude.com/docs/en/skills)适用于本地开发环境。此处没有配置 Claude 网页聊天或 Claude Desktop。

## DeepSeek Harness

有 `dsh` 命令时，先核对配置，再按需启动 Web 界面。`--patch` 在本次启动时追加一个服务器，退出后下次不带此参数即可恢复。配置文件为 [DeepSeek Harness 的 stdio 客户端](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md)生成。项目技能由支持扫描 `.agents/skills` 的模式发现。

```powershell
$patch = (Resolve-Path ./output/connections/8786-readonly/deepseek.patch.yml).Path
dsh --profile web --patch $patch --dump-config | Select-String 'mcp-case-atlas|serverName: case-atlas'
dsh --profile web --patch $patch
```

- Windows 桌面版若没有将命令加入 PATH，可在安装目录下找 `resources/runtime/cli/bin/dsh.cmd`，用 `& "完整路径\dsh.cmd"` 代替命令开头的 `dsh`。Web 配置和桌面配置彼此独立。
- 支持[服务器管理](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-manager/README.md)的桌面版可在设置中新增本地 MCP 服务。名称填 `case-atlas`，传输选 `stdio`。将生成文件中的 `command` 填入可执行程序，按顺序逐项填写 `args`，无需密钥。已有同名条目时核对并编辑原条目。`deepseek.patch.yml` 是命令行追加配置，不能当作管理器的 JSON 直接导入。
- 对于没有上述设置界面的旧版，可先用 Web 命令。不要用生成文件覆盖已有的 `cordis.patch.yml`。本项目不会更改用户级配置。

### 已登录桌面账号，命令行仍提示密钥无效

先确认客户端的模型提供方（Provider）。在实测的 0.2.1-rc.2 中，桌面账号登录与 API 密钥是两种选择。桌面端希望使用账号时，在客户端切换提供方并保留所需模型。切换默认值会影响其他桌面会话，操作前可备份用户目录下的 `.dsh/profiles/desktop/cordis.patch.yml`，备份也应留在本机。

无界面模式（Headless）可以单次复用同一系统用户已有的 DeepSeek 登录。以下示例只生成 DeepSeek 的两份补丁。一份指定工作台及权限，另一份启用账号服务并选择 V4 Pro。生成器不会读取密钥、复制登录凭据或修改桌面设置。最后一行会把检索结果交给已登录的模型。

```powershell
python -X utf8 -B -m studio.connect --port 8786 --deepseek-account --check
$dir = (Resolve-Path -LiteralPath ./output/connections/8786-readonly).Path
dsh --profile headless --patch "$dir/deepseek.patch.yml" --patch "$dir/deepseek-account.patch.yml" "用筑迹找出示例库中滨水博物馆和湖滨宾馆的入口研究。只列案例和对应证据，不保存。"
```

如需写入，在生成命令中加 `--allow-save` 并将 `$dir` 改为 `8786-reports` 所在目录。只用 API 密钥时省略账号补丁。不要向已有同名服务的会话重复追加连接。对话没有出现新增参数或工具时，请重新启动对应客户端会话。

## 测试一次跨项目研究

> 用筑迹查找滨水博物馆「前广场与入馆」和湖滨宾馆「落客前庭与大堂」。每个课题选一个有正式案例支持的做法，给出原课题链接，并把待核实的问题单列。先不保存。

默认只开放 `atlas_lookup`。若需要向目标项目新增 Word 报告，另行生成允许保存的配置。该命令本身不会写入资料库。

```powershell
python -X utf8 -B -m studio.connect --port 8786 --allow-save --check
```

将所选客户端命令中的 `8786-readonly` 改成 `8786-reports` 并重新启动该会话。确认有 `atlas_save_report` 后再明确要求保存，并核对回执中的成果页 `view`、本机路径 `location` 和下载链接 `link`。回执中断时先查「项目成果」，重试会再创建一份。返回只读配置即可收回该会话的保存工具。

- **工具可见但查询失败**时，确认工作台进程、端口与所选库。MCP 握手成功只能说明桥接进程已启动。
- **研究数据**可能随查询结果进入客户端模型上下文。工作台离线开关不控制外部客户端。上述工具不提供删除、直接入库或定时调度。检索新案和同步候选需要客户端拥有相应的联网和命令执行能力，按[调研与投递流程](codex-research.md)执行。

## 双端实测

在同一台 Windows 电脑上，Codex 命令行和 DeepSeek Harness 无界面模式各执行一次报告任务。均向对应模型提供了同一对示例课题的摘录，选择相同的两件入库案例，保存到博物馆的「前广场与入馆」。复测仅核查两案共同点，未再次写入。

| 客户端 | 首次生成报告 | 合并查询后的只读复测 |
| --- | --- | --- |
| Codex CLI | 查询 4 次，保存 1 份，33.93 秒 | 查询 1 次，17.71 秒 |
| DeepSeek Harness 0.2.1-rc.2，账号登录，V4 Pro | 查询 4 次，保存 1 份，82.67 秒 | 查询 1 次，20.24 秒 |

两份 Word 的下载内容都与磁盘原件一致，原有项目和课题资料未改动。首次任务明确要求四次分查，复测使用 `topics` 合并查找。实测四次查询共返回 2,680 字节，相同案例和证据合并后为 2,331 字节，均按 UTF-8 正文计算。两个任务的输出长度不同，每格只有一个样本，耗时包含客户端启动。不能据此预测长期速度、费用或词元节省比例。

实跑发现一处需要人工核实的推断。宾馆的下行再上行和博物馆的半地下入口，无法据此认定两案都通过平面转折引导参观者。复测时两端均指出共同点证据不足。写入报告前，建议先核对每个案例各自支持哪些判断。

## 离线连接检查

以下检查使用临时示例库，不向外部模型发送课题内容。

| 客户端 | 已验证 | 尚需在用户环境完成 |
| --- | --- | --- |
| Claude Code 2.1.358 | 识别仓库配置。用独立配置启动时，只读模式发现 1 个工具，报告模式发现 2 个工具 | 首次在自己的会话批准项目连接，确认工作台端口 |
| DeepSeek Harness 0.2.1-rc.2 | Web 模式加载补丁并完成 MCP 握手和工具发现。随附的 MCP 客户端库从宾馆研究中查到前庭资料，并向博物馆保存了对比报告 | 选择 Web 启动参数或在支持管理连接器的版本中配置桌面连接 |

配置与权限检查可通过 `python -X utf8 -B -m unittest discover -s tests -p test_clients.py` 重跑。此测试无需安装两个客户端。客户端的自然语言回答质量、登录状态和定时任务不在测试范围内。
