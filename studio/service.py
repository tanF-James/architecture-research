"""One local writer. Discovery never holds the document lock during network I/O."""
from copy import deepcopy
import os
from pathlib import Path
import threading
import time

from .storage import ProjectStore
from . import guides, inbox, local_images, memory, workspace as ws
from .export import archive
from .jobs import ResearchJobs
from .models import Models
from . import catalog, portfolio, folder_sync, tracking, workbench


class Studio:
    def __init__(self, folder, showcase=False):
        self.store = ProjectStore(folder)
        self.root = self.store.root
        self.showcase = showcase
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.models = Models()
        self.offline = self.store.offline()
        self.designs = {**memory.default_designs(), **self.store.designs()}
        self.projects, self.monitors = {}, {}
        self.jobs = ResearchJobs(lock=self.lock, projects=self.projects, monitors=self.monitors, commit=self.commit)
        for p in self.store.topics():
            self.prepare(p)
            self.projects[p["id"]] = p
            self.monitors[p["id"]] = tracking.configure(self.store.folder(p["id"]), p)
        if not self.projects and showcase:
            from .showcase import seed
            seed(self)
        elif not self.projects:
            self.commit(self.prepare(ws.create(dict(name="图书馆的夜间开放",
                                       question="主馆闭馆后，读者如何独立进入自习区？"), demo=True)))

    @property
    def running(self):
        return self.jobs.running

    def prepare(self, p):
        return ws.prepare(p, self.designs)

    def group_for(self, data):
        key = data.get("design") or memory.UNFILED
        if key not in self.designs:
            raise ValueError("未找到项目")
        return key

    def commit_designs(self, updated):
        self.store.save_designs(updated)
        self.designs = updated

    def set_offline(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("请选择网络模式")
        if enabled and self.running:
            raise ValueError("请等正在进行的检索或复查结束再切换")
        self.store.save_offline(enabled)
        self.offline = enabled

    def commit(self, p, rebuild=False):
        pid = p["id"]
        folder = self.store.folder(pid)
        folder.mkdir(exist_ok=True)
        monitor = self.monitors.get(pid)
        if rebuild or pid not in self.monitors:
            monitor = tracking.configure(folder, p)
        self.store.save_topic(p)
        self.monitors[pid] = monitor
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
                        error=self.jobs.failures.get(pid, ""), brave=catalog.brave_enabled(),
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

    def add_document(self, data, body):
        with self.lock:
            pid = data["project"]
            if pid not in self.projects:
                raise ValueError("请先选择课题")
            portfolio.store(self, data["design"], data["name"], body)
            return self.state(pid)

    def initialize_desktop(self):
        """Only called on startup for a standalone installed library."""
        from .examples import install
        if not self.store.preferences.exists():
            self.set_offline(True)
        install(self)

    def request_stop(self, stop):
        with self.lock:
            if self.running:
                raise ValueError("仍有课题正在检查，完成后再停止服务")
            stop()

    def read_image(self, url):
        return local_images.read(self, url)

    def read_document(self, url):
        with self.lock:
            record = portfolio.document(self, url)
        if record:
            info, path = record
            return info["name"], portfolio.MIME.get(info["ext"]), path.read_bytes()

    def scan_folder(self):
        return folder_sync.scan(self)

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
                return self.scan_folder()
            info = folder_sync.status(self)
            directory = Path(info["root"])
            if (not info["enabled"] or not directory.is_dir() or directory.resolve() != directory
                    or directory.parent != self.root or not hasattr(os, "startfile")):
                raise ValueError("请先启用同步，并在资源管理器中查看投放目录")
            os.startfile(str(directory))
            return info
        if action == "export":
            return archive(self.state(data["project"]), data.get("ids"))
        if action in ("lookup", "lookupTopics", "outputCatalog", "saveReport", "generate"):
            with self.lock:
                if action == "lookup":
                    return workbench.lookup(self, data)
                if action == "lookupTopics":
                    return workbench.lookup_topics(self, data)
                if action == "outputCatalog":
                    return dict(topics=workbench.catalog(self))
                return workbench.produce(self, data, save=action == "saveReport")
        if self.offline and action in ("answer", "planAI", "drawings"):
            raise ValueError("当前处于离线模式，请先在本地资料中恢复联网")
        if action in ("recall", "answer", "planAI"):
            return self.model_or_recall(data)
        if action == "drawings":
            selected = self.jobs.drawings(data)
            return dict(self.state(data["project"]), selected=selected)
        with self.lock:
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
                self.set_offline(data.get("enabled"))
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
                selected = self._edit_design(data)
                return dict(self.state(pid), selected=selected)
            if action == "preview":
                words = ws.queries(data)
                return dict(plans={src: catalog.lookup(src, words) for src in catalog.ROLES})
            if action in ("search", "scan", "both", "track", "revise", "add", "project", "unsubscribe") and pid in self.running:
                raise ValueError("本课题正在检查，请稍后再试")
            if action in ("search", "scan", "both"):
                self.jobs.request(pid, data)
                return dict(self.state(pid), selected="")
            return self._edit_topic(pid, action, data, files)

    def _edit_design(self, data):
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
        self.commit_designs(updated)
        return group["id"]

    def _edit_topic(self, pid, action, data, files):
        """Apply a local edit to a copy. The caller holds the writer lock."""
        p = deepcopy(self.projects[pid])
        selected = ""
        if action == "reference":
            other = data["id"]
            if other not in self.projects or other == pid:
                raise ValueError("请选择当前课题以外的历史研究")
            if other in p["references"]:
                p["references"].remove(other)
            else:
                p["references"].append(other)
            self.commit(p)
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
                self.jobs.scan(pid, True, only=sid)
            elif action == "track" and data.get("enabled") is True:
                self.jobs.start(pid, [], True, True, only=data["id"])
        return dict(self.state(pid), selected=selected)

    def tick(self):
        with self.lock:
            now = time.time()
            for pid in list(self.projects):
                inbox.consume(self, pid)
                if not self.offline:
                    self.jobs.schedule(pid, now)
