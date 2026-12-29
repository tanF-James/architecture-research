"""Read-only bridge tests with a disposable example workspace."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlsplit

from studio.codex import brief
from studio.service import Studio
from studio.sync import deliver


class CodexBriefTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_no_workbench_does_not_seed_and_rejects_unknown_topics(self):
        root = self.root / "absent"
        self.assertEqual(brief(root, 8786), [])
        for key in ("", "../studio", "0123456789abcdef"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                brief(root, 8786, key)
        self.assertFalse(root.exists())

    def test_writer_brief_and_sync_reject_a_misfiled_topic(self):
        pid = "0123456789abcdef"
        folder = self.root / pid
        folder.mkdir()
        path = folder / "project.json"
        raw = b'{"id":"fedcba9876543210"}'
        path.write_bytes(raw)
        for reader, args in ((Studio, ()), (brief, (8786, pid)), (deliver, (pid, {}))):
            with self.subTest(reader=reader.__name__), self.assertRaisesRegex(ValueError, "目录与编号"):
                reader(self.root, *args)
        self.assertEqual(path.read_bytes(), raw)
        self.assertFalse((self.root / "codex-inbox").exists())

    def test_links_match_current_topic_without_writing_or_copying_notes(self):
        app = Studio(self.root, showcase=True)
        rows = brief(self.root, 8786)
        self.assertEqual(len(rows), len(app.projects))
        self.assertTrue(all(set(row) == {"project", "topic", "id", "link"} for row in rows))
        topic = next(row["id"] for row in rows if row["topic"] == "医院流线分析")
        p = app.projects[topic]
        p["journal"].append({"at": 0, "text": "私人课题笔记"})
        p["cases"][0]["memo"] = "私人档案备注"
        app.commit(p)
        files = lambda: {f.relative_to(self.root): f.read_bytes() for f in self.root.rglob("*") if f.is_file()}
        before = files()
        report = brief(self.root, 8888, topic)
        self.assertEqual(before, files())
        self.assertNotIn("私人", json.dumps(report, ensure_ascii=False))
        self.assertEqual(report["project"], "示例 · 南区综合医院")
        self.assertEqual(sum(c["saved"] for c in report["cases"]), len(p["library"]))
        case = next(c for c in report["cases"] if c["name"] == "南京鼓楼医院")
        self.assertTrue(case["saved"])
        self.assertEqual(case["drawings"]["平面"]["count"], 3)
        self.assertIn("www.gooood.cn", case["articles"][0])
        link = urlsplit(case["drawings"]["平面"]["link"])
        self.assertEqual(link.netloc, "127.0.0.1:8888")
        cid = next(c["id"] for c in p["cases"] if c["name"] == case["name"])
        self.assertEqual(parse_qs(link.query), {"topic": [topic], "case": [cid], "kind": ["平面"]})
        for kind, view in report["candidate_views"].items():
            expected = sum(1 for c in report["cases"] if not c["saved"] and kind in c["drawings"])
            self.assertEqual(view["count"], expected)
            self.assertEqual(parse_qs(urlsplit(view["link"]).query), {"topic": [topic], "kind": [kind]})

    def test_legacy_files_can_be_read_without_migration(self):
        app = Studio(self.root)
        pid = next(iter(app.projects))
        file = self.root / pid / "project.json"
        data = json.loads(file.read_text("utf-8"))
        del data["design"]
        file.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(brief(self.root, 8784, pid)["project"], "示例项目")
        self.assertNotIn("design", json.loads(file.read_text("utf-8")))
