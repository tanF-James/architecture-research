"""Windows entry point for the self-contained distribution."""
import ctypes
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import sys
import webbrowser

from .__main__ import serve, already_running


def launch():
    base = Path(__file__).resolve().parents[2]
    test = (base / "portable.flag").exists()
    home = base / "test-data" if test else Path(os.environ["LOCALAPPDATA"]) / "CaseAtlas"
    link = home / "workspace.txt"
    demo = "--demo" in sys.argv
    shared = not demo and link.exists()
    if shared:
        root = Path(link.read_text("utf-16-le").lstrip("\ufeff").strip())
    else:
        root = home / ("Demo" if demo else "Data")
    if shared and not (root / "designs.json").is_file():
        raise ValueError(f"找不到原来的项目目录，请确认磁盘已连接。\n{root}\n工作台位置记录在 {link}")
    port = 8789 if demo else 8786 if shared else 8788
    if test:
        port = 18789 if demo else 18788
    browser = "--no-browser" not in sys.argv
    if already_running(port):
        client = HTTPConnection("127.0.0.1", port, timeout=6)
        try:
            client.request("GET", "/api", headers={"X-Studio":"1"})
            current = json.loads(client.getresponse().read())
            if Path(current.get("root", "")).resolve() != root.resolve():
                raise ValueError(f"端口 {port} 上已有其他资料库，请先停止该工作台。")
        finally:
            client.close()
        if browser:
            webbrowser.open(f"http://127.0.0.1:{port}/?view=vault")
        return
    serve(port, root, browser, showcase=shared or demo, desktop=True, linked=shared)


if __name__ == "__main__":
    try:
        launch()
    except (Exception, SystemExit) as exc:
        if "--no-browser" in sys.argv:
            raise
        ctypes.windll.user32.MessageBoxW(0, f"无法打开筑迹。\n{exc}", "筑迹 · Case Atlas", 16)
