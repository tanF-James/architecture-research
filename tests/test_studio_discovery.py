"""Offline tests for planning, local ranking and the two search providers."""
import io
import json
import os
import threading
import unittest
from copy import deepcopy
from http.client import HTTPResponse
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from studio import discovery as d


class LocalDiscoveryTests(unittest.TestCase):
    def test_plans_are_bilingual_and_bounded(self):
        samples = [
            ("主馆关闭后，如何独立进入自习区？", "图书馆", "study room"),
            ("学校体育馆晚间对社区开放，怎样隔离教学区？", "学校", "sports hall"),
            ("旧厂房改造如何保留结构？", "厂房", "adaptive reuse"),
            ("公寓庭院如何改善采光和通风？", "住宅", "daylighting"),
            ("School entrance and circulation", "学校", "circulation"),
            ("", "建筑", "architecture"),
        ]
        for question, chinese, english in samples:
            with self.subTest(question=question):
                queries = d.plan(question)
                self.assertTrue(2 <= len(queries) <= 4)
                self.assertEqual(len(queries), len(set(queries)))
                self.assertIn(chinese, " ".join(queries))
                self.assertIn(english, " ".join(queries))
                self.assertTrue(all(q.strip() == q and 0 < len(q) <= 350 for q in queries))

    def test_second_round_uses_public_concepts_only(self):
        question = r"秘密甲方 C:\inbox\private.md 图书馆夜间自习"
        seed = dict(name="内部资料", tags=["独立入口"], notes="保密姓名",
                    sources=[{"url": "https://secret.invalid", "excerpt": "私有文件内容"}])
        first = d.plan(question)
        second = d.plan(question, seeds=[seed])
        self.assertNotEqual(first, second)
        text = " ".join(second)
        for term in ("图书馆", "独立入口", "separate entrance", "study room", "after-hours", "开放公告"):
            self.assertIn(term, text)
        self.assertNotIn("独立入口 入口", text)
        focused = " ".join(d.plan(question, "查刷卡门禁，机密编号 A28", [seed]))
        self.assertIn("access control", focused)
        refined = d.plan("图书馆", "门禁", [seed])
        self.assertIn("独立入口", refined[0])
        self.assertIn("门禁", refined[0])
        for term in ("秘密", "inbox", "private", "内部", "保密", "secret", "私有", "A28", "机密"):
            self.assertNotIn(term, text + focused)

    def test_rank_is_local_stable_and_preserves_data(self):
        cases = [
            {"id": "school", "name": "校园自习室", "tags": ["夜间独立入口"]},
            {"id": "first", "category": "图书馆", "summary": "阅览区"},
            {"id": "second", "en": "West Library", "city": "X", "route": "separate entrance",
             "sources": [{"url": "https://example.org/library", "other": 1}], "extra": {"preserve": True}},
            {"id": "third", "category": "图书馆", "summary": "阅览区"},
            {"tags": None, "sources": None}, {},
        ]
        original = deepcopy(cases)
        with patch.object(d, "build_opener", side_effect=AssertionError("network")):
            result = d.rank(cases, "图书馆独立入口")
        self.assertEqual([r["id"] for r in result], ["second", "first", "third"])
        self.assertIn("独立入口", result[0]["reason"])
        self.assertGreater(result[0]["score"], result[1]["score"])
        self.assertEqual(cases, original)
        self.assertIsNot(result[0], cases[2])
        for key, value in cases[2].items():
            self.assertEqual(result[0][key], value)
        self.assertEqual(d.rank(cases, "图书馆", limit=0), [])
        self.assertEqual(d.rank(cases, "仓库改造"), [])
        self.assertEqual(d.rank(cases, "图书馆独立入口", limit=1), result[:1])

    def test_school_sports_hall_and_new_topics(self):
        cases = [{"name": "学校图书馆", "tags": ["夜间"]},
                 {"name": "学校体育馆", "tags": ["社区共享"]},
                 {"name": "旧厂房", "summary": "改建为办公楼"},
                 {"name": "西区住宅", "tags": ["竹编"]}]
        for question, chosen in (("学校体育馆夜间开放", 1), ("adaptive reuse", 2), ("竹编", 3)):
            with self.subTest(question=question):
                self.assertEqual([r["name"] for r in d.rank(cases, question)], [cases[chosen]["name"]])

    def test_tags_outrank_a_note_and_case_type_matters(self):
        cases = [{"name": "甲体育馆", "notes": "夜间入口待查。"},
                 {"name": "乙体育馆", "tags": ["夜间入口"]},
                 {"name": "住宅", "summary": "自然采光"}]
        self.assertEqual(d.rank(cases, "体育馆夜间入口")[0]["name"], "乙体育馆")
        self.assertEqual(d.rank(cases, "住房入口")[0]["name"], "住宅")

    def test_wikipedia_spelling_matches_locally_without_rewriting_the_title(self):
        cases = [{"name": "臺南市立圖書館"}, {"name": "學校體育館"}]
        self.assertEqual(d.rank(cases, "图书馆")[0]["name"], "臺南市立圖書館")
        self.assertEqual(d.rank(cases, "学校体育馆")[0]["name"], "學校體育館")
        self.assertEqual(d.rank(cases, "图书馆", seeds=[{"name": "台南市立图书馆"}]), [])

    def test_focus_and_seed_influence_and_deduplication(self):
        seed = dict(id="seed", name="北馆", category="图书馆", route="独立入口",
                    sources=[dict(url="https://example.org/north")])
        cases = [
            seed, dict(seed, name="北区分馆"), dict(seed, id="other", sources=[]),
            {"name": "其他图书馆", "sources": [{"url": "https://EXAMPLE.ORG/north/#tag"}]},
            {"id": "a", "name": "西图书馆", "tags": ["共享门厅"]},
            {"id": "b", "name": "南图书馆", "tags": ["独立入口"]},
            {"id": "b", "name": "南区图书馆"},
        ]
        ranked = d.rank(cases, "图书馆", seeds=[seed])
        self.assertEqual([r["id"] for r in ranked], ["b", "a"])
        self.assertIn("初选", ranked[0]["reason"])
        self.assertEqual(d.rank(cases, "图书馆", "共享门厅", [seed])[0]["id"], "a")


def response(payload, mime="application/json", declared=None):
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    size = len(body) if declared is None else declared
    headers = f"HTTP/1.1 200 OK\r\nContent-Type: {mime}\r\nContent-Length: {size}\r\n\r\n"
    sock = MagicMock()
    sock.makefile.return_value = io.BytesIO(headers.encode() + body)
    result = HTTPResponse(sock)
    result.begin()
    return result


def wiki(title):
    return response({"query": {"search": [{"title": title, "snippet": "A <span>plan</span> &amp; text"}]}})


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"BRAVE_SEARCH_API_KEY": "", "ARCHITECTURE_SEARCH_CONTACT": ""}))
        self.opener = self.enterContext(patch.object(d, "build_opener"))
        self.open = self.opener.return_value.open

    def test_wikipedia_language_url_and_snippet(self):
        self.open.side_effect = [wiki("台南 图书馆"), wiki("Reading Room")]
        result = d.search(["台南 图书馆", "library"], limit=2)
        self.assertEqual(result["provider"], "Wikipedia")
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["results"]), 2)
        self.assertEqual(result["results"][1], dict(title="Reading Room",
                         url="https://en.wikipedia.org/wiki/Reading_Room", snippet="A plan & text"))
        self.assertIn("%E5%8F%B0", result["results"][0]["url"])
        for call, lang, query in zip(self.open.call_args_list, ("zh", "en"), ("台南 图书馆", "library")):
            request = call.args[0]
            parts = urlsplit(request.full_url)
            self.assertEqual(parts.netloc, lang + ".wikipedia.org")
            self.assertEqual(parse_qs(parts.query)["srsearch"], [query])
            self.assertNotIn("X-subscription-token", request.headers)
            self.assertGreater(call.kwargs["timeout"], 0)

    def test_brave_key_only_in_header_and_results_interleaved(self):
        os.environ["BRAVE_SEARCH_API_KEY"] = "private-token"
        first = dict(title="甲", url="https://Example.org/a#one", description="建筑 <strong>入口</strong>")
        repeated = dict(title="甲", url="https://example.org/a/#two")
        second = dict(title="乙", url="https://example.org/b")
        third = dict(title="C", url="https://example.org/c")
        self.open.side_effect = [response({"web": {"results": [first, second]}}),
                                 response({"web": {"results": [third, repeated]}})]
        report = d.search(["图书馆", "  library ", "Library", ""], limit=3)
        self.assertEqual(report["provider"], "Brave Search")
        self.assertEqual(report["errors"], [])
        self.assertEqual([r["title"] for r in report["results"]], ["甲", "C", "乙"])
        self.assertEqual(report["results"][0]["snippet"], "建筑 入口")
        self.assertEqual(self.open.call_count, 2)
        for call in self.open.call_args_list:
            req = call.args[0]
            self.assertEqual(req.get_header("X-subscription-token"), "private-token")
            self.assertTrue(req.full_url.startswith("https://api.search.brave.com/res/v1/web/search?"))
            self.assertNotIn("private-token", req.full_url + str(report))

    def test_successful_empty_results_are_distinct_from_errors(self):
        self.open.return_value = response({"query": {"search": []}})
        self.assertEqual(d.search(["example"]), {"results": [], "errors": [], "provider": "Wikipedia"})
        os.environ["BRAVE_SEARCH_API_KEY"] = "test"
        self.open.return_value = response({"type": "search", "query": {"original": "example"}, "web": None})
        self.assertEqual(d.search(["example"]), {"results": [], "errors": [], "provider": "Brave Search"})

    def test_only_valid_web_links_are_returned(self):
        os.environ["BRAVE_SEARCH_API_KEY"] = "test"
        urls = ["javascript:alert(1)", "file:///tmp/a", "http://localhost/test", "https://u:p@example.org",
                "http://127.0.0.1", "https://10.0.0.1", "https://example.org:9", "http://[",
                "https://example.org/valid"]
        rows = [dict(title="Sample", url=url) for url in urls] + [{}, None]
        self.open.return_value = response({"web": {"results": rows}})
        report = d.search(["test"])
        self.assertEqual([r["url"] for r in report["results"]], [urls[-1]])
        self.assertTrue(report["errors"])

    def test_query_and_result_caps_and_local_input_skipped(self):
        self.open.side_effect = [wiki(f"Item {n}") for n in range(4)]
        result = d.search(["one", "two", "three", "four", "five"], limit=2)
        self.assertEqual(self.open.call_count, 4)
        self.assertEqual(len(result["results"]), 2)
        self.assertIn("上限", result["errors"][0])
        self.open.reset_mock()
        d.search(["ignored"], limit=0)
        d.search(["", r"C:\files\data.md", "/home/user/file", "file:///abc", "x" * 351])
        self.open.assert_not_called()

    def test_failures_do_not_discard_another_query_or_disclose_details(self):
        self.open.side_effect = [OSError("private-token"), response(b"broken"), response({"error": "secret"}),
                                 wiki("Valid")]
        report = d.search(["one", "two", "three", "four"])
        self.assertEqual(len(report["errors"]), 3)
        self.assertNotIn("private-token", str(report))
        self.assertNotIn("secret", str(report))
        self.assertEqual(report["results"][0]["title"], "Valid")

    def test_unsupported_oversized_truncated_or_missing_response(self):
        self.open.side_effect = [response(b"x", "text/html"), response(b"x" * (d._MAX_BYTES + 1)),
                                 response(b"{}", declared=200), response({"query": {}})]
        report = d.search(["one", "two", "three", "four"])
        self.assertFalse(report["results"])
        self.assertEqual(len(report["errors"]), 4)

    def test_rejected_or_throttled_requests_stop_without_fallback(self):
        os.environ["BRAVE_SEARCH_API_KEY"] = "token"
        for code in [401, 403, 429]:
            with self.subTest(code=code):
                self.open.reset_mock()
                self.open.side_effect = HTTPError("https://example.org", code, "token", {}, None)
                result = d.search(["one", "two"])
                self.open.assert_called_once()
                self.assertIn(str(code), str(result["errors"]))
                self.assertNotIn("token", str(result))
                self.assertIsNone(self.opener.call_args.args[0].redirect_request(None, None, 302, "", {}, ""))

    def test_slow_network_wait_is_bounded(self):
        gate = threading.Event()
        self.open.side_effect = lambda *a, **kw: gate.wait(2) and wiki("late")
        try:
            with patch.object(d, "_TIMEOUT", 0.05):
                self.assertIn("超时", str(d.search(["library"])["errors"]))
        finally:
            gate.set()


if __name__ == "__main__":
    unittest.main()
