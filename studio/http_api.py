"""Loopback HTTP adapter. Keep headers and wire formats out of application logic."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import traceback
from urllib.parse import parse_qs, urlsplit, quote

from .local_images import receive as receive_images
from .media import MEDIA
from .portfolio import receive as receive_document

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
            image = self.server.studio.read_image(req.path)
            if not image:
                return self.reply({"error": "未找到本地图件"}, 404)
            return self.reply(image[0], mime=image[1])
        if not post and req.path.startswith("/files/"):
            doc = self.server.studio.read_document(req.path)
            if not doc:
                return self.reply({"error":"本机找不到这个项目文件"}, 404)
            name, mime, body = doc
            mode = "inline" if mime and not req.query else "attachment"
            return self.reply(body, mime=mime or "application/octet-stream",
                              disposition=mode + "; filename*=UTF-8''" + quote(name, safe=""))
        if self.headers.get("X-Studio") != "1":
            return self.reply({"error": "无效请求"}, 404)
        studio = self.server.studio
        if post and req.path == "/api/files":
            if self.headers.get_content_type() != "application/octet-stream":
                raise ValueError("项目文件请求格式不支持")
            data, body = receive_document(self.rfile, int(self.headers.get("Content-Length", "0")))
            return self.reply(studio.add_document(data, body))
        if post and req.path == "/api/images":
            if self.headers.get_content_type() != "application/octet-stream":
                raise ValueError("图片请求格式不支持")
            data, files = receive_images(self.rfile, int(self.headers.get("Content-Length", "0")))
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
            studio.request_stop(self.server.stopped.set)
            self.reply(dict(stopped=True))
            self.server.shutdown()
            return
        result = studio.action(data)
        if data.get("action") == "export":
            return self.reply(result, mime="application/zip")
        if data.get("action") == "generate":
            name, mime, body = result
            return self.reply(body, mime=mime, disposition="attachment; filename*=UTF-8''" + quote(name, safe=""))
        self.reply(result)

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
