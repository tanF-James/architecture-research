# 建筑案例调研

这个项目帮助设计师围绕一个具体问题比较案例。你可以给每个设计课题单独指定资料、观察维度和检查频率，再查看各方案的原文摘录与历次变化。

## 第一次使用

在 Windows 双击 [start.cmd](start.cmd)，或在项目根目录运行下面的命令。需要 Python 3.11 或更高版本，仅使用标准库。内置样例离线运行。

```powershell
python -X utf8 -B -m examples.architecture
```

样例的问题是「社区图书馆夜间只开放自习区，读者需要穿过哪些空间？」庭院馆从侧门进入，河岸馆经过共享门厅再上楼。程序按空间布局、出入动线、立面与遮阳列出两份虚构方案的原文。首次成功采集建立基线（Baseline），后续可看到具体删改。历史记录仅保存在本地。

## 开始自己的课题

按[新建课题指南](projects/README.md)复制配置和文字资料，给不同设计项目各建一个文件夹。每次指定需要运行的课题即可。

```powershell
python -X utf8 -B -m examples.architecture '.\projects\社区图书馆'
python -X utf8 -B -m examples.architecture '.\projects\社区图书馆' --watch
```

第一行立即检查一次。第二行在当前窗口持续运行，按各来源的间隔检查，按 Ctrl+C 退出。修改配置后重启。同一课题一次只运行一个进程。项目没有注册系统计划任务。

| 想做什么 | 去哪里 |
| --- | --- |
| 查看虚构案例和配置 | [样例说明](examples/architecture/README.md)、[watch.json](examples/architecture/sample/watch.json)、[素材目录](examples/architecture/sample/inbox/) |
| 保存实际调研材料 | [projects/](projects/) 下每个课题各有一份 `watch.json` 和 `inbox/` |
| 备份一项研究 | 停止该课题后，复制整个课题目录，包括隐藏的 `.state/watch.sqlite3` 历史库 |
| 了解实现、测试和打包 | [项目维护说明](AGENTS.md) |

## 当前能力和边界

- 支持指定的本地文字资料和无需登录的公开静态网页。按关键词提取可核对的原文，比较相邻版本，记录每个来源的变化。抓取失败时保留上一次成功记录。
- 目前需要自己选案例、提供来源。图纸和照片要先整理成带图号或页码的文字说明。未匹配到关键词不代表方案缺少该设计，资料改动也不等于建筑已改造。
- 后续优先验证真实建筑课题中的资料组织与证据追溯，再考虑自动发现案例和图纸识读。项目尚未指定开源许可证。
