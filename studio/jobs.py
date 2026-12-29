"""Background search and source checks. Commit against the latest saved topic."""
from copy import deepcopy
import threading
import time
import traceback

from . import batches, catalog, discovery, media, publishers, tracking, workspace as ws


WEEK = 7 * 24 * 60 * 60


class ResearchJobs:
    def __init__(self, *, lock, projects, monitors, commit):
        self.lock = lock
        self.projects = projects
        self.monitors = monitors
        self.commit = commit
        self.running = {}
        self.failures = {}

    def request(self, pid, data):
        """Called by the writer under its lock after checking offline and busy state."""
        action = data["action"]
        p = deepcopy(self.projects[pid])
        if action == "search":
            batches.check(p, data)
            words = ws.queries(data)
            sites = data.get("sites", [])
            if not isinstance(sites, list) or len(sites) > 3 or any(s not in catalog.ROLES for s in sites):
                raise ValueError("检索来源无效")
            batches.touch(p, p["activeBatch"])
            if data.get("subscribe") is True:
                p.update(subscription=words, subscriptionSites=sites, nextRun=time.time() + WEEK, paused=False)
            self.commit(p)
            self.start(pid, words, False, True, sites=sites, batch=p["activeBatch"])
        elif action in ("scan", "both"):
            words = p["subscription"] if action == "both" else []
            if not words and not any(s.get("track") for _, s in ws.sources(p)):
                raise ValueError("请先在案例详情里启用网页复查，或添加本地文字")
            self.start(pid, words, True, True)

    def schedule(self, pid, now):
        p = self.projects[pid]
        if p["paused"] or pid in self.running:
            return
        words = p["subscription"] if now >= p["nextRun"] else []
        scan = tracking.due(self.monitors[pid], p, now)
        if words or scan:
            self.start(pid, words, scan)

    def scan(self, pid, force=False, only=None):
        with self.lock:
            m = self.monitors[pid]
            if not m:
                return
            subset = tracking.snapshot(m, self.projects[pid], only)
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
                    with self.lock:
                        known = ws.known(self.projects[pid])
                    publishers.refresh_new(response, known, words)
                else:
                    response = discovery.search(words, limit=20)
                with self.lock:
                    p = deepcopy(self.projects[pid])
                    subscribed = words == p["subscription"] and sites == p.get("subscriptionSites", [])
                    if subscribed:
                        p["nextRun"] = time.time() + WEEK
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

    def drawings(self, data):
        pid = data.get("project")
        with self.lock:
            if pid not in self.projects:
                raise ValueError("未找到课题")
            _, source = ws.source(self.projects[pid], data["id"])
            if not media.article(source["url"]):
                raise ValueError("仅支持三家建筑专业网站的项目原文")
        images, error = publishers.inspect(source["url"])
        with self.lock:
            p = deepcopy(self.projects[pid])
            c, s = ws.source(p, data["id"])
            prior = {m["id"]: m for m in s.get("media", [])}
            prior.update({m["id"]: m for m in images})
            s.update(media=list(prior.values()), mediaError=error, mediaChecked=time.time())
            self.commit(p)
            return c["parent"] or c["id"]
