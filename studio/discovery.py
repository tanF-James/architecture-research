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
import json
import os
import re
from concurrent.futures import Future
from itertools import zip_longest
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, build_opener

from .http_client import NoRedirect
# Keep existing imports of discovery.plan, discovery.rank, etc. working.
from .matching import (assess, clinical_context, plan, project_title, rank,
                       similar, tower_title, web_plan as _web_plan, web_url)


_MAX_QUERIES = 4
_MAX_BYTES = 512 * 1024
_TIMEOUT = 5


def web_plan(question, focus, seeds):
    return _web_plan(question, focus, seeds, brave=bool(os.getenv("BRAVE_SEARCH_API_KEY", "").strip()))


class _SearchError(Exception):
    """Only locally constructed, non-sensitive messages may reach the UI."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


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
        with build_opener(NoRedirect()).open(request, timeout=_TIMEOUT) as response:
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
            url = web_url(row.get("url"))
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
