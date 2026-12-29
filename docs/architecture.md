# 筑迹的依赖关系与分层

从一个设计问题出发看代码。要让「滨水博物馆的入口」搜到「湖滨宾馆的前庭」，先看 [memory.py](../studio/memory.py) 的召回规则和 [matching.py](../studio/matching.py) 的词表。想把这两项研究写进同一份报告，再看 [workbench.py](../studio/workbench.py) 的选案校验、[deliverables.py](../studio/deliverables.py) 的文档生成和 [portfolio.py](../studio/portfolio.py) 的成果登记。

## 从入口到数据

下图表示运行时调用与数据流。虚线表示按需执行的步骤。完整的 Python 导入关系可以用文末命令从源码生成。

```mermaid
flowchart TD
    UI["浏览器界面"] --> JS["client.js"]
    JS -->|HTTP| HTTP["http_api.py"]
    MCP["Codex / Claude Code / DeepSeek Harness"] -->|MCP stdio| Bridge["bridge.py"]
    Bridge -->|HTTP| HTTP
    Boot["desktop.py / python -m studio"] --> Main["__main__.py · 启动与单写入锁"]
    Main --> HTTP
    Main --> S
    HTTP --> S["Studio · 校验、调度、提交"]
    S --> W["workspace · 案例与批次"]
    S --> K["workbench · 检索与成果"]
    W --> Core["matching / records / media / batches"]
    K --> Memory["memory · 跨项目召回"]
    Memory --> Core
    K --> Report["deliverables · Word / HTML"]
    K --> Files["portfolio · 登记文件"]
    S --> Store["storage · ProjectStore"]
    Store --> Disk[("项目、课题、设置 JSON")]
    Files --> Vault[("项目文件与报告")]
    S -.-> Jobs["jobs · 检索和复查"]
    Jobs --> Search["discovery / publishers / plates"]
    Jobs --> Tracking["tracking → monitor"]
    Tracking --> DB[("SQLite · 快照与差异")]
    S -.-> Models["models · 可选模型"]
    Brief["codex · 只读摘要"] --> Store
    Sync["sync · 预检和投递"] --> Store
    Sync -.-> Queue["inbox · 候选队列"]
    Queue -->|工作台消费| S
```

[多客户端配置](agent-clients.md)由 [connect.py](../studio/connect.py) 在本机生成，三种客户端共用桥接协议和同一套权限检查。

## 各层职责

| 层次 | 代表模块 | 修改边界 |
| --- | --- | --- |
| 入口与装配（Composition Root） | [desktop](../studio/desktop.py)、[__main__](../studio/__main__.py) | 选择资料库和端口，取得写入锁，连接服务和请求处理器，启动周期任务。Windows 的关联库沿用原目录。 |
| 传输适配（Transport） | [client.js](../studio/static/client.js)、[http_api](../studio/http_api.py)、[bridge](../studio/bridge.py) | 浏览器统一处理 JSON、二进制上传、下载文件名和错误。HTTP 处理器校验来源、大小和类型，把操作交给服务。模型上下文协议（Model Context Protocol，MCP）桥接器只开放受限的查询与可选保存工具。 |
| 应用服务（Application Service） | [service](../studio/service.py)、[jobs](../studio/jobs.py)、[workbench](../studio/workbench.py) | `Studio` 协调离线策略、并发、提交和状态返回。`ResearchJobs` 管理订阅、来源复查和图件刷新。`workbench` 负责跨项目查询、选案和成果保存。 |
| 本地业务规则（Domain） | [workspace](../studio/workspace.py)、[batches](../studio/batches.py)、[memory](../studio/memory.py)、[matching](../studio/matching.py)、[media](../studio/media.py)、[records](../studio/records.py) | 课题、候选、批次、排序、图件来源规则和输入校验。`workspace` 使用 [catalog](../studio/catalog.py) 的随包索引。`memory` 只依赖 `batches`、`matching` 和 `records`。 |
| 持久化与文件（Persistence） | [storage](../studio/storage.py)、[portfolio](../studio/portfolio.py)、[local_images](../studio/local_images.py)、[folder_sync](../studio/folder_sync.py)、[inbox](../studio/inbox.py) | `ProjectStore` 统一读写项目登记、课题与偏好。文件登记、图片存放、文件夹投放及 Codex 投递各自管理专用路径。 |
| 外部服务适配（Adapters） | [discovery](../studio/discovery.py)、[publishers](../studio/publishers.py)、[plates](../studio/plates.py)、[models](../studio/models.py)、[tracking](../studio/tracking.py) | 通用搜索、专业站、图件解析和可选模型各有入口。`tracking` 负责将课题来源转换为独立监测器的配置。 |

## 三条容易混淆的路径

1. **读取与投递。** [codex.py](../studio/codex.py) 可以在工作台关闭时读摘要，读取不存在的资料库不会创建目录。[sync.py](../studio/sync.py) 默认预检，显式 `--collect` 才接入专业站图件读取器，`--submit` 才写入投递队列。后台或打开课题时消费队列，按回执确认同步。三个入口都核对 `project.json` 内的课题编号与目录名。
2. **本地检索与联网检索。** 本地召回、图件分类、报告生成可以脱离搜索提供方运行。联网检索由 `Studio` 检查离线模式和课题忙碌状态，再由 `ResearchJobs` 发起。检索等待网络响应时释放文档锁，返回后在锁内以当前课题副本合并，保留发起检索时的批次。后台任务通过传入的提交函数保存结果。
3. **生成与保存。** `generate` 返回文档供浏览器下载，`export` 返回案例压缩包，`saveReport` 将 Word 文档保存到目标项目并登记来源。网页与 MCP 的保存请求共用同一条校验和写入路径。项目登记失败会清理本次新建的文件。JSON 文件采用临时文件替换，跨文件和 SQLite 的写入没有统一事务。

## 依赖变化

以 `8d42adc` 为基线。统计范围是根目录三个 Python 模块和 `studio/*.py`，包含包入口、函数内导入及可选分支。按模块对去重。传递依赖（Transitive Dependency）统计从起点能到达的其他模块，排除起点自身。浏览器、标准库、文件读写和运行时回调均不算 Python 模块导入。

| 检查项 | 调整前 | 调整后 |
| --- | ---: | ---: |
| 涉及循环依赖（Circular Dependency）的模块 | 5 | 0 |
| 启动入口 `__main__` 直接依赖 | 8 | 2 |
| 跨项目检索 `memory` 可达模块 | 6 | 3 |
| 项目文件 `portfolio` 可达模块 | 22 | 3 |
| 成果生成 `deliverables` 可达模块 | 10 | 6 |
| 含浏览器 `fetch` 调用的脚本 | 3 | 1 |
| Python 模块总数 | 30 | 40 |
| 项目内部直接导入关系总数 | 76 | 92 |

之前 `portfolio`、`examples` 和 `showcase` 为了保存登记文件而导入 `service`，`service` 又直接使用这些模块或经 `workbench` 调用它们。现在登记变更通过 `commit_designs` 交给持有写入锁的工作台，文件写入细节归 `storage`。拆分使显式导入关系增加，核心模块可以单独加载。`Studio` 仍是集中协调点，文件夹同步与示例安装仍需工作台实例。静态检查只验证源码中的导入边界。

## 运行与验证

- 源码运行依赖 Python 3.11 及以上版本的标准库与现代浏览器。页面按 [index.html](../studio/static/index.html) 中的顺序加载脚本。Node.js 用于界面测试。
- [独立课题命令行](../examples/architecture/__main__.py) 与工作台共用 [monitor.py](../monitor.py)。它通过 [source_reader.py](../source_reader.py) 读取资料，通过 [analysis_engine.py](../analysis_engine.py) 比较内容。这个入口可独立运行。
- 专业站网络、Brave、模型服务和 Codex 均按需要启用。安装包的文件清单见 [windows/build.py](../windows/build.py)。本轮没有引入新的第三方包，也没有改动已有资料库格式。
- [依赖检查](../tests/test_dependencies.py) 会检查导入环、核心模块允许的依赖，以及离线读写路径是否拉入联网提供方或服务入口。修改模块后可以在仓库根目录运行下列命令。

```powershell
python -X utf8 -B tests/test_dependencies.py --graph
python -X utf8 -B -m unittest discover -s tests
node --test tests/test_navigation.cjs tests/test_inbox_ui.cjs
```
