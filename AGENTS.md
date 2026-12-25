# 建筑调研项目维护说明

本项目独立运行，以每个设计课题为单位管理来源、关键词、原文快照（Snapshot）和历史差异。先看 [README.md](README.md) 和[新建课题指南](projects/README.md)。

## 文件与职责

| 文件 | 用途 |
| --- | --- |
| [examples/architecture/__main__.py](examples/architecture/__main__.py) | 命令行入口、定时检查、按维度展示摘录和最近五条变化 |
| [monitor.py](monitor.py) | 读取配置、判断检查时间、管理每个课题的 SQLite 历史库 |
| [source_reader.py](source_reader.py) | 读取本地资料和公开静态网页、截取正文 |
| [analysis_engine.py](analysis_engine.py) | 分句、关键词匹配和前后版本比较 |
| [tests/](tests/) | 离线测试，包含课题隔离、读取与变更去重 |
| [examples/architecture/pack.py](examples/architecture/pack.py) | 从列出的代码和虚构样例生成本地试用包 |

根目录的三个 Python 模块随本项目独立维护。运行时不依赖其他工作目录。真实课题位于 `projects/<课题名>/`，原文、数据库和输出包不进入版本库。可分发样例位于 `examples/architecture/sample/`，验证修改建议使用临时副本。

## 验证与打包

在项目根目录执行。第一行跑离线测试，第二行只在需要重建试用包时执行，会刷新 `output/design-research-starter.zip`。

```powershell
python -X utf8 -B -m unittest discover -s tests
python -X utf8 -B examples/architecture/pack.py
```

试用包只提供运行样例所需的文件及通用测试。样例原文和配置受校验值保护，改动后需核对是否仍为虚构材料。不要用整目录压缩代替试用包。发布前单独确认资料使用权与许可证。
