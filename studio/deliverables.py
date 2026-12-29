"""Offline publications from an explicit set of saved cases, under Studio.lock."""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
import re

from . import records
from .report_docx import Word
from .report_html import Html
from .report_media import Images


TITLES = {"report": "建筑调研报告", "comparison": "跨案例对比分析", "atlas": "建筑图册"}
FORMATS = {"html": Html, "docx": Word}
FACTS = (("summary", "空间特点"), ("route", "出入动线"), ("access", "开放条件"))


@dataclass(frozen=True)
class Selection:
    number: str
    design: dict
    topic: dict
    case: dict

    @property
    def path(self):
        return f'{self.design["name"]}  /  {self.topic["name"]}'

    @property
    def title(self):
        return f'{self.number}　{self.case["name"]}'

    def records(self):
        # A merged source keeps its own field references, notes and attribution.
        yield self.case
        for other in self.topic["cases"]:
            if other.get("parent") == self.case["id"]:
                yield other


def _select(studio, data):
    def topic(key):
        p = studio.projects.get(key) if isinstance(key, str) else None
        if not p or p["id"] != key or p.get("design") not in studio.designs:
            raise ValueError("课题或所属项目不存在，请刷新后重选")
        if studio.designs[p["design"]]["id"] != p["design"]:
            raise ValueError("课题与项目编号不一致，请核对后重选")
        return p

    current = topic(data.get("project"))
    items = data.get("items", [])
    if not isinstance(items, list):
        raise ValueError("案例清单格式有误")
    if not items:
        items = [dict(topic=current["id"], case=cid) for cid in current["library"]]
    if not items:
        raise ValueError("当前课题还没有正式案例，请先入库或勾选其他课题的案例")
    if len(items) > 12:
        raise ValueError("每份成品最多 12 项，请分批勾选")
    result, used = [], set()
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError("案例清单格式有误")
        p = topic(item.get("topic"))
        cid = item.get("case")
        if not isinstance(cid, str) or not cid or cid not in p["library"]:
            raise ValueError("请选择对应课题正式库中的案例")
        case = records.find(p, cid)
        if case.get("parent") or case.get("shelved"):
            raise ValueError("案例已合并或移除，请重新选择正式案例")
        key = p["id"], cid
        if key in used:
            raise ValueError("同一课题的案例请勿重复勾选")
        used.add(key)
        result.append(Selection(f"{i:02d}", studio.designs[p["design"]], p, case))
    return result


def _url(value):
    if isinstance(value, str) and value:
        try:
            records.link(value)
            return value
        except ValueError:
            pass
    return ""


def _join(*parts):
    return "  ·  ".join(str(s) for s in parts if s)


def _facts(case, prefix):
    for key, label in FACTS:
        if case.get(key):
            refs = [f"[{prefix}.{i}]" for i, s in enumerate(case["sources"], 1)
                    if key in s.get("fields", [])]
            yield label, case[key] + "  " + (" ".join(refs) or "（出处待核实）")


def _info(c):
    return _join(c.get("category"), c.get("city"), c.get("year"), c.get("architect"))


def _media_count(item):
    counts = Counter(m["kind"] for c in item.records() for s in c["sources"]
                     for m in s.get("media", []))
    return _join(*(f"{key} {n}" for key, n in counts.items())) or "未登记"


def _compare(out, items):
    if len(items) == 1:
        out.p("本次仅选一案，表中列出可供后续对照的记录。", "Meta")
    else:
        out.p("按同一维度横向阅读。表中“未记录”仅指该栏缺少资料。图件统计包含原站链接。", "Meta")
    # End four remaining cases with two pairs, not a final one-case table.
    offset = 0
    while offset < len(items):
        width = 2 if len(items) - offset == 4 else 3
        group = items[offset:offset+width]
        if offset:
            out.p("案例对照　" + " / ".join(x.number for x in group), "Heading1", page=True)
        offset += len(group)
        columns = []
        for x in group:
            c = x.case
            columns.append({"项目 / 课题": x.path, "研究问题": x.topic["question"],
                            "档案信息": _info(c), **dict(_facts(c, x.number)),
                            "作者判断": c.get("interpretation"), "作者笔记": c.get("memo"), "待验证": c.get("gap"),
                            "图件登记": _media_count(x)})
        rows = [["对照维度", *(x.title for x in group)]]
        for label in ["项目 / 课题", "研究问题", "档案信息", *(name for _, name in FACTS),
                      "作者判断", "作者笔记", "待验证", "图件登记"]:
            values = [col.get(label) for col in columns]
            if not any(values) and label != "待验证":
                continue
            # Avoid a multi-page cell or a cut-off qualification. Details follow in full.
            rows.append([label, *(v if len(v or "") <= 150 else "详见分案记录" for v in values)])
        out.table([[v or "未记录" for v in row] for row in rows])


def _topic(out, x):
    out.p(x.path, "Label")
    out.p(x.topic["question"], "Question")
    for note in x.topic.get("journal", []):
        date = datetime.fromtimestamp(note["at"]).strftime("%Y.%m.%d") if note.get("at") else ""
        out.p("课题笔记　" + date, "Label")
        out.p(note["text"])


def _notes(out, case, prefix):
    for label, content in _facts(case, prefix):
        out.p(label, "Label")
        out.p(content)
    for key, label in (("notes", "迁移建议（推断）"), ("interpretation", "作者判断"),
                       ("memo", "作者笔记"), ("gap", "待验证")):
        if case.get(key) or key == "gap":
            out.p(label, "Pending" if key == "gap" else "Label")
            out.p(case.get(key) or "尚未记录待核实的问题。")


def _sources(out, case, prefix):
    out.p("资料出处", "Heading2")
    if not case["sources"]:
        out.p("尚未登记来源。", "Meta")
    for i, s in enumerate(case["sources"], 1):
        tag = f"[{prefix}.{i}]"
        out.p(tag + "　" + s["label"], "Source")
        url = _url(s.get("url"))
        group = s.get("group")
        period = ""
        if s.get("start") or s.get("end"):
            period = f'适用期 {s.get("start") or "未注明"} 至 {s.get("end") or "未注明"}'
        detail = _join(s.get("kind"), s.get("date"), period, s.get("locator"),
                       "同稿组 " + group if group and not re.fullmatch("[0-9a-f]{16}", group) else "")
        if detail:
            out.p(detail, "Meta")
        if url:
            out.p(url, "Link", url=url)
        if s.get("excerpt") and s["excerpt"] != case.get("memo"):
            out.p(s["excerpt"], "Excerpt")


def _figures(out, images, x, case, prefix, *, indexed=False):
    local, remote = [], []
    for i, s in enumerate(case["sources"], 1):
        for media in s.get("media", []):
            rows = local if media.get("local") else remote
            rows.append((f"[{prefix}.{i}]", s, media))
    for n, (tag, source, m) in enumerate(local + remote, 1):
        is_local = m.get("local")
        url = _url(m.get("original")) if is_local else _url(m.get("url"))
        obs = x.topic.get("observations", {}).get(m["id"], {})
        if obs.get("case") not in (None, case["id"], x.case["id"]):
            obs = {}
        note = obs.get("text")
        level = obs.get("level") or ("尚未读图" if is_local else "仅有链接")
        title = f'图 {prefix}-{n:02d}　{m["kind"]}　{m["caption"]}'
        picture, reason = images.read(x.topic["id"], m)
        if picture:
            # The per-image original can differ from the case's publication.
            out.figure(picture, title, _join(tag, source["label"], m.get("credit"), level),
                       url or _url(source.get("url")), case["name"], n > 1)
        else:
            if n == len(local) + 1 and not indexed:
                out.p("原站图件索引", "Heading2")
            text = _join(title, tag, m.get("credit"), level, reason)
            out.p(text, "Index", url=url)
        if note:
            out.p("读图记录　" + note, "Excerpt")


def _publish(out, template, items, query, images, stamp, title, analysis):
    topics = {x.topic["id"]: x for x in items}
    projects = {x.topic["design"] for x in items}
    out.p(f"筑迹    /    {stamp}    /    {len(projects)} 个项目    {len(topics)} 个课题    {len(items)} 项案例",
          "Kicker")
    out.p(title, "Title")
    if query and (len(topics) != 1 or query != items[0].topic["question"]):
        out.p(query, "Question")
    if template == "comparison":
        _compare(out, items)
    if analysis:
        out.p("设计分析与建议", "Heading1", page=template == "comparison")
        for heading, text in analysis:
            out.p(heading, "Heading2")
            out.p(text)
    if template == "report":
        for x in topics.values():
            _topic(out, x)
    seen, index = set(), []
    for x in items:
        out.p(x.title, "Heading1", page=x is not items[0] or template == "comparison")
        pid = x.topic["id"]
        if pid not in seen and template != "report":
            _topic(out, x)
        else:
            out.p(x.path, "Meta")
        seen.add(pid)
        for i, c in enumerate(x.records()):
            prefix = x.number if not i else f"{x.number}-{i}"
            if i:
                out.p(f'合并档案　{prefix}　{c["name"]}', "Heading2")
            info = _join(c.get("en"), _info(c))
            if info:
                out.p(info, "Meta")
            if template == "atlas":
                _figures(out, images, x, c, prefix)
                out.p("案例记录", "Heading2")
            _notes(out, c, prefix)
            media = [m for source in c["sources"] for m in source.get("media", [])]
            if template == "comparison" and media and not any(m.get("local") for m in media):
                index.append((x, c, prefix))
            elif template != "atlas":
                _figures(out, images, x, c, prefix)
            _sources(out, c, prefix)
    if index:
        out.p("原站图件索引", "Heading1", page=True)
        for x, c, prefix in index:
            out.p(prefix + "　" + c["name"], "Label")
            _figures(out, images, x, c, prefix, indexed=True)


def build(studio, data) -> tuple[str, str, bytes]:
    """Caller holds studio.lock. Does not refresh, persist or mutate the workspace."""
    if not isinstance(data, dict):
        raise ValueError("生成请求格式有误")
    template, fmt = data.get("template"), data.get("format")
    if not isinstance(template, str) or template not in TITLES:
        raise ValueError("请选择调研报告、案例对比或图册")
    if not isinstance(fmt, str) or fmt not in FORMATS:
        raise ValueError("请选择 HTML 或 DOCX 格式")
    items = _select(studio, data)
    query = records.value(data, "query", 800)
    stamp = datetime.now().strftime("%Y.%m.%d")
    title = records.value(data, "title", 70) or TITLES[template]
    sections = data.get("analysis", [])
    if not isinstance(sections, list) or len(sections) > 6 or any(
            not isinstance(s, dict) or set(s) != {"heading","text"} for s in sections):
        raise ValueError("分析最多 6 节，每节需填写标题和正文")
    analysis = [(records.value(s, "heading", 52, True), records.value(s, "text", 500, True)) for s in sections]
    out = FORMATS[fmt](template, title)
    _publish(out, template, items, query, Images(studio.root), stamp, title, analysis)
    return f"筑迹-{TITLES[template]}-{stamp}.{fmt}", out.mime, out.finish()
