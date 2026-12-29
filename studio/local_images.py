"""Original image files stay in the topic directory, separate from its JSON state."""
from contextlib import contextmanager
import json
import re
from uuid import uuid4

from . import records
from .media import KINDS


MIB = 1024 * 1024
MAX_HEADER = 200000
MIME = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
IMAGE_URL = re.compile(r"/images/([0-9a-f]{16})/([0-9a-f]{32})\.(png|jpg|webp)")


def image_type(body):
    # Previews are decoded by the browser. Do not trust extensions or client MIME.
    if (body.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") and b"IDAT" in body
            and body.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")):
        return "png"
    if (body.startswith(b"\xff\xd8\xff") and b"\xff\xda" in body and b"\xff\xd9" in body
            and any(mark in body for mark in (b"\xff\xc0", b"\xff\xc1", b"\xff\xc2"))):
        return "jpg"
    if (len(body) >= 26 and body.startswith(b"RIFF") and body[8:12] == b"WEBP"
            and body[12:16] in (b"VP8 ", b"VP8L", b"VP8X")
            and int.from_bytes(body[4:8], "little") == len(body) - 8):
        return "webp"
    raise ValueError("无法读取图片，请使用完整的 JPG、PNG 或 WebP 文件")


def receive(stream, size):
    # One UTF-8 JSON line followed by length-delimited original files. Keep the
    # ordinary JSON API small and avoid base64 copies of large drawing sets.
    if not 1 <= size <= 60 * MIB + MAX_HEADER:
        raise ValueError("图片合计不能超过 60 MB")
    header = stream.readline(min(size, MAX_HEADER))
    if not header.endswith(b"\n"):
        raise ValueError("图片资料格式有误或文字过长")
    data = json.loads(header.decode("utf-8"))
    if not isinstance(data, dict) or data.get("action") != "add":
        raise ValueError("仅添加案例或补充资料时可以上传图片")
    rows = data.pop("images", None)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 20:
        raise ValueError("一次可添加 1 至 20 张图片")
    remaining = size - len(header)
    if remaining > 60 * MIB:
        raise ValueError("图片合计不能超过 60 MB")
    files = []
    for row in rows:
        if not isinstance(row, dict) or row.get("kind") not in KINDS:
            raise ValueError("请选择图件类型")
        n = row.get("size")
        if type(n) is not int or not 0 < n <= min(20 * MIB, remaining):
            raise ValueError("图片为空、传输不完整或单张超过 20 MB")
        caption = records.value(row, "caption", 240, True)
        body = stream.read(n)
        if len(body) != n:
            raise ValueError("图片传输不完整，请重试")
        remaining -= n
        ext = image_type(body)
        token = uuid4().hex
        url = f'/images/{data["project"]}/{token}.{ext}'
        media = dict(id=token, local=True, url=url, preview=url, kind=row["kind"], caption=caption, credit="")
        files.append((media, body))
    if remaining:
        raise ValueError("图片长度与清单不符，请重新选择")
    return data, files


@contextmanager
def store(folder, files):
    """Discard only files created by this operation if the project save fails."""
    created = []
    try:
        if files:
            images = folder / "images"
            images.mkdir(parents=True, exist_ok=True)
            if images.resolve().parent != folder.resolve():
                raise ValueError("请检查本课题的图片目录")
            for media, body in files:
                path = images / media["url"].rsplit("/", 1)[1]
                with path.open("xb") as dest:
                    created.append(path)
                    dest.write(body)
        yield
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def read(studio, url):
    match = IMAGE_URL.fullmatch(url)
    if not match:
        return None
    pid, token, ext = match.groups()
    with studio.lock:
        project = studio.projects.get(pid)
        if not project or not any(m.get("local") and m["url"] == url
                                  for _, s in records.sources(project) for m in s.get("media", [])):
            return None
    folder = studio.root / pid / "images"
    path = folder / f"{token}.{ext}"
    if path.resolve().parent != folder or not path.is_file():
        return None
    return path.read_bytes(), MIME[ext]
