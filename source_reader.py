"""Read a bounded public page or an approved local document into comparable text."""
from __future__ import annotations

import codecs
import http.client
import ipaddress
import re
import socket
import ssl
import time
from concurrent.futures import Future
from html.parser import HTMLParser
from pathlib import Path
from threading import Thread
from urllib.parse import quote, urljoin, urlsplit

MAX_BYTES = 2 * 1024 * 1024
WEB_TIMEOUT = 15
MAX_REDIRECTS = 4
HTML_TYPES = {"text/html", "application/xhtml+xml"}
TEXT_TYPES = {"text/plain", "text/markdown", "text/x-markdown"}


class _BodyText(HTMLParser):
    """Ignore page chrome; preserve structural boundaries, including table rows."""

    # </head> and <body> can both be omitted. Skip the title and non-content
    # elements individually so the first implicit body block is retained.
    skip = {"title", "nav", "script", "style", "noscript", "template", "svg", "iframe", "footer"}
    blocks = set("p div li ul ol h1 h2 h3 h4 h5 h6 section article main tr table pre br hr dl dt dd blockquote".split())

    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignored = []
        self.pre = False

    def handle_starttag(self, tag, attrs):
        if tag in self.skip:
            self.ignored.append(tag)
        elif not self.ignored:
            if tag == "pre":
                self.pre = True
            if tag in self.blocks:
                self.parts.append("\n")
            elif tag in {"td", "th"}:
                self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.ignored:
            if self.ignored[-1] == tag:
                self.ignored.pop()
        elif tag in self.blocks:
            if tag == "pre":
                self.pre = False
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data if self.pre else re.sub(r"\s+", " ", data))


def _decode(data, html, charset):
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16")
    if html and not charset:
        match = re.search(rb"""<meta\b[^>]*?charset\s*=\s*["']?([\w.-]+)""", data[:4096], re.I)
        if match:
            charset = match[1].decode("ascii")
    chinese = (charset or "").lower() in {"gbk", "gb2312", "gb18030", "cp936"}
    encodings = ["gb18030", "utf-8-sig"] if chinese else ["utf-8-sig", "gb18030"]
    if (charset or "").lower() in {"big5", "big5-hkscs"}:
        encodings.insert(0, "big5hkscs")
    for encoding in encodings:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError("无法识别文本编码，请提供 UTF-8 文本")


def _normalize(data, html, charset, source):
    if len(data) > MAX_BYTES:
        raise ValueError("来源超过 2 MiB 上限")
    text = _decode(data, html, charset)
    if text.startswith("%PDF-") or re.search(r"[\x00-\x08\x0b\x0e-\x1f\x7f]", text):
        raise ValueError("不支持二进制文档")
    if html:
        parser = _BodyText()
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)
    text = "\n".join(clean for line in text.splitlines() if (clean := " ".join(line.split())))
    for key, label in [("start", "起始"), ("end", "结束")]:
        anchor = source.get(key)
        if anchor:
            before, found, after = text.partition(anchor)
            if not found:
                raise ValueError(f"未找到{label}锚点")
            text = after if key == "start" else before
    if not text.strip():
        raise ValueError("没有提取到正文")
    return text.strip()


def _public(address):
    ip = ipaddress.ip_address(address)
    if not ip.is_global or ip.is_multicast or ip.is_reserved:
        return False
    # Exclude mapped or translated addresses and IPv6 transition tunnels.
    return ip.version == 4 or (
        ip in ipaddress.ip_network("2000::/3") and ip.sixtofour is None and ip.teredo is None
    )


def _connect(url, deadline):
    if "\\" in url or any(ord(c) < 32 for c in url):
        raise ValueError("来源网址无效")
    parsed = urlsplit(url)
    port = {"http": 80, "https": 443}.get(parsed.scheme)
    if (not port or not parsed.hostname or parsed.username is not None
            or "%" in parsed.hostname or parsed.port not in {None, port}):
        raise ValueError("仅支持无登录信息且使用标准端口的 HTTP 或 HTTPS 网址")
    host = parsed.hostname.encode("idna").decode("ascii")
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses or not all(_public(addr[0]) for *_, addr in addresses):
        raise ValueError("仅允许访问公网地址")
    # Connect to the exact checked address. Keep the hostname for Host, TLS and
    # certificate validation. No proxy, second name lookup or implicit reconnect.
    for family, kind, proto, _, address in addresses:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("来源响应超时")
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(min(remaining, 6))
            sock.connect(address)
            if parsed.scheme == "https":
                sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
        except OSError as exc:
            sock.close()
            last_error = exc
            continue
        conn = http.client.HTTPConnection(host, port)
        conn.auto_open = False
        conn.sock = sock
        return conn, quote(parsed.path or "/", safe="/%;:@!$&'()*+,=-._~") + (
            "?" + quote(parsed.query, safe="/?%;:@!$&'()*+,=-._~") if parsed.query else ""
        )
    raise last_error


def _download(url, previous, deadline):
    headers = {"User-Agent": "CompetitorResearch/1.0", "Accept-Encoding": "identity"}
    if previous.get("etag"):
        headers["If-None-Match"] = previous["etag"]
    if previous.get("modified"):
        headers["If-Modified-Since"] = previous["modified"]
    for hop in range(MAX_REDIRECTS + 1):
        conn, path = _connect(url, deadline)
        try:
            conn.request("GET", path, headers=headers)
            with conn.getresponse() as response:
                if response.status in {301, 302, 303, 307, 308}:
                    location = response.getheader("Location")
                    if not location or hop == MAX_REDIRECTS:
                        raise ValueError("来源重定向无效或次数过多")
                    url = urljoin(url, location)
                    headers.pop("If-None-Match", None)
                    headers.pop("If-Modified-Since", None)
                    continue
                if response.status == 304 and ("If-None-Match" in headers or "If-Modified-Since" in headers):
                    return None
                if response.status != 200:
                    raise ValueError(f"来源返回 HTTP {response.status}")
                mime = response.headers.get_content_type()
                if mime not in HTML_TYPES | TEXT_TYPES or response.getheader("Content-Encoding", "identity") != "identity":
                    raise ValueError("仅支持未压缩的 HTML、纯文本和 Markdown 网页")
                if response.length is not None and response.length > MAX_BYTES:
                    raise ValueError("来源超过 2 MiB 上限")
                data = response.read(MAX_BYTES + 1)
                if response.length and len(data) <= MAX_BYTES:
                    raise ValueError("网页未完整传输")
                return (data, mime in HTML_TYPES, response.headers.get_content_charset(),
                        response.getheader("ETag", "") if not hop else "",
                        response.getheader("Last-Modified", "") if not hop else "")
        finally:
            conn.close()


def _fetch(url, previous):
    # Socket timeouts alone cannot bound DNS lookups or a slow trickle of bytes.
    result = Future()
    deadline = time.monotonic() + WEB_TIMEOUT

    def run():
        try:
            result.set_result(_download(url, previous, deadline))
        except Exception as error:
            result.set_exception(error)

    Thread(target=run, daemon=True).start()
    try:
        return result.result(timeout=WEB_TIMEOUT)
    except TimeoutError as error:
        raise TimeoutError("来源读取超时") from error


def read_source(source: dict, previous: dict | None = None) -> dict | None:
    """The caller checks the allowed local root. None signals HTTP 304."""
    location = source["location"]
    if source["kind"] == "file":
        path = Path(location)
        if not path.is_absolute() or not path.is_file():
            raise ValueError("本地来源必须是存在的文件绝对路径")
        html = path.suffix.lower() in {".html", ".htm", ".xhtml"}
        if not html and path.suffix.lower() not in {".md", ".markdown", ".txt"}:
            raise ValueError("本地来源仅支持 HTML、纯文本和 Markdown")
        with path.open("rb") as handle:
            data = handle.read(MAX_BYTES + 1)
        charset, etag, modified = None, "", ""
    elif source["kind"] == "web":
        fetched = _fetch(location, previous or {})
        if fetched is None:
            return None
        data, html, charset, etag, modified = fetched
    else:
        raise ValueError("未知来源类型")
    return {"text": _normalize(data, html, charset, source), "etag": etag, "modified": modified}
