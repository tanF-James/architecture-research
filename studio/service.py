"""One local writer. Discovery never holds the document lock during network I/O."""
from copy import deepcopy
import json
import os
from pathlib import Path
import threading
import time
import traceback

from monitor import Monitor
from . import batches, discovery, workspace as ws, publishers, plates, memory, guides, inbox, local_images
from .models import Models
from . import portfolio, folder_sync, workbench


DIMENSIONS = {
    "出入动线": ["入口", "通道", "门厅", "路线", "流线", "通行", "entrance", "access", "eingang"],
    "开放条件": ["开放", "闭馆", "门禁", "借书证", "时段", "关闭", "open", "hours", "closed", "öffnungs"],
    "空间布局": ["空间", "自习", "庭院", "阅览", "活动室", "球场", "room", "court", "hall"],
    "医疗流线": ["医护", "患者", "门诊", "急诊", "救护车", "医患", "ambulance", "patient"],
    "前场与到达": ["前广场", "前庭", "落客", "门廊", "开敞", "前厅", "forecourt", "plaza"],
}


def write(path, content):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(content, "utf-8")
    tmp.replace(path)


def save(path, data):
    write(path, json.dumps(data, ensure_ascii=False, indent=2))


def configure(folder, p):
    config = []
    for _, s in ws.sources(p):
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


class Studio:
    def __init__(self, folder, showcase=False):
        self.root = Path(folder).resolve()
        self.showcase = showcase
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.models = Models()
        self.registry = self.root / "designs.json"
        self.preferences = self.root / "preferences.json"
        self.offline = (self.preferences.is_file() and
                        json.loads(self.preferences.read_text("utf8")).get("offline") is True)
        self.designs = memory.default_designs()
        if self.registry.is_file():
            self.designs.update(json.loads(self.registry.read_text("utf8")))
        self.projects, self.monitors, self.running, self.failures = {}, {}, {}, {}
        for file in self.root.glob("*/project.json"):
            p = json.loads(file.read_text("utf-8"))
            if p["id"] != file.parent.name:
                raise ValueError("课题目录与编号不一致")
            self.prepare(p)
            self.projects[p["id"]] = p
            self.monitors[p["id"]] = configure(file.parent, p)
        if not self.projects and showcase:
            from .showcase import seed
            seed(self)
        elif not self.projects:
            self.commit(self.prepare(ws.create(dict(name="图书馆的夜间开放",
                                       question="主馆闭馆后，读者如何独立进入自习区？"), demo=True)))

    def prepare(self, p):
        # Older versions called each topic a project. Keep its ID, folder and history.
        p.setdefault("design", memory.group(p))
        p.setdefault("journal", [])
        p.setdefault("references", [])
        p.setdefault("observations", {})
        batches.prepare(p)
        if p["design"] not in self.designs:
            p["design"] = memory.UNFILED
        publishers.enrich(p, ws.entry)
        return p

    def group_for(self, data):
        key = data.get("design") or memory.UNFILED
        if key not in self.designs:
            raise ValueError("未找到项目")
        return key

    def commit(self, p, rebuild=False):
        pid = p["id"]
        folder = self.root / pid
        folder.mkdir(exist_ok=True)
        if rebuild or pid not in self.monitors:
            self.monitors[pid] = configure(folder, p)
        save(folder / "project.json", p)
        self.projects[pid] = p

    def state(self, pid=None):
        with self.lock:
            listing = [dict(id=p["id"], name=p["name"], demo=p["demo"], design=p["design"],
                            question=p["question"], saved=len(p["library"]))
                       for p in sorted(self.projects.values(), key=lambda x: x["created"])]
            pid = pid or listing[0]["id"]
            if pid not in self.projects:
                raise ValueError("课题不存在")
            inbox.consume(self, pid)
            p = self.projects[pid]
            m = self.monitors[pid]
            history = m.state() if m else dict(sources=[], events=[])
            result = ws.results(p, self.designs[p["design"]]["kind"])
            if self.showcase:
                guide = guides.for_topic(p, self.projects, self.designs)
                if guide:
                    result["guide"] = guide
            designs, images = portfolio.inventory(self)
            return dict(project=p, projects=listing, history=history, busy=self.running.get(pid, ""), showcase=self.showcase,
                        designs=designs, model=self.models.info(), offline=self.offline, root=str(self.root),
                        categories=portfolio.CATEGORIES, localImages=images, intake=folder_sync.status(self),
                        error=self.failures.get(pid, ""), brave=bool(os.getenv("BRAVE_SEARCH_API_KEY")),
                        **result)

    def model_or_recall(self, data):
        action = data["action"]
        with self.lock:
            pid = data.get("project")
            if pid not in self.projects:
                raise ValueError("请先选择课题")
            p = self.projects[pid]
            if action == "planAI":
                context = dict(question=p["question"], focus=p["focus"], kind=self.designs[p["design"]]["kind"],
                               seeds=[dict(name=c["name"], tags=c["tags"]) for c in ws.inputs(p)[2][:5]])
                if context != data.get("context"):
                    raise ValueError("课题已变化，请重新打开联网检索并核对内容")
            else:
                query = ws.value(data, "query", 800, True)
                hits = memory.recall(self.projects, self.designs, data)
                context = memory.context(hits)
                if action == "recall":
                    return dict(hits=hits, context=context)
                if context != data.get("context"):
                    raise ValueError("资料已变化，请重新检索后核对引用")
        # Models may be slow. Do not hold the writer lock during inference.
        if action == "planAI":
            return dict(queries=self.models.plan(context))
        return dict(answer=self.models.answer(query, context))

    def drawings(self, data):
        pid = data.get("project")
        with self.lock:
            if pid not in self.projects:
                raise ValueError("未找到课题")
            _, source = ws.source(self.projects[pid], data["id"])
            if not plates.article(source["url"]):
                raise ValueError("仅支持三家建筑专业网站的项目原文")
        images, error = publishers.inspect(source["url"])
        with self.lock:
            p = deepcopy(self.projects[pid])
            c, s = ws.source(p, data["id"])
            prior = {m["id"]: m for m in s.get("media", [])}
            prior.update({m["id"]: m for m in images})
            s.update(media=list(prior.values()), mediaError=error, mediaChecked=time.time())
            self.commit(p)
            return dict(self.state(pid), selected=c["parent"] or c["id"])

    def add_document(self, data, body):
        with self.lock:
            pid = data["project"]
            if pid not in self.projects:
                raise ValueError("请先选择课题")
            portfolio.store(self, data["design"], data["name"], body)
            return self.state(pid)

    def action(self, data, *, files=()):
        action = data.get("action")
        if action == "openReportFolder":
            with self.lock:
                record = portfolio.document(self, f'/files/{data.get("design")}/{data.get("id")}')
                if not record or "report" not in record[0] or not hasattr(os, "startfile"):
                    raise ValueError("无法打开该成果，请检查文件位置")
                os.startfile(str(record[1].parent))
                return dict(opened=True)
        if action in ("scanFolder", "setFolder", "openFolder"):
            if data.get("project") not in self.projects:
                raise ValueError("请先选择课题")
            if action == "setFolder":
                return folder_sync.configure(self, data.get("enabled"))
            if action == "scanFolder":
                return folder_sync.scan(self)
            info = folder_sync.status(self)
            directory = Path(info["root"])
            if (not info["enabled"] or not directory.is_dir() or directory.resolve() != directory
                    or directory.parent != self.root or not hasattr(os, "startfile")):
                raise ValueError("请先启用同步，并在资源管理器中查看投放目录")
            os.startfile(str(directory))
            return info
        if action in ("lookup", "outputCatalog", "saveReport"):
            with self.lock:
                if action == "lookup":
                    return workbench.lookup(self, data)
                if action == "outputCatalog":
                    return dict(topics=workbench.catalog(self))
                return workbench.produce(self, data, save=True)
        if self.offline and data.get("action") in ("answer", "planAI", "drawings"):
            raise ValueError("当前处于离线模式，请先在本地资料中恢复联网")
        if data.get("action") in ("recall", "answer", "planAI"):
            return self.model_or_recall(data)
        if data.get("action") == "drawings":
            return self.drawings(data)
        with self.lock:
            action = data.get("action")
            pid = data.get("project")
            if action == "create":
                p = self.prepare(ws.create(data))
                p["design"] = self.group_for(data)
                ws.include_index(p, self.designs[p["design"]]["kind"])
                self.commit(p)
                return self.state(p["id"])
            if pid not in self.projects:
                raise ValueError("请先选择课题")
            if action == "offline":
                enabled = data.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("请选择网络模式")
                if enabled and self.running:
                    raise ValueError("请等正在进行的检索或复查结束再切换")
                save(self.preferences, {"offline": enabled})
                self.offline = enabled
                return self.state(pid)
            if self.offline and (action in ("search", "scan", "both") or
                                 (action == "track" and data.get("enabled"))):
                raise ValueError("当前处于离线模式，请先在本地资料中恢复联网")
            if action == "examples":
                from .examples import install
                install(self)
                return self.state(pid)
            if action == "configure":
                self.models.configure(data)
                return self.state(pid)
            if action == "design":
                group = memory.design(data)
                if data.get("category"):
                    if data["category"] not in portfolio.CATEGORIES:
                        raise ValueError("请选择项目类别")
                    group["category"] = data["category"]
                if data.get("id"):
                    key = data["id"]
                    if key not in self.designs or key in memory.default_designs():
                        raise ValueError("该分组无法编辑")
                    group = {**self.designs[key], **group, "id": key}
                    if data.get("category") == "":
                        group.pop("category", None)
                updated = {**self.designs, group["id"]: group}
                save(self.registry, updated)
                self.designs = updated
                return dict(self.state(pid), selected=group["id"])
            if action == "preview":
                words = ws.queries(data)
                return dict(plans={src: publishers.lookup(src, words) for src in publishers.ROLES})
            p = deepcopy(self.projects[pid])
            selected = ""
            if action in ("search", "scan", "both", "track", "revise", "add", "project", "unsubscribe") and pid in self.running:
                raise ValueError("本课题正在检查，请稍后再试")
            if action == "reference":
                other = data["id"]
                if other not in self.projects or other == pid:
                    raise ValueError("请选择当前课题以外的历史研究")
                if other in p["references"]:
                    p["references"].remove(other)
                else:
                    p["references"].append(other)
                self.commit(p)
            elif action == "search":
                batches.check(p, data)
                words = ws.queries(data)
                sites = data.get("sites", [])
                if not isinstance(sites, list) or len(sites)>3 or any(s not in publishers.ROLES for s in sites):
                    raise ValueError("检索来源无效")
                batches.touch(p, p["activeBatch"])
                if data.get("subscribe") is True:
                    p.update(subscription=words, subscriptionSites=sites, nextRun=time.time() + 604800, paused=False)
                self.commit(p)
                self.start(pid, words, False, True, sites=sites, batch=p["activeBatch"])
            elif action in ("scan", "both"):
                words = p["subscription"] if action == "both" else []
                if not words and not any(s.get("track") for _, s in ws.sources(p)):
                    raise ValueError("请先在案例详情里启用网页复查，或添加本地文字")
                self.start(pid, words, True, True)
            elif action == "evidence":
                m = self.monitors[pid]
                item = m.evidence(int(data["version"])) if m else None
                if not item:
                    raise ValueError("找不到原文快照")
                return item
            elif action == "review":
                event = str(int(data["event"]))
                choice = data.get("choice")
                if choice not in ("采纳", "保留原判", "忽略", "待核实"):
                    raise ValueError("请选择处理方式")
                note = ws.value(data, "note", 1000, choice == "采纳")
                decision = dict(choice=choice, note=note, at=time.time(), **ws.dates(data))
                m = self.monitors[pid]
                if not m or not m.review(int(event), choice != "待核实"):
                    raise ValueError("未找到变化记录")
                p["decisions"][event] = decision
                self.commit(p)
            else:
                if action == "project" and "design" in data:
                    p["design"] = self.group_for(data)
                selected = ws.change(p, action, data, local_media=[media for media, _ in files])
                if action == "project":
                    ws.include_index(p, self.designs[p["design"]]["kind"])
                with local_images.store(self.root / pid, files):
                    self.commit(p, rebuild=action in ("track", "revise", "add"))
                if action == "revise" or (action == "add" and ws.find(p, selected)["sources"][-1]["track"]):
                    sid = data["id"] if action == "revise" else ws.find(p, selected)["sources"][-1]["id"]
                    self.scan(pid, True, only=sid)
                elif action == "track" and data.get("enabled") is True:
                    self.start(pid, [], True, True, only=data["id"])
            return dict(self.state(pid), selected=selected)

    def scan(self, pid, force=False, only=None):
        with self.lock:
            m = self.monitors[pid]
            if not m:
                return
            enabled = {s["id"] for _, s in ws.sources(self.projects[pid]) if s.get("track")}
            subset = Monitor(m.root)
            subset.sources = {k: s for k, s in subset.sources.items()
                              if s["id"] in enabled and (not only or only == s["id"])}
        subset.scan(force=force)

    def start(self, pid, words, scan, force=False, only=None, sites=None, batch=None):
        if pid in self.running:
            return
        self.running[pid] = "正在检索公开资料" if words else "正在复查资料"
        self.failures.pop(pid, None)
        if sites is None:
            sites = self.projects[pid].get("subscriptionSites", [])
        threading.Thread(target=self.work, args=(pid, words, scan, force, only, sites),
                         kwargs={"batch": batch}, daemon=True).start()

    def work(self, pid, words, scan, force, only, sites, batch=None):
        try:
            if words:
                if sites:
                    response = publishers.search(words, sites)
                    publishers.refresh_new(response, ws.known(self.projects[pid]), words)
                else:
                    response = discovery.search(words, limit=20)
                with self.lock:
                    p = deepcopy(self.projects[pid])
                    subscribed = words == p["subscription"] and sites == p.get("subscriptionSites", [])
                    if subscribed:
                        p["nextRun"] = time.time() + 604800
                    ws.ingest(p, response, words, subscribed, batch)
                    self.commit(p)
            if scan:
                self.scan(pid, force, only)
        except Exception as exc:
            traceback.print_exc()
            with self.lock:
                self.failures[pid] = str(exc)[:240] or "检查失败，请重试"
        finally:
            with self.lock:
                self.running.pop(pid, None)

    def tick(self):
        with self.lock:
            now = time.time()
            for pid in list(self.projects):
                inbox.consume(self, pid)
                p = self.projects[pid]
                if self.offline or p["paused"] or pid in self.running:
                    continue
                words = p["subscription"] if now >= p["nextRun"] else []
                m = self.monitors[pid]
                enabled = {s["id"] for _, s in ws.sources(p) if s.get("track")}
                scan = m and enabled and any(
                    row["product"] in enabled and (not row["due"] or row["due"] <= now)
                    for row in m.state()["sources"])
                if words or scan:
                    self.start(pid, words, bool(scan))
