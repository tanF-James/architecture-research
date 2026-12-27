"""Public article metadata only. Full images remain on the publisher's site."""
import hashlib
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit, unquote
from source_reader import _fetch, _decode

SITES = {"www.archdaily.com": "ArchDaily", "www.gooood.cn": "谷德", "www.archiposition.com": "有方"}
CDNS = {"ArchDaily": {"images.adsttc.com"}, "谷德": {"oss.gooood.cn", "www.gooood.cn"},
        "有方": {"www.archiposition.com", "archiposition.oss-cn-hangzhou.aliyuncs.com",
               "image.archiposition.com", "img.archiposition.com"}}
MEDIA = set.union(*CDNS.values())
KINDS = ("实景", "平面", "剖面", "总图", "图解", "其他")


def site(url):
    if not isinstance(url, str) or re.search(r"[\s\\<>\"'\x00-\x1f]", url):
        return ""
    parsed = urlsplit(url)
    return SITES.get(parsed.netloc.lower(), "") if parsed.scheme == "https" else ""


def article(url):
    path = urlsplit(url).path
    pattern = {"ArchDaily": r"/(?:zh/)?\d{5,}/[^/]+/?", "谷德": r"/(?:en/)?[^/]+\.htm", "有方": r"/items/[\w-]+/?"}
    return bool(site(url) and re.fullmatch(pattern[site(url)], path, re.I))


def readable(url):
    if not site(url):
        raise ValueError("仅支持三家专业站的公开网页")
    data, html, cs, *_ = _fetch(url, {})
    if not html:
        raise ValueError("未得到文章网页")
    return _decode(data, True, cs)


def safe_image(url, publisher):
    if not isinstance(url, str) or len(url) > 1800 or re.search(r"[\s\\<>\"'\x00-\x1f]", url):
        return False
    u = urlsplit(url)
    return u.scheme == "https" and u.netloc.lower() in CDNS.get(publisher, ()) and bool(
        re.search(r"\.(?:png|jpe?g|webp|avif)$", u.path, re.I))


def classify(label):
    t = unquote(label).replace("-", " ").replace("_", " ").lower()
    for kind, pat in [("总图", r"总平|總平|总图|site plan|master ?plan"),
                      ("剖面", r"剖面|剖视|\bsections?\b|corte\b"),
                      ("平面", r"平面|层图|層圖|\bplans?\b|planta\b"),
                      ("图解", r"示意|轴测|透视|效果图|渲染|分析图|立面图|diagram|render|axonomet|elevation"),
                      ("实景", r"\bphoto(s|graphy)?\b|实景|摄影|实拍|实景照|建成照")]:
        if re.search(pat, t):
            return kind
    return "其他"


def shorten(s, limit=150):
    return " ".join(s.split())[:limit]


class Page(HTMLParser):
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.publisher = site(url)
        self.link = ""
        self.anchor = []
        self.text = []
        self.listing = {}
        self.images = {}
        self.caption = ""
        self.in_para = False
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript", "svg"):
            self.skip += 1
        if self.skip:
            return
        if tag == "p":
            self.text, self.in_para = [], True
        if tag == "a":
            self.anchor = []
            self.link = urljoin(self.url, a.get("href") or "")
        if tag == "img":
            self.add_image(a)

    def handle_data(self, data):
        if self.skip or not data.strip():
            return
        if self.link:
            self.anchor.append(data)
        if self.in_para:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg"):
            self.skip = max(0, self.skip - 1)
        if self.skip:
            return
        if tag == "p":
            line = shorten("".join(self.text), 260)
            if line:
                self.caption = line if line.startswith(("▼", "▲", "△", "▽", "图")) or len(line) < 85 else ""
            self.in_para = False
        if tag == "a":
            link, self.link = self.link.split("?")[0].split("#")[0], ""
            if site(link) == self.publisher and article(link):
                name = shorten(" ".join(self.anchor), 230)
                if len(name) >= 3 and not re.search(r"招聘|投稿|征集|竞赛|competition|call for|^save|read more", name, re.I):
                    if len(name) > len(self.listing.get(link, "")):
                        self.listing[link] = name

    def add_image(self, a):
        alt = shorten(a.get("alt") or "")
        if self.link and alt:
            self.anchor.append(alt)
        if not article(self.url) or len(self.images) >= 120:
            return
        src = urljoin(self.url, a.get("data-src") or a.get("data-original") or a.get("src") or "")
        if not safe_image(src, self.publisher):
            return
        href = self.link
        if self.publisher == "ArchDaily":
            # Only members of this article's gallery, never advertisements or related posts.
            if site(href) != self.publisher or not urlsplit(href).path.startswith(urlsplit(self.url).path.rstrip("/") + "/"):
                return
            slug = unquote(urlsplit(href).path.rsplit("/", 1)[-1])
            title = slug.split(urlsplit(self.url).path.rstrip("/").split("/")[-1]+"-")[-1]
            label = title.replace("-", " ") if len(title) < 64 else alt
            credit = (a.get("title") or "").split("©")[-1] if "©" in (a.get("title") or "") else ""
            target = href.split("?")[0]
        else:
            if self.publisher == "有方" and not href and classify(alt or self.caption) != "其他":
                href = src
            if not safe_image(href, self.publisher) or re.search("招聘|广告|设计师 /|项目推荐", alt):
                return
            target = href
            title = (alt if self.publisher == "有方" else "") or self.caption.lstrip("▼▲△▽图 ").strip() or alt
            self.caption = ""
            label, _, credit = title.partition("©")
        if not site(target) and not safe_image(target, self.publisher):
            return
        kind = classify(label + " " + unquote(urlsplit(src).path.rsplit("/", 1)[-1]))
        if not label or len(label) > 165:
            label = kind + " · 请核对原图题"
        if self.publisher == "谷德" and not credit and kind == "其他" and not title.startswith("项目"):
            return
        if target in self.images and "medium_jpg" not in src:
            return
        self.images[target] = dict(id=hashlib.sha256(target.encode()).hexdigest()[:16], kind=kind,
                                   caption=shorten(label), credit=shorten(credit, 85), preview=src, url=target)


def parse(url, html):
    parser = Page(url)
    parser.feed(html)
    parser.close()
    return parser


def collect(url, limit=36):
    if not article(url):
        raise ValueError("请使用 ArchDaily、谷德或有方的项目原文地址")
    imgs = list(parse(url, readable(url)).images.values())
    # Avoid losing drawings at the tail of long galleries.
    chosen = []
    for kind in KINDS:
        chosen.extend([s for s in imgs if s["kind"] == kind][:max(2, limit // 3)])
    if not chosen:
        raise ValueError("未找到带有效来源的图件，请打开原文核对")
    return chosen[:limit]
