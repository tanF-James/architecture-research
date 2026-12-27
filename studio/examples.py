"""Optional offline studies. Commissions are fictional, references are photographs and measured drawings."""
import json
from pathlib import Path
from uuid import uuid4

from . import portfolio, workspace as ws, local_images


ASSETS = Path(__file__).with_name("samples")
STUDIES = [
    ("robie", "梧桐巷庭院住宅", "私人住宅", "独栋住宅",
     "窄面宽街角地块，梳理家人、访客和家务三条路径。", "起居空间的分与合",
     "餐厅和起居室如何彼此连通，又能在家中会客时保留私密性？",
     "罗比住宅", "芝加哥", "临街外观", "美国历史建筑测绘档案 HABS IL-1005",
     "在二层平面上找到楼梯和壁炉，分别描出家人从厨房到餐厅、访客从楼梯到起居室的路径。对照实景和窗扇详图，标出临街视线可能进入的位置。"),
    ("glass", "溪岸周末宅", "私人住宅", "独栋住宅",
     "在林缘布置小型度假住宅，研究观景、入户高差与私密边界。", "架空平台与室内外过渡",
     "从林地到室内，台阶、露台与玻璃界面如何安排到达节奏？",
     "范斯沃斯住宅", "普莱诺", "西南方向看南立面", "美国历史建筑测绘档案 HABS",
     "沿照片中的地面、平台和室内地板画三条水平线。记录踏步改变方向的位置，另列需要补查的地形、通行和夜间遮蔽条件。"),
    ("library", "海棠社区图书馆", "公共建筑", "图书馆",
     "在街区中心设计一座面向广场开放的小型公共图书馆。", "街道与阅览空间",
     "怎样由开放的城市界面进入安静的阅读空间？",
     "波士顿公共图书馆", "波士顿", "图书馆外观", "美国国家公园管理局 NPS",
     "在街景上找到入口、开窗和基座的分界，画出等候和通行空间。补查首层图后再判断入口到阅览室之间有几道缓冲。"),
    ("school", "城南中学校园", "公共建筑", "学校",
     "老城校园沿街更新，为步行到校和课后活动留出空间。", "校园边界与入口",
     "沿街校舍如何区分日常入口、课后活动入口和街角停留点？",
     "南本德中央高中与职业学校街区", "南本德", "沿街建筑与人行界面", "Nyttend · Wikimedia Commons",
     "把街道、建筑前沿与主要开口描在一张草图上。区分现场照片可见的门和实际开放的门，后者要用运营资料复核。"),
    ("station", "城际铁路南站", "公共建筑", "铁路车站",
     "围绕站前广场组织步行到达、落客与换乘。", "站前集散与入口识别",
     "如何从大尺度站前广场识别主入口，减少停留与穿行的冲突？",
     "华盛顿联合车站", "华盛顿", "车站南立面 · 1974", "美国国会图书馆 · 历史照片",
     "比较中央开口与两侧重复开间，标出从远处可辨认的视觉线索。照片只记录历史界面，现行换乘路径需要另查。"),
    ("factory", "北港风机厂更新", "工业建筑", "工业厂房",
     "将沿街厂房改造为小型工坊和展览空间，保留既有街道尺度。", "生产入口与展示界面",
     "如何利用既有门窗节奏组织参观、生产和装卸三类入口？",
     "克雷格尔风车厂", "内布拉斯加城", "工厂南立面", "美国历史工程档案 HAER NEB,66-NEBCI,6-2",
     "在立面照片上标出三处门与人行道的关系。分别提出装卸、接待、展示的假设，用测绘平面核查净宽和设备搬运路径。"),
]


def install(studio):
    """Add only absent examples. Never reset user edits or re-add dismissed cases."""
    from .service import save
    sources = json.loads((ASSETS / "sources.json").read_text("utf8"))
    for key, title, category, kind, brief, topic, question, ref, city, caption, credit, exercise in STUDIES:
        gid = "atlas" + key
        if gid in studio.designs and studio.designs[gid].get("exampleReady"):
            continue
        if gid not in studio.designs:
            studio.designs[gid] = dict(id=gid, name="示例 · "+title, kind=kind, brief=brief, category=category)
            save(studio.registry, studio.designs)
        rows = [(key+".jpg", "实景", caption)]
        if key == "robie":
            rows += [("plan.png", "平面", "二层平面 · HABS 1962 · 2/10"),
                     ("window.png", "其他", "二层窗扇详图 · HABS 1963 · 9/14")]
        if not any(p["design"] == gid for p in studio.projects.values()):
            p = studio.prepare(ws.create(dict(name=topic, question=question)))
            p["design"] = gid
            files = []
            for filename, label, name in rows:
                body = (ASSETS / filename).read_bytes()
                token = uuid4().hex
                url = f'/images/{p["id"]}/{token}.{local_images.image_type(body)}'
                media = dict(id=token, kind=label, caption=name, credit=credit, local=True,
                             url=url, preview=url, original=sources[filename])
                files.append((media, body))
            cid = ws.change(p, "add", dict(name=ref, city=city, category=kind, save=True,
                            url=sources[rows[0][0]], label=ref+" · 公开档案", locator=credit,
                            excerpt=exercise, kind="图件"), local_media=[m for m, _ in files])
            ws.find(p, cid)["memo"] = exercise
            with local_images.store(studio.root / p["id"], files):
                studio.commit(p)
        if not studio.designs[gid].get("files"):
            links = "\n".join(name+"\n"+sources[f]+"\n" for f, _, name in rows)
            text = (f"{title}　｜　前期调研提纲\n{category} · {kind} · 虚构设计委托\n\n"
                    f"场地和目标\n{brief}\n\n{topic}\n{question}\n\n参考案例　{ref} / {city}\n"
                    f"{exercise}\n\n建议交付\n一张标有出处的分析草图，一段可迁移的做法和一条待核实的问题。"
                    f"\n\n图件来源　{credit}\n{links}")
            portfolio.store(studio, gid, title+" · 调研提纲.txt", text.encode("utf-8"))
        studio.designs[gid]["exampleReady"] = True
        save(studio.registry, studio.designs)
