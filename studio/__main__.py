"""Loopback only. The browser can load previews from listed publishers."""
import argparse
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
import sqlite3
import threading
import traceback
import webbrowser

from .http_api import Handler, LocalServer
from .service import Studio


def serve(port, folder, launch=True, showcase=False, *, desktop=False, linked=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with (LocalServer(("127.0.0.1", port), Handler) as server,
          closing(sqlite3.connect(folder / "writer.sqlite3", timeout=0)) as writer):
        # A second port must never create a second writer for the same folder.
        try:
            writer.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as error:
            raise SystemExit("数据目录已被占用或不可写，请查看已打开的筑迹窗口。") from error
        server.studio = Studio(folder, showcase=showcase)
        if desktop and not linked:
            server.studio.initialize_desktop()
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"筑迹   {url}\n本地数据   {server.studio.root}\n保持窗口开启以检查更新。按 Ctrl+C 退出。", flush=True)
        stopped = threading.Event()
        server.stopped = stopped

        def periodic():
            while not stopped.is_set():
                try:
                    server.studio.tick()
                except Exception:
                    traceback.print_exc()
                stopped.wait(60)

        def receive_drawings():
            while not stopped.is_set():
                try:
                    server.studio.scan_folder()
                except Exception:
                    traceback.print_exc()
                stopped.wait(8)

        intake = threading.Thread(target=receive_drawings, name="atlas-intake", daemon=True)
        intake.start()
        threading.Thread(target=periodic, daemon=True).start()
        if launch:
            webbrowser.open(url + ("?view=vault" if desktop else ""))
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stopped.set()
            intake.join()


def already_running(port):
    try:
        with closing(HTTPConnection("127.0.0.1", port, timeout=2)) as client:
            client.request("GET", "/health")
            return client.getresponse().read(64) == b"case-atlas-local"
    except OSError:
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int)
    parser.add_argument("--demo", action="store_true", help="打开独立的医院、宾馆和博物馆示例库")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.port is None:
        args.port = 8786 if args.demo else 8784
    try:
        folder = Path(__file__).resolve().parents[1] / ".state" / ("showcase" if args.demo else "studio")
        serve(args.port, folder, not args.no_browser, showcase=args.demo)
    except OSError as error:
        if getattr(error, "winerror", 0) in (10048, 10013) or error.errno in (98, 48):
            if not args.no_browser and already_running(args.port):
                webbrowser.open(f"http://127.0.0.1:{args.port}/")
                raise SystemExit(0)
            raise SystemExit("端口已占用，请检查是否已启动，或用 --port 指定空闲端口。") from None
        raise
