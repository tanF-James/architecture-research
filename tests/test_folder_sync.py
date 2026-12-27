"""Exercise real Studio documents and images only under temporary roots."""
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import stat
from struct import pack
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4
import zlib

from studio import folder_sync as sync, local_images, plates, workspace as ws
from studio.service import Studio


WEBP = b64decode("UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA")


def png(red=0):
    """A real 1x1 RGB image. Each red value changes the decoded pixel."""
    def chunk(kind, data):
        return pack(">I", len(data)) + kind + data + pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes([0, red, 90, 30]))) + chunk(b"IEND", b""))


class FolderSync(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.studio = Studio(Path(tmp.name) / "资料")
        self.root = self.studio.root
        p = next(iter(self.studio.projects.values()))
        self.pid = p["id"]
        self.cid = "tainan"
        p["library"] = [self.cid]
        self.studio.commit(p)
        self.topic = self.root / self.pid
        self.drop = Path(sync.status(self.studio)["root"])

    def enable(self):
        info = sync.configure(self.studio, True)
        self.assertFalse(info["errors"], info)
        self.case = next(self.drop.glob(f"*/*/*【{self.cid}】"))
        self.plans = self.case / "平面"

    def media(self, cid=None):
        p = self.studio.projects[self.pid]
        return [m for c, s in ws.sources(p) if c["id"] == (cid or self.cid)
                for m in s.get("media", []) if m.get("local")]

    def scan(self):
        result = sync.scan(self.studio)
        self.assertEqual(result, json.loads(json.dumps(result)))
        return result

    def link(self, path, target):
        directory = target.is_dir()
        try:
            if not directory:
                path.hardlink_to(target)
            elif os.name == "nt":
                import _winapi
                _winapi.CreateJunction(str(target), str(path))
            else:
                path.symlink_to(target, target_is_directory=True)
        except PermissionError:
            # Restricted Windows test runners may forbid creating links.
            # Exercise the same rejection branch via lstat on a local copy.
            if directory:
                path.mkdir(exist_ok=True)
            else:
                path.write_bytes(target.read_bytes())
            lstat = Path.lstat

            def metadata(other):
                info = lstat(other)
                if other != path:
                    return info
                return SimpleNamespace(st_mode=info.st_mode, st_nlink=2,
                                       st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT if directory else 0)

            self.enterContext(patch.object(Path, "lstat", metadata))

    def test_opt_in_no_change_to_existing_documents_and_pause(self):
        files = set(self.root.rglob("*"))
        original = (self.topic / "project.json").read_bytes()
        self.assertFalse(self.scan()["enabled"])
        self.assertFalse(sync.configure(self.studio, False)["enabled"])
        self.assertEqual(files, set(self.root.rglob("*")))
        with self.assertRaises(ValueError):
            sync.configure(self.studio, "true")
        self.enable()
        self.assertTrue(self.drop.is_absolute())
        self.assertEqual(self.root, self.drop.parent)
        self.assertEqual({self.case}, set(self.drop.glob("*/*/*")))
        self.assertEqual(set(plates.KINDS), {p.name for p in self.case.iterdir()})
        self.assertIn("示例项目", self.case.parents[1].name)
        self.assertIn(self.pid, self.case.parent.name)
        self.assertIn("台南", self.case.name)
        self.assertEqual(original, (self.topic / "project.json").read_bytes())
        sync.configure(self.studio, False)
        (self.plans / "待补.png").write_bytes(png())
        self.studio = Studio(self.root)
        with patch.object(sync._Scan, "walk", side_effect=AssertionError):
            self.assertFalse(self.scan()["enabled"])
        self.assertEqual(original, (self.topic / "project.json").read_bytes())
        self.enable()
        self.assertEqual(1, self.scan()["pending"])
        self.assertEqual(1, self.scan()["imported"])

    def test_hundred_distinct_images_incremental_rescan_restart_and_catchup(self):
        self.enable()
        originals = {f"首层-{i:03}": png(i) for i in range(100)}
        self.assertEqual(100, len(set(originals.values())))
        for name, body in originals.items():
            (self.plans / (name + ".PNG")).write_bytes(body)
        self.assertEqual(100, self.scan()["pending"])
        self.assertEqual([], self.media())
        result = self.scan()
        self.assertEqual((100, 0, []), (result["imported"], result["skipped"], result["errors"]))
        self.assertEqual(result, sync.status(self.studio))
        self.assertEqual(100, len({m["id"] for m in self.media()}))
        for m in self.media():
            self.assertEqual("平面", m["kind"])
            self.assertEqual(originals[m["caption"]], local_images.read(self.studio, m["url"])[0])
            self.assertEqual(originals[m["caption"]], (self.plans / (m["caption"] + ".PNG")).read_bytes())
        original = (self.topic / "project.json").read_bytes()
        with patch.object(sync, "_read", side_effect=AssertionError("unchanged files were reread")):
            result = self.scan()
            self.assertEqual((0, 100), (result["imported"], result["skipped"]))
        self.studio = Studio(self.root)
        self.assertTrue(sync.status(self.studio)["enabled"])
        self.assertEqual(0, self.scan()["imported"])
        result = self.scan()
        self.assertEqual((0, 100, []), (result["imported"], result["skipped"], result["errors"]))
        self.assertEqual(100, len(self.media()))
        self.assertEqual(original, (self.topic / "project.json").read_bytes())
        (self.plans / "停机时投放.png").write_bytes(png(101))
        self.studio = Studio(self.root)
        self.scan()
        self.assertEqual(1, self.scan()["imported"])
        self.assertEqual(101, len(self.media()))

    def test_originals_renamed_deleted_and_replaced_never_remove_library_images(self):
        self.enable()
        source = self.plans / "原件.png"
        source.write_bytes(png())
        self.scan()
        self.scan()
        first, = self.media()
        moved = source.rename(self.case / "总图" / "新名.png")
        self.assertEqual(1, self.scan()["missing"])
        self.assertEqual(0, self.scan()["imported"])
        self.assertEqual([first], self.media())
        moved.write_bytes(png(77))
        os.utime(moved, (1700000000, 1700000000))
        self.assertEqual(1, self.scan()["pending"])
        self.assertEqual(1, self.scan()["imported"])
        moved.unlink()
        result = self.scan()
        self.assertEqual(1, result["missing"])
        self.assertIn("新名.png", result["errors"][0])
        self.assertEqual([png(), png(77)], [local_images.read(self.studio, m["url"])[0] for m in self.media()])

    def test_id_binding_same_name_manual_upload_duplicates_and_scope(self):
        p = deepcopy(self.studio.projects[self.pid])
        p["name"] = r"..\..\x/y:?*"
        p["library"].append("bruhl")
        for cid in p["library"]:
            ws.find(p, cid)["name"] = "CON.txt/同名"
        token = uuid4().hex
        url = f"/images/{self.pid}/{token}.png"
        existing = dict(id=token, local=True, url=url, preview=url, kind="剖面", caption="手动", credit="")
        ws.add(p, dict(id=self.cid), local_media=[existing])
        with local_images.store(self.topic, [(existing, png())]):
            self.studio.commit(p)
        self.enable()
        self.assertEqual(2, len(list(self.case.parent.iterdir())))
        other = next(self.case.parent.glob("*【bruhl】"))
        (other / "实景" / "同图.png").write_bytes(png())
        (self.plans / "手动传过.png").write_bytes(png())
        (self.plans / "新增.png").write_bytes(png(1))
        (self.plans / "副本.png").write_bytes(png(1))
        p = deepcopy(self.studio.projects[self.pid])
        ws.find(p, self.cid)["name"] = "已改名"
        p["name"] = "新课题名"
        self.studio.commit(p)
        self.scan()
        result = self.scan()
        self.assertEqual((2, 2, []), (result["imported"], result["skipped"], result["errors"]))
        self.assertEqual(2, len(self.media()))
        self.assertEqual(1, len(self.media("bruhl")))
        self.assertEqual(2, len(list(self.case.parent.iterdir())))
        self.assertEqual("实景", self.media("bruhl")[0]["kind"])

    def test_inactive_case_and_wrong_project_never_receive_files(self):
        self.enable()
        (self.plans / "错投.png").write_bytes(png())
        self.scan()
        p = deepcopy(self.studio.projects[self.pid])
        ws.change(p, "return", dict(id=self.cid))
        self.studio.commit(p)
        self.assertTrue(self.scan()["errors"])
        self.assertEqual([], self.media())
        p = deepcopy(p)
        p["design"] = "unfiled"
        p["library"] = [self.cid]
        self.studio.commit(p)
        self.scan()
        self.assertEqual(0, self.scan()["imported"])
        self.assertTrue((self.plans / "错投.png").is_file())
        correct = next(self.drop.glob("*【unfiled】/*/*/剖面"))
        (correct / "剖.png").write_bytes(png(3))
        self.scan()
        self.assertEqual(1, self.scan()["imported"])
        self.assertEqual("剖", self.media()[0]["caption"])

    def test_partial_copy_invalid_formats_and_three_supported_types(self):
        self.enable()
        path = self.plans / "在复制.png"
        path.write_bytes(png()[:20])
        self.assertEqual(1, self.scan()["pending"])
        path.write_bytes(png()[:30])
        self.assertEqual(1, self.scan()["pending"])
        self.assertTrue(self.scan()["errors"])
        self.assertEqual([], self.media())
        path.write_bytes(png())
        (self.plans / "西面.webp").write_bytes(WEBP)
        sample = Path(__file__).resolve().parents[1] / "studio" / "samples" / "robie.jpg"
        (self.plans / "立面.JPG").write_bytes(sample.read_bytes())
        (self.plans / "空.png").touch()
        (self.plans / "伪造.jpg").write_bytes(png())
        (self.plans / "无效.png").write_bytes(b"<svg/>")
        (self.plans / "伪装.exe").write_bytes(png())
        (self.plans / "嵌套").mkdir()
        (self.plans / "嵌套" / "不收.png").write_bytes(png(9))
        with (self.plans / "大图.jpg").open("wb") as stream:
            stream.truncate(20 * local_images.MIB + 1)
        self.assertEqual(0, self.scan()["imported"])
        result = self.scan()
        self.assertEqual((3, 6, 6), (result["imported"], result["errorCount"], result["skipped"]))
        self.assertEqual({"在复制", "西面", "立面"}, {m["caption"] for m in self.media()})
        self.assertTrue(all(any(name in msg for msg in result["errors"])
                            for name in ["空", "伪造", "无效", "伪装", "嵌套", "大图"]))

    def test_missing_library_file_is_reported_without_duplicate_record_on_restart(self):
        self.enable()
        (self.plans / "图.png").write_bytes(png())
        self.scan()
        self.scan()
        first, = self.media()
        path = self.topic / "images" / first["url"].rsplit("/", 1)[1]
        path.unlink()
        self.studio = Studio(self.root)
        self.scan()
        result = self.scan()
        self.assertEqual((1, 0), (result["missing"], result["imported"]))
        self.assertIn(first["id"], result["errors"][0])
        self.assertEqual([first], self.media())

    def test_broken_containers_with_signatures_are_not_imported_or_repeatedly_read(self):
        self.enable()
        bad = bytearray(png())
        bad[42] ^= 1  # Damage an IDAT byte without changing the signature or trailer.
        (self.plans / "损坏.png").write_bytes(bad)
        (self.plans / "缺图像.jpg").write_bytes(b"\xff\xd8\xff\xc0\xff\xda\xff\xd9")
        (self.plans / "错误块长.webp").write_bytes(WEBP[:16] + b"\xff" * 4 + WEBP[20:])
        self.scan()
        result = self.scan()
        self.assertEqual((0, 3), (result["imported"], result["errorCount"]))
        with patch.object(sync, "_read", side_effect=AssertionError("unchanged invalid files were reread")):
            self.assertEqual(3, self.scan()["errorCount"])
        self.assertEqual([], self.media())

    def test_linked_input_and_ambiguous_ids_are_rejected(self):
        self.enable()
        outside = self.root.parent / "外部"
        outside.mkdir()
        file = outside / "图.png"
        file.write_bytes(png())
        self.link(self.plans / "硬链接.png", file)
        (self.case / "剖面").rmdir()
        self.link(self.case / "剖面", outside)
        self.scan()
        result = self.scan()
        self.assertEqual(2, result["errorCount"], result)
        self.assertEqual([], self.media())
        (self.case.parent / f"冲突【{self.cid}】").mkdir()
        (self.plans / "新图.png").write_bytes(png(2))
        self.scan()
        result = self.scan()
        self.assertIn("多个目录", result["errors"][0])
        self.assertEqual([], self.media())

    def test_reject_linked_drop_root(self):
        outside = self.root.parent / "外部"
        outside.mkdir()
        self.link(self.drop, outside)
        self.assertTrue(sync.configure(self.studio, True)["errors"])
        self.assertEqual([], list(outside.iterdir()))

    def test_reject_linked_image_output(self):
        outside = self.root.parent / "外部"
        outside.mkdir()
        self.enable()
        (self.plans / "普通.png").write_bytes(png())
        self.link(self.topic / "images", outside)
        self.scan()
        self.assertTrue(self.scan()["errors"])
        self.assertEqual([], self.media())
        self.assertEqual([], list(outside.iterdir()))

    def test_save_failure_rolls_back_and_retries(self):
        self.enable()
        path = self.plans / "新图.png"
        path.write_bytes(png())
        self.scan()
        with patch.object(self.studio, "commit", side_effect=ValueError("模拟保存失败")):
            result = self.scan()
        self.assertEqual(0, result["imported"])
        self.assertTrue(result["errors"])
        self.assertEqual([], list((self.topic / "images").iterdir()))
        self.assertEqual([], self.media())
        self.assertEqual(png(), path.read_bytes())
        self.assertEqual(1, self.scan()["imported"])

    def test_concurrent_scan_disable_and_edit_do_not_block_or_overwrite(self):
        self.enable()
        (self.plans / "在读.png").write_bytes(png())
        self.scan()
        observed = Event()
        proceed = Event()
        read = sync._read

        def paused(*args):
            observed.set()
            self.assertTrue(proceed.wait(5))
            return read(*args)

        with patch.object(sync, "_read", side_effect=paused), ThreadPoolExecutor(1) as pool:
            running = pool.submit(sync.scan, self.studio)
            try:
                self.assertTrue(observed.wait(5))
                self.assertTrue(self.studio.lock.acquire(timeout=1))
                try:
                    self.assertTrue(sync.status(self.studio)["busy"])
                    self.assertTrue(self.scan()["busy"])
                    self.assertFalse(sync.configure(self.studio, False)["enabled"])
                finally:
                    self.studio.lock.release()
            finally:
                proceed.set()
            self.assertFalse(running.result(timeout=5)["enabled"])
        self.assertEqual([], self.media())
        self.enable()
        self.scan()

        def edit(*args):
            p = deepcopy(self.studio.projects[self.pid])
            ws.find(p, self.cid)["memo"] = "扫描时新增的笔记"
            self.studio.commit(p)
            return read(*args)

        with patch.object(sync, "_read", side_effect=edit):
            self.assertTrue(self.scan()["errors"])
        self.assertEqual([], self.media())
        self.assertEqual(1, self.scan()["imported"])
        self.assertEqual("扫描时新增的笔记", ws.find(self.studio.projects[self.pid], self.cid)["memo"])
