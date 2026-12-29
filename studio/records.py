"""Small, shared validators and accessors for the saved topic format."""
from datetime import date
import re
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4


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
