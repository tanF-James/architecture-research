"""Offline end-to-end checks of the studio's actual command and persistence layer."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from studio import workspace as ws
from studio.export import archive
from studio.service import Studio


class Study(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.app = Studio(self.root)
        self.pid = self.app.state()["project"]["id"]

    def do(self, action, **data):
        return self.app.action(dict(data, project=self.pid, action=action))

    def wait(self):
        deadline = time.monotonic() + 4
        while self.pid in self.app.running and time.monotonic() < deadline:
            time.sleep(.01)
        self.assertNotIn(self.pid, self.app.running)
        state = self.app.state(self.pid)
        self.assertFalse(state["error"])
        return state

    def test_rounds_restart_and_isolation(self):
        initial = self.app.state()
        ids = ["bruhl", "tainan"]
        self.assertEqual(initial["order"], self.do("draft", ids=ids)["order"])
        self.app = Studio(self.root)
        self.assertEqual(ids, self.app.state()["project"]["draft"])
        refined = self.do("refine", focus="夜间门禁")
        self.assertEqual(refined["order"][:2], ids)
        self.assertFalse(refined["project"]["library"])
        self.assertIn("门禁", " ".join(refined["plan"]))
        self.do("draft", ids=["tainan"])
        state = self.do("confirm")
        self.assertEqual(state["project"]["library"], ["tainan"])
        self.assertIn("bruhl", state["order"])
        self.assertNotIn("tainan", state["order"])
        other = self.do("create", name="体育馆", question="学校体育馆如何向社区开放？")
        self.assertIn("luoshe", other["order"])
        self.assertNotIn("tainan", other["order"])
        self.assertFalse(other["project"]["library"])
        self.assertEqual(Studio(self.root).state(self.pid)["project"]["library"], ["tainan"])

    def test_real_sources_no_duplicate_evidence(self):
        case = ws.find(self.app.state()["project"], "tainan")
        self.assertEqual(len(case["sources"]), 4)
        self.assertEqual(len({s["group"] for s in case["sources"]}), 1)
        with self.assertRaisesRegex(ValueError, "台南"):
            self.do("add", name="同一网址", url=case["sources"][0]["url"] + "#location")
        for url in ("javascript:alert(1)", "file:///temp", "https://a:b@example.org"):
            with self.assertRaises(ValueError):
                self.do("add", name="不支持的地址", url=url)

    def test_annotate_merge_split_and_export(self):
        cid = self.do("add", name="另一个名称", url="https://example.org/project")["selected"]
        sid = ws.find(self.app.state()["project"], cid)["sources"][0]["id"]
        with self.assertRaises(ValueError):
            self.do("edit", id=cid, route="从侧门进入")
        self.do("edit", id=cid, memo="测试批注 | 待核对", route="从侧门进入", routeRef=sid)
        self.do("draft", ids=["tainan"])
        self.do("confirm")
        state = self.do("merge", id=cid, parent="tainan")
        self.assertNotIn(cid, state["order"])
        with ZipFile(BytesIO(archive(state))) as bundle:
            self.assertEqual(len(bundle.namelist()), 2)
            case = bundle.read("case-tainan.md").decode()
            self.assertIn("测试批注", case)
            self.assertIn("https://example.org/project", case)
            self.assertIn(f"#s-{sid}", case)
            self.assertIn("case-tainan.md", bundle.read("案例对比.md").decode())
        self.app = Studio(self.root)
        self.assertIn(cid, self.do("split", id=cid)["order"])
        self.assertEqual(ws.find(self.app.state()["project"], cid)["memo"], "测试批注 | 待核对")

    def test_reordered_route_review_and_version_history(self):
        self.do("edit", id="bruhl", memo="保留这段批注")
        old, new = "入口经过安检再到门厅。", "入口经过门厅再到安检。"
        added = self.do("add", id="bruhl", label="现场记录", excerpt=old)
        sid = ws.find(added["project"], "bruhl")["sources"][-1]["id"]
        self.assertFalse(added["history"]["events"])
        state = self.do("revise", id=sid, excerpt=new)
        events = state["history"]["events"]
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual((e["dimension"], e["removed"], e["added"]), ("出入动线", old, new))
        self.assertEqual(old, self.do("evidence", version=e["old_id"])["body"])
        self.assertEqual(new, self.do("evidence", version=e["new_id"])["body"])
        self.do("revise", id=sid, excerpt=new)
        with self.assertRaises(ValueError):
            self.do("review", event=e["id"], choice="采纳", note="临时调整", start="2026-12-26", end="2026-12-24")
        self.do("review", event=e["id"], choice="采纳", note="临时调整", start="2026-12-24", end="2026-12-26")
        self.app = Studio(self.root)
        state = self.app.state()
        self.assertEqual(len(state["history"]["events"]), 1)
        self.assertTrue(state["history"]["events"][0]["reviewed"])
        self.assertEqual(ws.find(state["project"], "bruhl")["memo"], "保留这段批注")
        self.assertEqual(state["project"]["decisions"][str(e["id"])]["note"], "临时调整")
        self.assertFalse(self.do("review", event=e["id"], choice="待核实")["history"]["events"][0]["reviewed"])

    def test_success_then_failure_does_not_clear_baseline(self):
        sid = ws.find(self.app.state()["project"], "tainan")["sources"][0]["id"]
        with patch("monitor.read_source", return_value={"text": "入口夜间开放。"}) as read:
            self.do("track", id=sid, enabled=True)
            ok = self.wait()["history"]["sources"][0]
            self.assertEqual(read.call_count, 1)
            self.app.tick()
            self.assertFalse(self.app.running)
        with patch("monitor.read_source", side_effect=ValueError("网页未完整传输")):
            self.do("scan")
            state = self.wait()
        after = state["history"]["sources"][0]
        for field in ("success", "latest"):
            self.assertEqual(ok[field], after[field])
        self.assertIn("未完整", after["error"])
        self.assertFalse(state["history"]["events"])
        self.do("track", id=sid, enabled=False)
        with self.assertRaises(ValueError):
            self.do("scan")

    def test_weekly_poll_filter_and_duplicate(self):
        words = "intitle:图书馆 自习室\nintitle:library study room"
        titles = ["朝鲜战争", "Diaphragm (birth control)", "市图书馆站", "History of libraries",
                  "Seattle Central Library", "臺南市立圖書館", "杭州图书馆"]
        report = dict(provider="Wikipedia", errors=["第 2 条查询超时"], results=[
            dict(title=t, url=f"https://example.org/{n}", snippet="自习室" if n == 6 else "")
            for n, t in enumerate(titles)])
        with patch("studio.discovery.search", return_value=report) as search:
            self.do("search", queries=words, subscribe=True)
            state = self.wait()
            p = state["project"]
            run = p["runs"][0]
            self.assertFalse(p["library"])
            self.assertEqual(len(run["new"]), 3)
            self.assertEqual(len(run["withheld"]), 4)
            self.assertEqual(len(run["errors"]), 1)
            self.assertEqual(ws.find(p, state["order"][0])["name"], "杭州图书馆")
            self.assertIn("tainan", ws.find(p, run["new"][-1])["related"])
            self.app.tick()
            self.assertEqual(search.call_count, 1)
            self.do("pause", enabled=True)
            self.app.projects[self.pid]["nextRun"] = 1
            self.app.tick()
            self.assertEqual(search.call_count, 1)
            self.do("pause", enabled=False)
            self.app.tick()
            self.assertEqual(self.wait()["project"]["runs"][0]["repeated"], 3)
            self.assertEqual(search.call_count, 2)
            self.assertEqual(search.call_args.args[0], words.splitlines())

    def test_late_search_preserves_edits(self):
        gate = threading.Event()

        def slow(*args, **kwargs):
            gate.wait(3)
            return dict(provider="Wikipedia", results=[], errors=[])

        with patch("studio.discovery.search", side_effect=slow):
            self.do("search", queries="Seattle Central Library")
            try:
                self.assertTrue(self.app.state()["busy"])
                self.do("edit", id="tainan", memo="同时写下的笔记")
                with self.assertRaises(ValueError):
                    self.do("search", queries="Seattle Central Library")
            finally:
                gate.set()
            state = self.wait()
        self.assertEqual(ws.find(state["project"], "tainan")["memo"], "同时写下的笔记")
        self.assertFalse(state["project"]["subscription"])

    def test_clipping_ignores_jobs_but_preserves_access_and_failed_recheck(self):
        sid = ws.find(self.app.state()["project"], "tainan")["sources"][3]["id"]
        body = "<p>2021-02-23</p><p>自习室有独立出入口。</p><p>点击联系该项目/文章的创作/分享者</p>"
        pages = [(html.encode(), True, "utf-8", "", "") for html in
                 (body+"空间助理设计师", body+"虚拟空间设计师", "<p>未加载项目正文</p>")]
        with patch("source_reader._fetch", side_effect=pages):
            self.do("track", id=sid, enabled=True)
            first = self.wait()["history"]["sources"][0]
            self.assertEqual(self.do("evidence", version=first["latest"])["body"], "自习室有独立出入口。")
            self.do("scan")
            self.assertFalse(self.wait()["history"]["events"])
            self.do("scan")
            history = self.wait()["history"]
            self.assertTrue(history["sources"][0]["error"])
            self.assertEqual(history["sources"][0]["latest"], first["latest"])
            self.assertFalse(history["events"])

    def test_shelving_is_reversible_and_confirmation_uses_visible_selection(self):
        self.do("draft", ids=["bruhl", "tainan"])
        state = self.do("shelve", id="bruhl")
        self.assertNotIn("bruhl", state["order"])
        self.assertIn("tainan", state["order"])
        with self.assertRaisesRegex(ValueError, "变动"):
            self.do("confirm", ids=["bruhl", "tainan"])
        self.assertFalse(self.app.state()["project"]["library"])
        self.assertIn("bruhl", self.do("shelve", id="bruhl")["order"])
