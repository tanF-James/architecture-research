# 筑迹成品生成

调用方在 `studio.lock` 内执行 `studio.deliverables.build(studio, data)`，得到文件名、媒体类型（MIME type）和文件字节。只读取传入工作台中的正式案例与本地图件。生成时不会调用模型、打开网址、同步候选或写回课题。

| 参数 | 约定 |
| --- | --- |
| `project` | 当前课题的 `p["id"]`，必填。设计项目从该课题或各选中课题的 `design` 查找 |
| `items` | 按勾选顺序传入 `[{"topic": 课题编号, "case": 正式案例编号}]`。省略或传空数组时使用当前课题的整个正式库 |
| `template` | `report` 先列问题、课题笔记和分案记录。 `comparison` 用横向对照表，每组最多三案，再附完整记录。 `atlas` 先列图版和读图记录 |
| `format` | `html` 为可离线打开、按 A4 打印的单文件网页。 `docx` 含可编辑的段落、表格、原图和可点击的出处 |
| `query` | 可选，最多 800 字。作为调研问题或主要结论展示，保留所选案例及其原课题的问题 |
| `title` | 可选，报告标题，最多 70 字。省略时使用模板名称 |
| `analysis` | 可选，最多 6 个分析段落，每段含 `heading`（52 字内）和 `text`（500 字内）。与案例的原始记录分开展示 |

`saveReport` 将 Word 保存到工作台数据目录内的「研究成果 / 项目名【编号】」文件夹，并在项目文件中登记。管理页面按登记的课题和文件编号定位，不依赖标题唯一。原有上传文档仍从原路径读取。备份要包含整个工作台数据目录，避免在文件管理器中改名或移动原件。

每份允许 1 至 12 项。可跨项目、跨课题，同案在不同课题中的笔记各自保留。重复的课题与案例组合、无效编号、候选、已移除或已合并的子档、空库和超限请求都会抛出 `ValueError`。选主档会附上该案已合并的资料。编号 `[01.2]` 指第一案第二份资料，`[01-1.2]` 指该案第一份合并档案的第二份资料。图号是本次成品内的顺序号。

## 图件与体积

- 仅从课题对应的 `images/` 读取编号、路径和格式匹配的 JPG、PNG、WebP。原样内嵌，保留原文件元数据。分享前请核对署名、图片授权和笔记内容。部分 Word 阅读器无法显示 WebP，可用 HTML 版查看。
- 单图上限 20 MiB，按输出顺序累计内嵌不超过 60 MiB。超限、文件缺失或未通过格式检查时保留图名、可用出处及原因。HTML 的 Base64 编码会增加约三分之一图件体积。网页文字和标记上限 8 MiB，Word 正文 XML 上限 16 MiB，超限时提示分批生成。
- 未保存的原站图只列图题、出处链接和已有读图记录。只有主动点击外部链接才会访问原站。空间记录沿用原有出处编号，个人判断、迁移建议和待验证问题分别列出。

## 在临时目录生成六个样例

在仓库根目录用 PowerShell 执行。命令用临时工作台载入随程序提供的示例，选取罗比住宅和范斯沃斯住宅。结束时临时工作台自动清理，六份成品留在打印出的独立临时目录。

```powershell
@'
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from studio import deliverables, examples
from studio.service import Studio

out = Path(mkdtemp(prefix="case-atlas-"))
with TemporaryDirectory() as tmp:
    app = Studio(tmp)
    examples.install(app)
    items = [dict(topic=p["id"], case=cid) for p in app.projects.values()
             if p["design"] in ("atlasrobie", "atlasglass") for cid in p["library"]]
    with app.lock:
        for template in ("report", "comparison", "atlas"):
            for fmt in ("html", "docx"):
                data = dict(project=items[0]["topic"], items=items, template=template,
                            format=fmt, query="如何在接待访客时保留住宅私密性？")
                name, mime, body = deliverables.build(app, data)
                (out / name).write_bytes(body)
                print(name, len(body))
print(out)
'@ | python -X utf8 -B -
```

独立离线回归测试同样使用临时工作台，覆盖六种组合、八张图逐一核对、跨课题归属、合并档案、输入转义、缺图与限额。

```powershell
python -X utf8 -B -m unittest discover -s tests -p "test_deliverables*.py" -v
```
