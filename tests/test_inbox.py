"""End-to-end deltas using isolated state, synthetic publisher links and no network."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studio import inbox
from studio.codex import brief
from studio.service import Studio
from studio.sync import deliver


def plate(filename, kind):
    url = f"https://oss.gooood.cn/test/{filename}.jpg"
    return dict(kind=kind, url=url, preview=url, caption=filename)


class InboxTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = Studio(self.root)
        self.pid = next(iter(self.app.projects))
        self.original = deepcopy(self.app.projects[self.pid])
        self.file = self.root / self.pid / "project.json"
        self.payload = dict(topic=self.pid, design=self.original["design"],
                            cases=[dict(name="测试展厅", reason="核对天窗遮阳",
                                        url="https://www.gooood.cn/test-museum.htm?lang=zh#images",
                                        media=[plate("a", "实景"), plate("b", "剖面")])])

    def send(self):
        batch = inbox.validate(self.app.projects[self.pid], self.payload)
        return inbox.enqueue(self.root, batch)

    def state(self):
        return self.app.state(self.pid)["project"]

    def test_preview_then_delivery_offline_reopen_and_replay(self):
        before = self.file.read_bytes()
        first = deliver(self.root, self.pid, self.payload, required="剖面")
        self.assertEqual((first["status"], first["new"], first["images"]), ("preview", 1, 2))
        self.assertEqual(before, self.file.read_bytes())
        with patch("studio.sync.HTTPConnection.request", side_effect=ConnectionRefusedError):
            result = deliver(self.root, self.pid, self.payload, submit=True)
        self.assertEqual(result["status"], "queued")
        self.assertEqual(before, self.file.read_bytes())
        self.app = Studio(self.root)
        self.app.tick()
        p = self.state()
        self.assertEqual(p["codexRuns"][0]["id"], result["id"])
        self.assertEqual(p["library"], self.original["library"])
        self.assertTrue(p["cases"][-1]["codex"])
        self.payload["cases"][0]["url"] = "https://www.gooood.cn/test-museum.htm"
        self.send()
        p = self.state()
        run = p["codexRuns"][0]
        self.assertEqual((run["new"], run["images"], run["skipped"]), ([], 0, 1))
        self.assertEqual(len(p["cases"]), len(self.original["cases"]) + 1)
        self.assertEqual(brief(self.root, 8784, self.pid)["last_sync"], run)

    def test_supplement_preserves_user_selection_reading_and_metadata(self):
        self.send()
        p = self.state()
        c = p["cases"][-1]
        cid = c["id"]
        p["library"].append(cid)
        c["memo"] = "保留"
        old = deepcopy(c["sources"][0]["media"])
        p["observations"][old[0]["id"]] = dict(text="原批注", level="已看原图")
        self.app.commit(p)
        row = self.payload["cases"][0]
        row["name"] = "不应覆盖"
        row["media"][0]["caption"] = "不应替换"
        row["media"].extend([plate("c", "平面"), plate("c", "平面")])
        self.send()
        p = self.state()
        c = p["cases"][-1]
        self.assertEqual((c["name"], c["memo"]), ("测试展厅", "保留"))
        self.assertEqual(p["observations"][old[0]["id"]]["text"], "原批注")
        self.assertIn(cid, p["library"])
        self.assertEqual(c["sources"][0]["media"][:2], old)
        run = p["codexRuns"][0]
        self.assertEqual((run["images"], run["new"], run["updated"]), (1, [], [cid]))

    def test_validation_rejects_wrong_targets_and_unsafe_media_atomically(self):
        for change in (dict(topic="b"*16), dict(design="unfiled"), dict(question="变更"),
                       dict(cases=[{}]), dict(cases="bad")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                deliver(self.root, self.pid, dict(self.payload, **change), submit=True)
        for key, value in (("preview", "https://localhost/1.jpg"), ("url", "javascript:test"),
                           ("kind", "<img>"), ("url", "https://images.adsttc.com/a.jpg")):
            row = deepcopy(self.payload["cases"][0])
            row["media"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                inbox.validate(self.original, dict(self.payload, cases=self.payload["cases"] + [row]))
        self.assertFalse(inbox.directory(self.root, self.pid).exists())
        self.assertEqual(self.state(), self.original)

    def test_stale_delivery_does_not_follow_a_moved_topic(self):
        self.send()
        p = deepcopy(self.original)
        p["design"] = "unfiled"
        self.app.commit(p)
        p = self.state()
        self.assertTrue(p["codexRuns"][0]["errors"])
        self.assertEqual(p["cases"], self.original["cases"])

    def test_status_splits_outages_from_no_new_data(self):
        with patch("studio.publishers.inspect", return_value=([], "受限")):
            del self.payload["cases"][0]["media"]
            result = deliver(self.root, self.pid, self.payload, collect=True)
        self.assertEqual(result["new"], 0)
        self.assertIn("受限", result["errors"][0])
        self.payload.update(cases=[])
        self.send()
        self.assertEqual(self.state()["codexRuns"][0]["errors"], [])

    def test_required_drawing_and_actual_image_are_both_needed(self):
        for bad in ("平面", "实景"):
            self.payload["cases"][0]["media"] = [plate("one", bad)]
            result = deliver(self.root, self.pid, self.payload, required="平面")
            self.assertEqual(result["accepted"], [])
            self.assertTrue(result["errors"])

    def test_failed_save_is_retried_and_duplicate_receipt_is_consumed_once(self):
        self.send()
        queue = inbox.directory(self.root, self.pid)
        file = next(queue.glob("*.json"))
        original = file.read_bytes()
        with patch.object(self.app, "commit", side_effect=OSError):
            with self.assertRaises(OSError):
                self.state()
        self.assertEqual(self.app.projects[self.pid], self.original)
        self.assertEqual(file.read_bytes(), original)
        self.state()
        file.write_bytes(original)
        self.assertEqual(len(self.state()["codexRuns"]), 1)
        self.assertFalse(file.exists())

    def test_corrupt_queue_file_does_not_block_next_batch(self):
        self.send()
        file = next(inbox.directory(self.root, self.pid).glob("*.json"))
        file.write_text("{", encoding="utf-8")
        self.send()
        p = self.state()
        self.assertEqual(len(p["codexRuns"]), 2)
        self.assertTrue(p["codexRuns"][1]["errors"])
        self.assertEqual(p["codexRuns"][0]["images"], 2)
