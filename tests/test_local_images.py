"""Exercise the same-origin upload and image responses without opening a socket."""
from base64 import b64decode
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from studio import workspace as ws
from studio.__main__ import Handler
from studio.export import archive
from studio.service import Studio


PNG = b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
WEBP = b64decode("UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA")


class LocalImages(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.server = SimpleNamespace(studio=Studio(self.root), server_port=8784)
        self.pid = next(iter(self.server.studio.projects))
        self.folder = self.root / self.pid

    def request(self, path, body=None, trusted=True):
        h = Handler.__new__(Handler)
        h.server, h.path, h.headers = self.server, path, Message()
        h.headers["Host"] = "127.0.0.1:8784"
        h.headers["Origin"] = "http://127.0.0.1:8784"
        if body is not None:
            if trusted:
                h.headers["X-Studio"] = "1"
            h.headers["Content-Type"] = "application/octet-stream"
            h.headers["Content-Length"] = str(len(body))
            h.rfile = BytesIO(body)
        result = []
        h.reply = lambda data, code=200, mime="json": result.extend([code, data, mime])
        h.dispatch(body is not None)
        return result

    def upload(self, *files, **extra):
        data = dict(project=self.pid, action="add", name="滨海馆", images=[
            dict(caption=name, kind=kind, size=len(body)) for name, kind, body in files])
        data.update(extra)
        body = json.dumps(data, ensure_ascii=False).encode() + b"\n" + b"".join(row[2] for row in files)
        return self.request("/api/images", body)

    def test_image_only_batch_originals_restart_and_notes(self):
        status, result, _ = self.upload(("首层平面", "平面", PNG), ("东西剖面", "剖面", WEBP))
        self.assertEqual(status, 200, result.get("error"))
        pid, cid = self.pid, result["selected"]
        case = ws.find(result["project"], cid)
        self.assertIn(cid, result["order"])
        self.assertEqual(case["foundIn"], result["project"]["activeBatch"])
        s, = case["sources"]
        self.assertFalse(s["ever"] or s["track"] or s["excerpt"] or s["url"])
        self.assertFalse((self.folder / "watch.json").exists())
        self.assertEqual(["平面", "剖面"], [m["kind"] for m in s["media"]])
        self.assertNotIn("iVBORw0", (self.folder / "project.json").read_text("utf8"))
        m = s["media"][0]
        self.server.studio.action(dict(project=pid, action="observe", id=cid, media=m["id"],
                                       level="已看原图", text="临街入口"))
        self.server.studio = Studio(self.root)
        p = self.server.studio.state(pid)["project"]
        self.assertEqual("临街入口", p["observations"][m["id"]]["text"])
        self.assertEqual(s["media"], ws.find(p, cid)["sources"][0]["media"])
        with ZipFile(BytesIO(archive(self.server.studio.state(pid), [cid]))) as z:
            self.assertEqual(len(z.namelist()), 2)
            document = z.read(f"case-{cid}.md").decode()
            self.assertIn("首层平面（本地图件）", document)
            self.assertIn("临街入口", document)
            self.assertNotIn("/images/", document)
        for image, original, fmt in zip(s["media"], [PNG, WEBP], ["image/png", "image/webp"]):
            self.assertTrue(image["local"])
            self.assertEqual([200, original, fmt], self.request(image["preview"]))
            self.assertEqual(404, self.request(image["url"].replace(pid, "0" * 16))[0])

    def test_append_to_saved_case_with_text_and_source(self):
        status, result, _ = self.upload(("展厅", "实景", PNG), save=True, url="https://example.org/one")
        self.assertEqual(status, 200)
        cid = result["selected"]
        status, result, _ = self.upload(("展厅", "平面", PNG), id=cid, excerpt="主入口临街")
        self.assertEqual(status, 200)
        self.assertEqual([cid], result["project"]["library"])
        first, second = ws.find(result["project"], cid)["sources"]
        self.assertEqual("https://example.org/one", first["url"])
        self.assertTrue(second["track"])
        self.assertNotEqual(first["media"][0]["url"], second["media"][0]["url"])
        self.assertTrue(result["history"]["sources"])

    def test_validation_is_all_or_nothing(self):
        original = (self.folder / "project.json").read_bytes()
        for kind, body in (("平面", b"<svg/>"), ("平面", PNG[:32]), ("自定", PNG), ("平面", b"")):
            self.assertEqual(400, self.upload(("正确", "其他", PNG), ("无效", kind, body))[0])
        self.assertEqual(400, self.upload(("图", "实景", PNG), name="")[0])
        self.assertEqual(400, self.upload(("图", "实景", PNG), batchId="旧批次")[0])
        self.assertEqual(400, self.upload(*[("图", "平面", PNG)] * 21)[0])
        self.assertEqual(404, self.request("/api/images", b"bad", trusted=False)[0])
        self.assertEqual(404, self.request("/images/../designs.json")[0])
        self.assertEqual(400, self.request("/api/images", b'{"action":"shutdown"}\n')[0])
        self.assertEqual(original, (self.folder / "project.json").read_bytes())
        self.assertFalse(list((self.folder / "images").glob("*")))
        with self.assertRaises(ValueError):
            self.server.studio.action(dict(project=self.pid, action="add", name="空", images=[{}]))

    def test_failed_save_leaves_no_orphans(self):
        with patch.object(self.server.studio.store, "save_topic", side_effect=ValueError("模拟写入失败")):
            self.assertEqual(400, self.upload(("图", "剖面", PNG))[0])
        self.assertFalse(list((self.folder / "images").glob("*")))
