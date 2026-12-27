"""Offline checks of the showcase-only data used by the guide drawer."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studio import guides
from studio.service import Studio


class GuideUI(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = Studio(self.root, showcase=True)
        self.ids = {p["name"]: p["id"] for p in self.app.projects.values()}
        self.pid = self.ids["医院流线分析"]

    def test_reopened_showcase_links_saved_sources_and_exact_plates(self):
        app = Studio(self.root, showcase=True)
        targets = {"医院流线分析": "落客前庭与大堂", "落客前庭与大堂": "前广场与入馆",
                   "前广场与入馆": "落客前庭与大堂"}
        for topic, target in targets.items():
            state = app.state(self.ids[topic])
            p, guide = state["project"], state["guide"]
            self.assertEqual(guide["project"], p["id"])
            self.assertEqual(guide["bridge"]["project"], self.ids[target])
            self.assertEqual(len(guide["cases"]), 2)
            for row in guide["cases"]:
                self.assertIn(row["id"], p["library"])
                case = next(c for c in p["cases"] if c["id"] == row["id"])
                self.assertIn(row["source"], [s["url"] for s in case["sources"]])
                self.assertIn(len(row["plates"]), (2, 3))
                for plate in row["plates"]:
                    matches = [m for s in case["sources"] if s["url"] == plate["source"]
                               for m in s["media"] if m["id"] == plate["id"]]
                    self.assertEqual([m["url"] for m in matches], [plate["url"]])
        self.assertNotIn("guide", app.state(self.ids["候诊与庭院"]))

    def test_read_only_and_personal_workspace_isolated_even_with_same_records(self):
        before = deepcopy(self.app.projects)
        path = self.root / self.pid / "project.json"
        content = path.read_bytes()
        self.app.state(self.pid)
        self.assertEqual(before, self.app.projects)
        self.assertEqual(content, path.read_bytes())
        personal = Studio(self.root)
        with patch.object(guides, "for_topic", side_effect=AssertionError):
            for pid in personal.projects:
                self.assertNotIn("guide", personal.state(pid))

    def test_unavailable_or_broken_draft(self):
        with patch.object(guides, "BRIEFS", self.root):
            self.assertNotIn("guide", self.app.state(self.pid))
            for body in ("{", "null", '{"id":"hospital"}'):
                (self.root / "hospital.json").write_text(body, encoding="utf8")
                self.assertNotIn("guide", self.app.state(self.pid))

    def test_edited_topic_unsaved_case_wrong_source_or_plate(self):
        state = self.app.state(self.pid)
        row = state["guide"]["cases"][0]
        p = state["project"]
        case = next(c for c in p["cases"] if c["id"] == row["id"])
        source = next(s for s in case["sources"] if s["url"] == row["source"])
        media = next(m for m in source["media"] if m["id"] == row["plates"][0]["id"])
        for obj, key, bad in [(p, "question", "另一个同名课题"), (p, "library", []),
                              (source, "url", source["url"] + "#other"), (media, "id", "wrong"),
                              (media, "url", media["url"] + "?wrong"), (media, "preview", "")]:
            with self.subTest(field=key), patch.dict(obj, {key: bad}):
                self.assertNotIn("guide", self.app.state(self.pid))

    def test_ambiguous_destination_never_opens_a_same_named_topic(self):
        hotel = self.app.projects[self.ids["落客前庭与大堂"]]
        self.app.projects["copy"] = dict(hotel, id="copy")
        self.assertNotIn("project", self.app.state(self.pid)["guide"]["bridge"])
        self.assertNotIn("guide", self.app.state(hotel["id"]))
