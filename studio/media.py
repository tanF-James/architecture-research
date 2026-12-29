"""Allowed publisher URLs and drawing kinds, independent of the HTML reader."""
import re
from urllib.parse import urlsplit, unquote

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
