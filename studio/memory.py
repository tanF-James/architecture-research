"""Search the user's own studies. All matching and ranking is local."""
import re

from . import batches, matching, records


UNFILED = "unfiled"
DEMO = "sample"


def design(data):
    return dict(id=records.uid(), name=records.value(data, "name", 64, True),
                kind=records.value(data, "kind", 60), brief=records.value(data, "brief", 800))


def default_designs():
    return {key: dict(id=key, name=name, kind="", brief="") for key, name in (
        (UNFILED, "未归档课题"), (DEMO, "示例项目"))}


def group(p):
    return p.get("design") or (DEMO if p.get("demo") else UNFILED)


def _record(label, key, text, **origin):
    return dict(field=label, key=key, text=text, **origin)


def _source(s):
    return dict(source=s["id"], sourceLabel=s.get("label", ""), locator=s.get("locator", ""))


def _case_records(p, c, parent, selected):
    cid = parent["id"]
    origin = dict(case=cid, caseName=c["name"], originCase=c["id"])
    saved = cid in p["library"]
    studied = saved or c.get("origin") == "手动" or cid in selected
    if studied:
        label = "已入库案例" if saved else "研究线索"
        identity = [c.get(k) for k in ("name", "en", "city", "architect", "year", "category")]
        yield _record(label, "identity", " · ".join(filter(None, [*identity, *c.get("tags", ())])), **origin)
        for key in ("route", "summary", "access"):
            if c.get(key):
                ref = next((s for s in c["sources"] if s.get("id") and key in s.get("fields", ())), None)
                yield _record(label, key, c[key], **origin, **(_source(ref) if ref else {}))
    for key, label in (("memo", "案例笔记"), ("interpretation", "个人判断"), ("gap", "待核实")):
        if c.get(key):
            yield _record(label, key, c[key], **origin)

    for s in c["sources"]:
        if not s.get("id"):
            continue
        # Public indexes and their thumbnails also exist in untouched topics.
        lead = s.get("kind") == "检索线索"
        recorded = s.get("created") and not lead
        if (studied or recorded) and not lead:
            if s.get("excerpt"):
                yield _record("已录资料", "excerpt", s["excerpt"], **origin, **_source(s))
            for key in ("label", "locator"):
                if s.get(key) and not any(s[key] == m.get("caption") for m in s.get("media", ())):
                    yield _record("资料题名", key, s[key], **origin, **_source(s))
        for m in s.get("media", ()):
            if not m.get("id"):
                continue
            note = p.get("observations", {}).get(m["id"], {})
            # A merged case's annotation can predate the merge. Do not associate
            # an unrelated case just because a media ID was reused.
            if note.get("case") not in (cid, c["id"]):
                note = {}
            if not (studied or recorded or note or m.get("local")):
                continue
            image = dict(media=m["id"], caption=m.get("caption", ""), kind=m.get("kind", ""),
                         level=note.get("level", "尚未读图" if m.get("local") else "仅有链接"))
            if note.get("text"):
                yield _record("读图记录", "observation", note["text"], **origin, **_source(s), **image)
            if m.get("caption"):
                yield _record("图件题名", "caption", m["caption"], **origin, **_source(s), **image)


def _records(p):
    cases = {c["id"]: c for c in p["cases"]}
    active = {}
    for cid, c in cases.items():
        parent = cases.get(c.get("parent") or cid)
        if parent and not c.get("shelved") and not parent.get("shelved"):
            active[cid] = parent
    yield _record("课题与问题", "topic", p["name"] + " · " + p["question"], case="")
    for row in reversed(p.get("rounds", [])):
        if row.get("focus") and (not row.get("ids") or any(cid in active for cid in row["ids"])):
            yield _record("初选理由", "focus", row["focus"], case="", batch=row.get("batch", ""),
                          at=row.get("at"))
    if p.get("focus") and not any(r.get("focus") == p["focus"] for r in p.get("rounds", ())):
        yield _record("初选理由", "focus", p["focus"], case="", batch=p.get("activeBatch", ""))
    for note in p.get("journal", []):
        yield _record("课题笔记", "journal", note["text"], case="", journal=note.get("id", ""),
                      at=note.get("at"))
    selected = {cid for row in batches.selections(p) for cid in row.get("seeds", [])}
    for cid, parent in active.items():
        yield from _case_records(p, cases[cid], parent, selected)
    # Only sources that were monitored can have review events. If one of
    # those has been removed, a topic-only review cannot be safely attributed.
    hidden_monitor = any(s.get("ever") for cid in cases.keys() - active.keys() for s in cases[cid]["sources"])
    for event, review in p.get("decisions", {}).items():
        if review.get("choice") != "采纳" or not review.get("note"):
            continue
        # Legacy reviews only have an event number, not a case or source ID.
        cid = review.get("case")
        if (cid and cid not in active) or (not cid and hidden_monitor):
            continue
        origin = dict(case=active[cid]["id"], originCase=cid, caseName=cases[cid]["name"]) if cid else dict(case="")
        yield _record("已采纳复核", "decision", review["note"], event=event, at=review.get("at"),
                      **origin)


def entries(p):
    """Keep the original iterable of triples for callers that only need text."""
    for item in _records(p):
        yield item["case"], item["field"], item["text"]


# Local vocabulary only. Neither the public search planner nor any external
# request receives synonyms or private annotations from this module.
_EXTRA = {
    "车站": ("火车站", "高铁站", "地铁站", "railway station", "train station", "transit hub"),
    "养老院": ("养老设施", "养老中心", "护理院", "nursing home", "senior living"),
    "厂房": ("车间", "workshop"),
    "住宅": ("私宅", "独栋", "别墅", "房子", "villa"),
    "入口广场": ("门前空地", "门前场地", "站前广场", "门前留白", "entry plaza"),
    "门厅": ("序厅", "接待大厅", "vestibule", "entrance hall"),
    "入口": ("进门", "进馆", "主门", "进楼", "进场"),
    "侧门": ("边门", "旁门"),
    "开敞感": ("视野展开", "视野开阔", "视野一下打开", "视线放开", "敞亮", "开扬", "open view"),
    "空间收放": ("先抑后扬", "欲扬先抑", "先压后放", "先收后放", "收放", "压低净高", "压低层高",
                 "由窄到宽", "由低到高", "压缩与释放", "compression and release"),
    "挑高": ("通高", "挑空", "双层高", "double height", "double volume"),
    "到达": ("下客", "下车", "接送", "drop off", "dropoff"),
    "独立入口": ("单开门", "单独开门", "另开入口", "单独进出", "专门入口", "dedicated entry"),
    "高差": ("落差", "错层", "双首层", "标高变化", "高低差", "split level", "level change"),
    "人车分流": ("人车分离", "人车分开", "人车交叉", "人车混行", "pedestrian vehicle separation"),
    "客货分流": ("客货分开", "客货分离", "客货交叉", "货客分流", "客货混行", "separate service access"),
    "后勤": ("送餐", "服务流线", "服务通道", "布草", "后场", "back of house", "service corridor", "service route"),
    "装卸": ("卸货", "卸车", "卸载区", "货运", "货车", "货梯", "loading dock", "loading bay", "freight"),
    "回车": ("掉头", "调头", "转弯半径", "回转半径", "turning circle", "turning radius"),
    "环线": ("环形流线", "环路", "闭环", "环游", "绕一圈", "逛一圈", "回到起点", "不走回头路",
             "loop", "circular route"),
    "导向": ("导视", "寻路", "方向感", "找路", "认路", "识别入口", "wayfinding", "signage"),
    "医护动线": ("大夫", "医师", "医患", "doctor", "doctors", "nurses", "clinical staff"),
    "患者动线": ("医患", "看病", "门急诊", "patient", "patients", "outpatient", "outpatients"),
    "急救入口": ("急救车辆", "急诊到达", "120车", "ambulance", "ambulances"),
    "候诊": ("候医", "等候区", "候诊厅", "等叫号", "waiting room", "waiting area"),
    "疏散": ("逃跑路线", "消防疏散", "应急出口", "egress", "fire exit", "escape route"),
    "门禁": ("刷证", "刷脸", "检票", "门卡", "安全检查", "ticketing", "security check"),
    "分时开放": ("放学后", "周末开放", "非教学时间", "after school"),
    "社区开放": ("街坊", "周边居民", "邻里共享", "居民使用", "local residents", "public use"),
    "垂直交通": ("电梯", "扶梯", "上下楼", "高区换乘", "elevators", "elevator", "lift", "lifts", "escalator"),
    "楼梯": ("踏步", "stair", "steps"),
    "连廊": ("有顶走道", "抄手游廊", "游廊", "过廊", "空中走道", "skybridge", "covered walkway"),
    "避雨": ("风雨廊", "风雨连廊", "雨棚", "雨篷", "不淋雨", "不用打伞", "不用撑伞", "遮雨", "挡雨",
             "全天候步行", "全程有顶", "covered walkway", "rain shelter", "canopy"),
    "架空层": ("架空底层", "底层挑空", "一层架空", "架空首层", "抬起首层", "open ground floor"),
    "灰空间": ("半室外", "半户外", "过渡空间", "檐下", "semi outdoor", "transitional space"),
    "无障碍": ("推车", "无台阶", "无高差", "wheelchair", "step free", "universal design"),
    "庭院": ("小院", "院里", "院中", "patio"),
    "采光": ("天光", "自然照明", "采光井", "采光顶", "顶光", "进光", "引光", "光线", "skylight", "skylights"),
    "采光井": ("光井", "lightwell", "light well", "light shaft"),
    "漫射光": ("柔光", "间接采光", "反射光", "避免直射", "散射光", "漫反射", "diffuse light", "indirect light"),
    "通风": ("南北通透", "穿堂风", "空气流通", "自然风", "拔风", "烟囱效应", "cross ventilation", "stack effect"),
    "遮阳": ("西晒", "防晒", "遮光", "出檐", "遮挡阳光", "遮荫", "louver", "louvers",
             "louvres", "brise soleil", "solar control", "sun screen", "overhang"),
    "可调遮阳": ("可调百叶", "活动百叶", "可调节百叶", "adjustable louvers", "operable louvers",
               "adjustable external louvers", "movable shading"),
    "立面": ("外墙", "外立面", "elevation", "elevations"),
    "私密性": ("对视", "对望", "视线干扰", "视线遮挡", "挡视线", "遮挡视线", "防窥", "看进来",
              "窗对窗", "互相看见", "相互看见", "visual privacy"),
    "景观视线": ("借景", "框景", "对景", "望向", "景观视野", "framed view", "view corridor"),
    "改造": ("换用途", "旧改", "再使用", "转作", "修缮", "活用", "适应性再利用"),
    "结构保留": ("留下", "不拆", "留用", "保住", "retained", "preserved"),
    "桁架": ("屋架", "truss", "trusses"),
    "木结构": ("胶合木", "木梁", "木桁架", "glulam", "clt"),
    "总图": ("总平面", "总平", "场地平面", "site plan", "master plan", "site layout"),
    "平面": ("平层图", "plans", "floor plans"),
    "剖面": ("剖视图", "sections", "cross section"),
    "首层": ("一层", "地面层", "底层", "1f", "ground floor"),
    "详图": ("节点图", "大样", "构造图", "details", "detail"),
}
_TYPES = set(matching.TYPES) | {"车站", "养老院"}
# Weak terms help rank an already relevant entry. They must not turn an
# unrelated question containing e.g. “入口” into every entrance in the archive.
_GENERAL = {"入口", "动线", "到达", "分流", "平面", "剖面", "总图", "详图", "结构", "立面",
            "共享空间", "改造", "结构保留", "首层"}
_PLACES = {"门厅", "入口广场", "楼梯", "连廊", "庭院", "中庭", "屋顶"}
_PATTERNS = {**matching.PATTERNS, **{
    term: re.compile("|".join(matching.pattern(alias) for alias in (term, *matching.VOCAB.get(term, ()), *aliases)
                              if alias != "通透"))
    for term, aliases in _EXTRA.items()
}}
# Nearby terms describe one relationship. Do not infer separation from a
# single mention of a visitor, vehicle or pedestrian.
_RELATIONS = {
    "开敞感": r"视(线|野).{0,3}(展开|放开|打开|开阔)|(?<!南北)通透",
    "可调遮阳": r"(可调|调角度|活动|旋转).{0,5}(百叶|遮阳)|(百叶|遮阳).{0,5}(可调|可转动|旋转)",
    "人车分流": r"人[和跟与]?车.{0,5}(分|错开|打架|交叉|走)|"
                r"(步行|行人|走路|人行|人流).{0,8}(机动车|车流|车行|车辆|开车)|"
                r"(开车|机动车|车行|车辆|车流).{0,8}(行人|走路|步行|人行|人流)",
    "客货分流": r"客货.{0,5}(分|错开|打架|交叉|走)|(货物|送货|后勤|送餐).{0,8}(客人|顾客|访客|参观)|"
                r"(客人|顾客|访客|参观).{0,8}(货物|送货|后勤|送餐)",
    "候诊": r"排队.{0,3}看病|看病.{0,3}(排队|等候|等号)",
    "架空层": r"(楼底|楼下|底层|一层|首层).{0,4}(腾空|留空|架空|抬起)",
    "独立入口": r"(?<!不用)(另外|单独|另|独立).{0,3}(开|进|出).{0,2}门",
    "避雨": r"(雨天|下雨).{0,10}(遮|走|伞|淋湿|通行)",
    "漫射光": r"(光线?|阳光).{0,5}(打散|散开|柔和|反射)",
}
for _term, _extra in _RELATIONS.items():
    _PATTERNS[_term] = re.compile(_PATTERNS[_term].pattern + "|" + _extra)

_FILLER = re.compile(
    r"之前|以前|原来|曾经|过去|当时|当年|上次|做过|哪个|哪些|哪次|哪张|哪条|"
    r"可不可以|有没有|能不能|是否|怎样|怎么|如何|什么|想找|找回|查找|查一下|看看|帮我|请问|"
    r"研究|设计|项目|课题|案例|案子|做法|建筑|空间|方案|策略|处理|参考|借鉴|分析|记录|资料|"
    r"笔记|问题|图件|图纸|有关|相关|一下|一个|我们|这些|那些|这个|那个|关于|组织|方式|分别|"
    r"看过|提过|讲过|提到|哪里|在哪|可以|值得|需要|记得|一条|[的了嘛吗呢呀啊要把和与及在有我请]",
)
_DRAWING_NO = re.compile(r"(?<![a-z0-9])(?:[a-z]{1,3} ?\d{2,4}[a-z]?|\d{1,2}f)(?![a-z0-9])")
_PENDING = re.compile(r"(待|需).{0,4}(查|核|补|确认|验证|读图)|尚[需未缺]|未[核确验]|仍需|还需|"
                      r"待定|尚不|推测|不确定|缺[少乏]|不足以|是否|[?？]")
_CONTEXT_ONLY = {"topic", "focus", "identity", "caption", "label", "locator"}
_CLINICAL = {"医护动线", "患者动线", "急救入口"}


def _concepts(text, terms):
    return {tag: match[0] for tag in terms if (match := _PATTERNS[tag].search(text))}


def _words(text):
    return matching.local_words(_FILLER.sub(" ", text)) | set(_DRAWING_NO.findall(text))


def _query(q):
    value = matching.normalize(q)
    tags = set(_concepts(value, _PATTERNS))
    if not tags.intersection(_TYPES) and matching.clinical_context(tags):
        tags.add("医院")
    # Keep unfamiliar names, materials and drawing numbers as literal anchors.
    # Remove all overlapping aliases together (e.g. 入口 and 独立入口).
    rest = list(value)
    for tag in tags:
        for m in _PATTERNS[tag].finditer(value):
            rest[m.start():m.end()] = " " * len(m[0])
    return value, tags, _words(value), _words("".join(rest))


def passage(body, query):
    """Keep the original spelling. Center long excerpts on a matching phrase."""
    if len(body) <= 195:
        return body
    words = sorted(query, key=lambda s: (-len(s), s))
    value = body.casefold()
    first = next((value.find(w) for w in words if w in value), -1)
    if first < 0:
        value = matching.normalize(body)
        first = next((value.find(w) for w in words if w in value), 0)
    start = max(first - 52, 0)
    return ("…" if start else "") + body[start:start+190] + ("…" if start+190 < len(body) else "")


def _score(row, query, head, categories):
    q, tags, words, unknown = query
    key, body = row["key"], row["text"]
    title = key == "topic"
    value = matching.normalize(body)
    text = value + " " + head if title else value
    concepts = _concepts(text, tags)
    matched = set(concepts)
    methods = matched - _TYPES
    strong = methods - _GENERAL
    exact = words & _words(text)
    other = exact & unknown
    phrase = bool((tags or words) and q in text and (not q.isascii() or re.search(matching.pattern(q), text)))
    # A place name or rare construction term can be sufficient even if the
    # controlled vocabulary has never seen it. Ignore one stray pair of
    # characters unless the user asked for that short term on its own.
    literal = len(other) >= 2 or (other and len(unknown) == 1) or any(
        w.isascii() and len(w) >= 4 for w in other)
    # A room in the brief is only the setting when the rest of the question
    # asks about an unrelated subject. Do not return every lobby or courtyard.
    if len(strong) == 1 and strong <= _PLACES and len(unknown) >= 3 and not (literal or phrase):
        return
    if not (phrase or strong or literal):
        if unknown or tags - _TYPES - _GENERAL:
            return
        if tags - _TYPES:
            if not methods or (tags & _TYPES and not (tags & categories or matched & _TYPES)):
                return
        elif not matched:
            return

    pending = (key == "gap" or (key == "observation" and row["level"] in ("仅有链接", "尚未读图"))
               or (key not in _CONTEXT_ONLY and bool(_PENDING.search(body))))
    score = 8 * len(strong) + 2 * len(methods & _GENERAL) + min(5, len(exact))
    score += 5 * min(2, len(other)) + (12 if phrase else 0)
    if matched & _TYPES:
        score += 1
    if pending:
        score -= 4
    elif key not in _CONTEXT_ONLY:
        score += 3
    if key == "observation" and row["level"] == "已核对细节":
        score += 1
    if (key == "caption" and re.search("图|照片|剖面|平面|总图", q)
            or key == "observation" and "读图" in q
            or key == "gap" and "待核实" in q):
        score += 3

    anchors = set(concepts.values()) | exact
    if phrase:
        anchors.add(q)
    focus = {concepts[tag] for tag in strong} | other
    excerpt = passage(body, {q} if phrase else focus or anchors)
    evidence = dict(row, excerpt=excerpt, pending=pending,
                    highlights=sorted(w for w in anchors if w in excerpt.casefold()))
    del evidence["text"]
    return score, matched, evidence


def _hit(p, bucket, query):
    _, tags, _, _ = query
    head = matching.normalize([bucket["name"], bucket.get("kind", "")])
    categories = set(_concepts(matching.normalize(bucket.get("kind")), _TYPES)) or set(_concepts(head, _TYPES))
    if not categories:
        categories = set(_concepts(matching.normalize([p["name"], p["question"]]), _TYPES))
    scored = [item for row in _records(p) if (item := _score(row, query, head, categories))]
    if not scored:
        return
    scored.sort(key=lambda item: (-item[0], not item[2].get("source")))
    if matching.clinical_context(tags) and not any(terms & _CLINICAL for _, terms, _ in scored):
        return
    # Keep at least one substantive case excerpt even when several questions
    # or open issues match more terms. Repeated captions do not add weight.
    case = next((s for s in scored if s[2]["case"] and not s[2]["pending"]
                 and s[2]["key"] not in _CONTEXT_ONLY), None)
    if case and case not in scored[:3]:
        scored.remove(case)
        scored.insert(2, case)
    matches, seen, evidence = set(), set(), []
    for _, terms, row in scored:
        if row["excerpt"] in seen:
            continue
        seen.add(row["excerpt"])
        evidence.append(row)
        matches.update(terms)
        if len(evidence) == 3:
            break
    same_type = tags & categories
    matches.update(same_type)
    score = scored[0][0] + 2 * len(matches - _TYPES) + len(evidence) - 1 + int(bool(same_type))
    return dict(id=p["id"], name=p["name"], design=bucket["name"], group=bucket["id"],
                matches=sorted(matches), evidence=evidence, score=score,
                cross=bool(tags & _TYPES and not (same_type if categories else matches & _TYPES)))


def recall(projects, designs, data):
    query = _query(records.value(data, "query", 800, True))
    if not query[1] and not query[2]:
        return []
    hits = []
    for p in projects.values():
        if p["id"] == data.get("exclude") or (data.get("design") and group(p) != data["design"]):
            continue
        if hit := _hit(p, designs[group(p)], query):
            hits.append(hit)
    hits.sort(key=lambda item: -item["score"])
    # If a combination was found, discard loose matches to just one concept
    # (e.g. every lobby for a question about security screening in the lobby).
    if hits and len(set(hits[0]["matches"]) - _TYPES - _GENERAL) >= 2:
        hits = [hit for hit in hits if 2 * hit["score"] >= hits[0]["score"]
                or len(set(hit["matches"]) - _TYPES - _GENERAL) >= 2]
        # Keep a shared room searchable, but don't preselect a lobby alone
        # for a comparison about the relationship of forecourt and lobby.
        for hit in hits[1:]:
            concepts = set(hit["matches"]) - _TYPES - _GENERAL
            if len(concepts) == 1 and concepts <= _PLACES:
                hit["partial"] = True
        hits.sort(key=lambda hit: bool(hit.get("partial")))
    return hits[:15]


def _context_item(e):
    # Only the text shown in the existing confirmation dialog goes to the model.
    label = e["field"]
    if e.get("pending") and label != "待核实":
        label += " · 待核实"
    if e.get("key") in ("label", "locator", "caption"):
        label += " · 仅供定位"
    if e.get("caseName"):
        label += " · " + e["caseName"]
    return dict(field=label, excerpt=e["excerpt"])


def context(hits):
    return [dict(index=i, project=r["design"], topic=r["name"],
                 evidence=[_context_item(e) for e in r["evidence"]])
            for i, r in enumerate(hits[:5], 1)]
