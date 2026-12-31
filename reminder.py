# -*- coding: utf-8 -*-
"""提醒助手：局域网内接收其它桌宠发来的消息与文件（仅标准库）"""
import json
import os
import socket
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote

MAX_BYTES = 50 * 1024 * 1024   # 单个请求上限 50MB
MAX_TASK = 200                 # 单条任务文字上限

# 对方没上线时 TCP 连接会一直重试 SYN，urllib 的 timeout 一给大就会卡住界面。
# 局域网正常 RTT 远小于 1.5s，所以连接超时压到 1.5s，够用且失败得快。
CONNECT_TIMEOUT = 1.5
MSG_TIMEOUT = 2.0
FILE_TIMEOUT = 3.0

# 局域网直连，绕开系统代理（否则可能返回 502）
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def local_ip():
    """本机对外的局域网 IP（不发包，只为拿到路由选中的网卡地址）"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        s.close()


def safe_name(name, fallback="file"):
    """去掉路径与非法字符，防止对方写到接收目录之外"""
    name = os.path.basename((name or "").replace("\\", "/"))
    name = unquote(name).strip()
    name = "".join(c for c in name if c not in '<>:"|?*').strip(" .")
    return name[:120] or fallback


def unique_path(folder, name):
    stem, ext = os.path.splitext(name)
    path = os.path.join(folder, name)
    i = 1
    while os.path.exists(path):
        path = os.path.join(folder, f"{stem} ({i}){ext}")
        i += 1
    return path


# ---------- 客户端：给别的桌宠发东西 ----------

def split_addr(addr, default_port=8765):
    """'192.168.1.5:8765' / '192.168.1.5' → (host, port)"""
    host, _, port = (addr or "").strip().partition(":")
    host = host or "127.0.0.1"
    try:
        port = int(port or default_port)
    except ValueError:
        port = default_port
    return host, port


def _url(addr, path):
    host, port = split_addr(addr)
    return f"http://{host}:{port}{path}"


def ping(addr, timeout=CONNECT_TIMEOUT):
    """探测对方是否在线，返回 {"app":..., "name":...}"""
    with _OPENER.open(_url(addr, "/api/ping"), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def send_message(addr, sender, text, task="", timeout=MSG_TIMEOUT):
    payload = {"from": sender, "text": text}
    if task:
        payload["task"] = task
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        _url(addr, "/api/message"), data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8",
                 "X-From": quote(sender, safe="")})
    with _OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def send_task(addr, sender, text, timeout=MSG_TIMEOUT):
    """只派任务，不带消息正文和文件"""
    body = json.dumps({"from": sender, "text": text}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        _url(addr, "/api/task"), data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8",
                 "X-From": quote(sender, safe="")})
    with _OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def send_file(addr, sender, path, task="", timeout=FILE_TIMEOUT):
    with open(path, "rb") as f:
        blob = f.read()
    headers = {"Content-Type": "application/octet-stream",
               "X-Filename": quote(os.path.basename(path), safe=""),
               "X-From": quote(sender, safe="")}
    if task:
        headers["X-Task"] = quote(task, safe="")
    req = urllib.request.Request(_url(addr, "/api/file"), data=blob,
                                 method="POST", headers=headers)
    with _OPENER.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class ReminderServer:
    """监听端口接收提醒；事件在子线程触发，回调里不要直接碰界面"""

    def __init__(self, port, device_name, recv_dir, on_event):
        self.port = int(port)
        self.device_name = device_name
        self.recv_dir = recv_dir
        self.on_event = on_event
        self._httpd = None
        self._thread = None

    @property
    def running(self):
        return self._httpd is not None

    def start(self):
        self._httpd = ThreadingHTTPServer(("0.0.0.0", self.port), self._make_handler())
        self._httpd.daemon_threads = True
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        if self._httpd is None:
            return
        self._httpd.shutdown()
        self._httpd.server_close()
        self._httpd = None
        self._thread = None

    def _make_handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _json(self, code, payload):
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path.split("?")[0] == "/api/ping":
                    self._json(200, {"app": "dafeiyu-pet", "name": server.device_name})
                else:
                    self._json(404, {"ok": False, "error": "not found"})

            def do_POST(self):
                path = self.path.split("?")[0]
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = 0
                if length <= 0:
                    return self._json(400, {"ok": False, "error": "empty body"})
                if length > MAX_BYTES:
                    self.close_connection = True
                    return self._json(413, {"ok": False, "error": "too large"})
                body = self.rfile.read(length)
                sender = unquote(self.headers.get("X-From", "")).strip() or "局域网好友"
                # 任务可以搭在消息/文件上一起过来，也可以单独发
                task = unquote(self.headers.get("X-Task", "")).strip()[:MAX_TASK]
                # 记下对方的 IP：桌宠据此把「名字 → 地址」写进记忆，以后才知道往哪回
                peer = "%s:%d" % (self.client_address[0], server.port)

                if path == "/api/message":
                    try:
                        data = json.loads(body.decode("utf-8"))
                    except Exception:
                        return self._json(400, {"ok": False, "error": "bad json"})
                    text = (data.get("text") or "").strip()
                    sender = (data.get("from") or sender).strip() or sender
                    task = (data.get("task") or task).strip()[:MAX_TASK]
                    if not text:
                        return self._json(400, {"ok": False, "error": "empty text"})
                    server.on_event({"kind": "message", "from": sender, "ip": peer,
                                     "text": text[:500], "task": task})
                    return self._json(200, {"ok": True})

                if path == "/api/task":
                    try:
                        data = json.loads(body.decode("utf-8"))
                    except Exception:
                        return self._json(400, {"ok": False, "error": "bad json"})
                    text = (data.get("text") or "").strip()
                    sender = (data.get("from") or sender).strip() or sender
                    if not text:
                        return self._json(400, {"ok": False, "error": "empty text"})
                    server.on_event({"kind": "task", "from": sender, "ip": peer,
                                     "text": text[:MAX_TASK]})
                    return self._json(200, {"ok": True})

                if path == "/api/file":
                    name = safe_name(self.headers.get("X-Filename", ""))
                    os.makedirs(server.recv_dir, exist_ok=True)
                    dest = unique_path(server.recv_dir, name)
                    with open(dest, "wb") as f:
                        f.write(body)
                    server.on_event({
                        "kind": "file", "from": sender, "ip": peer,
                        "file": os.path.basename(dest),
                        "path": dest, "size": len(body), "task": task,
                    })
                    return self._json(200, {"ok": True, "saved": os.path.basename(dest)})

                self._json(404, {"ok": False, "error": "not found"})

        return Handler
