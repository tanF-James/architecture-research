"""Portable Markdown dossiers. Do not include raw snapshots or fetched images."""
from collections import Counter
from datetime import datetime
from io import BytesIO
import re
from zipfile import ZipFile, ZIP_DEFLATED

from .workspace import find
from .plates import KINDS


def clean(text):
    text = " ".join(str(text or "待核实").split())
    return re.sub(r"([\\\x60*_[\]|])", r"\\\1", text).replace("<", "&lt;").replace(">", "&gt;")


def period(item):
    if item.get("start") or item.get("end"):
        return f'　{item.get("start") or "未注明"} 至 {item.get("end") or "未注明"}'
    return ""


def media_summary(p, cid):
    counts = Counter(m["kind"] for c in p["cases"] if c["id"] == cid or c["parent"] == cid
                     for s in c["sources"] for m in s.get("media", []))
    return " · ".join(f"{k} {counts[k]}" for k in KINDS if counts[k]) or "待补"


def media_entries(p, source):
    if not source.get("media"):
        return []
    lines = ["#### 图件与读图记录", ""]
    for m in sorted(source["media"], key=lambda m: KINDS.index(m["kind"])):
        note = p.get("observations", {}).get(m["id"], {})
        credit = " © " + clean(m["credit"]) if m.get("credit") else ""
        if m.get("local"):
            lines.append(f'- {m["kind"]}　{clean(m["caption"])}（本地图件）　·　{note.get("level", "尚未读图")}')
        else:
            lines.append(f'- {m["kind"]}　[{clean(m["caption"])}](<{m["url"]}>){credit}　·　{note.get("level", "仅有链接")}')
        if note.get("text"):
            lines.append("  - 读图记录　" + clean(note["text"]))
    return lines + [""]


def archive(state, ids=None):
    p = state["project"]
    ids = p["library"] if ids is None else ids
    if not isinstance(ids, list) or not ids or len(ids) > len(p["cases"]):
        raise ValueError("请先选择要导出的案例")
    cases = [find(p, key) for key in ids]
    stamp = datetime.now().isoformat(timespec="minutes")
    question = clean(p["question"])
    groups = {g["id"]: g for g in state.get("designs", [])}
    design = groups.get(p.get("design"), {})
    heading = " / ".join(clean(t) for t in [design.get("name"), design.get("kind"), p["name"]] if t)
    rows = [("城市", "city"), ("设计", "architect"), ("年份", "year"), ("空间特点", "summary"),
            ("出入动线", "route"), ("开放条件", "access"), ("迁移建议（推断）", "notes"),
            ("我的判断", "interpretation"), ("待核实", "gap"), ("笔记", "memo")]
    table = [f"# {heading}", "", question, "", f"导出时间　{stamp}", "",
             "| 比较项 | " + " | ".join(f"[{clean(c['name'])}](case-{c['id']}.md)" for c in cases) + " |",
             "| --- |" + " --- |" * len(cases)]
    for label, k in rows:
        if not any(c.get(k) for c in cases):
            continue
        table.append(f"| {label} | " + " | ".join(clean(c.get(k)) for c in cases) + " |")
    table.append("| 图件链接 | " + " | ".join(media_summary(p, c["id"]) for c in cases) + " |")
    table += ["", "请打开各档案核对来源和读图记录。原站图件仅导出链接，本地图件仅导出图名、类型和读图记录，均不包含图片文件。"]
    if p.get("journal"):
        table += ["", "## 课题笔记", ""]
        for row in p["journal"]:
            table.append("- " + datetime.fromtimestamp(row["at"]).strftime("%Y-%m-%d") + "　" + clean(row["text"]))
    if p.get("references"):
        table += ["", "## 引用课题", ""]
        for topic in state.get("projects", []):
            if topic["id"] in p["references"]:
                group = groups.get(topic["design"], {}).get("name")
                table.append(f'- {clean(group)} / {clean(topic["name"])}　{clean(topic["question"])}')
    key_map = {s["product"]: s for s in state["history"]["sources"]}
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as zip_file:
        zip_file.writestr("案例对比.md", "\n".join(table) + "\n")
        for c in cases:
            lines = [f"# {clean(c['name'])}", "", f"[{heading}](案例对比.md)", "", question, "", f"导出时间　{stamp}　·　{c['id']}",
                     "正式案例" if c["id"] in p["library"] else "候选，尚未确认", ""]
            for case in [c] + [x for x in p["cases"] if x["parent"] == c["id"]]:
                if c != case:
                    lines += [f"## 合并档案　{clean(case['name'])}", ""]
                lines += [f"阅读优先级　{case.get('priority') or '未标记'}　·　{clean(case.get('reading') or '未读')}", ""]
                for label, k in [("外文名", "en")] + rows:
                    refs = " ".join(f"[资料 {i}](#s-{s['id']})" for i, s in enumerate(case["sources"], 1)
                                    if k in s["fields"])
                    if case.get(k) or k in ("route", "access"):
                        lines += [f"**{label}**　{clean(case.get(k))} {refs}", ""]
                for i, s in enumerate(case["sources"], 1):
                    lines += [f'<a id="s-{s["id"]}"></a>', "", f"### 资料 {i}　{clean(s['label'])}",
                              "", f'{clean(s["kind"])}　·　{clean(s["date"] or "日期未披露")}{period(s)}　·　同稿组 {clean(s["group"])}', ""]
                    if s["url"]:
                        lines += [f'[打开来源](<{s["url"]}>)', ""]
                    if s.get("locator"):
                        lines += ["定位　" + clean(s["locator"]), ""]
                    if s["excerpt"]:
                        lines += ["资料记录　" + clean(s["excerpt"]), ""]
                    lines += media_entries(p, s)
                    status = key_map.get(s["id"], {})
                    if status.get("success"):
                        lines += ["上次成功复查　" + datetime.fromtimestamp(status["success"]).isoformat(timespec="minutes"), ""]
                    if status.get("error"):
                        lines += ["复查失败　" + clean(status["error"]), ""]
                    for e in state["history"]["events"]:
                        if e["source"] == status.get("key"):
                            d = p["decisions"].get(str(e["id"]), {})
                            lines += [f'复核　{e["dimension"]}　{d.get("choice", "待核实")}{period(d)}　{clean(d.get("note") or "无附注")}', ""]
            zip_file.writestr(f"case-{c['id']}.md", "\n".join(lines) + "\n")
    return buffer.getvalue()
