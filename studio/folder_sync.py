"""Opt-in, local-only image intake. The caller owns the polling schedule."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from tempfile import NamedTemporaryFile
from threading import Lock
import time
from typing import NamedTuple
from uuid import uuid4
from zlib import crc32

from . import local_images, workspace as ws
from .media import KINDS


_ROOT = "图件投放"
_SETTING = "folder-sync.json"
_LIMIT = 20 * local_images.MIB
_EXTENSIONS = {".jpg": "jpg", ".jpeg": "jpg", ".png": "png", ".webp": "webp"}


class _Seen(NamedTuple):
    signature: tuple
    digest: str = ""
    invalid: str = ""


def _report():
    return dict(imported=0, skipped=0, pending=0, missing=0, errors=[], errorCount=0,
                checked=0, cases=0)


def _check(info, *, directory=False):
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("不接收链接或重解析点")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("需要普通目录")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("仅接收普通文件，不接收硬链接")


def _directory(path, create=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if not create:
            raise
        path.mkdir()
        info = path.lstat()
    _check(info, directory=True)


def _signature(info):
    _check(info)
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _read(root, path, signature, limit=_LIMIT):
    # Check each ancestor before opening. A replacement between enumeration
    # and open must still match the exact file we observed, before any read.
    parent = root
    for name in path.parent.relative_to(root).parts:
        parent = parent / name
        _directory(parent)
    if _signature(path.lstat()) != signature:
        raise ValueError("文件已变化，等待下次扫描")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        # Windows can report birth time via lstat and change time via fstat.
        # Compare ctime only between measurements made by the same API.
        opened = _signature(os.fstat(stream.fileno()))
        if opened[:4] != signature[:4]:
            raise ValueError("文件已被替换，等待下次扫描")
        body = stream.read(min(limit, signature[2]) + 1)
        if len(body) > limit:
            raise ValueError("文件过大")
        if (len(body) != signature[2] or _signature(os.fstat(stream.fileno())) != opened
                or _signature(path.lstat()) != signature):
            raise ValueError("文件复制中，等待下次扫描")
    return body


class _Session:
    def __init__(self, enabled=False):
        self.enabled = enabled
        self.lock = Lock()
        self.cache = {}
        self.report = _report()


def _session(studio):
    # Called with studio.lock. A new setting replaces the session, invalidating
    # any copy in progress without waiting on the scanner from the UI thread.
    if not hasattr(studio, "_folder_sync_session"):
        state = _Session()
        path = studio.root / _SETTING
        try:
            data = json.loads(_read(studio.root, path, _signature(path.lstat()), 4096))
            if not isinstance(data, dict) or type(data.get("enabled")) is not bool:
                raise ValueError
            state.enabled = data["enabled"]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, RecursionError):
            state.report.update(errors=["投放设置不可读，已暂停。请检查 folder-sync.json"], errorCount=1)
        studio._folder_sync_session = state
    return studio._folder_sync_session


def status(studio):
    """Latest completed scan. Reading status never creates files or starts I/O on images."""
    with studio.lock:
        state = _session(studio)
        return dict(enabled=state.enabled, root=str(studio.root / _ROOT), busy=state.lock.locked(),
                    **deepcopy(state.report))


def configure(studio, enabled):
    """Persist the switch independently of offline mode. Enabling prepares the tree only."""
    if type(enabled) is not bool:
        raise ValueError("请选择是否启用图件投放")
    with studio.lock:
        state = _session(studio)
        path = studio.root / _SETTING
        if state.enabled != enabled:
            try:
                _check(path.lstat())
            except FileNotFoundError:
                pass
            tmp = NamedTemporaryFile(dir=studio.root, delete=False)
            target = Path(tmp.name)
            try:
                with tmp:
                    tmp.write(json.dumps(dict(enabled=enabled)).encode())
                target.replace(path)
            finally:
                target.unlink(missing_ok=True)
            studio._folder_sync_session = _Session(enabled)
    return _run(studio, prepare=True) if enabled else status(studio)


def scan(studio):
    """Run one incremental pass. Concurrent requests return the current status."""
    return _run(studio, prepare=False)


def _run(studio, prepare):
    with studio.lock:
        state = _session(studio)
        if not state.enabled or not state.lock.acquire(blocking=False):
            return status(studio)
    try:
        task = _Scan(studio, state)
        task.walk(prepare)
        with studio.lock:
            if not prepare:
                state.cache = task.cache
                task.report["checked"] = time.time()
            state.report = task.report
    finally:
        state.lock.release()
    return status(studio)


def _folder_name(name, key):
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", key):
        raise ValueError("目录编号无效")
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f.【】]', "_", name).strip()[:20] or "未命名"
    return f"{title}【{key}】"


def _storage(folder):
    _directory(folder)
    _check((folder / "project.json").lstat())
    try:
        _check((folder / "project.tmp").lstat())
    except FileNotFoundError:
        pass
    try:
        _directory(folder / "images")
    except FileNotFoundError:
        pass


def _media(pid, path, ext, digest):
    token = uuid4().hex
    url = f"/images/{pid}/{token}.{ext}"
    caption = " ".join(path.stem.split())[:240].encode("utf8", "replace").decode() or path.parent.name
    return dict(id=token, local=True, url=url, preview=url, kind=path.parent.name,
                caption=caption, credit="", folderSha256=digest)


def _complete(body, ext):
    """Validate container boundaries before automatic intake, without decoding pixels."""
    if local_images.image_type(body) != ext:
        return False
    if ext == "jpg":
        # Skip EXIF and other length-prefixed segments. A thumbnail inside an
        # incomplete copy may itself contain a start of scan and end marker.
        pos, frame = 2, False
        while pos + 4 <= len(body) and body[pos] == 0xFF:
            marker = body[pos + 1]
            if marker == 0xFF:
                pos += 1
                continue
            size = int.from_bytes(body[pos + 2:pos + 4], "big")
            pos += size + 2
            if size < 2 or pos >= len(body):
                return False
            if marker in (0xC0, 0xC1, 0xC2):
                frame = size >= 11
            if marker == 0xDA:
                return frame and size >= 8 and pos < len(body) - 2 and body.endswith(b"\xff\xd9")
        return False
    if ext == "png":
        pos, data = 8, False
        view = memoryview(body)
        while pos + 12 <= len(body):
            size = int.from_bytes(body[pos:pos + 4], "big")
            end = pos + size + 8
            if end + 4 > len(body) or crc32(view[pos + 4:end]) != int.from_bytes(body[end:end + 4], "big"):
                return False
            if body[pos + 4:pos + 8] == b"IDAT" and size:
                data = True
            pos = end + 4
        return data and pos == len(body)
    # WebP uses RIFF chunks with even-byte padding. VP8X alone is just a header.
    pos, data = 12, False
    while pos + 8 <= len(body):
        size = int.from_bytes(body[pos + 4:pos + 8], "little")
        if body[pos:pos + 4] in (b"VP8 ", b"VP8L", b"ANMF") and size >= 5:
            data = True
        pos += 8 + size + (size & 1)
    return data and pos == len(body)


class _Scan:
    def __init__(self, studio, state):
        self.studio, self.state = studio, state
        self.root = studio.root / _ROOT
        self.report = _report()
        self.cache = {}
        self.visited = set()
        self.present = set()

    def error(self, path, reason):
        if isinstance(reason, FileNotFoundError):
            self.report["missing"] += 1
            reason = "找不到文件或目录，已保留库内记录"
        elif isinstance(reason, OSError):
            reason = reason.strerror or "无法访问，请检查读写权限"
        self.report["errorCount"] += 1
        if len(self.report["errors"]) < 20:
            where = path.relative_to(self.studio.root)
            self.report["errors"].append(f"{where} · {reason}".encode("utf8", "replace").decode())

    def folders(self, parent, expected, *, kinds=False):
        # Directory labels may change. Only accept an unambiguous ID under
        # the correct parent from the current library, never a path from JSON.
        matched = {}
        try:
            paths = list(parent.iterdir())
        except OSError as exc:
            self.error(parent, exc)
            return
        for path in paths:
            suffix = re.search(r"【([a-z0-9_-]+)】\Z", path.name)
            key = path.name if kinds else suffix[1] if suffix else ""
            if not key or key not in expected:
                self.error(path, "未匹配当前投放目录，已忽略")
                continue
            matched.setdefault(key, []).append(path)
        for key, name in expected.items():
            paths = matched.get(key, [])
            if len(paths) > 1:
                self.error(paths[0], "同一编号对应多个目录，已跳过")
                continue
            path = parent
            try:
                path = paths[0] if paths else parent / (key if kinds else _folder_name(name, key))
                _directory(path, create=True)
            except (ValueError, OSError) as exc:
                self.error(path, exc)
                continue
            yield key, path

    def walk(self, prepare):
        with self.studio.lock:
            projects = self.studio.projects.copy()
            designs = self.studio.designs.copy()
        groups = {p["design"]: designs[p["design"]]["name"] for p in projects.values()}
        try:
            _directory(self.root, create=True)
            for gid, group in self.folders(self.root, groups):
                topics = {pid: p["name"] for pid, p in projects.items() if p["design"] == gid}
                for pid, topic in self.folders(group, topics):
                    p = projects[pid]
                    if not re.fullmatch("[0-9a-f]{16}", pid) or pid != p["id"]:
                        self.error(topic, "课题编号无效")
                        continue
                    cases = {c["id"]: c["name"] for c in p["cases"] if c["id"] in p["library"]
                             and not c["parent"] and not c.get("shelved")}
                    for cid, case in self.folders(topic, cases):
                        if self.state is not self.studio._folder_sync_session:
                            return
                        self.report["cases"] += 1
                        try:
                            kinds = list(self.folders(case, dict.fromkeys(KINDS), kinds=True))
                            if not prepare:
                                self.collect(gid, pid, cid, kinds)
                        except (ValueError, OSError) as exc:
                            self.error(case, exc)
        except (ValueError, OSError) as exc:
            self.error(self.root, exc)
        for path in self.state.cache.keys() - self.present:
            if path.parent in self.visited:
                self.error(path, FileNotFoundError())

    def incoming(self, kinds):
        for _, folder in kinds:
            try:
                paths = sorted(folder.iterdir())
            except OSError as exc:
                self.error(folder, exc)
                continue
            self.visited.add(folder)
            self.present.update(paths)
            for path in paths:
                self.report["skipped"] += 1
                try:
                    sig = _signature(path.lstat())
                    ext = _EXTENSIONS.get(path.suffix.lower())
                    if not ext:
                        raise ValueError("仅支持 JPG、PNG 和 WebP")
                    if not 0 < sig[2] <= _LIMIT:
                        raise ValueError("文件为空或大于 20 MB")
                    seen = self.state.cache.get(path)
                    if not seen or sig != seen.signature:
                        self.cache[path] = _Seen(sig)
                        self.report["pending"] += 1
                        self.report["skipped"] -= 1
                        continue
                    self.cache[path] = seen
                    if seen.invalid:
                        self.error(path, seen.invalid)
                        continue
                    yield path, ext, seen
                except (ValueError, OSError) as exc:
                    self.error(path, exc)

    def existing(self, p, cid, folder, need_hash):
        known = set()
        for case, source in ws.sources(p):
            if (case["parent"] or case["id"]) != cid:
                continue
            for media in source.get("media", []):
                if not media.get("local"):
                    continue
                match = local_images.IMAGE_URL.fullmatch(media["url"])
                if not match or match[1] != p["id"] or match[2] != media["id"]:
                    self.error(folder, "库图路径与编号不一致")
                    continue
                path = folder / "images" / f"{match[2]}.{match[3]}"
                digest = media.get("folderSha256")
                if digest:
                    known.add(digest)
                try:
                    sig = _signature(path.lstat())
                    if not digest and need_hash:
                        seen = self.state.cache.get(path)
                        if not seen or seen.signature != sig:
                            seen = _Seen(sig, sha256(_read(self.studio.root, path, sig)).hexdigest())
                        known.add(seen.digest)
                        self.cache[path] = seen
                except (OSError, ValueError) as exc:
                    self.error(path, exc)
        return known

    def collect(self, gid, pid, cid, kinds):
        with self.studio.lock:
            p = self.studio.projects.get(pid)
            if not p or p["design"] != gid or cid not in p["library"] or ws.find(p, cid)["parent"]:
                raise ValueError("课题或正式案例已变更，已停止投放")
        folder = self.studio.root / pid
        _storage(folder)
        ready = list(self.incoming(kinds))
        known = self.existing(p, cid, folder, bool(ready))
        files, size = [], 0
        for path, ext, seen in ready:
            if self.state is not self.studio._folder_sync_session:
                return
            if seen.digest in known:
                continue
            try:
                body = _read(self.studio.root, path, seen.signature)
            except (ValueError, OSError) as exc:
                self.error(path, exc)
                continue
            try:
                if not _complete(body, ext):
                    raise ValueError("图件内容不完整或与扩展名不符")
            except ValueError as exc:
                self.cache[path] = _Seen(seen.signature, invalid=str(exc))
                self.error(path, exc)
                continue
            digest = sha256(body).hexdigest()
            self.cache[path] = _Seen(seen.signature, digest)
            if digest in known:
                continue
            if files and (len(files) == 20 or size + len(body) > 60 * local_images.MIB):
                p = self.commit(p, cid, folder, files)
                files, size = [], 0
            known.add(digest)
            files.append((_media(pid, path, ext, digest), body))
            size += len(body)
        if files:
            self.commit(p, cid, folder, files)

    def commit(self, original, cid, folder, files):
        # Project documents are copy-on-write. Never overwrite edits made
        # while scanning. An unsuccessful batch is retried on the next pass.
        p = deepcopy(original)
        ws.add(p, dict(id=cid, label=f"目录投放 · {len(files)} 张"),
               local_media=[media for media, _ in files])
        _storage(folder)
        with local_images.store(folder, files):
            with self.studio.lock:
                if (self.studio.projects.get(p["id"]) is not original
                        or self.state is not _session(self.studio)):
                    raise ValueError("投放设置或课题已变化，已取消本批")
                self.studio.commit(p)
        self.report["imported"] += len(files)
        self.report["skipped"] -= len(files)
        return p
