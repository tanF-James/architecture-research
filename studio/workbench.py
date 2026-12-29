"""Small projections for local clients and the output picker. Never send the full state."""
from . import memory, portfolio


def _catalog_row(studio, p):
    group = studio.designs[p["design"]]
    saved = set(p["library"])
    cases = {c["id"]: c for c in p["cases"] if c["id"] in saved and not c.get("shelved") and not c["parent"]}
    counts = dict.fromkeys(cases, 0)
    for c in p["cases"]:
        key = c["parent"] or c["id"]
        if key in counts and not c.get("shelved"):
            counts[key] += sum(bool(m.get("local")) for s in c["sources"] for m in s.get("media", []))
    return dict(topic=p["id"], name=p["name"], design=p["design"], project=group["name"],
                cases=[dict(case=k, name=cases[k]["name"], local=counts[k])
                       for k in p["library"] if k in cases])


def catalog(studio):
    rows = [_catalog_row(studio, p) for p in studio.projects.values()]
    return sorted(rows, key=lambda row: (row["project"], row["name"], row["topic"]))


def _summary(row, project=None):
    item = dict(topic=row["topic"], project=row["project"], name=row["name"], saved=len(row["cases"]))
    if project is not None:
        item.update(question=project["question"], cases=row["cases"][:30])
    return item


def _evidence(row, hit):
    by_id = {c["case"]: c for c in row["cases"]}
    evidence = []
    for e in hit["evidence"][:3]:
        excerpt = e["excerpt"]
        entry = dict(field=e["field"], text=excerpt[:150] + ("…" if len(excerpt)>150 else ""))
        entry.update({k:e[k] for k in ("source","media","journal","event","pending","locator","kind") if e.get(k)})
        if e.get("case"):
            entry.update(case=e["case"], saved=e["case"] in by_id)
            if entry["saved"]:
                entry.update(by_id[e["case"]])
        evidence.append(entry)
    return evidence


def lookup_topics(studio, data):
    """Read only the requested topics, independently ranked under one studio lock."""
    ids = data.get("topics")
    if (data.keys() - {"action", "topics", "query"} or not isinstance(ids, list) or not 1 <= len(ids) <= 4
            or any(not isinstance(t, str) or not t.strip() for t in ids) or len(set(ids)) != len(ids)):
        raise ValueError("topics 需要 1 到 4 个不同的课题编号，仅可搭配 query")
    if any(t not in studio.projects for t in ids):
        raise ValueError("找不到指定课题，请先核对所有课题编号")
    results = []
    for pid in ids:
        project = studio.projects[pid]
        row = _catalog_row(studio, project)
        item = _summary(row, project)
        if "query" in data:
            hits = memory.recall({pid: project}, studio.designs, {"query": data["query"]})
            item.update(partial=bool(hits and hits[0].get("partial")), evidence=_evidence(row, hits[0]) if hits else [])
        results.append(item)
    return dict(total=len(ids), results=results)


def lookup(studio, data):
    if "topics" in data:
        raise ValueError("指定多个课题时请使用 lookupTopics")
    limit = data.get("limit", 5)
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("每次可返回 1 到 10 条结果")
    topic = data.get("topic")
    if topic and topic not in studio.projects:
        raise ValueError("找不到该课题，请先列出课题编号")
    query = data.get("query")
    rows = ({topic: _catalog_row(studio, studio.projects[topic])} if topic
            else {row["topic"]: row for row in catalog(studio)})
    if not query:
        keys = list(rows)
        offset = data.get("offset", 0)
        if type(offset) is not int or offset < 0:
            raise ValueError("分页位置无效")
        page = keys[offset:offset + limit]
        result = [_summary(rows[pid], studio.projects[pid] if topic else None) for pid in page]
        return dict(total=len(keys), results=result)
    hits = memory.recall({k: studio.projects[k] for k in rows}, studio.designs, {"query":query})
    result = []
    for h in hits[:limit]:
        result.append(dict(topic=h["id"], project=h["design"], name=h["name"],
                           partial=h.get("partial", False), evidence=_evidence(rows[h["id"]], h)))
    return dict(results=result)


def produce(studio, data, *, save=False):
    """Serialize reads with edits so a generated report always refers to one library version."""
    from . import deliverables
    pid = data.get("project")
    if not isinstance(pid, str) or pid not in studio.projects:
        raise ValueError("请选择实际存在的课题")
    items = data.get("items", [])
    if (not isinstance(items, list) or len(items) > 12 or
            any(not isinstance(i, dict) or not isinstance(i.get("topic"),str) or
                not isinstance(i.get("case"),str) for i in items)):
        raise ValueError("请选择至多 12 个已入库案例")
    if not isinstance(data.get("query", ""), str) or len(data.get("query",""))>800:
        raise ValueError("研究问题限 800 字")
    if save and data.get("format") != "docx":
        raise ValueError("仅可保存 Word 成果到本地项目")
    name, mime, payload = deliverables.build(studio, data)
    if not save:
        return name, mime, payload
    design = studio.projects[pid]["design"]
    project = studio.designs[design]["name"]
    title = data.get("title", "").strip() or deliverables.TITLES[data["template"]]
    sources = []
    for item in items or [dict(topic=pid, case=cid) for cid in studio.projects[pid]["library"]]:
        topic = studio.projects[item["topic"]]
        sources.append(dict(topic=topic["id"], case=item["case"], name=topic["name"],
                            project=studio.designs[topic["design"]]["name"]))
    report = dict(topic=pid, topicName=studio.projects[pid]["name"], title=title,
                  template=data["template"], query=data.get("query", "").strip(),
                  cases=len(sources), sources=sources)
    token = portfolio.store(studio, design, name, payload, report=report)
    url = f"/files/{design}/{token}"
    entry, location = portfolio.document(studio, url)
    return dict(file=entry["name"], id=token, path=url, topic=pid, project=project, topicName=report["topicName"],
                location=str(location), view=f"/?topic={pid}&view=reports&file={token}", bytes=len(payload))
