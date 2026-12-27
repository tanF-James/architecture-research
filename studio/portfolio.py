"""Project categories, local file storage and offline media inventory."""
from copy import deepcopy
from pathlib import Path
import json
import re
import time
from uuid import uuid4

from . import workspace as ws


CATEGORIES = ("公共建筑", "私人住宅", "集合住宅", "商业办公", "工业建筑", "城市与景观", "其他")
FORMATS = {"pdf", "txt", "md", "docx", "xlsx", "pptx", "dwg", "dxf", "skp", "rvt"}
MIME = {"pdf": "application/pdf", "txt": "text/plain; charset=utf-8", "md": "text/plain; charset=utf-8"}
MAX_DOC = 100 * 1024 * 1024


def category(g):
    if g.get("category") in CATEGORIES:
        return g["category"]
    kind = g.get("kind", "")
    for pattern, name in (("私宅|私人住宅|独栋|别墅|自建房", "私人住宅"), ("住宅|公寓|宿舍", "集合住宅"),
                          ("医院|学校|图书馆|博物馆|美术馆|体育馆|剧院|车站|社区中心", "公共建筑"),
                          ("宾馆|商业|超高层|办公|酒店", "商业办公"), ("工厂|厂房|工业|仓库", "工业建筑"),
                          ("公园|景观|广场|绿道", "城市与景观")):
        if re.search(pattern, kind):
            return name
    return "其他"


def receive(stream, length):
    if not 0 < length <= MAX_DOC + 4096:
        raise ValueError("请选择不超过 100 MB 的项目文件")
    line = stream.readline(min(4096, length))
    if not line.endswith(b"\n"):
        raise ValueError("缺少项目文件信息")
    data = json.loads(line.decode("utf8"))
    if not isinstance(data, dict):
        raise ValueError("文件信息有误")
    size = length - len(line)
    if not 0 < size <= MAX_DOC:
        raise ValueError("文件为空或超过 100 MB")
    body = stream.read(size)
    if len(body) != size:
        raise ValueError("文件传输不完整")
    return data, body


def _part(text):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", text).strip(". ")[:38].rstrip(". ") or "未命名"


def store(studio, design, name, body, *, report=None):
    from .service import save
    if design not in studio.designs or not re.fullmatch("[a-z0-9]+", design):
        raise ValueError("请指定有效项目")
    name = ws.value({"name":name}, "name", 220, True)
    ext = Path(name).suffix[1:].lower()
    if ext not in FORMATS or re.search(r'[\\/:*?"<>|\x00-\x1f]', name):
        raise ValueError("请检查文件名与格式，支持 PDF、TXT、MD、DOCX、XLSX、PPTX、DWG、DXF、SKP、RVT")
    if not 0 < len(body) <= MAX_DOC or (ext == "pdf" and not body.startswith(b"%PDF-")):
        raise ValueError("文件为空、过大或 PDF 格式不正确")
    token = uuid4().hex
    doc = dict(id=token, name=name, size=len(body), at=time.time(), ext=ext)
    if report is not None:
        if ext != "docx" or studio.projects.get(report["topic"], {}).get("design") != design:
            raise ValueError("请核对研究成果所属项目")
        project = studio.designs[design]["name"].removeprefix("示例 · ")
        folder = f"{_part(project)}【{design}】"
        when = time.strftime("%Y%m%d-%H%M%S")
        file = f'{_part(report["topicName"])} · {_part(report["title"])} · {when}-{token[:6]}.docx'
        doc.update(name=file, report=dict(report, folder=folder))
        parent = studio.root / "研究成果"
    else:
        parent, folder, file = studio.root / "files", design, f"{token}.{ext}"
    directory = parent / folder
    for component in (parent, directory):
        if component.resolve() != component:
            raise ValueError("请检查项目文件夹")
        component.mkdir(exist_ok=True)
    path = directory / file
    updated = deepcopy(studio.designs)
    updated[design].setdefault("files", []).insert(0, doc)
    target = path.open("xb")
    try:
        with target:
            target.write(body)
        save(studio.registry, updated)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    studio.designs = updated
    return token


def document(studio, url):
    match = re.fullmatch(r"/files/([a-z0-9]+)/([a-f0-9]{32})", url)
    if not match:
        return None
    design, token = match.groups()
    group = studio.designs.get(design, {})
    for doc in group.get("files", []):
        if doc["id"] == token and doc["ext"] in FORMATS:
            if "report" in doc:
                folder, name = doc["report"]["folder"], doc["name"]
                if (not folder.endswith(f"【{design}】") or doc["ext"] != "docx" or
                        not name.endswith(f"-{token[:6]}.docx") or
                        any(re.search(r'[\\/:*?"<>|\x00-\x1f]', k) or k in (".","..") for k in (folder,name))):
                    return None
                path = studio.root / "研究成果" / folder / name
            else:
                path = studio.root / "files" / design / (token + "." + doc["ext"])
            if path.resolve() == path and path.is_file():
                return doc, path
    return None


def inventory(studio):
    from .local_images import IMAGE_URL
    designs = []
    for g in studio.designs.values():
        files = []
        for doc in g.get("files", []):
            record = document(studio, f'/files/{g["id"]}/{doc["id"]}')
            item = dict(doc, missing=not record)
            if record and "report" in doc:
                item["location"] = str(record[1])
            files.append(item)
        designs.append(dict(g, category=category(g), files=files))
    images = []
    for p in studio.projects.values():
        for c,s in ws.sources(p):
            for m in s.get("media", []):
                if not m.get("local") or not IMAGE_URL.fullmatch(m["url"]):
                    continue
                path = studio.root / p["id"] / "images" / m["url"].rsplit("/", 1)[1]
                images.append(dict(topic=p["id"], design=p["design"], case=c["parent"] or c["id"],
                                   name=c["name"], caption=m["caption"], kind=m["kind"], url=m["url"],
                                   id=m["id"], missing=not path.is_file()))
    return designs, images
