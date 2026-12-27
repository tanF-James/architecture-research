"""主管验收。实际交付与示例库作交叉核验，不访问网络和工作区数据。"""
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studio import guides, plates, publishers, workspace
from studio.service import Studio


ROOT = Path(__file__).resolve().parents[1]
SCOPE = {
    "hospital": ("医院流线分析", "hotel", {"纳尔逊·曼德拉儿童医院", "山东大学齐鲁医院急诊综合楼"}),
    "hotel": ("落客前庭与大堂", "museum", {"汤山云夕博物纪温泉酒店", "卡门凯悦度假酒店"}),
    "museum": ("前广场与入馆", "hotel", {"招商局历史博物馆及微波山公园", "香港故宫文化博物馆"}),
}


class ResearchAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        demo = Studio(temp.name, showcase=True)
        cls.demo = demo
        cls.topics = {p["name"]: p for p in demo.projects.values()}
        cls.packs = {key: json.loads((ROOT / "studio" / "briefs" / f"{key}.json").read_text("utf8"))
                     for key in SCOPE}

    def check_text(self, row, *fields):
        for field in fields:
            self.assertIsInstance(row[field], str)
            self.assertTrue(row[field].strip(), field)

    def test_coverage_and_bridges(self):
        for key, (topic, target, names) in SCOPE.items():
            with self.subTest(team=key):
                pack = self.packs[key]
                self.assertEqual(set(pack), {"id", "topic", "question", "cases", "bridge"})
                self.assertEqual((pack["id"], pack["topic"]), (key, topic))
                self.check_text(pack, "question")
                self.assertEqual(len(pack["cases"]), 2)
                self.assertEqual({c["name"] for c in pack["cases"]}, names)
                link = pack["bridge"]
                self.assertEqual(link["to"], target)
                self.check_text(link, "question")
                self.assertIn(self.packs[target]["topic"], self.topics)

    def test_facts_have_locators_and_archived_sources(self):
        for key, pack in self.packs.items():
            p = self.topics[pack["topic"]]
            report = (ROOT / "docs" / "research" / f"{key}.md").read_text("utf8")
            for case in pack["cases"]:
                with self.subTest(team=key, case=case["name"]):
                    self.check_text(case, "source", "finding", "locator", "gap")
                    self.assertLessEqual(len(case["finding"]), 110)
                    url = case["source"]
                    self.assertIn(url, report)
                    self.assertEqual(publishers.BY_URL[url]["title"], case["name"])
                    matches = [c for c in p["cases"] if c["name"] == case["name"] and
                               c["id"] in p["library"] and any(s["url"] == url for s in c["sources"])]
                    self.assertEqual(1, len(matches))

    def test_live_binding_and_bridges_on_the_real_packs(self):
        for key, (topic, target, _) in SCOPE.items():
            with self.subTest(team=key):
                pid = self.topics[topic]["id"]
                guide = self.demo.state(pid)["guide"]
                self.assertEqual(guide["bridge"]["project"], self.topics[SCOPE[target][0]]["id"])
                self.assertEqual([c["source"] for c in guide["cases"]], [c["source"] for c in self.packs[key]["cases"]])
                for actual, expected in zip(guide["cases"], self.packs[key]["cases"], strict=True):
                    self.assertEqual([(m["id"], m["check"]) for m in actual["plates"]],
                                     [(m["id"], m["check"]) for m in expected["plates"]])
        self.assertNotIn("guide", self.demo.state(self.topics["候诊与庭院"]["id"]))

    def test_substitute_every_plate_with_one_from_the_other_case(self):
        with TemporaryDirectory() as folder, patch.object(guides, "BRIEFS", Path(folder)):
            for key, original in self.packs.items():
                path = Path(folder) / (key + ".json")
                topic = self.topics[original["topic"]]
                path.write_text(json.dumps(original), "utf8")
                self.assertIn("guide", self.demo.state(topic["id"]))
                for i, case in enumerate(original["cases"]):
                    for j, plate in enumerate(case["plates"]):
                        with self.subTest(team=key, plate=plate["id"]):
                            bad = deepcopy(original)
                            bad["cases"][i]["plates"][j]["id"] = original["cases"][1-i]["plates"][0]["id"]
                            path.write_text(json.dumps(bad), "utf8")
                            self.assertNotIn("guide", self.demo.state(topic["id"]))

    def test_every_plate_resolves_once_in_its_own_case(self):
        seen = set()
        for pack in self.packs.values():
            p = self.topics[pack["topic"]]
            for item in pack["cases"]:
                with self.subTest(case=item["name"]):
                    actual = next(workspace.find(p, cid) for cid in p["library"]
                                  if workspace.find(p, cid)["name"] == item["name"])
                    self.assertIn(len(item["plates"]), (2, 3))
                    kinds = set()
                    for ref in item["plates"]:
                        self.check_text(ref, "id", "check")
                        self.assertNotIn(ref["id"], seen)
                        seen.add(ref["id"])
                        pairs = [(s, m) for s in actual["sources"] for m in s.get("media", [])
                                 if m["id"] == ref["id"]]
                        self.assertEqual(1, len(pairs), ref)
                        source, media = pairs[0]
                        article = publishers.BY_URL[source["url"]]
                        self.assertEqual(article["title"], item["name"])
                        self.assertIn(media, article["media"])
                        self.assertTrue(plates.safe_image(media["preview"], plates.site(source["url"])))
                        kinds.add(media["kind"])
                    self.assertTrue(kinds & {"平面", "总图"}, kinds)
                    self.assertTrue(kinds & {"剖面", "实景"}, kinds)
