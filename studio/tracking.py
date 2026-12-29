"""Translate topic sources into the standalone change monitor's file format."""
from monitor import Monitor
from .records import sources
from .storage import save, write


DIMENSIONS = {
    "出入动线": ["入口", "通道", "门厅", "路线", "流线", "通行", "entrance", "access", "eingang"],
    "开放条件": ["开放", "闭馆", "门禁", "借书证", "时段", "关闭", "open", "hours", "closed", "öffnungs"],
    "空间布局": ["空间", "自习", "庭院", "阅览", "活动室", "球场", "room", "court", "hall"],
    "医疗流线": ["医护", "患者", "门诊", "急诊", "救护车", "医患", "ambulance", "patient"],
    "前场与到达": ["前广场", "前庭", "落客", "门廊", "开敞", "前厅", "forecourt", "plaza"],
}


def configure(folder, p):
    config = []
    for _, s in sources(p):
        if not s.get("ever"):
            continue
        location = s["url"]
        if not location:
            location = f'inbox/{s["id"]}.txt'
            (folder / "inbox").mkdir(exist_ok=True)
            write(folder / location, s["excerpt"])
        # Validity dates and web extraction markers have different meanings.
        bounds = {k: s[field] for k, field in (("start", "afterText"), ("end", "beforeText")) if s.get(field)}
        config.append(dict(id=s["id"], product=s["id"], label=s["label"], kind="web" if s["url"] else "file",
                           location=location, every_minutes=1440, **bounds))
    if config:
        save(folder / "watch.json", dict(project=p["name"], dimensions=DIMENSIONS, sources=config))
        return Monitor(folder)


def enabled_sources(topic):
    return {s["id"] for _, s in sources(topic) if s.get("track")}


def due(monitor, topic, now):
    enabled = enabled_sources(topic)
    return bool(monitor and enabled and any(
        row["product"] in enabled and (not row["due"] or row["due"] <= now)
        for row in monitor.state()["sources"]))


def snapshot(monitor, topic, only=None):
    """Take a private scan configuration before releasing the document lock."""
    enabled = enabled_sources(topic)
    subset = Monitor(monitor.root)
    subset.sources = {k: s for k, s in subset.sources.items()
                      if s["id"] in enabled and (not only or only == s["id"])}
    return subset
