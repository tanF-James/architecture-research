"""Project documents. A selection is a draft until an explicit user decision."""
import json
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from . import batches, discovery, publishers, plates


def uid():
    return uuid4().hex[:16]


def value(data, key, limit=240, required=False):
    text = data.get(key, "")
    if not isinstance(text, str) or len(text.strip()) > limit or "\0" in text:
        raise ValueError(f"请检查填写内容，长度上限为 {limit} 字")
    if required and not text.strip():
        raise ValueError("请填写必填项")
    return text.strip()


def link(url):
    if not url:
        return ""
    parsed = urlsplit(url)
    if (parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username is not None
            or re.search(r'[\s\\<>"\x00-\x1f]', url) or parsed.port == 0):
        raise ValueError("请输入完整的公开网页地址，使用 https:// 或 http://")
    return urlunsplit((parsed.scheme, parsed.netloc.lower(), parsed.path or "/", parsed.query, parsed.fragment))


def identity(url):
    return publishers.article_key(link(url)).split("#")[0].rstrip("/")


def dates(data):
    start, end = (value(data, k, 10) for k in ("start", "end"))
    try:
        for d in (start, end):
            if d and date.fromisoformat(d).isoformat() != d:
                raise ValueError
    except ValueError:
        raise ValueError("请使用年-月-日格式") from None
    if start and end and start > end:
        raise ValueError("截止日期应晚于或等于起始日期")
    return dict(start=start, end=end)


def create(data, demo=False):
    cases = json.loads(Path(__file__).with_name("catalog.json").read_text("utf-8-sig"))
    for c in cases:
        c.update(origin="精选", memo="", priority="", parent="")
        for s in c["sources"]:
            s.update(id=uid(), url=link(s["url"]))
    return dict(id=uid(), name=value(data, "name", 48, True),
                question=value(data, "question", 500, True), demo=demo, cases=cases,
                focus="", seeds=[], draft=[], library=[], rounds=[], runs=[], decisions={},
                subscription=[], nextRun=0, checked=0, paused=False, created=time.time())


def find(p, cid):
    for c in p["cases"]:
        if c["id"] == cid:
            return c
    raise ValueError("未找到案例")


def sources(p):
    for c in p["cases"]:
        for s in c["sources"]:
            yield c, s


def source(p, sid):
    for c, s in sources(p):
        if s["id"] == sid:
            return c, s
    raise ValueError("未找到资料")


def known(p):
    return {identity(s["url"]): c for c, s in sources(p) if s["url"]}


def inputs(p):
    return p["question"], p["focus"], [find(p, cid) for cid in p["seeds"]]


def research_question(p, kind):
    question = p["question"]
    types = discovery._criteria(question, p["focus"], [])[0]
    # Only recognized public terms from the topic and project type can shape a query.
    context = discovery._criteria(p["name"], kind, [])[0]
    if "超高层" in context and "超高层" not in types:
        return "超高层 " + question
    if context and not types:
        return " ".join([*context, question])
    return question


def include_index(p, kind):
    """Offer matching bibliography entries without counting them as personal work."""
    types = discovery._criteria(research_question(p, kind), p["focus"], [])[0]
    if not types:
        return
    names = {c["name"] for c in p["cases"]}
    urls = known(p)
    for row in publishers.INDEX:
        if row["match"] or row.get("paired") or row["title"] in names or identity(row["url"]) in urls:
            continue
        common = [t for t in types if t in discovery._matches(discovery._normalize(row["title"]))]
        if not common:
            continue
        name = plates.site(row["url"])
        c = add(p, dict(name=row["title"], category=common[0], url=row["url"], kind="检索线索",
                        label=name + " · 项目原文"), "索引")
        c["reason"] = name + " · 专业站索引"
        names.add(c["name"])
    publishers.enrich(p, entry)


def results(p, kind=""):
    _, focus, seeds = inputs(p)
    q = research_question(p, kind)
    pool = [c for c in p["cases"] if not c["parent"] and not c.get("shelved") and c["id"] not in p["library"]]
    # Re-evaluate old search hits against today's topic. Unread and selected are UI
    # states, not evidence. A deliberate initial shortlist remains pinned.
    types, methods, selected, *_ = discovery._criteria(q, focus, seeds)
    criteria = [*types, q, focus]
    off_topic = {}
    matches = {}
    for c in pool:
        if c["origin"] != "联网" or c.get("codex") or c["id"] in p["seeds"]:
            continue
        item = dict(title=c["name"], snippet=c["sources"][0].get("excerpt", ""))
        score, reason = discovery.assess(item, criteria, False)
        if not score:
            off_topic[c["id"]] = reason
        else:
            matches[c["id"]] = reason
    pool = [c for c in pool if c["id"] not in off_topic]
    ranked = discovery.rank(pool, q, focus, seeds, limit=max(10, len(pool)))
    reasons = {c["id"]: c["reason"] for c in ranked}
    order = [s["id"] for s in seeds if s in pool] + list(reasons)
    if p["demo"] and not p["rounds"]:
        first = [key for key in ("tainan", "bruhl", "musashino") if any(c["id"] == key for c in pool)]
        order = list(dict.fromkeys(first + order))
    # Never move the card beneath the pointer just because the user selected it.
    extras = [c for c in pool if c["origin"] in ("联网", "手动")]
    extras.sort(key=lambda c: -c.get("discovered", c["sources"][0].get("created", 0)))
    leads = [c for c in extras if not c.get("seen") or c["id"] in reasons or c["id"] in matches]
    lead_ids = [c["id"] for c in leads if not c.get("professional")]
    # A batch of new links should not push useful floor plans off the first page.
    other_links = [c["id"] for c in leads if c.get("professional")]
    draft = [key for key in p["draft"] if key not in off_topic]
    complete = [c["id"] for c in leads if c.get("professional") and
                {"实景", "平面", "剖面"}.issubset(
                    m["kind"] for s in c["sources"] for m in s.get("media", []))]
    order = list(dict.fromkeys(p["seeds"] + lead_ids + complete + order + other_links + draft))
    for c in extras:
        if c["id"] in matches:
            site = plates.site(c["sources"][0]["url"])
            reasons[c["id"]] = (site + " · " if site else "") + matches[c["id"]]
        elif c.get("reason"):
            reasons[c["id"]] = c["reason"]
    # Don't propose a catch-all search when the vocabulary has no useful anchor.
    queries = discovery.plan(q, focus, seeds) if types or methods or selected else []
    reasons.update(off_topic)
    return dict(order=order, reasons=reasons, offTopic=list(off_topic),
                plan=discovery.web_plan(q, focus, seeds) if queries else [],
                proPlan=queries, plans={k: publishers.lookup(k, queries) for k in publishers.ROLES} if queries else {})


def entry(data, *, local_media=()):
    url = link(value(data, "url", 3000))
    text = value(data, "excerpt", 20000)
    if not url and not text and not local_media:
        raise ValueError("请添加图片、来源链接或资料正文，至少提供一项")
    kind = value(data, "kind", 30) or ("公开网页" if url else "图件" if local_media else "本地文字")
    label = urlsplit(url).hostname if url else "本地文字"
    if local_media and not url:
        label = local_media[0]["caption"] if len(local_media) == 1 else f"本地图件 · {len(local_media)} 张"
    track = not url and bool(text)
    field = value(data, "field")
    after, before = (value(data, k, 160) for k in ("afterText", "beforeText"))
    if (after or before) and not url:
        raise ValueError("正文范围只适用于网页链接")
    return dict(id=uid(), url=url, label=value(data, "label") or label,
                afterText=after, beforeText=before,
                kind=kind, excerpt=text, group=value(data, "group", 80) or uid(),
                date=value(data, "date", 40), locator=value(data, "locator"), created=time.time(),
                fields=[field] if field in ("route", "access", "summary") else [],
                track=track, ever=track, **dates(data))


def add(p, data, origin="手动", *, local_media=()):
    s = entry(data, local_media=local_media)
    other = known(p).get(identity(s["url"])) if s["url"] else None
    if other:
        if find(p, other["parent"] or other["id"]).get("shelved"):
            raise ValueError("该网址已移除，请在「发现案例 → 已移除」中恢复")
        raise ValueError(f"该网址已收录在「{other['name']}」")
    target = data.get("id")
    if target:
        c = find(p, target)
        c["sources"].append(s)
    else:
        c = dict(id=uid(), name=value(data, "name", 240, True), en=value(data, "en"),
                 city=value(data, "city"), architect=value(data, "architect"), year=value(data, "year", 24),
                 category=value(data, "category", 40) or "待分类", tags=[], summary="", route="", access="",
                 notes="", plate="community", origin=origin, memo="", priority="", parent="", sources=[s])
        p["cases"].append(c)
    item = publishers.BY_URL.get(identity(s["url"])) if s["url"] else None
    if item and item["media"]:
        s["media"] = item["media"]
    if local_media:
        s["media"] = [*local_media, *s.get("media", [])]
    return c


def ingest(p, report, queries, subscription=False, batch=None):
    run = dict(at=time.time(), provider=report["provider"], queries=queries, errors=report["errors"][:8],
               new=[], repeated=0, withheld=[], subscription=subscription)
    run["coverage"] = report.get("coverage", [])
    if batch:
        run["batch"] = batch
    leads = []
    for item in report["results"][:20]:
        try:
            if not item["url"] or identity(item["url"]) in known(p):
                run["repeated"] += 1
                continue
            score, reason = discovery.assess(item, queries, report["provider"] == "Wikipedia")
            if report["provider"] == "建筑专业站" and score:
                media = item.get("media", [])
                score += sum(any(m["kind"] == kind for m in media) for kind in ("实景","平面","剖面"))
                reason = plates.site(item["url"]) + " · " + reason
            leads.append((score, reason, item))
        except (ValueError, KeyError):
            run["errors"].append("一条线索缺少有效标题或链接，已跳过")
    for score, reason, item in sorted(leads, key=lambda row: -row[0]):
        try:
            if not score or len(run["new"]) >= 10:
                run["withheld"].append(dict(label=item["title"][:240], url=link(item["url"]),
                                             reason=reason if not score else "超过本轮 10 条上限"))
                continue
            c = add(p, dict(name=item["title"][:240], url=item["url"], kind="检索线索",
                            excerpt=item["snippet"][:800]), "联网")
            c.update(discovered=run["at"], reason=reason, professional=report["provider"] == "建筑专业站")
            if batch:
                c["foundIn"] = batch
            if item.get("media") or item.get("mediaError"):
                c["sources"][0].update(media=item.get("media", []), mediaError=item.get("mediaError", ""))
            c["related"] = [x["id"] for x in p["cases"] if x != c and not x["parent"] and discovery.similar(c, x)]
            run["new"].append(c["id"])
        except (ValueError, KeyError):
            run["errors"].append("一条线索缺少有效标题或链接，已跳过")
    p["runs"] = [run] + p["runs"][:39]


def queries(data):
    lines = list(dict.fromkeys(line.strip() for line in value(data, "queries", 2000, True).splitlines() if line.strip()))
    if not 1 <= len(lines) <= 4 or max(map(len, lines)) > 350:
        raise ValueError("请填写 1 至 4 行查询，每行最多 350 字")
    return lines


def candidates(p, ids):
    if not isinstance(ids, list) or not all(isinstance(key, str) for key in ids):
        raise ValueError("名单无效")
    cases = [find(p, key) for key in dict.fromkeys(ids)]
    if any(c["parent"] or c["id"] in p["library"] for c in cases):
        raise ValueError("案例已合并或已入库，请刷新")
    return cases


def choose(p, ids):
    cases = candidates(p, ids)
    if any(c.get("shelved") for c in cases):
        raise ValueError("案例已移除，请先恢复再勾选")
    p["draft"] = [c["id"] for c in cases]


def set_removed(p, ids, removed):
    cases = candidates(p, ids)
    if not cases:
        raise ValueError("请先选择候选案例")
    for c in cases:
        c["shelved"] = removed
    if removed:
        batches.reconcile(p, ids)


def change(p, action, data, *, local_media=()):
    batches.prepare(p)
    batches.check(p, data)
    cid = data.get("id")
    if action == "batchNew":
        return batches.start(p, value(data, "name", 48))
    elif action == "batchSwitch":
        return batches.switch(p, batches.get(p, cid))
    elif action == "batchRename":
        batches.get(p, cid)["name"] = value(data, "name", 48)
        batches.touch(p, cid)
    elif action == "project":
        question = value(data, "question", 500, True)
        p.update(name=value(data, "name", 48, True), demo=False)
        if question != p["question"]:
            p.update(question=question, subscription=[], nextRun=0)
            for selection in batches.selections(p):
                selection.update(focus="", seeds=[])
            for c in p["cases"]:
                if c["origin"] == "联网":
                    c["seen"] = True
    elif action == "journal":
        p.setdefault("journal", []).insert(0, dict(id=uid(), at=time.time(), text=value(data, "text", 5000, True)))
    elif action == "observe":
        case = find(p, cid)
        mid = value(data, "media", 40, True)
        level = value(data, "level", 30, True)
        image = next((m for c in p["cases"] if c == case or c["parent"] == cid
                      for s in c["sources"] for m in s.get("media", []) if m["id"] == mid), None)
        if image is None:
            raise ValueError("未找到该案例的图件")
        if level not in ("尚未读图" if image.get("local") else "仅有链接", "已看原图", "已核对细节"):
            raise ValueError("未知阅读状态")
        p.setdefault("observations", {})[mid] = dict(case=cid, level=level, at=time.time(),
                text=value(data, "text", 2000, level == "已核对细节"))
    elif action == "draft":
        choose(p, data.get("ids"))
        if p["draft"]:
            batches.touch(p, p["activeBatch"])
    elif action in ("dismiss", "restore"):
        set_removed(p, data.get("ids"), action == "dismiss")
    elif action in ("refine", "confirm"):
        keys = p["draft"][:]
        if data.get("ids", keys) != keys:
            raise ValueError("初选名单已变动，请刷新后核对再提交")
        if not keys:
            raise ValueError("请先勾选候选案例")
        if action == "refine":
            p.update(focus=value(data, "focus", 300), seeds=keys)
            batches.record(p, action, keys)
        else:
            admit = data.get("admit", keys)
            if (not isinstance(admit, list) or not admit or not all(k in keys for k in admit)
                    or len(set(admit)) != len(admit)):
                raise ValueError("请选择本批勾选名单中的案例入库")
            batches.admit(p, admit, finish=True)
    elif action == "return":
        if cid not in p["library"]:
            raise ValueError("该案例尚未入库")
        p["library"].remove(cid)
        find(p, cid).pop("admittedIn", None)
    elif action == "add":
        c = add(p, data, local_media=local_media)
        if not data.get("id"):
            batches.touch(p, p["activeBatch"])
            c["foundIn"] = p["activeBatch"]
            if data.get("save") is True:
                batches.admit(p, [c["id"]], finish=False)
        return c["id"]
    elif action == "edit":
        c = find(p, cid)
        if "reading" in data and data["reading"] not in ("未读", "精读中", "已读"):
            raise ValueError("阅读状态无效")
        if "priority" in data and data["priority"] not in ("", "A", "B", "C"):
            raise ValueError("优先级无效")
        for k in ("summary", "route", "access"):
            if k not in data or c["origin"] == "精选":
                continue
            text = value(data, k, 1000)
            sid = value(data, k + "Ref")
            if text and not any(s["id"] == sid for s in c["sources"]):
                raise ValueError("请给填写的空间特点、动线或开放条件选择出处")
            c[k] = text
            for s in c["sources"]:
                s["fields"] = [field for field in s["fields"] if field != k]
                if text and s["id"] == sid:
                    s["fields"].append(k)
        for field in ("name", "en", "architect", "city", "year", "category", "memo", "priority",
                      "interpretation", "gap", "reading"):
            if field in data:
                c[field] = value(data, field, 5000 if field in ("memo", "gap", "interpretation") else 240, field == "name")
    elif action == "merge":
        c = find(p, cid)
        parent = find(p, data.get("parent"))
        if c.get("shelved") or parent.get("shelved"):
            raise ValueError("请先恢复已移除的案例")
        if (c == parent or parent["parent"] or c["parent"] or
                any(x["parent"] == cid for x in p["cases"])):
            raise ValueError("需先拆分合并过的案例，请保留主档")
        c["parent"] = parent["id"]
        if cid in p["library"]:
            p["library"].remove(cid)
            saved_in = c.pop("admittedIn", None)
            if parent["id"] not in p["library"]:
                p["library"].append(parent["id"])
                if saved_in:
                    parent["admittedIn"] = saved_in
        if parent["id"] in p["library"]:
            batches.reconcile(p, [cid, parent["id"]])
        else:
            batches.reconcile(p, [cid], parent["id"])
    elif action == "split":
        find(p, cid)["parent"] = ""
    elif action == "track":
        _, s = source(p, cid)
        if not s["url"] or s["kind"] == "图件":
            raise ValueError("仅网页来源支持在线复查")
        s.update(ever=True, track=data.get("enabled") is True)
    elif action == "revise":
        _, s = source(p, cid)
        if s["url"] or not s.get("ever"):
            raise ValueError("只能修订本地文字")
        s["excerpt"] = value(data, "excerpt", 20000, True)
    elif action == "pause":
        p["paused"] = data.get("enabled") is True
    elif action == "unsubscribe":
        p.update(subscription=[], nextRun=0)
    elif action == "seen":
        find(p, cid)["seen"] = True
    elif action == "shelve":
        # Compatibility with already-open versions of the client.
        set_removed(p, [cid], not find(p, cid).get("shelved"))
    else:
        raise ValueError("不支持的操作")
