"""Validated, per-topic deliveries. Only Studio commits a project document."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from time import time, time_ns
from urllib.parse import urlsplit

from . import catalog, media, workspace as ws

MAX_BYTES = 2 * 1024 * 1024


def read(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("单次同步文件不能超过 2 MiB")
    data = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("同步文件必须是对象")
    return data


def article(raw):
    url = ws.link(ws.value(raw, "url", 1800, True))
    if not media.article(url):
        raise ValueError("仅接收 ArchDaily、谷德和有方的项目原文")
    return catalog.article_key(url)


def drawing(raw, url):
    if not isinstance(raw, dict):
        raise ValueError("图件应包含原图出处、预览和图题")
    site = media.site(url)
    target = ws.value(raw, "url", 2200, True)
    preview = ws.value(raw, "preview", 1800, True)
    gallery = (site == "ArchDaily" and media.site(target) == site and
               urlsplit(target).path.startswith(urlsplit(url).path + "/"))
    if not media.safe_image(preview, site) or not (gallery or media.safe_image(target, site)):
        raise ValueError(f"{site} 图件和原文来源不匹配")
    kind = ws.value(raw, "kind", 16, True)
    if kind not in media.KINDS:
        raise ValueError("图件类型无效")
    return dict(id=sha256(target.encode()).hexdigest()[:16], kind=kind, preview=preview,
                url=target, caption=ws.value(raw, "caption", 180, True),
                credit=ws.value(raw, "credit", 160))


def check_target(p, batch):
    if batch.get("topic") != p["id"] or batch.get("design") != p["design"]:
        raise ValueError("课题或所属项目不匹配，未同步")
    if batch.get("question", p["question"]) != p["question"]:
        raise ValueError("课题问题已变更，请重新核对")


def validate(p, batch, *, inspect_article=None):
    check_target(p, batch)
    required = batch.get("required", "")
    if required not in ("", "平面", "剖面", "总图", "实景"):
        raise ValueError("请指定有效的目标图种")
    errors, cases = batch.get("errors", []), batch.get("cases")
    if not isinstance(errors, list) or len(errors) > 12 or not all(
            isinstance(x, str) and len(x) <= 240 for x in errors):
        raise ValueError("站点异常记录应为最多 12 条简短文字")
    if not isinstance(cases, list) or len(cases) > 10:
        raise ValueError("每轮需提供案例列表，最多 10 条")
    clean = dict(topic=p["id"], design=p["design"], question=p["question"],
                 cases=[], errors=errors.copy(), required=required)
    for row in cases:
        if not isinstance(row, dict):
            raise ValueError("请提供案例和原文")
        url = article(row)
        name = ws.value(row, "name", 200, True)
        items = row.get("media")
        if not items and inspect_article is not None:
            items, error = inspect_article(url)
            if error:
                clean["errors"].append(f"{name[:60]} · {error[:150]}")
                continue
        if not isinstance(items, list) or not 1 <= len(items) <= 36:
            raise ValueError(f"{name} 需提供 1 至 36 张图件或使用 --collect 读取原文")
        drawings = {m["id"]: m for m in (drawing(item, url) for item in items)}
        kinds = {m["kind"] for m in drawings.values()}
        if required and not {required, "实景"} <= kinds:
            clean["errors"].append(f"{name[:60]} · 缺少实景或{required}，未加入候选")
            continue
        clean["cases"].append(dict(name=name, city=ws.value(row, "city"),
                                   architect=ws.value(row, "architect"),
                                   year=ws.value(row, "year", 24), url=url,
                                   reason=ws.value(row, "reason", 480, True),
                                   media=list(drawings.values())))
    clean["errors"] = clean["errors"][:12]
    return clean


def merge(p, batch, rid):
    """Preview or commit the same delta on an isolated document. Preserve all user edits."""
    result = deepcopy(p)
    run = dict(id=rid, at=time(), new=[], updated=[], images=0, skipped=0,
               errors=batch["errors"].copy())
    for item in batch["cases"]:
        url = item["url"]
        found = next(((c, s) for c, s in ws.sources(result)
                      if s["url"] and ws.identity(s["url"]) == url), None)
        if found:
            case, source = found
        else:
            duplicate = any(c["name"].strip().casefold() == item["name"].casefold() and
                            (not c["city"] or not item["city"] or c["city"] == item["city"])
                            for c in result["cases"])
            if duplicate:
                run["skipped"] += 1
                run["errors"].append(item["name"][:60] + " · 疑似同案不同报道，需人工核对")
                continue
            case = ws.add(result, dict(item, label=media.site(url) + " · 项目原文",
                                      kind="检索线索"), "联网")
            case.update(codex=True, professional=True, reason=item["reason"],
                        discovered=run["at"])
            source = case["sources"][0]
            run["new"].append(case["id"])
        owner = case["parent"] or case["id"]
        prior = {m["id"]: m for m in source.get("media", [])}
        added = [m for m in item["media"] if m["id"] not in prior]
        if found and not added:
            run["skipped"] += 1
            continue
        source["media"] = list(prior.values()) + added
        run["images"] += len(added) if found else len(source["media"])
        if found and owner not in run["updated"] and owner not in run["new"]:
            run["updated"].append(owner)
    result["codexRuns"] = [run] + result.get("codexRuns", [])[:39]
    return result, run


def directory(root, pid):
    if not re.fullmatch("[0-9a-f]{16}", pid):
        raise ValueError("无效课题编号")
    return Path(root) / "codex-inbox" / pid


def enqueue(root, batch):
    folder = directory(root, batch["topic"])
    folder.mkdir(parents=True, exist_ok=True)
    rid = ws.uid()
    file = folder / f"{time_ns()}-{rid}.json"
    content = json.dumps(batch, ensure_ascii=False).encode("utf-8")
    if len(content) > MAX_BYTES:
        raise ValueError("图件记录超过 2 MiB，请减少图件数量")
    tmp = file.with_suffix(".tmp")
    tmp.write_bytes(content)
    tmp.replace(file)
    return rid


def consume(studio, pid):
    """Called under the Studio writer lock. No network calls on this path."""
    folder = directory(studio.root, pid)
    if not folder.is_dir():
        return
    for file in sorted(folder.glob("*.json"))[:10]:
        match = re.fullmatch(r"[0-9]+-([0-9a-f]{16})\.json", file.name)
        if not match:
            continue
        rid = match[1]
        p = studio.projects[pid]
        if not any(r["id"] == rid for r in p.get("codexRuns", [])):
            try:
                batch = validate(p, read(file))
                result, _ = merge(p, batch, rid)
            except (ValueError, TypeError, KeyError, RecursionError) as error:
                result, _ = merge(p, dict(cases=[], errors=["同步退回 · " + str(error)[:180]]), rid)
            studio.commit(result)
        # A crash between commit and removal is safe: the saved receipt wins.
        file.unlink(missing_ok=True)
