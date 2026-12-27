"""Selection can be resumed, refined repeatedly, or admitted in pieces."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

from studio.service import Studio
from studio import workspace as ws


class SelectionBatches(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = Studio(self.root)
        self.pid = next(iter(self.app.projects))

    def act(self, action, **kw):
        return self.app.action(dict(project=self.pid, action=action, **kw))["project"]

    def test_switch_resume_partial_and_repeated_admission(self):
        p = self.act("draft", ids=["tainan", "bruhl", "musashino"])
        first = p["activeBatch"]
        self.act("batchRename", id=first, name="夜间入口")
        self.act("refine", focus="门禁")
        self.act("refine", focus="侧门")
        p = self.act("batchNew", name="中庭采光")
        second = p["activeBatch"]
        self.assertNotEqual(first, second)
        self.assertEqual(([], [], ""), (p["draft"], p["seeds"], p["focus"]))
        self.act("draft", ids=["bruhl"])
        self.act("confirm")
        self.app = Studio(self.root)
        p = self.app.state(self.pid)["project"]
        self.assertNotIn(p["activeBatch"], [first, second])
        p = self.act("batchSwitch", id=first)
        self.assertEqual(["tainan", "musashino"], p["draft"])
        self.assertEqual(p["draft"], p["seeds"])
        self.assertEqual("侧门", p["focus"])
        p = self.act("confirm", admit=["tainan"])
        self.assertEqual(first, p["activeBatch"])
        self.assertEqual(["musashino"], p["draft"])
        self.assertEqual(["musashino"], p["seeds"])
        self.assertEqual("侧门", p["focus"])
        p = self.act("confirm")
        self.assertEqual(["bruhl", "tainan", "musashino"], p["library"])
        self.assertEqual([first, first, second, first, first], [r["batch"] for r in p["rounds"]])
        self.assertEqual(["门禁", "侧门", "", "侧门", "侧门"], [r["focus"] for r in p["rounds"]])
        self.assertEqual("夜间入口", p["batches"][0]["name"])
        self.assertEqual(second, ws.find(p, "bruhl")["admittedIn"])
        self.assertEqual(first, ws.find(p, "tainan")["admittedIn"])
        self.assertEqual("侧门", self.act("batchSwitch", id=first)["focus"])

    def test_empty_next_batch_dates_from_first_use_and_survives_revisits(self):
        first = self.act("draft", ids=["tainan"])["activeBatch"]
        p = self.act("confirm")
        next_id = p["activeBatch"]
        self.assertEqual(0, p["batches"][-1]["started"])
        self.act("batchSwitch", id=first)
        self.act("draft", ids=["bruhl"])
        self.assertEqual(next_id, self.act("confirm")["activeBatch"])
        self.app = Studio(self.root)
        with patch("studio.batches.time", return_value=1900000000):
            p = self.act("draft", ids=["musashino"])
        self.assertEqual(2, len(p["batches"]))
        self.assertEqual(1900000000, p["batches"][-1]["started"])

    def test_paused_work_is_reconciled_on_remove_merge_and_question_change(self):
        p = self.act("draft", ids=["tainan", "musashino"])
        first = p["activeBatch"]
        self.act("refine", focus="旧问题")
        self.act("batchNew")
        self.act("dismiss", ids=["tainan"])
        self.act("merge", id="musashino", parent="bruhl")
        self.act("project", name="另一个问题", question="图书馆外立面")
        p = self.act("batchSwitch", id=first)
        self.assertEqual(["bruhl"], p["draft"])
        self.assertEqual(([], ""), (p["seeds"], p["focus"]))
        self.assertEqual("旧问题", p["rounds"][0]["focus"])
        self.assertEqual(["tainan", "musashino"], p["rounds"][0]["ids"])

    def test_filter_stale_submissions_and_manual_save(self):
        first = self.act("draft", ids=["tainan"])["activeBatch"]
        second = self.act("batchNew")["activeBatch"]
        self.act("draft", ids=["tainan"])
        for action, kw in [("draft", dict(ids=[])), ("confirm", dict(ids=["tainan"])),
                           ("refine", dict(focus="误操作")), ("search", dict(queries="杭州"))]:
            with self.assertRaisesRegex(ValueError, "批次"):
                self.act(action, batchId=first, **kw)
        for subset in [[], ["bruhl"], ["tainan", "tainan"], "tainan"]:
            with self.assertRaises(ValueError):
                self.act("confirm", admit=subset)
        p = self.act("add", name="补充馆", url="https://example.org/central", save=True)
        cid, = p["library"]
        self.assertEqual(["tainan"], p["draft"])
        self.assertEqual(second, ws.find(p, cid)["admittedIn"])
        self.assertEqual(second, p["rounds"][-1]["batch"])
        p = self.act("return", id=cid)
        self.assertFalse(ws.find(p, cid).get("admittedIn"))

    def test_history_migration_groups_by_confirmation_not_midnight(self):
        path = self.root / self.pid / "project.json"
        old = json.loads(path.read_text("utf8"))
        old.pop("activeBatch", None)
        old.pop("batches", None)
        old.update(draft=["bruhl"], library=["tainan"], focus="明天继续", seeds=["bruhl"])
        old["rounds"] = [dict(at=t, action=a, ids=[cid], focus=f, question="原问题")
                         for t,a,cid,f in [(1,"refine","tainan","入口"), (90000,"confirm","tainan",""),
                                            (90020,"refine","bruhl","明天继续")]]
        path.write_text(json.dumps(old), encoding="utf8")
        before = path.read_bytes()
        self.app = Studio(self.root)
        p = self.app.state(self.pid)["project"]
        self.assertEqual(before, path.read_bytes())
        first, second = p["batches"]
        self.assertEqual([first["id"], first["id"], second["id"]], [r["batch"] for r in p["rounds"]])
        self.assertEqual(first["id"], ws.find(p, "tainan")["admittedIn"])
        self.assertEqual(second["id"], p["activeBatch"])
        self.assertEqual(["bruhl"], p["draft"])

    def test_search_in_flight_stays_with_initiating_batch(self):
        gate = threading.Event()
        def delayed(*args, **kw):
            gate.wait(3)
            return dict(provider="Wikipedia", errors=[], results=[
                dict(title="杭州图书馆", url="https://example.org/first", snippet="")])
        with patch("studio.discovery.search", side_effect=delayed):
            first = self.act("search", queries="图书馆")["activeBatch"]
            try:
                second = self.act("batchNew")["activeBatch"]
            finally:
                gate.set()
            until = time.monotonic() + 4
            while self.pid in self.app.running and time.monotonic() < until:
                time.sleep(.01)
        state = self.app.state(self.pid)
        self.assertFalse(state["error"] or state["busy"])
        p = state["project"]
        self.assertEqual(second, p["activeBatch"])
        self.assertEqual(first, p["runs"][0]["batch"])
        self.assertEqual(first, ws.find(p, p["runs"][0]["new"][0])["foundIn"])
