"""Exercise publications only against disposable workspaces, without sockets."""
from base64 import b64decode
from copy import deepcopy
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from studio import deliverables, examples, local_images, workspace as ws
from studio.service import Studio


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
DRAW = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
WEBP = b64decode("UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA")
ATTACK = """<script>alert("A & B")</script> ' 路线"""


class Page(HTMLParser):
    def __init__(self, payload):
        super().__init__()
        self.tags, self.links, self.images, self.content = [], [], [], []
        self.figure = None
        self.feed(payload.decode())
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        data = dict(attrs)
        if tag == "figure":
            self.figure = {}
        if tag == "img":
            scheme, encoded = data["src"].split(",", 1)
            self.figure.update(scheme=scheme, alt=data["alt"], body=b64decode(encoded, validate=True))
        if tag == "a":
            self.links.append(data["href"])
            if self.figure is not None:
                self.figure["url"] = data["href"]

    def handle_endtag(self, tag):
        if tag == "figure":
            self.images.append(self.figure)
            self.figure = None

    def handle_data(self, data):
        self.content.append(data)


class Deliverables(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.studio = Studio(Path(tmp.name))
        self.p = next(iter(self.studio.projects.values()))
        self.pid = self.p["id"]
        offline = patch("socket.socket", side_effect=AssertionError("不应联网"))
        offline.start()
        self.addCleanup(offline.stop)

    def make(self, **extra):
        data = dict(project=self.pid, template="report", format="html", items=[], query="")
        data.update(extra)
        with self.studio.lock:
            return deliverables.build(self.studio, data)

    def word(self, payload):
        with ZipFile(BytesIO(payload)) as z:
            self.assertIsNone(z.testzip())
            xml = {p: ET.fromstring(z.read(p)) for p in z.namelist() if p.endswith((".xml", ".rels"))}
            doc = xml["word/document.xml"]
            rels = {r.get("Id"): r for r in xml["word/_rels/document.xml.rels"]}
            for rel in rels.values():
                if rel.get("TargetMode") == "External":
                    self.assertTrue(rel.get("Type").endswith("/hyperlink"))
                    self.assertRegex(rel.get("Target"), "^https?://")
                else:
                    self.assertIn("word/" + rel.get("Target"), z.namelist())
            links = [rels[a.get(R+"id")].get("Target") for a in doc.iter(W+"hyperlink")]
            images = []
            for para in doc.iter(W+"p"):
                blip = para.find(".//" + DRAW + "blip")
                if blip is not None:
                    rel = rels[blip.get(R+"embed")]
                    self.assertTrue(rel.get("Type").endswith("/image"))
                    title = para.find(".//{*}docPr").get("descr")
                    images.append(dict(body=z.read("word/" + rel.get("Target")), alt=title))
                link = para.find(W+"hyperlink")
                if link is not None and images:
                    images[-1].setdefault("url", rels[link.get(R+"id")].get("Target"))
            self.assertEqual(len(images), len([p for p in z.namelist() if p.startswith("word/media/")]))
            return doc, links, images

    def test_all_six_outputs_match_captions_notes_files_and_per_image_originals(self):
        examples.install(self.studio)
        items, expected, names = [], [], []
        for p in self.studio.projects.values():
            for cid in p["library"]:
                c = ws.find(p, cid)
                items.append(dict(topic=p["id"], case=cid))
                names.extend([c["name"], p["name"], self.studio.designs[p["design"]]["name"]])
                for m in c["sources"][0]["media"]:
                    path = self.studio.root / p["id"] / "images" / m["url"].split("/")[-1]
                    expected.append((path.read_bytes(), c["name"], m))
        self.assertEqual(len(expected), 8)
        before = deepcopy(self.studio.projects)
        for template in ("report", "comparison", "atlas"):
            for fmt in ("html", "docx"):
                with self.subTest(template=template, fmt=fmt):
                    name, mime, data = self.make(items=items, template=template, format=fmt, query=ATTACK)
                    self.assertTrue(name.endswith("." + fmt))
                    self.assertNotIn(ATTACK, name)
                    self.assertLess(len(data), 24 * 1024**2)
                    if fmt == "html":
                        self.assertTrue(mime.startswith("text/html"))
                        page = Page(data)
                        text, links, images = "".join(page.content), page.links, page.images
                        self.assertIn("@media print", text)
                        self.assertNotIn("script", page.tags)
                        self.assertEqual("table" in page.tags, template == "comparison")
                        self.assertTrue(all(i["scheme"] in ("data:image/png;base64", "data:image/jpeg;base64")
                                            for i in images))
                    else:
                        self.assertEqual(mime, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                        doc, links, images = self.word(data)
                        text = "".join(doc.itertext())
                        self.assertEqual(len(list(doc.iter(W+"tbl"))), 2 if template == "comparison" else 0)
                        self.assertEqual(doc.find(".//"+W+"pgSz").get(W+"orient") == "landscape",
                                         template == "comparison")
                    self.assertIn(ATTACK, text)
                    self.assertNotIn("/images/", text)
                    self.assertNotIn(str(self.studio.root), text)
                    self.assertIn(deliverables.TITLES[template], text)
                    self.assertEqual(text.index("作者笔记") > text.index("临街外观"), template == "atlas")
                    for label in names:
                        self.assertIn(label, text)
                    self.assertEqual(len(images), len(expected))
                    for actual, (body, case, m) in zip(images, expected):
                        self.assertEqual(actual["body"], body)
                        self.assertIn(case, actual["alt"])
                        self.assertIn(m["caption"], actual["alt"])
                        self.assertIn(m["credit"], text)
                        self.assertEqual(actual["url"], m["original"])
                        self.assertIn(m["original"], links)
        self.assertEqual(before, self.studio.projects)

    def test_case_scope_merged_evidence_and_unsafe_content(self):
        p = self.p
        cid = ws.change(p, "add", dict(name="展馆" + ATTACK, save=True, url="https://example.org/a?x=1&y=2",
                                       label="专访", locator="页 12", excerpt="现场资料"))
        child = ws.change(p, "add", dict(name="展馆补图", url="https://example.org/b", label="附图"))
        ws.change(p, "merge", dict(id=child, parent=cid))
        ws.change(p, "journal", dict(text="课题随笔"))
        c, other = ws.find(p, cid), ws.find(p, child)
        c.update(route="经东门", memo="笔记甲\n第二行", interpretation="个人判断", gap="核对净高")
        c["sources"][0]["fields"] = ["route"]
        other.update(route="经西门")
        s = other["sources"][0]
        s.update(fields=["route"], media=[
            dict(id="a", caption="东门 <平面>", kind="平面", url="https://example.org/door?x=1&y=2",
                 preview="https://example.org/not-a-source"),
            dict(id="b", caption="另一张图", kind="剖面", url="javascript:alert(1)")])
        ws.change(p, "observe", dict(id=cid, media="a", level="仅有链接", text="核对图号" + ATTACK))
        p["observations"]["b"] = dict(case="elsewhere", text="别案读图笔记")
        for template in deliverables.TITLES:
            for fmt in ("html", "docx"):
                with self.subTest(template=template, fmt=fmt):
                    data = self.make(template=template, format=fmt)[2]
                    if fmt == "html":
                        page = Page(data)
                        self.assertNotIn("script", page.tags)
                        text, links, images = "".join(page.content), page.links, page.images
                    else:
                        doc, links, images = self.word(data)
                        text = "".join(doc.itertext())
                    self.assertFalse(images)
                    for part in ("展馆" + ATTACK, "页 12", "课题随笔", "经东门  [01.1]", "经西门  [01-1.1]",
                                 "笔记甲", "第二行", "核对净高", "个人判断", "合并档案", "核对图号" + ATTACK):
                        self.assertIn(part, text)
                    self.assertNotIn("别案读图笔记", text)
                    self.assertCountEqual(links, ["https://example.org/a?x=1&y=2", s["url"], s["media"][0]["url"]])

    def test_reject_bad_inputs_stale_selection_and_unconfirmed_cases(self):
        with self.assertRaises(ValueError):
            self.make()
        cid = ws.change(self.p, "add", dict(name="甲", save=True, url="https://example.org/1"))
        row = dict(topic=self.pid, case=cid)
        for args in [dict(items=v) for v in (None, {}, "x", [None], [{}], [row, row], [row]*13,
                     [dict(row, topic="absent")], [dict(row, case=[])], [dict(row, case="tainan")])] + [
                     dict(template=""), dict(format=[]), dict(query=1), dict(query="题"*801),
                     dict(project="unknown", items=[row]), dict(project={})]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.make(**args)
        other = self.studio.prepare(ws.create(dict(name="课题二", question="课题二的问题")))
        self.studio.projects[other["id"]] = other
        with self.assertRaises(ValueError):
            self.make(items=[dict(row, topic=other["id"])])
        with patch.dict(self.studio.designs[self.p["design"]], id="mismatched"):
            with self.assertRaises(ValueError):
                self.make(items=[row])
        self.p["library"].remove(cid)
        with self.assertRaises(ValueError):
            self.make(items=[row])

    def test_same_catalog_id_in_different_topics_and_twelve_case_limit(self):
        p = self.p
        p["library"] = [c["id"] for c in p["cases"][:12]]
        self.assertEqual(len(p["library"]), 12)
        self.assertEqual(Page(self.make(template="comparison")[2]).tags.count("table"), 4)
        another = self.studio.prepare(ws.create(dict(name="重复案例的另一课题", question="新的问题")))
        self.studio.projects[another["id"]] = another
        cid = p["library"][0]
        another["library"] = [cid]
        ws.find(another, cid)["memo"] = "独立笔记"
        items = [dict(topic=x["id"], case=cid) for x in (p, another)]
        html = self.make(items=items)[2].decode()
        self.assertIn("独立笔记", html)
        self.assertNotIn(ws.find(p, p["library"][1])["name"], html)
        ws.change(p, "add", dict(name="第十三案", save=True, url="https://example.org/extra"))
        with self.assertRaisesRegex(ValueError, "12"):
            self.make()

    def test_local_webp_budget_missing_damaged_and_topic_or_token_mismatch(self):
        token = "1" * 32
        media = dict(id=token, local=True, caption="钢梯", kind="实景",
                     url=f"/images/{self.pid}/{token}.webp", original="https://example.org/steel")
        cid = ws.change(self.p, "add", dict(name="钢厂", save=True), local_media=[media])
        with local_images.store(self.studio.root / self.pid, [(media, WEBP)]):
            self.studio.commit(self.p)
        ws.change(self.p, "observe", dict(id=cid, media=token, level="已看原图", text="A 梯"))
        self.assertEqual(self.word(self.make(format="docx")[2])[2][0]["body"], WEBP)
        self.assertEqual(Page(self.make()[2]).images[0]["scheme"], "data:image/webp;base64")

        def only_citation():
            page = Page(self.make()[2])
            self.assertFalse(page.images)
            self.assertIn(media["original"], page.links)
            self.assertIn("钢梯", "".join(page.content))
            self.assertIn("A 梯", "".join(page.content))

        with patch("studio.report_media.MAX_TOTAL", 1):
            only_citation()
        with patch.dict(media, url=media["url"].replace(self.pid, "0"*16)):
            only_citation()
        with patch.dict(media, url=media["url"].replace(token, "2"*32)):
            only_citation()
        path = self.studio.root / self.pid / "images" / (token + ".webp")
        path.write_bytes(b"not an image")
        only_citation()
        path.unlink()
        only_citation()
