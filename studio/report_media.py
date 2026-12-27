"""Read only the selected topic's own image files. No preview or network I/O."""
from dataclasses import dataclass
import struct

from .local_images import IMAGE_URL, MIB, MIME, image_type


MAX_FILE = 20 * MIB
MAX_TOTAL = 60 * MIB


@dataclass(frozen=True)
class Picture:
    body: bytes
    ext: str
    width: int
    height: int

    @property
    def mime(self):
        return MIME[self.ext]


def _dimensions(body, ext):
    """Read stored pixel dimensions for a proportional inline drawing in Word."""
    if ext == "png":
        return struct.unpack_from(">II", body, 16)
    if ext == "webp":
        kind = body[12:16]
        if kind == b"VP8X" and len(body) >= 30:
            return tuple(1 + int.from_bytes(body[i:i+3], "little") for i in (24, 27))
        if kind == b"VP8L" and body[20] == 0x2f:
            n = int.from_bytes(body[21:25], "little")
            return 1 + (n & 0x3fff), 1 + ((n >> 14) & 0x3fff)
        if kind == b"VP8 " and body[23:26] == b"\x9d\x01\x2a":
            return tuple(n & 0x3fff for n in struct.unpack_from("<HH", body, 26))
        raise ValueError
    # JPEG segments include the two length bytes, but not the marker itself.
    offset = 2
    while offset < len(body) and body[offset] == 0xff:
        while offset < len(body) and body[offset] == 0xff:
            offset += 1
        marker = body[offset]
        offset += 1
        if marker == 0xda:
            break
        size, = struct.unpack_from(">H", body, offset)
        if size < 2 or offset + size > len(body):
            break
        if marker in (0xc0, 0xc1, 0xc2) and size >= 8:
            h, w = struct.unpack_from(">HH", body, offset + 3)
            return w, h
        offset += size
    raise ValueError


class Images:
    def __init__(self, root):
        self.root = root
        self.remaining = MAX_TOTAL

    def read(self, topic, media):
        """Return a picture or a visible reason for keeping only its citation."""
        if not media.get("local"):
            return None, "原站图件"
        url = media.get("url")
        match = IMAGE_URL.fullmatch(url) if isinstance(url, str) else None
        if not match or match.groups()[:2] != (topic, media["id"]):
            return None, "本地图件归属待核实"
        ext = match[3]
        path = self.root / topic / "images" / f"{match[2]}.{ext}"
        try:
            if path.resolve() != path or not path.is_file():
                return None, "本地图件不可用"
            size = path.stat().st_size
            if size > MAX_FILE:
                return None, "单张超过 20 MB"
            if size > self.remaining:
                return None, "内嵌后将超过图件总量上限"
            with path.open("rb") as stream:
                body = stream.read(size + 1)
            if len(body) != size or image_type(body) != ext:
                raise ValueError
            width, height = _dimensions(body, ext)
            if width < 1 or height < 1:
                raise ValueError
        except (OSError, RuntimeError, ValueError, IndexError, struct.error):
            return None, "本地图件无法读取"
        self.remaining -= size
        return Picture(body, ext, width, height), ""
