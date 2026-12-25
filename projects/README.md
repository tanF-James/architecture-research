# 新建一个建筑调研课题

每个课题独立保存配置、资料和历史。例如，在项目根目录下新建「社区图书馆」课题。下列命令只复制原始配置和两份虚构说明，避免沿用样例数据库。

```powershell
$project = '.\projects\社区图书馆'
if (Test-Path -LiteralPath $project) { throw '该课题已存在，请改用新名称。' }
New-Item -ItemType Directory -Path $project | Out-Null
Copy-Item -LiteralPath '.\examples\architecture\sample\watch.json' -Destination $project
Copy-Item -LiteralPath '.\examples\architecture\sample\inbox' -Destination $project -Recurse
python -X utf8 -B -m examples.architecture $project
```

先在副本里试一次。将 `inbox/courtyard.md` 中的挑檐深度从 1.2 米改成 1.8 米，再运行最后一行。「立面与遮阳」会出现一条改动。再次运行仍能看到该记录，数量不会增加。正式调研可以换一个新课题名，从原始模板开始，替换虚构材料后再首次采集。

## 配置文件

打开课题里的 `watch.json`，参考[样例配置](../examples/architecture/sample/watch.json)。用 UTF-8 保存。

| 字段 | 怎么填 |
| --- | --- |
| `project` | 研究问题，例如「学校体育馆晚间对社区开放时，怎样隔离教学区？」 |
| `dimensions` | 维度和对应关键词，如「出入动线」对应「入口、门厅、楼梯」。使用样例中的数组格式 |
| `sources[].id` | 课题内唯一且稳定的来源编号。一个案例有多份资料时分别编号 |
| `product`、`label` | 分别填案例名称、出处或图号，例如「南区体育馆」「首层平面图 A-101」 |
| `kind`、`location` | `file` 配合课题内的 `inbox/说明.md`，或 `web` 配合可公开读取的静态网页地址 |
| `every_minutes` | 持续检查时的间隔分钟数，取 1 至 10080 的整数 |

同一案例更新原文时沿用来源编号、案例名称和文件路径。更换编号、案例名、类型、位置或截取范围会建立新的来源时间线。变更显示标签或检查间隔保留已有历史。

将项目资料保存在自己的课题内，备份时保留该目录下的 `.state/`。本目录下的实际课题默认由 Git 忽略。
