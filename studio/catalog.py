"""Bundled case and article indexes, enrichment and publisher query previews."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.parse import quote

from . import matching, media

INDEX = json.loads(Path(__file__).with_name("publications.json").read_text("utf8"))
BY_URL = {x["url"]: x for x in INDEX}
TAGS = {"超高层": "skyscrapers", "图书馆": "library", "博物馆": "museum", "酒店": "hotels", "医院": "hospital",
        "体育馆": "sports-architecture", "学校": "schools", "幼儿园": "kindergarten",
        "住宅": "housing", "公园": "public-space", "厂房": "adaptive-reuse", "仓库": "adaptive-reuse",
        "办公楼": "offices", "社区中心": "community-center", "剧院": "theater"}
ROLES = {"ArchDaily": "archdaily.com", "谷德": "gooood.cn", "有方": "archiposition.com"}


def article_key(url):
    if not media.article(url):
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
                s = entry(dict(label=media.site(item["url"]) + " 项目图集", url=item["url"],
                               kind="项目报道", group=c["sources"][0]["group"]))
                s["id"] = sha256((p["id"] + item["url"]).encode()).hexdigest()[:16]
                s.pop("created", None)
                s["media"] = item["media"]
                c["sources"].append(s)
                known.add(item["url"])


def brave_enabled():
    return bool(os.environ.get("BRAVE_SEARCH_API_KEY", "").strip())


def lookup(source, terms):
    if source not in ROLES:
        raise ValueError("请选择建筑专业站")
    types = [t for t in matching.matches(matching.normalize(terms)) if t in TAGS]
    kind = types[0] if types else ""
    english = next((q for q in terms if q.isascii()), terms[0])
    chinese = next((q for q in terms if not q.isascii()), terms[0])
    term = english if source == "ArchDaily" else chinese
    if brave_enabled():
        return "site:" + ROLES[source] + " " + term[:300]
    if source == "ArchDaily":
        slug = TAGS.get(kind) or re.sub("[^a-z0-9]+", "-", english.casefold()).strip("-")[:60]
        return "https://www.archdaily.com/tag/" + (slug or "architecture")
    if source == "谷德":
        # Publisher search is exact phrase based. Use one public term, then rank locally.
        return "https://www.gooood.cn/search?q=" + quote(kind or chinese.split()[0])
    return ""


def cases():
    """Each new topic needs a fresh, editable copy of the bundled cases."""
    return json.loads(Path(__file__).with_name("catalog.json").read_text("utf-8-sig"))
