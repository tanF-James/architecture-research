"""Small projections for local clients and the output picker. Never send the full state."""
from . import memory, portfolio


def catalog(studio):
    rows = []
    for p in studio.projects.values():
        group = studio.designs[p["design"]]
        saved = set(p["library"])
        cases = {c["id"]: c for c in p["cases"] if c["id"] in saved and not c.get("shelved") and not c["parent"]}
        counts = dict.fromkeys(cases, 0)
        for c in p["cases"]:
            key = c["parent"] or c["id"]
            if key in counts and not c.get("shelved"):
                counts[key] += sum(bool(m.get("local")) for s in c["sources"] for m in s.get("media", []))
        rows.append(dict(topic=p["id"], name=p["name"], design=p["design"], project=group["name"],
                         cases=[dict(case=k, name=cases[k]["name"], local=counts[k])
                                for k in p["library"] if k in cases]))
    return sorted(rows, key=lambda row: (row["project"], row["name"], row["topic"]))


def lookup(studio, data):
    limit = data.get("limit", 5)
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("每次可返回 1 到 10 条结果")
    topic = data.get("topic")
    if topic and topic not in studio.projects:
        raise ValueError("找不到该课题，请先列出课题编号")
    query = data.get("query")
    rows = {row["topic"]: row for row in catalog(studio)}
    if topic:
        rows = {topic: rows[topic]}
    if not query:
        keys = list(rows)
        offset = data.get("offset", 0)
        if type(offset) is not int or offset < 0:
            raise ValueError("分页位置无效")
        page = keys[offset:offset + limit]
        result = []
        for pid in page:
            row = rows[pid]
            item = dict(topic=pid, project=row["project"], name=row["name"], saved=len(row["cases"]))
            if topic:
                item.update(question=studio.projects[pid]["question"], cases=row["cases"][:30])
            result.append(item)
        return dict(total=len(keys), results=result)
    hits = memory.recall({k: studio.projects[k] for k in rows}, studio.designs, {"query":query})
    result = []
    for h in hits[:limit]:
        row = rows[h["id"]]
        by_id = {c["case"]: c for c in row["cases"]}
        evidence = []
        for e in h["evidence"][:3]:
            excerpt = e["excerpt"]
            entry = dict(field=e["field"], text=excerpt[:150] + ("…" if len(excerpt)>150 else ""))
            entry.update({k:e[k] for k in ("source","media","journal","event","pending","locator","kind") if e.get(k)})
            if e.get("case"):
                entry.update(case=e["case"], saved=e["case"] in by_id)
                if entry["saved"]:
                    entry.update(by_id[e["case"]])
            evidence.append(entry)
        result.append(dict(topic=h["id"], project=h["design"], name=h["name"],
                           partial=h.get("partial", False), evidence=evidence))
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
