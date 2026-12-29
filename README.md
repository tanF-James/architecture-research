# 筑迹 · 建筑案例研究工作台

**[简体中文](README.md)　·　[English](README.en.md)　·　[日本語](README.ja.md)**

**按项目整理资料，按设计问题找回案例。** 筑迹（Case Atlas）把照片、平剖面、来源、读图笔记和成果放在同一个本地工作台。下一次遇到类似的设计问题，可以从当年的判断和依据接着做。

[快速使用](#快速使用) · [主要功能](#主要功能) · [连接 DeepSeek Harness](#连接-deepseek-harness) · [连接 Codex](#连接-codex) · [技术架构](#技术架构) · [贡献](#贡献) · [完整操作指南](GUIDE.zh-CN.md)

**[下载 Windows x64 安装包 · 1.2.0](https://github.com/tanF-James/architecture-research/releases/download/v1.2.0/CaseAtlas-Setup-1.2.0-x64.exe)**　·　[SHA-256](https://github.com/tanF-James/architecture-research/releases/download/v1.2.0/CaseAtlas-Setup-1.2.0-x64.sha256)　·　[版本说明](https://github.com/tanF-James/architecture-research/releases/tag/v1.2.0)　·　[MIT](LICENSE)

![离线资料库展示六个项目的建筑实景、罗比住宅二层平面及窗扇详图，图件下方可回到所属课题](docs/images/local.png)

*图 1　中文版工作台「本地资料」里的八张示例图件。图下的项目名和课题名说明这张图当初为什么被收集。[图件出处](studio/samples/sources.json)*

## 为什么做筑迹

做设计前期调研时，我们常把资料分散在一个个项目文件夹里。文件夹能告诉你图存在哪里，却很难直观地看出，当时为什么留这张图、哪条动线还没想明白、另一个项目是否已经研究过同样的问题。

比如，设计滨水博物馆时，想让游客穿过前广场，进入门厅后突然看到开阔的水面。之前做宾馆时，可能已经研究过落客、前庭和大堂之间的视线变化。只按「博物馆」找，恰好会错过那次研究。

筑迹让一次调研留下三种可以复用的内容。

| 留下什么 | 当时怎样记录 | 下个项目怎样使用 |
| --- | --- | --- |
| 设计问题 | 前厅的开敞感是在什么时候产生的？ | 按空间关系搜索，不必记得项目名 |
| 证据与判断 | 原文描述下行、穿过前厅、再上行。高差与视线的关系还需剖面核对 | 沿命中片段回到图纸和原文，区分记录与推断 |
| 尚未解决的问题 | 宾馆的到达体验能否适应团队参观和安检排队？ | 将旧课题引用到博物馆，在新条件下继续研究 |

目标是提高建筑案例和读图成果的复用率。这里展示的是可复现的工作流程，目前没有长期用户复用率数据。

## 竞品分析与主要优势

以下按一次前期调研中会遇到的任务进行比较。链接指向各产品的公开功能页，表中没有对未验证的能力或付费版本作判断。

| 任务 | 可参考的工具和特长 | 筑迹如何处理这项工作 |
| --- | --- | --- |
| 发现可比的建筑 | [ArchEyes Precedent Finder](https://archeyes.com/precedent-finder/) 可按功能、结构、场地等条件筛选，并排看方案和图纸 | 把筛选放在具体课题下，每轮可以保留不同的选案重点、候选和入库过程 |
| 追到一张图的出处 | [Roark](https://roark.archi/plans/libraries) 将图纸与同一建筑的照片、署名和来源关联 | 针对每张图记录阅读状态、图号、观察与疑问，再从其他项目检索这些记录 |
| 管理本地灵感素材 | [Eagle](https://en.eagle.cool/blog/post/folders-or-tags) 通过文件夹和标签组织素材 | 文件夹可直接接收图片。每张导入的图还对应项目、课题、正式案例和图件类型 |
| 跟踪网页更新 | [Inoreader](https://www.inoreader.com/help/pro/web-feeds/should-i-use-web-feeds-or-track-changes) 可关注链接列表或指定区域的变化 | 把检索到的新案和已知原文的变化分开，保留前后版本，交给研究者判断是否影响原结论 |

**最值得试的是跨项目研究。** 从一个新问题出发，找到以前读过的案例，回看证据，再把比较结果保存到这次设计的项目。查资料、判断和交付可以发生在不同时间。

## 快速使用

### 1. 启动独立示例库

#### 安装 Windows 版

双击安装包，运行环境已内置。升级前请在工作台的「本地资料 → 数据位置与备份」确认资料目录，停止本地服务后备份。安装包未做代码签名。

- **自己的项目**　从桌面打开「筑迹」。工作台会在本机浏览器中打开，首次新建资料库默认离线。
- **跟着示例操作**　从开始菜单打开「筑迹 · 示例库」，进入「滨水博物馆 → 前广场与入馆」，再点「问研究库 → 从酒店前庭到博物馆」。可直接继续下文第 2 步。示例库与个人库分别保存。
- **切换语言**　在左侧标志下方选择简体中文、English 或日本語。浏览器会记住选择，原始资料与导出模板保留原文。

![筑迹工作台在简体中文、英文和日文下的侧栏及问研究库入口](docs/images/languages.png)

#### 从源码启动

准备 Python 3.11 或更高版本和现代浏览器。工作台运行只用 Python 标准库，无需安装前端依赖或配置模型。下载源码并解压后，Windows 用户可以双击 [studio-demo.cmd](studio-demo.cmd)。也可用 Git 执行以下命令。

```powershell
git clone https://github.com/tanF-James/architecture-research.git
cd architecture-research
python -X utf8 -B -m studio --demo
```

| 用途 | 启动方式 | 默认地址 | 数据目录 |
| --- | --- | --- | --- |
| 试用医院、宾馆和博物馆 | `python -X utf8 -B -m studio --demo` | [示例库](http://127.0.0.1:8786/) | `.state/showcase/` |
| 开始自己的设计项目 | `python -X utf8 -B -m studio` 或 [studio.cmd](studio.cmd) | [个人库](http://127.0.0.1:8784/) | `.state/studio/` |

源码版与安装版的默认资料目录不同。上表中的地址及路径仅用于源码版。

首次试用建议先在「本地资料」切换离线模式，再到「项目与课题」点击「添加离线示例」，即可看到图 1 的六项额外设计委托和八张本地图件。委托为虚构练习，建筑案例和档案图件有真实来源。以下截图均来自独立演示环境。

![项目与课题按建筑类别筛选，展开滨水博物馆后能看到前广场与入馆的研究问题](docs/images/projects.png)

*图 2　用左侧项目树选择课题。展开「滨水博物馆」，点击「前广场与入馆」。*

### 2. 先选保存目标，再检索旧研究

确认顶部显示「滨水博物馆 / 前广场与入馆」。打开「问研究库」，范围选「所有项目」，点击「从酒店前庭到博物馆」。也可以粘贴这句并点「查找旧研究」。

> 博物馆前广场怎样获得开阔感？之前酒店前庭与前厅是如何衔接的？

![搜索命中两个课题，第一条是湖滨宾馆的落客前庭与大堂，动线摘录和来源可回查](docs/images/recall.png)

*图 3　这组示例命中两个课题。点击「定位资料」核对原文，或「查看原档案」回到宾馆案例。*

[汤山云夕酒店的原文](https://www.archiposition.com/items/700ccd79e0)给出从前广场下行、经过前厅、再上行到大堂的顺序。[招商局历史博物馆及微波山公园](https://www.archiposition.com/items/20240809112237)记录了半地下入口和室外游览路径。一个值得试画的方案是让馆门从广场上就清晰可见，把完整水景留到门厅展开。还需在平面上核对排队范围，在剖面上核对视线与标高。

### 3. 选两个案例，生成对比

点「生成成果 → 案例对比」。核对酒店和博物馆两条记录已勾选，输出方式选「保存 Word 到『示例 · 滨水博物馆』的项目文件」，再点「保存到项目」。窗口提示「仅文字」代表没有本地原图可嵌入，已登记的外站图件仍可列在出处索引中。

![跨项目选案窗口选中酒店与博物馆，保存位置提示指向博物馆课题](docs/images/selection.png)

*图 4　先看绿色保存提示，再确认两案。每份成果最多选择 12 个正式案例。*

### 4. 找到报告原件

保存后会跳到「项目成果」。以后任选滨水博物馆下的课题，再点侧栏「项目成果」即可找到。卡片上的「研究来源」能回到每个案例，「打开所在文件夹」可在 Windows 定位原件，也能复制路径或下载副本。

![项目成果页显示报告摘要、两条研究来源、本机文件路径及打开文件夹和下载按钮](docs/images/reports.png)

*图 5　演示库中带自定义标题的成果示例。网页直接生成的成果默认使用模板标题。图中盘符和编号因电脑和项目而异。*

> **保存位置**　项目内保存的 Word 文件位于 `<数据目录>/研究成果/<项目名>【项目编号】/`。同名成果各保留一份。若只选「下载 Word」或「下载离线网页」，请到浏览器的下载位置查找。

## 主要功能

### 项目、课题与多轮选案

- **建立层级。** 用「项目与课题」区分公共建筑、住宅、商业和工业等类别。同一个医院项目可以同时研究急救落客、候诊庭院和医患流线。每个课题有独立的问题、笔记、来源和案例库。
- **分轮推进。** 「发现案例 → 新建批次」可将第一轮的前广场与第二轮的门厅采光分开。可回到旧批次，暂缓精筛，或直接入库。移除的候选可在「已移除」恢复。正式库按课题共享。
- **筛选专业来源。** 从 [ArchDaily](https://www.archdaily.com/)、[谷德](https://www.gooood.cn/)和[有方](https://www.archiposition.com/)的本地索引与可用公开入口找线索，按实景、平面、剖面和总图查看。部分网站会限制自动访问，覆盖范围取决于来源、网络和是否启用 Brave Search。入选索引的图纸仍需对照原图核实。

### 读图与离线整理

在「本地资料」打开罗比住宅二层平面，放大楼梯、壁炉和起居室的交界处。先记录图上可见的位置关系，再写一个需要剖面或现场资料才能验证的问题。保存读图记录后，可以用其中的关键词查回这张图。

![罗比住宅二层平面在本地打开，右侧是来源、阅读状态和读图记录](docs/images/plan.png)

*图 6　美国历史建筑测绘档案（Historic American Buildings Survey，HABS）中的罗比住宅。预览用于定位，量测请核对原图比例。*

| 输入方式 | 适用场景 | 工作台行为 |
| --- | --- | --- |
| 「添加案例」或「补充资料」 | 手里已有几张照片或图纸 | 选择、粘贴或拖入 JPG、PNG、WebP，可逐张调整图名和类型。每批最多 20 张，单张 20 MB，合计 60 MB |
| 「本地资料 → 文件夹同步」 | 用文件管理器持续整理 | 启用后按「项目 / 课题 / 已入库案例 / 图件类型」投放。服务约每 8 秒扫描一次，连续两轮稳定后复制。删除投放文件保留库图 |
| 「添加文件」 | 保存任务书、模型或图纸文件 | 每份最多 100 MB。PDF、TXT、Markdown 可预览，其他支持格式下载后用相应程序打开 |

「离线模式」暂停工作台的网络检索、订阅复查、原站图和模型请求。笔记、本地搜寻、文件夹导入和模板输出仍可用。原站链接不会自动变成本地图片。详见[投放目录和排错](docs/folder-sync.md)。

### 持续更新与成果交付

服务运行且联网时，可按周重查关键词、按日复查已登记的公开静态网页。每次成功复查会和上一份原文快照（Snapshot）比较。失败时保留旧记录。打开「更新动态」可查看差异、采纳意见或保留原判。网页正文变动与图件更新分别处理。

「对比研究」可并排查看最多 6 案。「生成成果」可从多个课题选择 1 至 12 案，生成调研报告、案例对比或建筑图册。Word 便于继续编辑，独立 HTML 可离线查看或打印。模板整理已有记录，额外的设计分析可由研究者或 Codex 提供。[成果格式和引用规则](docs/deliverables.md)

## 连接 DeepSeek Harness

保持工作台运行。在本仓库执行 `python -X utf8 -B -m studio.connect --port 8786 --deepseek-account --check`，生成本机连接配置与单独的账号登录补丁。命令只检查查询和权限，不会调用模型。无界面模式可按需加载已有账号，保存 Word 需要另加 `--allow-save`。详见[客户端配置与实测](docs/agent-clients.md)，包括如何选择资料库、使用 API 密钥或复用已登录的 DeepSeek 账号。

## 连接 Codex

项目内的[调研技能（Skill）](.agents/skills/atlas-research/SKILL.md)说明如何核对证据和选择目标课题。[模型上下文协议（Model Context Protocol，MCP）服务](studio/bridge.py)提供查询和保存工具。工作台可以独立使用，连接 Codex 属于可选配置。

在已安装 Codex 命令行工具的 Windows 电脑上，保持示例库运行，另开 PowerShell 并切到仓库根目录。首次连接时执行以下命令。已有连接请先用最后一行查看，避免重复注册。

```powershell
$python = (Get-Command python).Source
$bridge = (Resolve-Path -LiteralPath studio/bridge.py).Path
codex mcp add case-atlas -- $python -X utf8 -B $bridge --port 8786 --allow-save
codex mcp get case-atlas --json
```

- 个人库请改用 `8784`。只读时去掉 `--allow-save`。工具固定连接所选端口，切换浏览器标签不会切换数据源。
- 在本仓库新开 Codex 对话，先要求「用 `$atlas-research` 查滨水博物馆的入馆研究和湖滨宾馆的前庭研究，各找一个有动线记录的案例，列出出处，暂不保存」。再要求「用刚才两案生成对比报告，保存到滨水博物馆的前广场与入馆，返回成果页和本机路径」。
- 已知课题编号时，用 `atlas_lookup` 的 `topics` 和 `query` [一次核对多个课题](docs/codex-connection.md#一次核对多个课题)。每个课题独立返回正式案例和摘录，未命中时保留该课题。
- `atlas_lookup` 返回课题、案例编号或证据片段。`atlas_save_report` 按指定的目标课题新增 Word 文件，回执带有 `view`、`location` 和 `link`。写入可能已完成时先查「项目成果」，避免重复保存。移除连接用 `codex mcp remove case-atlas`。
- 若要检索新案并送入候选区，参见[联网调研与定时任务](docs/codex-research.md)。候选仍需用户确认入库。[连接方式与词元（Token）实测](docs/codex-connection.md)说明各次测试的条件和局限。

## 技术架构

```mermaid
flowchart LR
    UI["浏览器工作台"] -->|HTTP| S["本机 Python 服务"]
    C["Codex 与项目技能"] -->|MCP stdio| B["bridge.py"]
    B -->|HTTP| S
    S --> R["选案、跨项目检索与报告"]
    S --> W["来源复查与图件导入"]
    R --> D[("项目与课题 JSON、图件和成果")]
    W --> D
    W --> H[("SQLite 原文快照与差异")]
    S -.-> X["可选的专业站与模型服务"]
```

[依赖图、分层边界与验证方法](docs/architecture.md)

| 模块 | 代码入口 | 职责 |
| --- | --- | --- |
| 界面与本机接口 | [static/client.js](studio/static/client.js) · [http_api.py](studio/http_api.py) | 浏览器请求、上传下载和本机 HTTP 校验 |
| 服务与后台任务 | [service.py](studio/service.py) · [jobs.py](studio/jobs.py) | 协调课题编辑、联网检索和定期复查 |
| 数据与项目文件 | [storage.py](studio/storage.py) · [portfolio.py](studio/portfolio.py) | 读写课题与项目登记，保存文件并记录来源 |
| 发现与复查 | [matching.py](studio/matching.py) · [discovery.py](studio/discovery.py) · [plates.py](studio/plates.py) · [monitor.py](monitor.py) | 拆分检索词，解析图题和出处，定期检查正文 |
| 知识检索 | [memory.py](studio/memory.py) · [workbench.py](studio/workbench.py) | 本地词表、同义表达和短语匹配，返回可回查的记录。只命中题名的结果需要复核 |
| 图件与报告 | [folder_sync.py](studio/folder_sync.py) · [deliverables.py](studio/deliverables.py) | 检查文件稳定性和归属，登记项目文件，生成 Word 或 HTML |
| 可选模型 | [models.py](studio/models.py) | 在「问研究库」配置本机 Ollama 或 OpenAI，辅助拟定检索词、归纳文字证据 |

**数据与备份。** `designs.json` 保存项目及文件登记，课题目录里的 `project.json`、`images/` 与 SQLite 历史库分别保留研究记录、图件和变化。备份前停止本地服务，复制整个数据目录。关闭浏览器标签页不会停止服务，可在启动终端按 Ctrl+C。避免直接改动已登记的文件名。

**隐私。** 联网检索会向相应站点发送查询，远程预览会请求图片。外部模型或 Codex 可能收到问题和检索片段。工作台离线开关只影响自身请求。分享报告前检查笔记、图片元数据和使用权限。

## 贡献

欢迎建筑师、学生和开发者[反馈问题](https://github.com/tanF-James/architecture-research/issues)或提交合并请求（Pull Request）。最有用的反馈通常是可复现的错配，例如「想找门厅视线，结果只命中了酒店名称」。

1. 写明使用的库、操作系统、Python 版本、查询、预期和实际结果。用虚构项目复现，去掉委托方、密钥和个人路径。
2. 修改检索时附一组应命中和不应命中的问题。变更图件规则时附来源、图题、预期类型及可分发的最小样例。修改报告时验证目标项目、旧文件和来源项目。
3. 在仓库根目录运行以下检查。界面测试需要有内置测试运行器的 Node.js。界面有变更时同步更新相关截图和三份文档。

```powershell
python -X utf8 -B -m unittest discover -s tests
node --test tests/test_inbox_ui.cjs tests/test_navigation.cjs
git diff --check
```

[检索评测](docs/knowledge.md) · [三个主题的验收记录](docs/research/README.md) · [原命令行课题指南](projects/README.md)

## 参考项目与资料

- [Architectural Research Skill](https://github.com/light24-arch/architectural-research-skill) 的前期调研流程启发了按设计问题选案、人工确认以及补充已有研究的做法。
- [PM Skills](https://github.com/phuryn/pm-skills) 和 [Knowledge Work Plugins](https://github.com/anthropics/knowledge-work-plugins) 提供了按任务比较竞品的思路。以上项目均为方法参考，运行筑迹无需安装。
- [医院](docs/research/hospital.md)、[宾馆](docs/research/hotel.md)、[博物馆](docs/research/museum.md)简报列出各案的专业媒体出处与待核实问题。[离线示例来源表](studio/samples/sources.json)逐张链接至 Wikimedia Commons 档案页。

**许可说明。** 本项目代码采用 [MIT 许可证](LICENSE)。照片、图纸和文章按各自来源的权利说明使用，详见[演示图件来源](studio/samples/sources.json)。请勿将个人研究库、受限图纸或密钥提交到仓库。
