from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studio import local_images, portfolio
from studio.service import Studio


class Portfolio(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = Studio(self.root)
        self.pid = next(iter(self.app.projects))

    def do(self, action, **values):
        return self.app.action(dict(project=self.pid, action=action, **values))

    def test_project_categories_and_files_survive_edit_and_restart(self):
        group = self.do("design", name="林居", kind="独栋住宅")["selected"]
        raw = "核查采光条件".encode()
        data = dict(project=self.pid, design=group, name="设计说明.txt")
        packet = json.dumps(data).encode() + b"\n" + raw
        state = self.app.add_document(*portfolio.receive(BytesIO(packet), len(packet)))
        g = next(g for g in state["designs"] if g["id"] == group)
        self.assertEqual("私人住宅", g["category"])
        url = f'/files/{group}/{g["files"][0]["id"]}'
        self.do("design", id=group, name="林居更新", category="集合住宅", kind="公寓")
        app = Studio(self.root)
        self.assertEqual("集合住宅", app.designs[group]["category"])
        self.assertEqual(raw, portfolio.document(app, url)[1].read_bytes())
        self.assertIsNone(portfolio.document(app, url.replace(group, "sample")))
        self.assertIsNone(portfolio.document(app, "/files/../designs.json"))
        with self.assertRaises(ValueError):
            self.do("design", name="随意", category="无效类别")
        for name in ("../介绍.txt", "样例.exe", "无效.pdf", "a.js", "x.txt:bad.txt"):
            with self.assertRaises(ValueError):
                app.add_document({**data, "name":name}, raw)
        self.assertEqual(1, len(app.designs[group]["files"]))

    def test_example_pack_is_local_and_additive(self):
        previous = (self.root / self.pid / "project.json").read_bytes()
        state = self.do("examples")
        self.assertEqual(6, sum(bool(g.get("exampleReady")) for g in state["designs"]))
        self.assertEqual(8, len(state["localImages"]))
        self.assertEqual(6, sum(len(g["files"]) for g in state["designs"]))
        self.assertTrue(all(not image["missing"] for image in state["localImages"]))
        for image in state["localImages"]:
            self.assertIsNotNone(local_images.read(self.app, image["url"]))
        self.do("design", name="保留手动修改", id="atlasrobie", kind="独栋")
        self.app = Studio(self.root)
        state2 = self.do("examples")
        self.assertEqual("保留手动修改", self.app.designs["atlasrobie"]["name"])
        self.assertEqual(state["projects"], state2["projects"])
        self.assertCountEqual(state["localImages"], state2["localImages"])
        self.assertEqual(previous, (self.root / self.pid / "project.json").read_bytes())

    def test_registry_failure_preserves_last_saved_design_and_removes_new_file(self):
        design = self.do("design", name="旧项目名")["selected"]
        with patch.object(self.app.store, "save_designs", side_effect=OSError("磁盘不可写")):
            with self.assertRaises(OSError):
                self.do("design", id=design, name="尚未保存")
            with self.assertRaises(OSError):
                self.app.add_document(dict(project=self.pid, design=design, name="资料.txt"), b"draft")
        self.assertEqual(self.app.designs[design]["name"], "旧项目名")
        self.assertFalse(self.app.designs[design].get("files"))
        self.assertEqual(self.app.designs, Studio(self.root).designs)
        self.assertFalse(list((self.root / "files" / design).iterdir()))

    def test_desktop_bootstrap_respects_an_explicit_online_preference(self):
        self.app.initialize_desktop()
        self.assertTrue(self.app.offline)
        count = len(self.app.projects)
        self.do("offline", enabled=False)
        reopened = Studio(self.root)
        reopened.initialize_desktop()
        self.assertFalse(reopened.offline)
        self.assertEqual(len(reopened.projects), count)

    def test_offline_persists_and_blocks_network_but_keeps_local_research(self):
        self.app.projects[self.pid]["subscription"] = ["建筑案例"]
        self.app.commit(self.app.projects[self.pid])
        self.do("offline", enabled=True)
        self.app = Studio(self.root)
        with patch.object(self.app.jobs, "start") as start:
            self.app.tick()
            start.assert_not_called()
        for action in ("search", "scan", "both", "planAI", "answer", "drawings", "track"):
            with self.assertRaisesRegex(ValueError, "离线"):
                self.do(action, enabled=True)
        self.assertTrue(self.do("add", name="院落", excerpt="门厅采光")["offline"])
        self.assertTrue(self.do("recall", query="门厅采光")["hits"])
        self.assertFalse(self.do("offline", enabled=False)["offline"])
