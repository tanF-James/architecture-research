"""Preview deliveries, then queue validated candidate metadata for the local writer."""
import argparse
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path

from . import catalog, inbox, memory, workspace
from .storage import ProjectStore


def deliver(root, topic, payload, *, submit=False, required="", collect=False, port=8784):
    inbox.directory(root, topic)  # Validate before constructing file paths.
    store = ProjectStore(root)
    p = store.topic(topic)
    if p is None:
        raise ValueError("本库没有该课题，请检查 --demo 和编号")
    p["design"] = memory.group(p)
    catalog.enrich(p, workspace.entry)
    if required:
        payload = dict(payload, required=required)
    inspect_article = None
    if collect:
        from .publishers import inspect as inspect_article
    batch = inbox.validate(p, payload, inspect_article=inspect_article)
    _, preview = inbox.merge(p, batch, "preview")
    result = dict(topic=topic, link=f"http://127.0.0.1:{port}/?topic={topic}&inbox=1",
                  status="preview", accepted=[row["name"] for row in batch["cases"]],
                  new=len(preview["new"]), updated=len(preview["updated"]),
                  images=preview["images"], skipped=preview["skipped"], errors=preview["errors"])
    if not submit:
        return result
    rid = inbox.enqueue(root, batch)
    result.update(id=rid, status="queued")
    # Wake the local writer if available. Only the on-disk receipt confirms delivery.
    client = HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        client.request("GET", "/api?project=" + topic, headers={"X-Studio": "1"})
        client.getresponse().read()
    except (OSError, HTTPException):
        pass
    finally:
        client.close()
    saved = store.topic(topic) or {}
    receipt = next((r for r in saved.get("codexRuns", []) if r["id"] == rid), None)
    if receipt:
        result.update(status="synced", new=len(receipt["new"]), updated=len(receipt["updated"]),
                      images=receipt["images"], skipped=receipt["skipped"], errors=receipt["errors"])
    return result


def main():
    parser = argparse.ArgumentParser(description="核验候选与图件，默认只预览，--submit 才投递")
    parser.add_argument("--demo", action="store_true", help="独立示例库")
    parser.add_argument("--port", type=int, help="自定义工作台端口")
    parser.add_argument("--topic", required=True, help="目标课题编号")
    parser.add_argument("--input", type=Path, required=True, help="本轮案例 JSON")
    parser.add_argument("--required", choices=["剖面", "平面", "实景", "总图"], default="",
                        help="同时要求指定图种和实景")
    parser.add_argument("--collect", action="store_true", help="对缺少图件的条目，从三站原文读取图件索引")
    parser.add_argument("--submit", action="store_true", help="将校验通过的候选投递给筑迹")
    args = parser.parse_args()
    port = args.port if args.port is not None else (8786 if args.demo else 8784)
    if not 1 <= port <= 65535:
        parser.error("端口必须在 1 到 65535 之间")
    root = Path(__file__).resolve().parents[1] / ".state" / ("showcase" if args.demo else "studio")
    try:
        result = deliver(root, args.topic, inbox.read(args.input), submit=args.submit,
                         required=args.required, collect=args.collect, port=port)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
