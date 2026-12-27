"""Architecture-first retrieval with a local bibliography and public publisher pages."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.parse import quote

from . import discovery as d, plates

INDEX = json.loads(Path(__file__).with_name("publications.json").read_text("utf8"))
BY_URL = {x["url"]: x for x in INDEX}
TAGS = {"超高层": "skyscrapers", "图书馆": "library", "博物馆": "museum", "酒店": "hotels", "医院": "hospital",
        "体育馆": "sports-architecture", "学校": "schools", "幼儿园": "kindergarten",
        "住宅": "housing", "公园": "public-space", "厂房": "adaptive-reuse", "仓库": "adaptive-reuse",
        "办公楼": "offices", "社区中心": "community-center", "剧院": "theater"}
ROLES = {"ArchDaily": "archdaily.com", "谷德": "gooood.cn", "有方": "archiposition.com"}


def article_key(url):
    if not plates.article(url):
        return url
    return url.split("?")[0].split("#")[0].rstrip("/")


def enrich(p, entry):
    """Join by exact article URL or explicit curated case ID. No fuzzy automatic merges."""
    known = {article_key(s["url"]) for c in p["cases"] for s in c["sources"]}
    for c in p["cases"]:
        original = article_key(c["sources"][0]["url"])
        if c["origin"] == "索引" and not c.get("metadataChecked"):
            for key, value in BY_URL.get(original, {}).get("metadata", {}).items():
                if not c.get(key):
                    c[key] = value
            c["metadataChecked"] = True
        for s in c["sources"]:
            item = BY_URL.get(article_key(s["url"]))
            if item and item["media"] and not s.get("media"):
                s["media"] = item["media"]
        for item in INDEX:
            paired = item.get("paired") == original and c["origin"] == "索引"
            matched = c["origin"] == "精选" and item["match"] == c["id"]
            if (paired or matched) and item["media"] and item["url"] not in known:
                s = entry(dict(label=plates.site(item["url"]) + " 项目图集", url=item["url"],
                               kind="项目报道", group=c["sources"][0]["group"]))
                s["id"] = sha256((p["id"] + item["url"]).encode()).hexdigest()[:16]
                s.pop("created", None)
                s["media"] = item["media"]
                c["sources"].append(s)
                known.add(item["url"])


def lookup(source, terms):
    if source not in ROLES:
        raise ValueError("请选择建筑专业站")
    types = [t for t in d._matches(d._normalize(terms)) if t in TAGS]
    kind = types[0] if types else ""
    english = next((q for q in terms if q.isascii()), terms[0])
    chinese = next((q for q in terms if not q.isascii()), terms[0])
    term = english if source == "ArchDaily" else chinese
    if os.environ.get("BRAVE_SEARCH_API_KEY", "").strip():
        return "site:" + ROLES[source] + " " + term[:300]
    if source == "ArchDaily":
        slug = TAGS.get(kind) or re.sub("[^a-z0-9]+", "-", english.casefold()).strip("-")[:60]
        return "https://www.archdaily.com/tag/" + (slug or "architecture")
    if source == "谷德":
        # Publisher search is exact phrase based. Use one public term, then rank locally.
        return "https://www.gooood.cn/search?q=" + quote(kind or chinese.split()[0])
    return ""


def related(title, terms):
    kinds = set(d._matches(d._normalize(terms))).intersection(d._TYPES)
    title_words = d.project_title(title)
    if "超高层" in kinds:
        return d.tower_title(title_words)
    if kinds:
        return bool(kinds.intersection(d._matches(title_words)))
    return bool(d._local_words(title_words).intersection(d._local_words(d._normalize(terms))))


def listing(source, terms):
    url = lookup(source, terms)
    if not url:
        return [], []
    if url.startswith("site:"):
        result = d.search([url], limit=12)
        return [i for i in result["results"] if plates.article(i["url"]) and plates.site(i["url"]) == source], result["errors"]
    entries = plates.parse(url, plates.readable(url)).listing
    rows = [dict(title=name.removesuffix(" - Featured Image"), url=link, snippet="")
            for link, name in entries.items() if related(name, terms)]
    return rows[:12], [] if rows else ["未识别到相关项目条目"]


def search(queries, sources):
    if not sources or any(s not in ROLES for s in sources):
        raise ValueError("至少选择一个专业站")
    report = dict(provider="建筑专业站", results=[], errors=[], coverage=[])
    batches = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = {src: pool.submit(listing, src, queries) for src in dict.fromkeys(sources)}
        for src, future in tasks.items():
            try:
                live, errors = future.result()
            except Exception as exc:
                live, errors = [], [str(exc)[:80] if isinstance(exc, (ValueError, TimeoutError)) else "网页未能读取"]
            for error in errors:
                report["errors"].append(src + " · " + error)
            local = [dict(title=r["title"], url=r["url"], snippet="", indexed=True)
                     for r in INDEX if not r["match"] and plates.site(r["url"]) == src and related(r["title"], queries)]
            report["coverage"].append(dict(name=src, live=len(live), local=len(local), query=lookup(src, queries)))
            # Preserve fresh candidates as well as material with verified drawing links.
            batches.append(local[:2] + live + local[2:])
    seen = set()
    for i in range(max(map(len, batches), default=0)):
        for batch in batches:
            if i >= len(batch):
                continue
            row = batch[i]
            url = article_key(row["url"])
            if url in seen:
                continue
            seen.add(url)
            r = BY_URL.get(url, {})
            row.update(url=url, media=r.get("media", []))
            if row.get("indexed"):
                row["snippet"] = "专业站文章索引 · 请打开原文核实项目资料"
            report["results"].append(row)
    return report


def inspect(url):
    try:
        return plates.collect(url), ""
    except Exception as exc:
        reason = str(exc)[:130] if isinstance(exc, (ValueError, TimeoutError)) else "网络或页面解析失败"
        return [], reason


def refresh_new(report, known, queries):
    # Spend at most one article read per publisher during broad retrieval.
    targets = {}
    for row in sorted(report["results"][:20], key=lambda x: -d.assess(x, queries, False)[0]):
        source = plates.site(row["url"])
        if (source and not row.get("indexed") and not row["media"] and row["url"].rstrip("/") not in known
                and d.assess(row, queries, False)[0] > 0):
            targets.setdefault(source, row)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row, (images, error) in zip(targets.values(), pool.map(inspect, [r["url"] for r in targets.values()])):
            row.update(media=images, mediaError=error)
