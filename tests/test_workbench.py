"""Cross-module acceptance using only the bundled sample and local tools."""
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from studio import bridge, examples, portfolio, workbench
from studio.service import Studio


class WorkbenchIntegration(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = Studio(tmp.name)
        examples.install(self.app)
        self.catalog = self.app.action({"action":"outputCatalog"})["topics"]
        self.topics = {t["design"]: t for t in self.catalog}
        self.target = self.topics["atlasrobie"]["topic"]
        self.app.action(dict(project=self.target,action="offline",enabled=True))

    def test_folder_to_search_to_report(self):
        one = self.topics["atlasrobie"]
        second = self.topics["atlasglass"]
        request = dict(project=self.target, action="setFolder", enabled=True)
        root = Path(self.app.action(request)["root"])
        to = next(root.glob("*atlasrobie*/**/实景"))
        picture = (examples.ASSETS / "station.jpg").read_bytes()
        (to / "接驳入口样例.jpg").write_bytes(picture)
        for _ in range(3):
            self.app.action(dict(action="scanFolder",project=self.target))
        self.assertEqual(9,len(self.app.state()["localImages"]))
        lookup = self.app.action(dict(action="lookup",query="接驳入口样例"))
        self.assertEqual(self.target,lookup["results"][0]["topic"])
        self.assertTrue(any(e.get("case")==one["cases"][0]["case"] for e in lookup["results"][0]["evidence"]))
        items = [dict(topic=t["topic"],case=t["cases"][0]["case"]) for t in (one,second)]
        req = dict(action="saveReport",project=self.target,template="comparison",items=items,format="docx")
        doc = self.app.action(req)
        reopened = Studio(self.root)
        path = portfolio.document(reopened,doc["path"])[1]
        with ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            self.assertIn(picture, [z.read(f) for f in z.namelist() if f.startswith("word/media/")])
            body = z.read("word/document.xml").decode()
            for t in (one,second):
                self.assertIn(t["cases"][0]["name"],body)
        self.assertTrue(reopened.offline)
        self.assertEqual(2,len(reopened.designs["atlasrobie"]["files"]))
        self.assertEqual(1,len(reopened.designs["atlasglass"]["files"]))
        with self.assertRaises(ValueError):
            self.app.action(dict(req,items=[dict(topic=items[0]["topic"],case="bad")]))
        self.assertEqual(2,len(self.app.designs["atlasrobie"]["files"]))

    def test_paired_lookup_matches_four_single_reads_in_one_request(self):
        ids = [self.topics[key]["topic"] for key in ("atlasrobie", "atlasglass")]
        query = "住宅"
        with patch.object(bridge, "send", side_effect=lambda port, data: self.app.action(data)) as send:
            paired = bridge.invoke(8786, False, "atlas_lookup", dict(topics=ids, query=query))
            send.assert_called_once_with(8786, dict(action="lookupTopics", topics=ids, query=query))
            self.assertEqual([r["topic"] for r in paired["results"]], ids)
            for row in paired["results"]:
                single = bridge.invoke(8786, False, "atlas_lookup", dict(topic=row["topic"]))["results"][0]
                hits = bridge.invoke(8786, False, "atlas_lookup", dict(topic=row["topic"], query=query))["results"]
                self.assertEqual({k: row[k] for k in single}, single)
                self.assertTrue(hits)
                self.assertEqual(row["evidence"], hits[0]["evidence"])
                self.assertEqual(row["partial"], hits[0]["partial"])
            empty = bridge.invoke(8786, False, "atlas_lookup", dict(topics=ids, query="qzxnomatch314159"))
            self.assertEqual([r["evidence"] for r in empty["results"]], [[], []])
            self.assertTrue(all(r["cases"] for r in empty["results"]))
            mixed = bridge.invoke(8786, False, "atlas_lookup", dict(topics=ids[::-1], query="平面"))
            self.assertEqual([r["topic"] for r in mixed["results"]], ids[::-1])
            self.assertEqual([bool(r["evidence"]) for r in mixed["results"]], [False, True])
            cases = bridge.invoke(8786, False, "atlas_lookup", dict(topics=ids))
            self.assertEqual(cases["total"], 2)
            self.assertTrue(all("evidence" not in r and r["cases"] for r in cases["results"]))
            with self.assertRaisesRegex(ValueError, "课题"):
                bridge.invoke(8786, False, "atlas_lookup", dict(topics=ids + ["unknown"], query=query))

    def test_topic_selection_never_widens_to_the_library(self):
        valid = dict(topics=[self.target], query="住宅")
        with self.assertRaisesRegex(ValueError, "lookupTopics"):
            self.app.action(dict(action="lookup", **valid))
        bad = [{"topics": value} for value in (None, self.target, [], [None], [[]], [" "],
                                               [self.target] * 2, list("abcde"))]
        bad.extend([dict(offset=1), dict(limit=1), dict(topic=self.target), dict(query=" ")])
        with patch.object(bridge, "send") as send:
            for change in bad:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    bridge.invoke(8786, False, "atlas_lookup", {**valid, **change})
            send.assert_not_called()
        for change in bad:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.app.action(dict(action="lookupTopics", **{**valid, **change}))

    def test_saved_analysis_is_addressable_in_just_the_target_project(self):
        items = [dict(topic=t["topic"],case=t["cases"][0]["case"]) for t in
                 (self.topics["atlasrobie"],self.topics["atlasglass"])]
        args = dict(topic=self.target,template="comparison",items=items,title="入口 / 视野",
                    analysis=[dict(heading="可试画的方案",text="留出庭院 & 复核路线")])
        with patch.object(bridge,"send",side_effect=lambda port,data:self.app.action(data)):
            for params in [dict(title=None),dict(analysis="error"),dict(analysis=[{}]),
                           dict(analysis=args["analysis"]*7),dict(analysis=[dict(heading=" ",text="hi")])]:
                with self.assertRaises(ValueError):
                    bridge.invoke(8786,True,"atlas_save_report",dict(args,**params))
            first, second = [bridge.invoke(8786,True,"atlas_save_report",args) for _ in range(2)]
        self.assertNotEqual(first["location"], second["location"])
        self.assertEqual(len(self.app.designs["atlasrobie"]["files"]),3)
        self.assertEqual(len(self.app.designs["atlasglass"]["files"]),1)
        reopened = Studio(self.root)
        file = Path(first["location"])
        self.assertEqual(file.parent.parent, self.root / "研究成果")
        self.assertEqual(file.name,first["file"])
        self.assertIn("入口 _ 视野",file.name)
        self.assertEqual(first["view"],f'http://127.0.0.1:8786/?topic={self.target}&view=reports&file={first["id"]}')
        key = f'/files/atlasrobie/{first["id"]}'
        self.assertEqual(first["link"],f'http://127.0.0.1:8786{key}?download=1')
        doc, path = portfolio.document(reopened, key)
        self.assertEqual(path,file)
        rows = next(g for g in reopened.state()["designs"] if g["id"]=="atlasrobie")["files"]
        self.assertEqual(rows[1]["location"],str(path))
        self.assertEqual([s["topic"] for s in doc["report"]["sources"]],[t["topic"] for t in items])
        with ZipFile(file) as z:
            self.assertIn("留出庭院 &amp; 复核路线",z.read("word/document.xml").decode())
        with patch("studio.service.os.startfile",create=True) as open_dir:
            reopened.action(dict(action="openReportFolder",design="atlasrobie",id=doc["id"]))
            open_dir.assert_called_once_with(str(file.parent))
        doc["report"]["folder"]="../"+doc["report"]["folder"]
        self.assertIsNone(portfolio.document(reopened,key))
        with self.assertRaises(ValueError):
            reopened.action(dict(action="openReportFolder",design="atlasrobie",id=doc["id"]))

    def test_connector_capabilities_and_validation(self):
        def call(method,params=None,allow=False):
            return bridge.handle(dict(jsonrpc="2.0",id=1,method=method,params=params or {}),8786,allow)["result"]
        self.assertEqual(len(call("tools/list")["tools"]),1)
        self.assertEqual(len(call("tools/list",allow=True)["tools"]),2)
        self.assertIsNone(bridge.handle(dict(jsonrpc="2.0",method="notifications/initialized"),8786))
        with patch.object(bridge,"send",side_effect=lambda port,data:self.app.action(data)) as send:
            for name,arguments in [("atlas_save_report",{}),("atlas_lookup",{"action":"shutdown"}),("delete",{})]:
                self.assertTrue(call("tools/call",dict(name=name,arguments=arguments))["isError"])
            send.assert_not_called()
            resp = bridge.invoke(8786,False,"atlas_lookup",dict(topic=self.target))
            row = resp["results"][0]
            self.assertNotIn("root",row)
            self.assertEqual(row["cases"][0]["name"],"罗比住宅")
            with self.assertRaises(ValueError):
                bridge.invoke(8786,False,"atlas_lookup",dict(limit=11))
            with self.assertRaises(ValueError):
                workbench.produce(self.app,dict(project=self.target,format="html"),save=True)
