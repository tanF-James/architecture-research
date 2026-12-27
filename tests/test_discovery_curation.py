"""Regression cases for project-aware discovery and reversible topic exclusions."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from studio import discovery, publishers, workspace as ws
from studio.service import Studio


def item(title, n=0):
    return dict(title=title, snippet="", url=f"https://www.gooood.cn/example-{n}.htm")


NOISE = ["海南比勒费尔德应用科学大学（一期），儋州 / 同济大学建筑设计研究院",
         "景德镇观音阁窑址展示馆 / 中国建筑设计研究院有限公司",
         "苏州昆山亭林园步行桥 / 中国建筑设计研究院", "深圳香蜜湖公园景观设计",
         "艺术馆 / 超高层设计研究所", "公园 / 深圳某大学", "书店和咖啡厅",
         "美术馆改造", "海得拉巴店", "海南大学健康研究中心"]


@patch.dict(os.environ, {"BRAVE_SEARCH_API_KEY": ""})
class DiscoveryCuration(unittest.TestCase):
    def test_plans_and_sources(self):
        for question, kind in [("对这个超高层设计想一个concept", ""), ("需要设计概念", "超高层"),
                               ("办公和住宅如何分区", "超高层"), ("skyscraper design", "")]:
            p = ws.create(dict(name="私密客户甲", question=question))
            result = ws.results(p, kind)
            self.assertIn("超高层", result["proPlan"][0])
            self.assertIn("skyscraper", result["proPlan"][1])
            self.assertNotIn("私密", str(result["plans"]))
            self.assertTrue(result["plans"]["ArchDaily"].endswith("/tag/skyscrapers"))
            self.assertTrue(result["plans"]["谷德"].endswith("q=%E8%B6%85%E9%AB%98%E5%B1%82"))

    def test_broad_queries_and_towers(self):
        fallback = discovery.plan("")
        for name in NOISE:
            self.assertFalse(discovery.assess(item(name), fallback, False)[0], name)
        terms = discovery.plan("超高层办公住宅的空中花园")
        for name in NOISE + ["低层住宅", "普通办公楼", "Eiffel Tower", "gooood合辑：超高层建筑",
                             "New Skyscraper Ban in Paris", "展厅 / Sky Skyscraper Studio"]:
            self.assertFalse(discovery.assess(item(name), terms, False)[0], name)
        for name in ["台州之眼超高层综合体", "南京金融城二期416米超高层建筑落成",
                     "Mixed-use skyscraper", "Supertall Tower", "摩天大楼"]:
            self.assertTrue(discovery.assess(item(name), terms, False)[0], name)
        self.assertFalse(discovery.assess(item("学校 / 医院建筑设计院"), ["医院"], False)[0])

    def test_topic_listing_separates_project_reports_from_editorials(self):
        page = ('<a href="/123456/office">Mixed-use Skyscraper / Studio</a>'
                '<a href="/234567/office-skyscraper">Art Gallery / Office</a>'
                '<a href="/345678/ban">A skyscraper ban in Paris</a>'
                '<a href="/456789/future">Supertall Tower under construction</a>')
        with patch("studio.plates.readable", return_value=page):
            report = publishers.search(["超高层", "skyscraper mixed-use"], ["ArchDaily"])
        p = ws.create(dict(name="百层", question="超高层设计"))
        ws.ingest(p, report, ["超高层"])
        run = p["runs"][0]
        self.assertEqual(2, len(run["new"]))
        self.assertIn("在建", ws.find(p, run["new"][1])["reason"])
        self.assertIn("行业信息", run["withheld"][0]["reason"])
        self.assertFalse(ws.results(ws.create(dict(name="自拟课题", question="想个概念")))["proPlan"])

    def test_reassess_unread_old_results_and_draft_without_deleting(self):
        p = ws.create(dict(name="超高层的前沿概念", question="概念"))
        for i, title in enumerate(NOISE):
            ws.add(p, dict(name=title, url=item(title, i)["url"]), "联网")
        bad = p["cases"][-1]["id"]
        ws.choose(p, [bad])
        synced = ws.add(p, dict(name="华润大厦", url=item("", 11)["url"]), "联网")
        synced.update(codex=True, professional=True, reason="已核对图件")
        ws.ingest(p, dict(provider="建筑专业站", errors=[], results=[
            item("超高层办公楼 / 设计院", 12), item("艺术馆 / 超高层研究院", 13)]),
            ["超高层"])
        added, = p["runs"][0]["new"]
        self.assertEqual(1, len(p["runs"][0]["withheld"]))
        state = ws.results(p)
        self.assertCountEqual([added, synced["id"]], state["order"])
        self.assertEqual([bad], p["draft"])
        self.assertEqual(len(NOISE), len(state["offTopic"]))
        self.assertEqual("超高层", state["proPlan"][0].split()[0])
        self.assertTrue(all(not ws.find(p, cid).get("shelved") for cid in state["offTopic"]))

    def test_remove_persists_research_and_suppresses_repeat_until_restored(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            app = Studio(root)
            pid = app.state()["project"]["id"]
            def act(action, **kw):
                return app.action(dict(action=action, project=pid, **kw))
            a = act("add", name="市图书馆", url=item("", 1)["url"])["selected"]
            act("edit", id=a, memo="读图笔记")
            act("draft", ids=[a, "bruhl", "tainan"])
            act("refine", focus="门禁")
            act("dismiss", ids=[a, "bruhl"])
            app = Studio(root)
            state = app.state(pid)
            p = state["project"]
            self.assertEqual(p["draft"], ["tainan"])
            self.assertEqual(p["seeds"], ["tainan"])
            self.assertFalse({a, "bruhl"}.intersection(state["order"]))
            self.assertEqual("读图笔记", ws.find(p, a)["memo"])
            with self.assertRaises(ValueError):
                act("draft", ids=[a])
            report = dict(provider="建筑专业站", results=[item("市图书馆", 1)], errors=[])
            ws.ingest(p, report, ["图书馆"])
            self.assertFalse(p["runs"][0]["new"])
            self.assertTrue(ws.find(p, a)["shelved"])
            self.assertIn(a, act("restore", ids=[a])["order"])
            self.assertIn(a, act("restore", ids=[a])["order"])
            other = act("create", name="第二课题", question="图书馆")
            self.assertIn("bruhl", other["order"])

    def test_remove_rejects_library_and_merged_candidates_atomically(self):
        p = ws.create(dict(name="测试", question="图书馆"))
        p["library"].append("tainan")
        ws.change(p, "merge", {"id": "musashino", "parent": "tainan"})
        for ids in [["bruhl", "tainan"], ["bruhl", "musashino"], ["bruhl", "gone"], [], "bruhl"]:
            with self.assertRaises(ValueError):
                ws.change(p, "dismiss", dict(ids=ids))
            self.assertFalse(ws.find(p, "bruhl").get("shelved"))
        self.assertEqual(p["library"], ["tainan"])
