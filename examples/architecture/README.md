# 建筑案例调研 · 社区图书馆

**夜间自习区独立开放时，读者需要穿过哪些空间？** 两份虚构方案分别采用庭院侧门和共享门厅。对照入口、分区和立面摘录，再回到平面图核对闭馆后的开放范围。示例仅包含文字，不联网。

在含 `monitor.py` 的根目录运行，使用 Python 3.11 及以上版本的标准库。

```powershell
python -X utf8 -B -m examples.architecture
```

首次运行输出三个维度的原文，保存两份基线（Baseline）。要验证变化，可以按下方步骤复制一份项目并运行一次，再把副本中[庭院馆方案](sample/inbox/courtyard.md)的挑檐从 `1.2 米` 改为 `1.8 米` 后重跑。「立面与遮阳」会显示一条删增记录。再次运行仍显示这条历史记录，数量不增加。

## 每个项目单独维护

1. 在自己的资料目录新建项目文件夹，只复制 [watch.json](sample/watch.json) 和 [inbox](sample/inbox) 两项。每个项目的历史独立保存在该目录下的 `.state/watch.sqlite3`。
2. 将 `project` 改为本次研究问题，在 `dimensions` 中写维度及关键词。每个来源的 `product` 填案例名，`label` 写出处和图号，`location` 指向该项目 `inbox/` 中的文字资料。若要跟踪允许访问的公开静态网页，将 `kind` 改为 `web`，并把 `location` 换成无需登录的网址。
3. 将下方目录换成实际项目路径。单次运行立即检查所有来源。加 `--watch` 时按各来源的 `every_minutes` 间隔持续检查。示例为 5 分钟。按 Ctrl+C 退出，修改配置后重启。同一目录同时只运行一个实例。

```powershell
python -X utf8 -B -m examples.architecture 'D:\研究\社区图书馆' --watch
```

程序复用[通用监测器](../../monitor.py)，按关键词展示最新成功摘录和最近五条变化。只跟踪已指定的资料，无法自动寻找新案例或解读图纸。资料措辞的变化还需通过图纸版本、设计说明等核实。

独立压缩包解压后可在根目录运行 `python -X utf8 -B -m unittest discover -s tests` 验证资料读取和变化分析。测试中的网络请求使用模拟响应。
