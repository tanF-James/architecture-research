"""Architecture-first retrieval with a local bibliography and public publisher pages."""
from concurrent.futures import ThreadPoolExecutor

from . import discovery, matching, plates
from .catalog import BY_URL, INDEX, ROLES, TAGS, article_key, enrich, lookup


def related(title, terms):
    kinds = set(matching.matches(matching.normalize(terms))).intersection(matching.TYPES)
    title_words = matching.project_title(title)
    if "超高层" in kinds:
        return matching.tower_title(title_words)
    if kinds:
        return bool(kinds.intersection(matching.matches(title_words)))
    return bool(matching.local_words(title_words).intersection(matching.local_words(matching.normalize(terms))))


def listing(source, terms):
    url = lookup(source, terms)
    if not url:
        return [], []
    if url.startswith("site:"):
        result = discovery.search([url], limit=12)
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
    for row in sorted(report["results"][:20], key=lambda x: -matching.assess(x, queries, False)[0]):
        source = plates.site(row["url"])
        if (source and not row.get("indexed") and not row["media"] and row["url"].rstrip("/") not in known
                and matching.assess(row, queries, False)[0] > 0):
            targets.setdefault(source, row)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row, (images, error) in zip(targets.values(), pool.map(inspect, [r["url"] for r in targets.values()])):
            row.update(media=images, mediaError=error)
