"""Loopback only. The browser can load previews from listed publishers."""
import argparse
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import sqlite3
import threading
import traceback
from urllib.parse import parse_qs, urlsplit, quote
import webbrowser

from . import local_images, portfolio, folder_sync, workbench
from .service import Studio
from .export import archive
from .plates import MEDIA

STATIC = Path(__file__).parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
FILES = {"/" + file.relative_to(STATIC).as_posix(): file for file in STATIC.rglob("*")
         if file.is_file() and file.suffix in TYPES}


class LocalServer(ThreadingHTTPServer):
    # SO_REUSEADDR allows multiple listeners on one port on Windows.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, code=200, mime="application/json; charset=utf-8", disposition=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        hosts = " ".join("https://" + host for host in sorted(MEDIA))
        policy = f"default-src 'self'; img-src 'self' blob: {hosts}; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
        if disposition:
            self.send_header("Content-Disposition", disposition)
            policy = "default-src 'none'; object-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        self.send_header("Content-Security-Policy", policy)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if mime == "application/zip":
            self.send_header("Content-Disposition", 'attachment; filename="case-atlas.zip"')
        self.end_headers()
        self.wfile.write(body)

    def handle_request(self, post=False):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host or self.headers.get("Origin", "http://" + host) != "http://" + host:
            return self.reply({"error": "请使用本机启动地址"}, 403)
        req = urlsplit(self.path)
        if not post and req.path == "/health":
            return self.reply(b"case-atlas-local", mime="text/plain")
        if not post and (req.path in FILES or req.path == "/"):
            f = FILES[req.path if req.path != "/" else "/index.html"]
            return self.reply(f.read_bytes(), mime=TYPES[f.suffix])
        if not post and req.path.startswith("/images/"):
            image = local_images.read(self.server.studio, req.path)
            if not image:
                return self.reply({"error": "未找到本地图件"}, 404)
            return self.reply(image[0], mime=image[1])
        if not post and req.path.startswith("/files/"):
            doc = portfolio.document(self.server.studio, req.path)
            if not doc:
                return self.reply({"error":"本机找不到这个项目文件"}, 404)
            info, path = doc
            mime = portfolio.MIME.get(info["ext"], "application/octet-stream")
            mode = "inline" if info["ext"] in portfolio.MIME and not req.query else "attachment"
            return self.reply(path.read_bytes(), mime=mime,
                              disposition=mode + "; filename*=UTF-8''" + quote(info["name"], safe=""))
        if self.headers.get("X-Studio") != "1":
            return self.reply({"error": "无效请求"}, 404)
        studio = self.server.studio
        if post and req.path == "/api/files":
            if self.headers.get_content_type() != "application/octet-stream":
                raise ValueError("项目文件请求格式不支持")
            data, body = portfolio.receive(self.rfile, int(self.headers.get("Content-Length", "0")))
            return self.reply(studio.add_document(data, body))
        if post and req.path == "/api/images":
            if self.headers.get_content_type() != "application/octet-stream":
                raise ValueError("图片请求格式不支持")
            data, files = local_images.receive(self.rfile, int(self.headers.get("Content-Length", "0")))
            return self.reply(studio.action(data, files=files))
        if req.path != "/api":
            return self.reply({"error": "无效请求"}, 404)
        if not post:
            return self.reply(studio.state(parse_qs(req.query).get("project", [None])[0]))
        size = int(self.headers.get("Content-Length", "0"))
        if not 1 <= size <= 200000 or self.headers.get_content_type() != "application/json":
            return self.reply({"error": "请求大小或格式不支持"}, 400)
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError("请求格式有误")
        if data.get("action") == "shutdown":
            with studio.lock:
                if studio.running:
                    raise ValueError("仍有课题正在检查，完成后再停止服务")
                self.server.stopped.set()
            self.reply(dict(stopped=True))
            self.server.shutdown()
            return
        if data.get("action") == "export":
            return self.reply(archive(studio.state(data["project"]), data.get("ids")), mime="application/zip")
        if data.get("action") == "generate":
            with studio.lock:
                name, mime, body = workbench.produce(studio, data)
            return self.reply(body, mime=mime, disposition="attachment; filename*=UTF-8''"+quote(name, safe=""))
        self.reply(studio.action(data))

    def dispatch(self, post=False):
        try:
            self.handle_request(post)
        except (ValueError, TypeError, KeyError) as e:
            self.reply({"error": str(e)[:320] or "请检查输入"}, 400)
        except (ConnectionError, TimeoutError):
            return
        except Exception:
            traceback.print_exc()
            self.reply({"error": "无法完成操作，请检查本地窗口中的记录"}, 500)

    def do_GET(self):
        self.dispatch()

    def do_POST(self):
        self.dispatch(True)

    def log_message(self, *args):
        pass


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
            # Fresh installed libraries use local samples. Never seed a linked source library.
            from .examples import install
            from .service import save
            if not server.studio.preferences.exists():
                save(server.studio.preferences, {"offline": True})
                server.studio.offline = True
            install(server.studio)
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
                    folder_sync.scan(server.studio)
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
