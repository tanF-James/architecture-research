"""Real files and HTTP parsing, with no outbound network connections."""
import io
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import source_reader as reader


class LocalReaderTests(unittest.TestCase):
    def read(self, data, suffix=".txt", **anchors):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ("说明书" + suffix)
            path.write_bytes(data)
            return reader.read_source({"kind": "file", "location": str(path), **anchors})

    def test_plain_text_and_anchors(self):
        value = "噪声\r\n起点\r\n  双击\t切换    模式  \r\n\r\n 铰链  \r\n终点\n广告"
        for encoding in ["utf-8-sig", "utf-16", "gb18030"]:
            with self.subTest(encoding=encoding):
                result = self.read(value.encode(encoding), ".md", start="起点", end="终点")
                self.assertEqual(result, {"text": "双击 切换 模式\n铰链", "etag": "", "modified": ""})

    def test_html_blocks(self):
        html = """<head><title>忽略</title><meta charset=gb2312></head>
            <body><nav>登录</nav><script>跳过</script><style>跳过</style>
            <section>屏幕&nbsp;与<strong>指示灯</strong><br>按压</section>
            <table><tr><td>铰链</td><td>双轴</td></tr></table>
            <footer>忽略</footer></body>"""
        result = self.read(html.encode("gbk"), ".HTML")
        self.assertEqual(result["text"], "屏幕 与指示灯\n按压\n铰链 双轴")

    def test_optional_html_tags_and_preformatted_lines(self):
        html = "<head><title>跳过</title><pre>操作：双击\n结构：双轴</pre>"
        self.assertEqual(self.read(html.encode(), ".htm")["text"], "操作：双击\n结构：双轴")

    def test_reject_invalid(self):
        for data, suffix in [(b"", ".md"), (b"  \n", ".txt"), (b"\0x", ".txt"),
                             (b"text", ".pdf"), (b"%PDF-1.7", ".txt"),
                             (b"a" * (reader.MAX_BYTES + 1), ".txt"),
                             (b"<script>JS only</script>", ".html")]:
            with self.subTest(size=len(data), suffix=suffix), self.assertRaises(ValueError):
                self.read(data, suffix)
        for anchors in [{"start": "missing"}, {"end": "missing"}, {"start": "b", "end": "a"},
                        {"start": "a", "end": "b"}]:
            with self.subTest(anchors=anchors), self.assertRaises(ValueError):
                self.read(b"a  b", **anchors)
        with self.assertRaises(ValueError):
            reader.read_source({"kind": "file", "location": "relative.txt"})


def resolved(*addresses):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addr, 443)) for addr in addresses]


class WebReaderTests(unittest.TestCase):
    source = {"kind": "web", "location": "https://sample.test/规格?a=1"}

    def setUp(self):
        def mock(name):
            p = patch(name)
            self.addCleanup(p.stop)
            return p.start()

        self.dns = mock("source_reader.socket.getaddrinfo")
        self.dns.return_value = resolved("93.184.216.34")
        self.socket = mock("source_reader.socket.socket")
        self.context = mock("source_reader.ssl.create_default_context").return_value
        self.context.wrap_socket.side_effect = lambda sock, **kwargs: sock

    def reply(self, status, headers="", body=b""):
        sock = MagicMock()
        head = f"HTTP/1.1 {status} Test\r\n{headers}\r\n".encode("ascii")
        sock.makefile.return_value = io.BytesIO(head + body)
        self.socket.return_value = sock
        return sock

    def test_pinned_https_and_conditional_request(self):
        body = "<p>金属铰链</p>".encode("utf-8")
        sock = self.reply(200, f"Content-Type: text/html; charset=UTF-8\r\nContent-Length: {len(body)}\r\n"
                              'ETag: "v1"\r\nLast-Modified: Tue, 14 Apr 2026 10:00:00 GMT\r\n', body)
        result = reader.read_source(self.source)
        self.assertEqual(result["text"], "金属铰链")
        self.dns.assert_called_once()
        sock.connect.assert_called_once_with(("93.184.216.34", 443))
        self.context.wrap_socket.assert_called_once_with(sock, server_hostname="sample.test")
        self.assertIn(b"GET /%E8%A7%84%E6%A0%BC?a=1 ", sock.sendall.call_args.args[0])
        sock = self.reply(304)
        self.assertIsNone(reader.read_source(self.source, result))
        request = sock.sendall.call_args.args[0]
        self.assertIn(b'If-None-Match: "v1"', request)
        self.assertIn(b"If-Modified-Since: Tue, 14 Apr 2026 10:00:00 GMT", request)

    def test_reject_nonpublic_and_mixed_dns(self):
        for address in ["127.0.0.1", "10.0.0.5", "169.254.169.254", "100.64.0.1", "::1",
                        "::ffff:127.0.0.1", "ff02::1", "fc00::1", "224.0.0.1"]:
            self.dns.return_value = resolved("93.184.216.34", address)
            with self.subTest(address=address), self.assertRaises(ValueError):
                reader.read_source(self.source)
        self.socket.assert_not_called()

    def test_reject_invalid_urls(self):
        for url in ["file:///C:/local", "ftp://a", "https://a:b@example.com", "http://a:8080",
                    "https://a\\b", "https://a\n"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                reader.read_source({"kind": "web", "location": url})
        self.dns.assert_not_called()

    def test_redirect_validates_every_hop(self):
        self.reply(301, "Location: http://internal.test/\r\n")
        self.dns.side_effect = [resolved("93.184.216.34"), resolved("192.168.0.1")]
        with self.assertRaisesRegex(ValueError, "公网"):
            reader.read_source(self.source)
        self.socket.assert_called_once()

    def test_maximum_redirects(self):
        self.socket.side_effect = [
            self.reply(302, "Location: /next\r\n") for _ in range(reader.MAX_REDIRECTS + 1)
        ]
        with self.assertRaisesRegex(ValueError, "重定向"):
            reader.read_source(self.source)
        self.assertEqual(self.socket.call_count, reader.MAX_REDIRECTS + 1)

    def test_reject_unsuitable_or_incomplete_responses(self):
        for status, headers in [(200, "Content-Type: application/pdf\r\n"),
                                (200, "Content-Length: 9\r\n"),
                                (200, "Content-Length: 9999999\r\n"),
                                (200, "Content-Encoding: gzip\r\n"), (304, ""), (403, "")]:
            self.reply(status, headers, b"abc")
            with self.subTest(status=status, headers=headers), self.assertRaises(ValueError):
                reader.read_source(self.source)

    def test_limit_dns_wait(self):
        gate = threading.Event()
        self.dns.side_effect = lambda *args, **kwargs: gate.wait(2) and []
        try:
            with patch.object(reader, "WEB_TIMEOUT", 0.05), self.assertRaises(TimeoutError):
                reader.read_source(self.source)
        finally:
            gate.set()


if __name__ == "__main__":
    unittest.main()
