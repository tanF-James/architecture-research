"""Local, single-writer source monitor. A source change and its evidence commit together."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import Lock
import time
from urllib.parse import urlsplit

from analysis_engine import analyze, extract
from source_reader import read_source


def nonempty(value):
    return isinstance(value, str) and value.strip()


def document_path(root, location):
    path = Path(location)
    if path.anchor or ".." in path.parts or ":" in location or path.parts[:1] != ("inbox",):
        raise ValueError("本地文件应放在项目的 inbox 目录内")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root / "inbox"):
        raise ValueError("本地文件超出了 inbox 目录")
    return resolved


def load_config(root):
    demo = not (root / "watch.json").exists()
    config = json.loads((root / ("demo.json" if demo else "watch.json")).read_text("utf-8-sig"))
    if not isinstance(config, dict) or not nonempty(config.get("project")):
        raise ValueError("请填写项目名称 project")
    dims = config.get("dimensions")
    if not isinstance(dims, dict) or not dims or "其他变化" in dims or not all(
        nonempty(k) and isinstance(v, list) and v and all(map(nonempty, v))
        for k, v in dims.items()
    ):
        raise ValueError("每个维度需要名称和关键词列表，其他变化为保留名称")
    sources = config.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("至少需要一个来源")
    seen = set()
    for s in sources:
        if not isinstance(s, dict) or not all(nonempty(s.get(k)) for k in ("id", "product", "label", "kind")):
            raise ValueError("每个来源需要 id、product、label、kind")
        if s["id"] in seen:
            raise ValueError(f"来源 id 重复 {s['id']}")
        seen.add(s["id"])
        if type(s.get("every_minutes")) is not int or not 1 <= s["every_minutes"] <= 10080:
            raise ValueError("every_minutes 应为 1 至 10080 的整数")
        if demo:
            if s["kind"] != "demo" or len(s.get("revisions", [])) < 2:
                raise ValueError("演示来源需包含多个版本")
        else:
            if not nonempty(s.get("location")) or not all(
                nonempty(s[k]) for k in ("start", "end") if k in s
            ):
                raise ValueError("请检查来源位置和可选的正文范围")
            if s["kind"] == "file":
                document_path(root, s["location"])
            elif s["kind"] == "web":
                url = urlsplit(s["location"])
                if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None:
                    raise ValueError("请使用无需登录的公开网页")
            else:
                raise ValueError("实际来源只支持 web 或 file")
        # Changes to scope reset the baseline. Cosmetic labels and cadence do not.
        identity = [s.get(k) for k in ("id", "product", "kind", "location", "start", "end")]
        s["key"] = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    return demo, config


SCHEMA = """
CREATE TABLE IF NOT EXISTS status (
  source TEXT PRIMARY KEY, checked REAL, success REAL, changed REAL,
  latest INTEGER, etag TEXT, modified TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS snapshot (
  id INTEGER PRIMARY KEY, source TEXT NOT NULL, captured REAL NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS event (
  id INTEGER PRIMARY KEY, source TEXT NOT NULL, detected REAL NOT NULL,
  dimension TEXT NOT NULL, removed TEXT NOT NULL, added TEXT NOT NULL,
  old_id INTEGER NOT NULL REFERENCES snapshot, new_id INTEGER NOT NULL REFERENCES snapshot,
  reviewed INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS by_source ON event(source, detected);
"""


class Monitor:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.demo, config = load_config(self.root)
        self.project = config["project"]
        self.dims = config["dimensions"]
        self.sources = {s["key"]: s for s in config["sources"]}
        directory = self.root / ".state"
        directory.mkdir(exist_ok=True)
        self.database = directory / ("demo.sqlite3" if self.demo else "watch.sqlite3")
        self.scanning = Lock()
        with self.connect() as db:
            db.executescript(SCHEMA)
            for idx, (key, s) in enumerate(self.sources.items()):
                db.execute("INSERT OR IGNORE INTO status(source) VALUES (?)", (key,))
                old = self.previous(db, key)
                if self.demo and not old["latest"]:
                    now = time.time()
                    for i, age in enumerate([7 * 86400, 900 + idx * 26500]):
                        self.record(db, key, self.previous(db, key), {"text": s["revisions"][i]}, now - age)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.database)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def previous(db, key):
        return dict(db.execute("""
          SELECT status.*, body AS text FROM status
          LEFT JOIN snapshot ON latest=snapshot.id WHERE status.source=?
        """, (key,)).fetchone())

    def read(self, s, old, simulate):
        if self.demo:
            text = old["text"]
            if simulate:
                versions = s["revisions"]
                text = versions[1] if text == versions[-1] else versions[-1]
            return {"text": text}
        if s["kind"] == "file":
            s = dict(s, location=str(document_path(self.root, s["location"])))
        return read_source(s, old)

    def record(self, db, key, old, result, now):
        latest, changed = old["latest"], old["changed"]
        if result is None:  # HTTP 304
            result = old
        if result["text"] != old["text"]:
            latest = db.execute("INSERT INTO snapshot(source,captured,body) VALUES (?,?,?)",
                                (key, now, result["text"])).lastrowid
            for item in analyze(old["text"], result["text"], self.dims):
                changed = now
                db.execute("""
                    INSERT INTO event(source,detected,dimension,removed,added,old_id,new_id)
                    VALUES (?,?,?,?,?,?,?)
                """, (key, now, item["dimension"], item["before"], item["after"], old["latest"], latest))
        db.execute("""UPDATE status SET checked=?, success=?, changed=?, latest=?,
                   etag=?, modified=?, error=NULL WHERE source=?""",
                   (now, now, changed, latest, result.get("etag"), result.get("modified"), key))

    def scan(self, *, force=False, simulate=False, on_commit=None):
        """One pass, in source order. A delayed pass checks overdue sources only once."""
        if simulate and not self.demo:
            raise ValueError("仅演示模式支持模拟")
        if not self.scanning.acquire(blocking=False):
            return None
        count = 0
        try:
            for key, s in self.sources.items():
                if simulate and s["id"] != "arc-tech":
                    continue
                with self.connect() as db:
                    last = db.execute("SELECT checked FROM status WHERE source=?", (key,)).fetchone()[0]
                    if not (force or simulate) and last and time.time() < last + s["every_minutes"] * 60:
                        continue
                    old = self.previous(db, key)
                    count += 1
                    try:
                        result = self.read(s, old, simulate)
                    except Exception as exc:
                        message = str(exc)[:320] or type(exc).__name__
                        db.execute("UPDATE status SET checked=?, error=? WHERE source=?",
                                   (time.time(), message, key))
                    else:
                        self.record(db, key, old, result, time.time())
                if on_commit:
                    on_commit()
        finally:
            self.scanning.release()
        return count

    def review(self, event_id, reviewed):
        with self.connect() as db:
            row = db.execute("SELECT source FROM event WHERE id=?", (event_id,)).fetchone()
            if not row or row["source"] not in self.sources:
                return False
            db.execute("UPDATE event SET reviewed=? WHERE id=?", (int(reviewed), event_id))
            return True

    def evidence(self, version):
        with self.connect() as db:
            row = db.execute("SELECT * FROM snapshot WHERE id=?", (version,)).fetchone()
            if row and row["source"] in self.sources:
                return dict(row)

    def state(self):
        sources = []
        with self.connect() as db:
            db.execute("BEGIN")
            for key, s in self.sources.items():
                old = self.previous(db, key)
                item = {k: s.get(k) for k in ("key", "product", "label", "kind", "every_minutes", "location")}
                item.update({k: old[k] for k in ("checked", "success", "changed", "latest", "error")})
                item["fields"] = extract(old["text"] or "", self.dims)
                item["due"] = old["checked"] + s["every_minutes"] * 60 if old["checked"] else None
                sources.append(item)
            params = tuple(self.sources)
            where = "source IN (" + ",".join("?" for _ in params) + ")"
            events = [dict(e) for e in db.execute(
                f"SELECT * FROM event WHERE {where} ORDER BY detected DESC, id DESC LIMIT 201", params)]
        return {"project": self.project, "demo": self.demo, "dimensions": list(self.dims),
                "sources": sources, "events": events[:200], "truncated": len(events) > 200}
