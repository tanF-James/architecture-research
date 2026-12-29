"""Exercise professional sources, drawing evidence, cross-project recall and model boundaries offline."""
import json
import os
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from studio import discovery, plates, publishers, workspace as ws
from studio.export import archive
from studio.models import Models
from studio.service import Studio


class Studies(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.app = Studio(self.root)
        self.pid = self.app.state()["project"]["id"]

    def do(self, action, **kw):
        return self.app.action(dict(project=self.pid, action=action, **kw))

    def topic(self, project, kind, topic, question):
        design = self.do("design", name=project, kind=kind)["selected"]
        result = self.do("create", name=topic, question=question, design=design)
        self.pid = result["project"]["id"]
        return result

    def test_showcase_is_separate_and_idempotent(self):
        app = Studio(self.root / "demo", showcase=True)
        start = app.state()
        self.assertEqual(4, len(start["projects"]))
        self.assertEqual(3, len(start["project"]["library"]))
        qilu = next(c for c in start["project"]["cases"] if "齐鲁医院" in c["name"])
        self.assertEqual(2, len(qilu["sources"]))
        self.assertEqual(1, len({s["group"] for s in qilu["sources"]}))
        self.assertTrue(any(m["kind"] == "平面" for s in qilu["sources"] for m in s["media"]))
        new = Studio(self.root / "demo", showcase=True)
        self.assertEqual(start["projects"], new.state()["projects"])
        for question, expected in [("医生、患者、紧急逃生和救护车走什么路线？", "医院流线分析"),
                                   ("博物馆前广场怎么营造开阔感，怎么衔接前厅？", "落客前庭与大堂")]:
            data = dict(action="recall", project=start["project"]["id"], query=question)
            self.assertEqual(expected, new.action(data)["hits"][0]["name"])
        data["query"] = "以前研究医院时，医生、病人、救护车和紧急逃生的流程各怎么走？"
        hits = new.action(data)["hits"]
        self.assertTrue(all("医院" in r["design"] for r in hits))
        self.assertTrue(any("文化西路" in e["excerpt"] for e in hits[0]["evidence"]))
        data["query"] = "医生、病人、救护车和紧急逃生的流程各怎么走？"
        self.assertEqual(["医院流线分析"], [h["name"] for h in new.action(data)["hits"]])
        self.assertNotIn("南区综合医院", str(self.app.state()["designs"]))
        self.assertEqual(1, len(self.app.projects))

    def test_old_document_identity_and_placement(self):
        old = ws.create(dict(name="原调研", question="入口的位置"))
        folder = self.root / old["id"]
        folder.mkdir()
        record = folder / "project.json"
        before = json.dumps(old)
        record.write_text(before, "utf8")
        self.pid = old["id"]
        self.app = Studio(self.root)
        p = self.app.state(self.pid)["project"]
        self.assertEqual("unfiled", p["design"])
        self.assertEqual(before, record.read_text("utf8"))
        source = ws.find(p, "musashino")["sources"][-1]
        self.app = Studio(self.root)
        self.assertEqual(source["url"], ws.source(self.app.projects[self.pid], source["id"])[1]["url"])
        group = self.do("design", name="综合楼", kind="医院")["selected"]
        self.do("project", design=group, name=old["name"], question=old["question"])
        moved = Studio(self.root).projects[self.pid]
        self.assertEqual(group, moved["design"])
        self.assertEqual(old["cases"][0]["sources"][0]["id"], moved["cases"][0]["sources"][0]["id"])

    def test_flows_and_new_hospital(self):
        first = self.topic("南区", "综合医院", "流程分析", "患者、医护、急救车、疏散路径如何分开？")
        pid = self.pid
        self.assertNotIn("tainan", first["order"])
        articles = [ws.find(first["project"], key) for key in first["order"]]
        self.assertEqual(set(publishers.ROLES), {plates.site(c["sources"][0]["url"]) for c in articles})
        self.assertIn("医院", first["proPlan"][0])
        self.assertTrue(articles[0]["sources"][0]["media"])
        self.do("journal", text="需要另行核查急救车的落客区。")
        self.topic("北区", "医院", "照明", "天窗怎么处理？")
        hits = self.do("recall", query="医院的医生、病人、救护车及紧急逃生的流程分别怎么组织？")["hits"]
        self.assertEqual(pid, hits[0]["id"])
        self.assertTrue({"患者动线", "医护动线", "急救入口", "疏散"} <= set(hits[0]["matches"]))
        self.assertTrue(any("落客区" in e["excerpt"] for e in hits[0]["evidence"]))
        self.assertFalse(hits[0]["cross"])
        self.assertFalse(self.do("recall", query="纳尔逊·曼德拉")["hits"])

    def test_cross_type_transfer_and_reference(self):
        state = self.topic("湖滨宾馆", "宾馆", "落客前庭", "从到达前场到大堂如何保持开敞视野？")
        self.assertNotIn("tainan", state["order"])
        self.assertTrue(any("汤山" in ws.find(state["project"], cid)["name"] for cid in state["order"]))
        old = self.pid
        self.topic("滨水文化馆", "博物馆", "展陈", "馆藏与出入口")
        args = dict(query="博物馆的前广场要有开阔感，前厅应怎么衔接？", exclude=self.pid)
        hits = self.do("recall", **args)["hits"]
        self.assertEqual(old, hits[0]["id"])
        self.assertTrue(hits[0]["cross"])
        self.assertTrue({"入口广场", "开敞感", "门厅"} <= set(hits[0]["matches"]))
        self.assertFalse(self.do("recall", design=self.app.projects[self.pid]["design"], **args)["hits"])
        self.do("reference", id=old)
        self.app = Studio(self.root)
        self.assertEqual([old], self.app.projects[self.pid]["references"])
        self.assertFalse(self.app.projects[old]["references"])
        with self.assertRaises(ValueError):
            self.do("reference", id=self.pid)
        self.do("journal", text="比较到达过程")
        state = self.app.state(self.pid)
        with ZipFile(BytesIO(archive(state, state["order"][:1]))) as z:
            table = z.read("案例对比.md").decode()
            for s in ("湖滨宾馆", "落客前庭", "滨水文化馆", "比较到达过程"):
                self.assertIn(s, table)
        self.assertFalse(self.do("reference", id=old)["project"]["references"])

    def test_drawing_review_export_and_refresh(self):
        c = ws.find(self.app.projects[self.pid], "tainan")
        s = next(s for s in c["sources"] if s.get("media"))
        m = next(m for m in s["media"] if m["kind"] == "平面")
        with self.assertRaisesRegex(ValueError, "图件"):
            self.do("observe", id="bruhl", media=m["id"], level="已看原图")
        with self.assertRaisesRegex(ValueError, "阅读状态"):
            self.do("observe", id="tainan", media=m["id"], level="自动验证")
        with self.assertRaisesRegex(ValueError, "必填"):
            self.do("observe", id="tainan", media=m["id"], level="已核对细节")
        self.do("observe", id="tainan", media=m["id"], level="仅有链接", text="需复核独立自修入口")
        with patch("studio.plates.collect", side_effect=ValueError("HTTP 403")):
            state = self.do("drawings", id=s["id"])
        refreshed = ws.source(state["project"], s["id"])[1]
        self.assertIn(m, refreshed["media"])
        self.assertIn("403", refreshed["mediaError"])
        self.app = Studio(self.root)
        hits = self.do("recall", query="独立自修入口")["hits"]
        self.assertIn("读图记录", [e["field"] for e in hits[0]["evidence"]])
        with ZipFile(BytesIO(archive(self.app.state(), ["tainan"]))) as z:
            details = z.read("case-tainan.md").decode()
            self.assertIn(m["url"], details)
            self.assertIn("需复核独立自修入口", details)
            self.assertIn("仅有链接", details)
            self.assertIn("剖面", z.read("案例对比.md").decode())
            self.assertTrue(all(x.endswith(".md") for x in z.namelist()))

    def test_preview_rechecked_and_secret_not_stored(self):
        secret = "mock-secret-never-send"
        self.do("configure", mode="openai", model="example", secret=secret)
        self.do("journal", text="核对疏散距离")
        self.assertNotIn(secret, json.dumps(self.app.state()))
        self.assertFalse(any(secret in x.read_text("utf8") for x in self.root.rglob("*.json")))
        query = "疏散"
        context = self.do("recall", query=query)["context"]
        self.do("journal", text="新增疏散问题")
        with patch.object(self.app.models, "call") as send:
            with self.assertRaisesRegex(ValueError, "变化"):
                self.do("answer", query=query, context=context)
            with self.assertRaisesRegex(ValueError, "变化"):
                self.do("planAI", context={})
            send.assert_not_called()

    def test_subscription_preserves_selected_sources(self):
        with patch.object(self.app.jobs, "start") as start:
            self.do("search", sites=["谷德", "有方"], queries="医院", subscribe=True)
            start.assert_called_once()
        self.app = Studio(self.root)
        self.assertEqual(["谷德", "有方"], self.app.projects[self.pid]["subscriptionSites"])
        with self.assertRaisesRegex(ValueError, "来源"):
            self.do("search", sites=["非法来源"], queries="医院")
        with patch("studio.jobs.threading.Thread") as task:
            self.do("both")
            self.assertEqual(["谷德", "有方"], task.call_args.kwargs["args"][-1])


class Sources(unittest.TestCase):
    def test_gallery_parsing_and_hosts(self):
        arch = "https://www.archdaily.com/123456/hospital"
        html = ('<a href="/123456/hospital/gallery-hospital-first-floor-plan">'
                '<img src="https://images.adsttc.com/a.jpg"></a>'
                '<a href="/123456/hospital/gallery-hospital-section"><img src="https://other.test/b.jpg"></a>'
                '<a href="/234567/another/photo"><img src="https://images.adsttc.com/ad.jpg"></a>')
        self.assertEqual(["平面"], [m["kind"] for m in plates.parse(arch, html).images.values()])
        goo = "https://www.gooood.cn/test.htm"
        html = ('<p>▼剖面图 © 设计院</p><a href="https://oss.gooood.cn/b.png">'
                '<img src="https://oss.gooood.cn/s.jpg"></a>')
        shot, = plates.parse(goo, html).images.values()
        self.assertEqual(("剖面", "设计院"), (shot["kind"], shot["credit"]))
        yf = "https://www.archiposition.com/items/abc123"
        shot, = plates.parse(yf, '<img src="https://image.archiposition.com/img.jpg" alt="总平面图">').images.values()
        self.assertEqual("总图", shot["kind"])
        self.assertFalse(plates.site("https://www.archdaily.com@other.test/"))
        self.assertFalse(plates.safe_image("https://images.adsttc.com.evil.test/a.png", "ArchDaily"))

    def test_bibliography_media_provenance(self):
        self.assertEqual(len(publishers.BY_URL), len(publishers.INDEX))
        galleries = set()
        for item in publishers.INDEX:
            self.assertTrue(plates.article(item["url"]))
            name = plates.site(item["url"])
            for m in item["media"]:
                galleries.add(name)
                self.assertTrue(plates.safe_image(m["preview"], name))
                self.assertTrue(plates.site(m["url"]) == name or plates.safe_image(m["url"], name))
                self.assertIn(m["kind"], plates.KINDS)
        self.assertEqual(set(publishers.ROLES), galleries)

    @patch.dict(os.environ, {"BRAVE_SEARCH_API_KEY": ""})
    def test_professional_search_and_animal_exclusion(self):
        page = ('<a href="/123456/hospital">City Hospital</a>'
                '<a href="/nanjing.htm">南京某医院</a><a href="/other.htm">外国语小学</a>')
        with patch("studio.plates.readable", return_value=page) as fetch:
            result = publishers.search(["医院 急诊", "hospital"], list(publishers.ROLES))
        self.assertEqual(2, fetch.call_count)
        self.assertEqual([1, 1, 0], [c["live"] for c in result["coverage"]])
        self.assertGreater(result["coverage"][2]["local"], 0)
        self.assertNotIn("小学", str(result))
        item = dict(title="Veterinary Hospital", snippet="")
        self.assertEqual(0, discovery.assess(item, ["hospital"], False)[0])
        self.assertGreater(discovery.assess(item, ["animal hospital"], False)[0], 0)
        self.assertEqual(0, discovery.assess(dict(title="某医院保育园", snippet=""), ["医院"], False)[0])

    def test_prioritize_drawings_over_bare_leads(self):
        p = ws.create(dict(name="急诊", question="医院急诊到达"))
        ws.include_index(p, "医院")
        report = dict(provider="建筑专业站", errors=[], results=[
            dict(title=f"第{i}医院", url=f"https://www.gooood.cn/test-{i}.htm", snippet="", media=[])
            for i in range(10)])
        ws.ingest(p, report, ["医院"])
        ids = ws.results(p)["order"]
        self.assertTrue(any(s.get("media") for s in ws.find(p, ids[0])["sources"]))
        self.assertEqual(10, len(p["runs"][0]["new"]))

    @patch.dict(os.environ, {"BRAVE_SEARCH_API_KEY": "example"})
    def test_brave_domain_restriction(self):
        source = "https://www.archiposition.com/items/abc"
        other = "https://example.org/items/abc"
        with patch("studio.discovery.search", return_value=dict(
                results=[dict(url=source), dict(url=other)], errors=[])) as search:
            result, errors = publishers.listing("有方", ["医院"])
        self.assertEqual([dict(url=source)], result)
        self.assertEqual(["site:archiposition.com 医院"], search.call_args.args[0])
        self.assertFalse(errors)


@patch.dict(os.environ, {"OPENAI_API_KEY": "", "OLLAMA_MODEL": ""})
class ModelCalls(unittest.TestCase):
    @patch("studio.models.build_opener")
    def test_responses(self, build):
        model = Models()
        with self.assertRaisesRegex(ValueError, "尚未"):
            model.plan({})
        build.assert_not_called()
        model.configure(dict(mode="openai", model="test", secret="example"))
        reply = dict(output=[dict(type="message", content=[dict(type="output_text", text='{"queries":["医院","hospital"]}')])])
        build.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(reply).encode()
        self.assertEqual(["医院", "hospital"], model.plan(dict(kind="医院")))
        req = build.return_value.open.call_args.args[0]
        self.assertEqual("https://api.openai.com/v1/responses", req.full_url)
        self.assertIs(False, json.loads(req.data)["store"])
        self.assertNotIn(b"example", req.data)

    @patch("studio.models.build_opener")
    def test_local_and_citations(self, build):
        model = Models()
        model.configure(dict(mode="ollama", model="local"))
        response = build.return_value.open.return_value.__enter__.return_value.read
        response.return_value = json.dumps(dict(message=dict(content="待核对 [1]"))).encode()
        self.assertEqual("待核对 [1]", model.answer("医院", [{"topic": "门诊"}]))
        req = build.return_value.open.call_args.args[0]
        self.assertEqual("http://127.0.0.1:11434/api/chat", req.full_url)
        self.assertNotIn("Authorization", req.headers)
        response.return_value = json.dumps(dict(message=dict(content="不可靠 [2]"))).encode()
        with self.assertRaisesRegex(ValueError, "课题编号"):
            model.answer("医院", [{"topic": "门诊"}])
        with self.assertRaisesRegex(ValueError, "没有匹配"):
            model.answer("医院", [])
