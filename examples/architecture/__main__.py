"""Run one research project using the shared text monitor, without a web server."""
import argparse
from pathlib import Path
import time

from monitor import Monitor


def show(state):
    sources = {s["key"]: s for s in state["sources"]}
    print(f'\n{state["project"]}')
    for source in sources.values():
        if source["error"]:
            print(f'  {source["product"]} · {source["label"]} 读取失败，仅显示已有记录。{source["error"]}')
    for dimension in state["dimensions"]:
        print(f'\n【{dimension}】')
        for source in sources.values():
            excerpt = source["fields"][dimension] or "暂无匹配摘录"
            print(f'  {source["product"]} · {source["label"]}（{source["location"]}）')
            print(f'  {excerpt}')
    print("\n【最近的资料变化，最多 5 条】")
    if not state["events"]:
        print("  尚无变化。首次成功读取仅保存原文。")
    for event in state["events"][:5]:
        source = sources[event["source"]]
        stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(event["detected"]))
        print(f'  {stamp} · {source["product"]} · {source["label"]} · {event["dimension"]}')
        if event["removed"]:
            print(f'  − {event["removed"]}')
        if event["added"]:
            print(f'  + {event["added"]}')


def main():
    parser = argparse.ArgumentParser(description="按研究维度比较案例原文并记录变化")
    parser.add_argument("project", nargs="?", type=Path, default=Path(__file__).parent / "sample",
                        help="包含 watch.json 的项目目录，默认运行虚构示例")
    parser.add_argument("--watch", action="store_true", help="按来源间隔持续检查，按 Ctrl+C 退出")
    args = parser.parse_args()
    if not (args.project / "watch.json").is_file():
        parser.error("项目目录缺少 watch.json")
    try:
        monitor = Monitor(args.project)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    monitor.scan(force=not args.watch)
    state = monitor.state()
    show(state)
    if not args.watch:
        return int(any(s["error"] for s in state["sources"]))
    while True:
        time.sleep(5)
        if monitor.scan():
            show(monitor.state())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        pass
