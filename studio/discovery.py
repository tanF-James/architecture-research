"""建筑案例发现。plan 和 rank 只做本地匹配，search 才发送经用户确认的检索词。

设置 BRAVE_SEARCH_API_KEY 使用 Brave Search，未设置时只查中、英文维基百科。
可用 ARCHITECTURE_SEARCH_CONTACT 为维基百科请求提供公开联系网址或邮箱。
Brave 出错时不把本次查询转给其他服务。搜索摘要仅是线索，显示时仍需转义，
读取详情须重新验证目标网址、解析地址和每次跳转。

https://api-dashboard.search.brave.com/api-reference/web/search/get
https://www.mediawiki.org/wiki/API:Search
https://foundation.wikimedia.org/wiki/User-Agent_policy
"""
from __future__ import annotations

import html
import http.client
import ipaddress
import json
import os
import re
import unicodedata
from concurrent.futures import Future
from itertools import zip_longest
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


# Only these public terms and fixed search templates leave plan(). No names,
# document text, paths, free-form annotations or source metadata are copied.
_TYPES = {
    "超高层": ("skyscraper", "skyscrapers", "super tall", "supertall", "摩天楼", "摩天大楼",
             "摩天大厦", "百层塔楼", "百层大厦", "百层建筑", "百层综合体"),
    "图书馆": ("library", "图书室", "阅览馆", "libraries", "reading room"),
    "体育馆": ("sports hall", "体育中心", "体育场", "运动馆", "风雨操场", "gymnasium",
            "stadium", "gym", "sports center", "sports centre", "arena"),
    "学校": ("school", "校园", "中学", "小学", "高中", "大学", "教学楼", "教学区",
           "校舍", "中小学", "campus", "university", "schools"),
    "幼儿园": ("kindergarten", "幼稚园", "托儿所", "preschool", "nursery"),
    "住宅": ("housing", "公寓", "住区", "住房", "保障房", "居住", "民居", "住宅楼", "宿舍",
           "residential", "apartment", "apartments", "house", "houses", "dormitory"),
    "厂房": ("factory", "工业遗产", "工厂", "工业建筑", "industrial", "factories", "mill"),
    "仓库": ("warehouse", "仓储", "粮仓", "warehouses"),
    "博物馆": ("museum", "展览馆", "美术馆", "艺术馆", "gallery", "museums"),
    "社区中心": ("community center", "文化中心", "社区活动中心", "community centre"),
    "医院": ("hospital", "医疗", "诊所", "卫生院", "clinic", "医院建筑", "门诊", "急救中心", "急诊", "hospitals"),
    "办公楼": ("office", "办公", "写字楼", "offices"),
    "剧院": ("theater", "剧场", "音乐厅", "theatre"),
    "酒店": ("hotel", "民宿", "旅馆", "宾馆", "度假村", "resort"),
    "公园": ("park", "园林"),
}
_METHODS = {
    "复合功能": ("mixed-use", "混合功能", "混合用途", "多功能复合", "综合体"),
    "垂直交通": ("vertical transportation", "电梯分区", "垂直动线", "垂直分区", "空中大堂",
               "sky lobby", "elevator zoning", "vertical circulation"),
    "空中花园": ("sky garden", "空中庭院", "空中绿化", "空中平台", "sky gardens", "sky terrace"),
    "改造": ("adaptive reuse", "更新", "再利用", "活化", "改建", "再生", "翻新", "转型",
           "改为", "改成", "renovation", "conversion", "reuse", "retrofit", "refurbishment"),
    "独立入口": ("separate entrance", "独立出入口", "单独入口", "独立进出", "独立出入",
             "独立门", "专用入口", "单独进入", "独立进入", "独立通道", "独立自修室入口", "独立自习室入口",
             "independent entrance", "separate access"),
    "侧门": ("side entrance", "侧入口", "侧向入口", "side door"),
    "自习室": ("study room", "自修", "自习", "自学室", "study area", "study hall", "study rooms"),
    "夜间开放": ("after-hours", "夜间", "晚间", "晚上", "延时", "闭馆", "主馆关闭", "夜读",
             "夜晚", "夜里", "夜校", "24小时", "24 小时", "全天", "night", "evening", "24 hour"),
    "分时开放": ("timed access", "分时", "错时", "分区开放", "分段开放", "单独开放", "只开放", "独立开放", "课后"),
    "社区开放": ("community access", "向社区", "对社区", "社区共享", "对外开放", "公众开放",
              "社区使用", "社会开放", "校外", "公共开放", "public access", "community use"),
    "分流": ("separate circulation", "人车分离", "分离", "隔离", "动静分区", "流线分开", "分区管理", "分隔", "separation"),
    "门禁": ("access control", "闸机", "刷卡", "安检", "凭证", "借书证", "门控", "读卡器", "学生证", "card access"),
    "预约": ("booking", "预订", "预约制", "reservation"),
    "自助借阅": ("self-service library", "自助图书馆", "无人值守", "无人图书馆"),
    "入口": ("entrance", "出入", "进入", "进出", "入馆", "入校", "入户", "入场", "entry", "entrances"),
    "动线": ("circulation", "流线", "路径", "路线", "经过", "穿过", "通道", "行走", "route", "流程"),
    "医护动线": ("staff circulation", "医护", "医务", "医生", "护士", "医患分流", "医患分离"),
    "患者动线": ("patient circulation", "患者", "病人", "就诊", "门诊", "医患分流", "医患分离"),
    "急救入口": ("ambulance entrance", "救护车", "急救车", "急诊入口", "急救通道", "救护通道"),
    "疏散": ("evacuation", "逃生", "安全出口", "疏散通道", "紧急出口", "emergency exit"),
    "入口广场": ("entrance plaza", "前广场", "前庭", "门前广场", "入口前场", "前场", "前院", "集散广场", "落客广场", "forecourt"),
    "开敞感": ("openness", "开阔", "开敞", "空旷", "通透", "视线展开", "视野打开", "豁然开朗", "宽敞"),
    "到达": ("arrival", "落客", "人行到达", "迎宾"),
    "剖面": ("section", "剖切", "纵剖", "横剖"),
    "共享空间": ("shared space", "共享", "共用", "公共空间", "公共活动", "shared", "communal space"),
    "门厅": ("lobby", "前厅", "大厅", "大堂", "foyer", "入口厅"),
    "楼梯": ("stairs", "台阶", "staircase"),
    "连廊": ("walkway", "廊道", "走廊", "外廊", "架空廊", "连桥", "corridor"),
    "架空层": ("pilotis", "底层架空", "首层架空"),
    "无障碍": ("accessibility", "适老", "轮椅", "barrier free", "accessible"),
    "坡道": ("ramp", "坡路"),
    "庭院": ("courtyard", "院落", "合院", "内院", "天井", "院子", "courtyards"),
    "中庭": ("atrium", "内庭"),
    "采光": ("daylighting", "日照", "自然光", "天窗", "引光", "daylight", "natural light"),
    "通风": ("ventilation", "穿堂风", "对流"),
    "遮阳": ("shading", "挑檐", "遮阴", "百叶", "sunshade"),
    "立面": ("facade", "表皮", "幕墙", "façade"),
    "屋顶": ("roof", "屋面", "屋盖", "rooftop"),
    "大跨度": ("long span", "大跨", "无柱", "column free"),
    "结构保留": ("structural preservation", "保留", "旧结构", "原结构", "保护", "preservation", "retention"),
    "结构": ("structure", "桁架", "钢架", "梁柱", "柱网", "structural"),
    "木结构": ("timber", "木构", "木材", "wood"),
    "私密性": ("privacy", "隐私", "私密"),
    "平面": ("floor plan", "布局", "布置", "户型", "分区", "plan", "layout"),
    "开放时间": ("opening hours", "开放时段", "开放规则", "开放公告", "临时关闭", "开放安排"),
}
_VOCAB = {**_TYPES, **_METHODS}
# A few common variants in Chinese Wikipedia titles. Only used when comparing.
_GLYPHS = str.maketrans(
    "臺灣圖書館學體廠倉庫區園醫院廳門獨開時間習動線結構風層樓梯舊",
    "台湾图书馆学体厂仓库区园医院厅门独开时间习动线结构风层楼梯旧",
)


def _normalize(value) -> str:
    if isinstance(value, (list, tuple)):
        return " ".join(_normalize(v) for v in value)
    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFKC", value).casefold().translate(_GLYPHS)
    return " ".join(re.sub(r"[-_‐‑–]", " ", text).split())


def _fields(case, keys):
    return " ".join(_normalize(case.get(key)) for key in keys)


def _pattern(alias):
    word = re.escape(_normalize(alias))
    return rf"(?<![a-z]){word}(?![a-z])" if alias.isascii() else word


_PATTERNS = {zh: re.compile("|".join(map(_pattern, (zh, *terms)))) for zh, terms in _VOCAB.items()}


def _matches(text):
    return [term for term, pattern in _PATTERNS.items() if pattern.search(text)]


def _distinct(found):
    return [t for t in dict.fromkeys(found) if not any(t != other and t in other for other in found)]


def clinical_context(terms):
    return len({"医护动线", "患者动线", "急救入口"}.intersection(terms)) >= 2


def _criteria(question, focus, seeds):
    question_terms = _matches(_normalize(question))
    focused = _matches(_normalize(focus))
    reasons = _matches(" ".join(_fields(s, ("memo", "gap", "selection_reason", "why", "reason"))
                                for s in seeds))
    examples = _matches(" ".join(_fields(s, ("category", "tags", "route", "access", "summary", "name", "en", "notes"))
                                for s in seeds))
    types = [t for t in dict.fromkeys(question_terms + focused) if t in _TYPES]
    if not types and clinical_context(question_terms + focused):
        types = ["医院"]
    if not types and "自习室" in question_terms + focused:
        types = ["图书馆"]
    if not types:
        types = [t for t in examples if t in _TYPES]
    if "超高层" in types:
        # Office and housing describe uses inside the tower, not alternatives to it.
        types = ["超高层"] + [t for t in types if t != "超高层"]
    methods = [t for t in _distinct(focused + question_terms) if t in _METHODS]
    selected = [t for t in _distinct(reasons + examples) if t in _METHODS]
    return types, methods, selected, focused, reasons


def plan(question: str, focus: str = "", seeds: list[dict] | None = None) -> list[str]:
    """生成可编辑的中英文查询。第二轮优先加入初选理由或做法，保留原题。"""
    types, methods, selected, focused, reasons = _criteria(question, focus, seeds or [])
    base = types[:1] if "超高层" in types else types[:2]
    if not base and not methods and not selected:
        return ["建筑设计 案例 平面", "architecture case study floor plan"]

    def pair(terms, zh="", en=""):
        words = _distinct(base + terms)
        english = [_VOCAB[t][0] for t in words]
        return [" ".join([*words, zh]).strip(), " ".join([*english, en]).strip()]

    preferred = [t for t in _distinct(focused + reasons) if t in _METHODS]
    approaches = _distinct(preferred + selected)[:2]
    if "超高层" in types:
        topics = _distinct(preferred + methods + types[1:] + selected)
        detail = [t for t in topics[3:] if t not in ("平面", "剖面")][:1]
        return pair(topics[:3] or ["复合功能", "空中花园"]) + pair(
            detail or ["垂直交通"], "平面图 剖面图", "floor plan section")
    main = _distinct(approaches + methods)[:4]
    remaining = [t for t in _distinct(approaches + methods) if t not in main]
    detail = _distinct(remaining + approaches)[:2] or main[:1]
    if any(t in methods + selected for t in ("夜间开放", "门禁", "分时开放", "社区开放")):
        more = pair(detail, "开放公告", "opening hours")
    else:
        more = pair(detail, "建筑设计 平面图", "architecture floor plan")
    return pair(main) + more


def web_plan(question, focus, seeds):
    """Wikipedia works best with a title anchor and a single spatial feature."""
    types, methods, selected, focused, reasons = _criteria(question, focus, seeds)
    if os.getenv("BRAVE_SEARCH_API_KEY", "").strip() or not types:
        return plan(question, focus, seeds)
    kind = next((t for t in types if t != "学校"), types[0])
    english = _TYPES[kind][0]
    if " " in english:
        english = f'"{english}"'
    wanted = _distinct([t for t in focused + reasons if t in _METHODS] + methods + selected)
    if not wanted:
        return [f"intitle:{kind}", f"intitle:{english}"]
    # Cover the original use, its control point and the requested follow-up.
    contexts = [t for t in ("自习室", "社区开放", "改造") if t in wanted]
    wanted = list(dict.fromkeys(contexts + wanted))
    facets = wanted[:4]
    if len(facets) == 2:
        facets += facets[::-1]
    elif len(facets) < 4:
        facets += [facets[0]]
    return [f"intitle:{kind} {word}" if i % 2 == 0
            else f"intitle:{english} {_METHODS[word][0]}" for i, word in enumerate(facets)]


def project_title(title):
    # Publishers append the practice after a slash. Its name is not the building type.
    return _normalize(title).partition("/")[0].strip()


def tower_title(title):
    """Require explicit tower evidence. A generic 'Tower' can be a water tower."""
    return bool(_PATTERNS["超高层"].search(title) or (
        re.search(r"(?<!\d)(?:[3-9]\d\d\s*(?:米|m\b|meters?|metres?)|1\d\d\s*(?:层|stor(?:y|ey)))", title)
        and re.search(r"大厦|大楼|塔楼|摩天|tower|high rise", title)))


def assess(item, queries, wikipedia):
    """Rank leads against what was actually sent. Snippets never become facts."""
    title = project_title(item["title"])
    text = _normalize([title, item["snippet"]])
    search = _normalize(queries)
    terms = _matches(search)
    types = [t for t in terms if t in _TYPES]
    if len(types) > 1 and "学校" in types:
        types.remove("学校")
    if re.search(r"^(history of |list of |category:)|合辑|合集|盘点|(?:列表|消歧义|消歧義)$", title):
        return 0, "专题或列表，项目身份待确认"
    if "超高层" in types:
        types = ["超高层"]
        if re.search(r"\bban\b|禁令|政策|限高令|榜单|roundup|collection of|benefits of|"
                     r"from demolition|^revisiting |^rethinking |^redefining |深度报道[：:]", title):
            return 0, "行业信息，未确认具体塔楼"
    if "图书馆" in types and re.search(r"馆站|station$|software library|digital library", title):
        return 0, "可能是交通站点或数字资源"
    if "医院" in types and re.search(r"动物医院|宠物医院|veterinary|animal hospital", title) and not re.search(
            r"动物|宠物|veterinary|animal", search):
        return 0, "动物医疗设施与本次医院研究对象不同"
    if "医院" in types and re.search(r"保育园|幼儿园|托儿所|nursery school|kindergarten|residential|apartments", title) and not re.search(
            r"保育园|幼儿园|托儿所|住宅|改造|kindergarten|housing|residential|apartments", search):
        return 0, "标题涉及医院附属托育或住宅，需另行确认用途"
    heading = _matches(title)
    body = _matches(text)
    match = [t for t in types if t in heading]
    details = _distinct([t for t in terms if t in _METHODS and t in body])
    if "超高层" in types and tower_title(title):
        match = ["超高层"]
    if types and not match:
        if wikipedia or not details or not set(types).intersection(body):
            return 0, "未确认目标建筑类型"
    if not types:
        # A drawing request or a random building type does not identify a project.
        specific = re.sub(r"建筑设计|建筑案例|平面图?|剖面图?|\bfloor plan\b|\bsection\b", " ", search)
        if not (set(details) - {"平面", "剖面"} or
                _local_words(title).intersection(_local_words(specific))):
            return 0, "缺少与课题匹配的建筑类型或设计关键词"
    if "超高层" in match and re.search(r"在建|建设中|施工中|nears completion|under construction", title):
        return 1, "超高层在建报道 · 竣工与实景待核实"
    if "超高层" in match and re.search(r"概念方案|设计方案|方案公布|未建|proposal|proposed|conceptual|"
                                     r"unveils?|renderings", title):
        return 1, "超高层方案参考 · 建成状态与实景待核实"
    subject = "、".join(match or [t for t in types if t in body])
    if details:
        return 4 + len(details) + bool(match), "标题或摘要涉及" + "、".join(filter(None, [subject, *details[:3]])) + "，需核对原文"
    if subject:
        return 2, "匹配「" + subject + "」，空间做法待核实"
    return 2, "仅匹配项目名称或类型，空间做法待核实"


def similar(a, b):
    names = {_normalize(a.get(k)) for k in ("name", "en")} - {""}
    return any(_normalize(b.get(k)) in names for k in ("name", "en"))


def _web_url(raw) -> str:
    """Conservative syntax filter only. Never resolve or visit result URLs here."""
    if not isinstance(raw, str) or len(raw) > 3000 or re.search(r'[\s\\<>"\x00-\x1f\x7f\ud800-\udfff]', raw):
        return ""
    try:
        parts = urlsplit(raw)
        host = parts.hostname
        port = {"https": 443, "http": 80}.get(parts.scheme)
        if not host or not port or parts.username is not None or parts.port not in (None, port):
            return ""
        host = host.encode("idna").decode("ascii").lower().rstrip(".")
        if not re.fullmatch(r"[a-z0-9.-]+", host) or "." not in host or host.endswith((".local", ".localhost")):
            return ""
        if host.rsplit(".", 1)[1].isdigit():
            ip = ipaddress.ip_address(host)
            if not ip.is_global or ip.is_multicast:
                return ""
        return urlunsplit((parts.scheme, host, parts.path or "/", parts.query, ""))
    except ValueError:
        return ""


def _identities(case):
    keys = set()
    if case.get("id") is not None and case["id"] != "":
        keys.add(("id", str(case["id"])))
    for field in ("name", "en"):
        name = _normalize(case.get(field))
        if name:
            keys.add(("name", name, _normalize(case.get("city"))))
    for source in case.get("sources") or []:
        if isinstance(source, dict) and (url := _web_url(source.get("url"))):
            keys.add(("url", url.rstrip("/")))
    return keys


def _local_words(text):
    """Match unfamiliar places, materials and project names locally only."""
    words = set(re.findall(r"[a-z]{3,}|\d{4}", text))
    words -= set("the and with for how can from design architecture building case study".split())
    for segment in re.findall(r"[\u3400-\u9fff]{2,}", text):
        words.update(segment[i:i + 2] for i in range(len(segment) - 1))
    return words - set("如何 什么 怎样 能否 设计 案例 建筑 是否 实现 需要 方式 空间 进行 项目".split())


def rank(cases: list[dict], question: str, focus: str = "", seeds: list[dict] | None = None,
         limit: int = 10) -> list[dict]:
    """按题目、补充重点和初选做法排序。分数只表示文本相关性，不能作为事实依据。"""
    if limit <= 0:
        return []
    seeds = seeds or []
    types, methods, selected, focused, reasons = _criteria(question, focus, seeds)
    words = _local_words(_normalize([question, focus]))
    ranked = []
    for case in cases:
        heading = _fields(case, ("name", "en", "category", "tags"))
        text = heading + " " + _fields(case, ("city", "architect", "year", "summary", "route", "access", "notes"))
        terms = set(_matches(text))
        keywords = set(_matches(heading))
        primary = keywords.intersection(_TYPES)
        kind = [t for t in types if t in (primary or terms)]
        if "超高层" in types and "超高层" not in kind:
            continue
        if types and not kind:
            continue
        # A school alone is not enough for a question specifically about a campus gym.
        if "学校" in types and len(types) > 1 and kind == ["学校"]:
            continue
        direct = [t for t in methods if t in terms]
        similar = [t for t in selected if t in terms]
        common = words.intersection(_local_words(text))
        if not (kind or direct or similar or common):
            continue
        score = 10 * len(kind) + 3 * len(direct) + 2 * len(similar) + min(4, len(common))
        media = [m for s in case.get("sources", []) for m in s.get("media", [])]
        if media:
            kinds = {m["kind"] for m in media}
            score += len(kinds.intersection(("平面", "实景", "剖面")))
            captions = _matches(_normalize([m["caption"] for m in media]))
            score += 2 * len(set(methods).intersection(captions))
        score += 7 * len(terms.intersection(focused)) + 4 * len(terms.intersection(reasons))
        score += 2 * len(keywords.intersection(kind + direct + similar))
        if similar:
            # Keep the user's question ahead of incidental features in the seed.
            compare = [t for t in direct if t in similar] or similar
            labels = kind + [t for t in direct if t not in compare][:1]
            reason = ("匹配「" + "、".join(labels) + "」，" if labels else "")
            reason += "可对照初选的" + "、".join(compare[:2])
        else:
            labels = _distinct(kind + direct)
            reason = "匹配「" + "、".join(labels[:4]) + "」" if labels else "资料与问题中的关键词相符"
        ranked.append(dict(case, reason=reason, score=score))

    seen = set()
    for seed in seeds:
        seen.update(_identities(seed))
    results = []
    for case in sorted(ranked, key=lambda c: -c["score"]):
        keys = _identities(case)
        if keys & seen:
            continue
        seen.update(keys)
        results.append(case)
        if len(results) >= limit:
            break
    return results


_MAX_QUERIES = 4
_MAX_BYTES = 512 * 1024
_TIMEOUT = 5


class _SearchError(Exception):
    """Only locally constructed, non-sensitive messages may reach the UI."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _download(query, key, lang, count):
    headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
    if key:
        host = "api.search.brave.com"
        params = dict(q=query, count=count, result_filter="web", country="ALL", text_decorations="false",
                      search_lang="zh-hans" if lang == "zh" else "en")
        path = "/res/v1/web/search?" + urlencode(params)
    else:
        host = f"{lang}.wikipedia.org"
        path = "/w/api.php?" + urlencode(dict(action="query", list="search", format="json", srsearch=query,
                                              srlimit=count, srnamespace=0, srprop="snippet"))
        contact = os.environ.get("ARCHITECTURE_SEARCH_CONTACT", "").strip()
        headers["User-Agent"] = "ArchitectureResearchBot/1.0"
        if re.fullmatch(r"[\x21-\x7e]{1,200}", contact):
            headers["User-Agent"] += f" ({contact})"
    # Use normal system network settings. No provider credential can follow a redirect.
    request = Request(f"https://{host}{path}", headers=headers)
    if key:
        request.add_unredirected_header("X-Subscription-Token", key)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT) as response:
            if response.status != 200:
                raise _SearchError(f"服务返回 HTTP {response.status}", response.status)
            if (response.headers.get_content_type() != "application/json"
                    or response.getheader("Content-Encoding", "identity") != "identity"):
                raise _SearchError("响应格式不受支持")
            data = response.read(_MAX_BYTES + 1)
            if len(data) > _MAX_BYTES:
                raise _SearchError("响应超过 512 KiB")
            if response.length:
                raise _SearchError("响应传输不完整")
            return json.loads(data.decode("utf-8"))
    except HTTPError as error:
        error.close()
        raise _SearchError(f"服务返回 HTTP {error.code}", error.code) from None


def _request(query, key, lang, count):
    # Bound caller wait even if name resolution or an intermittent read stalls.
    pending = Future()

    def run():
        try:
            pending.set_result(_download(query, key, lang, count))
        except Exception as exc:
            pending.set_exception(exc)

    Thread(target=run, daemon=True).start()
    return pending.result(timeout=_TIMEOUT)


def _text(value, limit):
    if not isinstance(value, str):
        return ""
    text = re.sub(r"<[^<>]*>", "", html.unescape(value[:limit * 4]))
    return " ".join(re.sub(r"[<>\x00-\x1f\x7f\ud800-\udfff]", " ", text).split())[:limit]


def _parse(payload, brave, lang):
    if not isinstance(payload, dict) or "error" in payload or "errors" in payload:
        raise _SearchError("搜索服务返回错误")
    section = payload.get("web" if brave else "query")
    if brave and section is None and payload.get("type") == "search":
        return [], False
    rows = section.get("results" if brave else "search") if isinstance(section, dict) else None
    if not isinstance(rows, list):
        raise _SearchError("响应缺少结果列表")
    results = []
    for row in rows[:20]:
        if not isinstance(row, dict) or not (title := _text(row.get("title"), 240)):
            continue
        if brave:
            url = _web_url(row.get("url"))
            snippet = row.get("description")
        else:
            slug = quote(title.replace(" ", "_"), safe="")
            url = f"https://{lang}.wikipedia.org/wiki/{slug}"
            snippet = row.get("snippet")
        if url:
            results.append(dict(title=title, url=url, snippet=_text(snippet, 800)))
    return results, len(results) < len(rows[:20])


def search(queries: list[str], limit: int = 10) -> dict:
    """仅发送调用方确认的词。每轮至多 4 次请求，每次等待至多 5 秒，合并后最多 20 条。

    结果按各查询排名交错，优先保留每种语言的首条。失败记录查询序号，不回显密钥、
    服务器原文或异常详情。未命中返回空列表，网络或响应失败另记入 errors。
    """
    key = os.environ.get("BRAVE_SEARCH_API_KEY", "").strip()
    report = dict(results=[], errors=[], provider="Brave Search" if key else "Wikipedia")
    errors = report["errors"]
    limit = min(limit, 20)
    if limit <= 0:
        return report
    if key and not re.fullmatch(r"[\x21-\x7e]+", key):
        errors.append("请检查 BRAVE_SEARCH_API_KEY 格式")
        return report
    seen = set()
    batches = []
    for index, raw in enumerate(queries, 1):
        query = " ".join(raw.split()) if isinstance(raw, str) else ""
        if not query or query.casefold() in seen:
            continue
        if len(seen) >= _MAX_QUERIES:
            errors.append("已达 4 次查询上限，剩余查询未执行")
            break
        seen.add(query.casefold())
        label = f"第 {index} 条查询"
        if (len(query) > 350 or len(query.split()) > 75
                or re.search(r"[\x00-\x1f\ud800-\udfff\\]|file:|[a-z]:/|(?:^|\s)(?:[.~]*/|[.][.]/)", query, re.I)):
            errors.append(f"{label}含路径、无效字符或过长，已跳过")
            continue
        lang = "zh" if re.search(r"[\u3400-\u9fff]", query) else "en"
        try:
            payload = _request(query, key, lang, limit)
            batch, skipped = _parse(payload, bool(key), lang)
            batches.append(batch)
            if skipped:
                errors.append(f"{label}已跳过无效条目")
        except _SearchError as error:
            errors.append(f"{label}失败，{error}")
            if error.status in (401, 403, 429):
                if index < len(queries):
                    errors.append("服务拒绝访问或限流，未执行后续查询")
                break
        except TimeoutError:
            errors.append(f"{label}超时")
        except (OSError, http.client.HTTPException):
            errors.append(f"{label}连接或读取失败")
        except (ValueError, RecursionError):
            errors.append(f"{label}响应无法解析")

    links = {}
    for group in zip_longest(*batches):
        for item in group:
            if item:
                links.setdefault(item["url"].rstrip("/"), item)
    report["results"] = list(links.values())[:limit]
    return report
