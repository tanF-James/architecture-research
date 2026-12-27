"""Offline, fictional projects. Labels are topic IDs, never passed to recall."""
import unittest
from copy import deepcopy

from studio import memory


# Each project has competing topics. Each topic also has its own copy of a
# case ID, as happens with the built-in catalog. No generated files or images.
STUDIES = [
    # Project, type, topic ID, topic, question, evidence field, text
    ("松湖", "宾馆", "arrival", "迎宾序列", "落客和步行入口如何组织？", "route",
     "从前庭穿过低矮门洞，压低净高后进入挑高大堂，视野随即打开。"),
    ("松湖", "宾馆", "service", "宴会层", "大厅和厨房如何衔接？", "memo",
     "客货分流。布草、餐车走后勤通道，客人从前厅到宴会厅。"),
    ("松湖", "宾馆", "screen", "客房界面", "庭院侧的采光如何？", "caption",
     "West elevation · adjustable external louvers"),
    ("河西", "博物馆", "museum", "广场与展厅", "从入口广场进大厅后怎样排队？", "summary",
     "在门厅内将散客安检和团体检票分开，室外设置集散区。"),
    ("河西", "博物馆", "daylight", "顶层展廊", "室内如何获得自然光？", "observation",
     "天窗下用反光板引入漫射光，避开画作直射。"),
    ("河西", "博物馆", "loop", "展陈组织", "展厅之间怎么走？", "journal",
     "参观流线环绕中庭形成闭环，出口接回序厅。"),
    ("南苑", "医院", "triage", "多标高到达", "门急诊的交通如何组织？", "route",
     "Ambulance drop-off at the upper level. Outpatients enter the lower lobby."),
    ("南苑", "医院", "clinical", "诊区走廊", "哪些人员共用通道？", "memo",
     "医患分流，医护走内廊，就诊者沿外廊去候诊。"),
    ("南苑", "医院", "garden", "候诊空间", "怎样改善等候体验？", "observation",
     "在候诊区坐下时也能透过低窗看到内院树冠。"),
    ("江湾", "学校", "night", "球场边界", "体育馆出入口怎么设置？", "access",
     "After-hours community access via a separate entrance. 校内连廊设门禁。"),
    ("江湾", "学校", "rain", "教学组团", "教学楼如何联系食堂？", "journal",
     "连续的风雨连廊串接各栋，课间步行全程有顶。"),
    ("江湾", "学校", "gate", "门前广场", "高峰到达时怎么组织交通？", "summary",
     "人车分流，接送车辆在西侧港湾停靠，步行入口退到东侧。"),
    ("北岸", "图书馆", "reading", "首层开放", "闭馆后哪些区域可用？", "decision",
     "自修区从侧入口刷卡进入，借阅区单独上锁。"),
    ("北岸", "图书馆", "atrium", "阅览大厅", "怎样改善进深处的采光？", "caption",
     "Section B-B · light well above reading desks"),
    ("北岸", "图书馆", "slope", "地形与入口", "如何从广场抵达门厅？", "excerpt",
     "沿地形用折返坡道消化高差，轮椅和步行者共用入口。"),
    ("双桥", "住宅", "air", "窄面宽户型", "院落和起居室的关系？", "memo",
     "Cross ventilation through operable windows on opposite walls."),
    ("双桥", "住宅", "privacy", "首层入户", "客厅如何面向小巷？", "interpretation",
     "错开对面窗洞，用格栅遮挡视线，保证私密性。"),
    ("双桥", "住宅", "raised", "公共活动场地", "底层有哪些共享空间？", "journal",
     "首层架空，雨天孩子可以在楼下玩，柱间布置座椅。"),
    ("东埠", "厂房", "reuse", "展览改造", "厂房如何更新？", "summary",
     "保留原有钢桁架，在内部插入可拆卸的盒子作为展亭。"),
    ("东埠", "厂房", "loading", "生产动线", "参观者和货物如何分开？", "caption",
     "Site plan · loading dock and truck turning radius"),
    ("云岭", "办公楼", "tower", "高层换乘", "高区人流怎么上楼？", "journal",
     "Express lifts to a sky lobby, then local elevators."),
    ("云岭", "办公楼", "terrace", "屋面与平台", "休息区如何联系室外？", "memo",
     "退台形成空中花园，沿平台连续绿化。"),
    ("云岭", "办公楼", "shade", "西向幕墙", "下午怎么控制室内日照？", "gap",
     "外遮阳百叶是否可调？还需查构件详图。"),
    ("西坪", "体育馆", "arena", "运动大厅", "怎样提高场地灵活性？", "excerpt",
     "Long-span timber trusses create a column-free court."),
]

QUESTIONS = [
    ("新美术馆进门想先压后放，哪次做过让人一下子豁然开朗的处理？", "arrival"),
    ("做养老院时想把送餐和访客的路错开，之前哪个案子讲过客货分开？", "service"),
    ("西晒厉害，有没有能调角度的室外百叶图？", "screen"),
    ("以前哪个大厅把旅行团和散客的安检拆开了？", "museum"),
    ("看过一张图，展品怕晒，顶上进来的光是怎样打散的？", "daylight"),
    ("想让人逛一圈回到起点，哪个项目的参观路线不用走回头路？", "loop"),
    ("急救车在哪儿下客，跟普通门诊是不是同一层？", "triage"),
    ("大夫跟病人各走一条道的做法，老笔记里有吗？", "clinical"),
    ("以前在哪儿记过，排队看病坐着也能看见院子里的树？", "garden"),
    ("学校放学后想让街坊来打球，能不能另外开个门？", "night"),
    ("民宿的几栋楼想串起来，下雨天去吃饭不用撑伞，有什么可借鉴的？", "rain"),
    ("早高峰接孩子，怎么让走路的和开车的互不打架？", "gate"),
    ("闭馆了还想进去自习，记得有一条刷证走边门的复核意见？", "reading"),
    ("哪张剖面图画出了阅览座位上面的采光井？", "atrium"),
    ("新剧院入口有落差，推轮椅怎么绕上去又不用另开门？", "slope"),
    ("房子不开空调也想南北通透，哪条笔记说过怎么做穿堂风？", "air"),
    ("沿街客厅怕跟对面楼对视，怎么挡住路人的视线？", "privacy"),
    ("想给幼儿园做个下雨也能玩的灰空间，楼底下留空的例子在哪？", "raised"),
    ("老车间换用途时，哪个方案把原来的屋架留下又塞了个盒子？", "reuse"),
    ("以前有没有一张总图标了货车掉头和卸货的位置？", "loading"),
]


def corpus():
    projects, designs = {}, {}
    for name, kind, pid, topic, question, field, text in STUDIES:
        gid = "d" + name
        designs[gid] = dict(id=gid, name=name, kind=kind)
        p = projects[pid] = dict(id=pid, design=gid, name=topic, question=question, focus="",
                                 rounds=[], journal=[], decisions={}, observations={},
                                 seeds=[], library=["c"], cases=[])
        source = dict(id="s", kind="设计说明", label="说明册", created=1, locator="P.12",
                      fields=[], excerpt="", media=[])
        c = dict(id="c", name=name + "方案", parent="", origin="手动", tags=[], category=kind,
                 summary="", route="", access="", sources=[source])
        p["cases"].append(c)
        if field in ("caption", "observation"):
            source["media"] = [dict(id="m", kind="其他", caption=text if field == "caption" else "图一")]
            if field == "observation":
                p["observations"]["m"] = dict(case="c", level="已核对细节", text=text)
        elif field == "journal":
            p["journal"].append(dict(id="n", text=text))
        elif field == "decision":
            p["decisions"]["17"] = dict(choice="采纳", note=text)
        elif field == "excerpt":
            source["excerpt"] = text
        else:
            c[field] = text
            if field in ("route", "summary", "access"):
                source["fields"].append(field)
    return projects, designs


def measure(projects, designs):
    for query, target in QUESTIONS:
        hits = memory.recall(projects, designs, dict(query=query))
        ids = [hit["id"] for hit in hits]
        yield query, target, ids.index(target) + 1 if target in ids else None, hits


class Knowledge(unittest.TestCase):
    def setUp(self):
        self.projects, self.designs = corpus()

    def search(self, query, **scope):
        return memory.recall(self.projects, self.designs, dict(query=query, **scope))

    def assert_origin(self, hit, e):
        # Resolve references from the original structures, independently of
        # memory.entries and the scorer. A valid topic ID alone is insufficient.
        p = self.projects[hit["id"]]
        self.assertEqual(hit["group"], p["design"])
        self.assertEqual(hit["design"], self.designs[p["design"]]["name"])
        self.assertEqual(hit["name"], p["name"])
        self.assertTrue({"case", "field", "excerpt"} <= e.keys())
        key = e["key"]
        if e["case"]:
            cases = {c["id"]: c for c in p["cases"]}
            c = cases[e["originCase"]]
            self.assertEqual(e["case"], c["parent"] or c["id"])
            self.assertFalse(c.get("shelved") or cases[e["case"]].get("shelved"))
            self.assertEqual(e["caseName"], c["name"])
            if "source" in e:
                s, = [s for s in c["sources"] if s["id"] == e["source"]]
                self.assertEqual(e["sourceLabel"], s["label"])
                self.assertEqual(e["locator"], s["locator"])
            if key == "decision":
                decision = p["decisions"][e["event"]]
                self.assertEqual(c["id"], decision["case"])
                self.assertEqual("采纳", decision["choice"])
                raw = decision["note"]
            elif key in ("caption", "observation"):
                m, = [m for m in s["media"] if m["id"] == e["media"]]
                self.assertEqual(e["kind"], m["kind"])
                self.assertEqual(e["caption"], m["caption"])
                raw = m["caption"]
                if key == "observation":
                    note = p["observations"][m["id"]]
                    self.assertIn(note["case"], (e["case"], c["id"]))
                    self.assertEqual(note["level"], e["level"])
                    raw = note["text"]
            elif key in ("label", "locator", "excerpt"):
                raw = s[key]
            elif key == "identity":
                raw = " · ".join(filter(None, [c.get(k) for k in
                    ("name", "en", "city", "architect", "year", "category")] + c["tags"]))
            else:
                if key in ("route", "summary", "access"):
                    self.assertIn(key, s["fields"])
                raw = c[key]
        elif key == "topic":
            raw = p["name"] + " · " + p["question"]
        elif key == "journal":
            note, = [n for n in p["journal"] if n["id"] == e["journal"]]
            raw = note["text"]
        elif key == "decision":
            review = p["decisions"][e["event"]]
            self.assertEqual("采纳", review["choice"])
            raw = review["note"]
        elif key == "focus":
            row, = [r for r in p["rounds"] if r["at"] == e["at"] and r["batch"] == e["batch"]]
            raw = row["focus"]
        else:
            self.fail("Unknown evidence field " + key)
        self.assertTrue(e["excerpt"].strip("…"))
        self.assertIn(e["excerpt"].strip("…"), raw)

    def test_benchmark_and_every_returned_excerpt(self):
        self.assertEqual(20, len(set(q for q, _ in QUESTIONS)))
        self.assertGreaterEqual(len(self.projects), 10)
        gold = {s[2]: s[-1] for s in STUDIES}
        before = deepcopy((self.projects, self.designs))
        successes = 0
        for q, target, rank, hits in measure(self.projects, self.designs):
            with self.subTest(q=q):
                for h in hits:
                    self.assertTrue({"id", "name", "design", "group", "matches", "score", "cross"} <= h.keys())
                    self.assertTrue(1 <= len(h["evidence"]) <= 3)
                    for e in h["evidence"]:
                        self.assert_origin(h, e)
                for item in memory.context(hits):
                    hit = hits[item["index"]-1]
                    self.assertEqual((hit["design"], hit["name"]), (item["project"], item["topic"]))
                    self.assertEqual([e["excerpt"] for e in hit["evidence"]],
                                     [e["excerpt"] for e in item["evidence"]])
                if rank and rank <= 5:
                    self.assertIn(gold[target], [e["excerpt"] for e in hits[rank-1]["evidence"]])
                    successes += 1
        self.assertGreaterEqual(successes, 17)
        self.assertEqual(before, (self.projects, self.designs))
        reverse = dict(reversed(list(self.projects.items())))
        self.assertGreaterEqual(sum(bool(rank and rank <= 5) for _, _, rank, _ in
                                    measure(reverse, self.designs)), 17)

    def test_no_unrelated_type_or_generic_vocabulary_matches(self):
        for q in ("以前做过哪些设计研究？", "哪个案例的处理方式值得借鉴？", "医院的质子加速器机房怎么做？",
                  "学校入口处的自动贩卖机怎么摆？", "酒店的香氛配方用什么？", "超导磁悬浮试验台",
                  "以前研究过鲨鱼迁徙路线吗？", "卫星姿态调整怎样分区？", "planetary planning",
                  "办公大厅的生物识别门锁有哪些品牌？", "博物馆入口广场的垃圾回收站放哪里？"):
            with self.subTest(q=q):
                self.assertEqual([], self.search(q))
        self.assertEqual(["museum"], [h["id"] for h in self.search("门厅的团体安检")])
        self.assertEqual(["air"], [h["id"] for h in self.search("有没有南北通透的户型？")])
        self.assertEqual(["gate"], [h["id"] for h in self.search("学校的人车怎么分开？")])
        with self.assertRaises(ValueError):
            self.search("   ")
        with self.assertRaises(ValueError):
            self.search("图" * 801)

    def test_scope_transfer_and_two_way_aliases(self):
        hits = self.search("剧院入口有落差，轮椅如何进门？")
        self.assertEqual("slope", hits[0]["id"])
        self.assertTrue(hits[0]["cross"])
        self.assertFalse(self.search("轮椅如何进门", exclude="slope"))
        self.assertFalse(self.search("轮椅如何进门", design="d松湖"))
        self.assertEqual("slope", self.search("wheelchair ramp", design="d北岸")[0]["id"])
        for q, target in (("column free timber", "arena"), ("木结构无柱大跨度", "arena"),
                           ("SKY LOBBY", "tower"), ("高区电梯分区", "tower"), ("sky garden", "terrace"),
                           ("separate service access", "service"), ("site plan", "loading")):
            with self.subTest(q=q):
                self.assertEqual(target, self.search(q)[0]["id"])

    def test_manual_and_annotated_work_only(self):
        p = self.projects["screen"]
        c = p["cases"][0]
        p["library"].clear()
        c.update(origin="索引", name="青石试验楼")
        s = c["sources"][0]
        s.pop("created")
        s.update(kind="检索线索", excerpt="冰晶旋转灯")
        self.assertFalse(self.search("青石试验楼"))
        self.assertFalse(self.search("West elevation", design=p["design"]))
        p["batches"] = [dict(id="2", pending=dict(seeds=[c["id"]]))]
        self.assertTrue(self.search("青石试验楼"))
        self.assertFalse(self.search("冰晶旋转灯"))
        p["batches"].clear()
        p["observations"]["m"] = dict(case="c", level="仅有链接", text="窄缝见光，待核实")
        p["observations"]["orphan"] = dict(case="c", level="已核对细节", text="青桐树影")
        self.assertFalse(self.search("青桐树影"))
        row = self.search("窄缝见光")[0]["evidence"][0]
        self.assertTrue(row["pending"])
        self.assertEqual("m", row["media"])
        self.assertTrue(self.search("West elevation"))
        p["observations"]["m"]["case"] = "other"
        self.assertFalse(self.search("窄缝见光"))

    def test_merged_and_removed_rows_rounds_and_reviews(self):
        p = self.projects["daylight"]
        c = p["cases"][0]
        parent = dict(id="root", name="主档", origin="手动", tags=[], sources=[], parent="")
        p["cases"].append(parent)
        c.update(parent="root", memo="云母拼接", gap="蓝色格板", interpretation="日晷刻度")
        c["sources"][0]["excerpt"] = "细砂纹理"
        p.update(library=[], focus="棱镜折射", rounds=[
            dict(ids=["c"], at=7, batch="2", focus="棱镜折射")])
        p["decisions"] = {"1": dict(choice="忽略", note="琉璃色阶"),
                          "2": dict(choice="采纳", note="黄铜嵌条", case="c")}
        self.assertFalse(self.search("琉璃色阶"))
        for query in ("漫射光", "棱镜折射", "日晷刻度", "细砂纹理", "黄铜嵌条"):
            hit, = self.search(query)
            self.assert_origin(hit, hit["evidence"][0])
        parent["shelved"] = True
        for query in ("漫射光", "云母拼接", "棱镜折射", "蓝色格板", "黄铜嵌条", "日晷刻度", "细砂纹理"):
            with self.subTest(q=query):
                self.assertFalse(self.search(query))
        parent["shelved"] = False
        c["shelved"] = True
        self.assertFalse(self.search("漫射光"))
        self.assertFalse(self.search("云母拼接"))

    def test_legacy_review_with_a_removed_monitored_source(self):
        p = self.projects["reading"]
        c = p["cases"][0]
        c["sources"][0]["ever"] = True
        p["library"].clear()
        self.assertTrue(self.search("自修区"))
        c["shelved"] = True
        self.assertFalse(self.search("自修区"))
        c["shelved"] = False
        self.assertTrue(self.search("自修区"))

    def test_pending_evidence_is_labelled_and_not_upgraded(self):
        p = self.projects["slope"]
        c = p["cases"][0]
        c.update(gap="折返坡道")
        p["journal"].append(dict(id="n", text="折返坡道待核查"))
        hits = self.search("折返坡道")
        self.assertEqual("已录资料", hits[0]["evidence"][0]["field"])
        ctx = memory.context(hits)
        self.assertEqual({"index", "project", "topic", "evidence"}, set(ctx[0]))
        self.assertEqual([False, True, True], ["待核实" in e["field"] for e in ctx[0]["evidence"]])
        self.assertTrue(all(set(e) == {"field", "excerpt"} for e in ctx[0]["evidence"]))
        self.assertIn("仅供定位", memory.context(self.search("装卸货车"))[0]["evidence"][0]["field"])
        self.assertEqual([], memory.context([]))

    def test_long_note_numbered_source_and_context_limits(self):
        p = self.projects["night"]
        p["journal"].append(dict(id="full", text="无关。" * 300 + "避雨门廊" + "其他。" * 200))
        p["cases"][0]["sources"][0]["locator"] = "索引图 A-115"
        hit = self.search("rain shelter", design=p["design"])[0]
        e = hit["evidence"][0]
        self.assertIn("避雨门廊", e["excerpt"])
        self.assertLessEqual(len(e["excerpt"]), 195)
        self.assert_origin(hit, e)
        self.assertEqual("night", self.search("图号 A-115")[0]["id"])
        for topic in self.projects.values():
            topic["journal"].append(dict(id="second", text="试验板样"))
        hits = self.search("试验板样")
        self.assertEqual(15, len(hits))
        ctx = memory.context(hits)
        self.assertEqual(list(range(1, 6)), [r["index"] for r in ctx])
        self.assertEqual([h["name"] for h in hits[:5]], [r["topic"] for r in ctx])


if __name__ == "__main__":
    rows = list(measure(*corpus()))
    for i, (query, expected, rank, hits) in enumerate(rows, 1):
        print(i, expected, rank or "—", [hit["id"] for hit in hits[:5]], query)
    print("Top1", sum(r == 1 for _, _, r, _ in rows),
          "Hit@5", sum(bool(r and r <= 5) for _, _, r, _ in rows),
          "Questions", len(rows), "Topics", len(STUDIES),
          "Excerpts", sum(len(h["evidence"]) for *_, hits in rows for h in hits))
