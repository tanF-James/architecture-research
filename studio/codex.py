"""Read-only topic briefs for Codex. No server, network or model credentials needed."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from urllib.parse import urlencode

from . import memory, plates, publishers, workspace


def brief(root, port, topic=None):
    """Use saved documents directly. Starting Studio here could seed or migrate them."""
    registry = root / "designs.json"
    designs = memory.default_designs()
    if registry.is_file():
        designs.update(json.loads(registry.read_text("utf-8")))
    if topic is not None and not re.fullmatch(r"[0-9a-f]{16}", topic):
        raise ValueError("请从课题列表复制完整编号")

    def url(pid, **params):
        return f"http://127.0.0.1:{port}/?" + urlencode(dict(topic=pid, **params))

    def summary(p):
        return dict(id=p["id"], project=designs[p["design"]]["name"],
                    topic=p["name"], link=url(p["id"]))

    def read(path):
        p = json.loads(path.read_text("utf-8"))
        if p["id"] != path.parent.name:
            raise ValueError("课题编号和目录不符")
        group = memory.group(p)
        p["design"] = group if group in designs else memory.UNFILED
        return p

    if topic is None:
        return [summary(read(path)) for path in sorted(root.glob("*/project.json"))]

    path = root / topic / "project.json"
    if not path.is_file():
        raise ValueError("当前工作台没有该课题，请检查编号及 --demo 选项")
    p = read(path)
    publishers.enrich(p, workspace.entry)
    kind = designs[p["design"]]["kind"]
    ranked = workspace.results(p, kind)["order"]
    cases = []
    for cid in dict.fromkeys(p["library"] + ranked):
        case = workspace.find(p, cid)
        sources = [s for c, s in workspace.sources(p) if c["id"] == cid or c["parent"] == cid]
        articles = list(dict.fromkeys(s["url"] for s in sources if plates.site(s["url"])))
        counts = Counter(m["kind"] for s in sources for m in s.get("media", []))
        drawings = {k: dict(count=counts[k], link=url(topic, case=cid, kind=k))
                    for k in plates.KINDS if counts[k]}
        cases.append(dict(name=case["name"], saved=cid in p["library"],
                          link=url(topic, case=cid), articles=articles, drawings=drawings))
    views = {}
    for key in ("实景", "平面", "剖面", "总图"):
        count = sum(not c["saved"] and key in c["drawings"] for c in cases)
        if count:
            views[key] = dict(count=count, link=url(topic, kind=key))
    return dict(**summary(p), design=p["design"], question=p["question"],
                inbox=url(topic, inbox=1), last_sync=next(iter(p.get("codexRuns", [])), None),
                candidate_views=views, cases=cases)


def main():
    parser = argparse.ArgumentParser(description="只读列出本地课题，或按编号查看研究问题与图件索引")
    parser.add_argument("--demo", action="store_true", help="仅使用独立示例库")
    parser.add_argument("--topic", help="课题编号，省略时列出课题")
    parser.add_argument("--port", type=int, help="工作台使用自定义端口时指定链接端口")
    args = parser.parse_args()
    port = args.port if args.port is not None else (8786 if args.demo else 8784)
    if not 1 <= port <= 65535:
        parser.error("端口必须在 1 到 65535 之间")
    root = Path(__file__).resolve().parents[1] / ".state" / ("showcase" if args.demo else "studio")
    try:
        result = brief(root, port, args.topic)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"无法读取本机课题，请核对工作台和数据文件。{exc}")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
