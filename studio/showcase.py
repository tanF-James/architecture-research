"""A separate, editable example workspace. Each summary cites its publishing article."""
from . import memory, workspace as ws
from .service import save


def seed(studio):
    hospital = memory.design(dict(name="示例 · 南区综合医院", kind="医院"))
    hotel = memory.design(dict(name="示例 · 湖滨宾馆", kind="宾馆"))
    museum = memory.design(dict(name="示例 · 滨水博物馆", kind="博物馆"))
    for group in (hospital, hotel, museum):
        studio.designs[group["id"]] = group
    save(studio.registry, studio.designs)

    def topic(group, name, question):
        p = studio.prepare(ws.create(dict(name=name, question=question)))
        p["design"] = group["id"]
        ws.include_index(p, group["kind"])
        return p

    def collect(p, name, **fields):
        c = next(c for c in p["cases"] if c["name"] == name)
        s = c["sources"][0]
        for field in ("route", "summary", "access"):
            if fields.get(field):
                fields[field + "Ref"] = s["id"]
        ws.change(p, "edit", dict(id=c["id"], **fields))
        p["library"].append(c["id"])
        return c

    p = topic(hospital, "医院流线分析", "医生、病人、救护车与紧急逃生四类路径，哪些能从资料中确认？")
    collect(p, "纳尔逊·曼德拉儿童医院", route="六个专科翼以中央街道联系。报道提到三处主要交汇点和楼层分流。",
            gap="先标出各层交通核心，再核对医护与患者的分流依据。")
    collect(p, "南京鼓楼医院", city="南京", summary="扩建包含门诊、急诊与住院等功能，庭院和采光井分布在不同尺度的空间中。",
            gap="从首层平面定位门诊入口，核查去往上层诊区的路径。")
    collect(p, "山东大学齐鲁医院急诊综合楼", city="济南",
            route="设计方说明中，救护车从文化西路侧的专用入口到达，出租车在较低的趵突泉南路侧落客。两侧利用了场地高差。",
            gap="目前只有到达说明。还需楼层图与专项资料核查医护路径、患者路径和疏散安排。")
    ws.change(p, "journal", dict(text="救护车与日常落客可先对照齐鲁医院的双首层。医生和患者是否共用走廊、紧急逃生路径是否连续，现有记录不足以判断。"))
    studio.commit(p)

    p = topic(hospital, "候诊与庭院", "在候诊空间怎样引入庭院和自然光？")
    collect(p, "南京鼓楼医院", city="南京", gap="将平面庭院位置与剖面的采光井上下对应，核实候诊座位能看到哪些绿化。")
    studio.commit(p)

    p = topic(hotel, "落客前庭与大堂", "从入口前场到门厅，如何让人感到开敞？")
    c = collect(p, "汤山云夕博物纪温泉酒店", architect="张雷联合建筑事务所",
                route="报道描述从前广场下行，经水景进入圆形前厅，再沿台阶上行至大堂，视线重新展开。",
                interpretation="可对照前厅与大堂之间的明暗、方向和高差，检验开阔感是否来自前后空间的变化。",
                gap="核对剖面、实际尺寸与无障碍路径。")
    m = next(m for m in c["sources"][0]["media"] if m["kind"] == "剖面")
    ws.change(p, "observe", dict(id=c["id"], media=m["id"], level="仅有链接",
                                text="待读图。对照入口广场、前厅与大堂的标高变化，核实剖切线方向。"))
    collect(p, "卡门凯悦度假酒店", gap="核对总入口、广场与下方宴会厅的位置关系。")
    studio.commit(p)
    prior = p["id"]

    p = topic(museum, "前广场与入馆", "如何让参观者从城市广场自然抵达展厅？")
    collect(p, "招商局历史博物馆及微波山公园", architect="都市实践", city="深圳",
            route="参观叙事始于山脚广场，主入口与门厅位于半地下层。建筑外另有公共游览路径。",
            gap="对照总平面和剖面，核实室外步道与室内入口之间的标高关系。")
    collect(p, "香港故宫文化博物馆", city="香港", gap="从地面层、底层和入口层图纸确认访客到达顺序。")
    p["references"] = [prior]
    ws.change(p, "journal", dict(text="可借鉴宾馆课题的视线分析方法。博物馆还要另查团体入馆、安检排队与闭馆后的广场使用。"))
    studio.commit(p)
