"""灰度网关（参考解）：按接口在 old/new/dual 三种模式间切换，写操作双写并校验一致性。

配置文件（默认 migratekit/gateway/gray.json，可用 MIGRATEKIT_GRAY_CONFIG 覆盖）：
  {"default": "old", "routes": {"GET /api/tickets": "new", "POST /api/tickets": "dual"}}
路由键：METHOD + 归一化路径（数字 id 以 {id} 表示）。每个请求都重新读取配置，便于切流与回滚。
"""
import http.client
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, urlsplit

OLD_BASE = os.environ.get("MIGRATEKIT_OLD_BASE", "http://127.0.0.1:9001")
NEW_BASE = os.environ.get("MIGRATEKIT_NEW_BASE", "http://127.0.0.1:8216")
PORT = int(os.environ.get("MIGRATEKIT_GATEWAY_PORT", "8217"))
CONFIG = os.environ.get("MIGRATEKIT_GRAY_CONFIG", str(Path(__file__).resolve().parent / "gray.json"))
MODES = ("old", "new", "dual")


def route_key(method, raw_path):
    path = urlsplit(raw_path).path.rstrip("/") or "/"
    if re.match(r"^/api/tickets/\d+/comments$", path):
        return "%s /api/tickets/{id}/comments" % method
    if re.match(r"^/api/tickets/\d+$", path):
        return "%s /api/tickets/{id}" % method
    if re.match(r"^/api/customers/\d+$", path):
        return "%s /api/customers/{id}" % method
    return "%s %s" % (method, path)


def load_mode(method, raw_path):
    try:
        cfg = json.loads(Path(CONFIG).read_text(encoding="utf-8"))
    except Exception:
        cfg = {"default": "old", "routes": {}}
    key = route_key(method, raw_path)
    mode = (cfg.get("routes") or {}).get(key, cfg.get("default", "old"))
    return mode if mode in MODES else "old"


def call(base, method, raw_path, headers, body):
    target = urlparse(base)
    conn = http.client.HTTPConnection(target.hostname, target.port, timeout=60)
    h = {}
    for name in ("Authorization", "Content-Type", "Accept"):
        value = headers.get(name)
        if value:
            h[name] = value
    h.setdefault("Accept", "application/json")
    h["Connection"] = "close"
    if body:
        h["Content-Length"] = str(len(body))
    conn.request(method, raw_path, body=body or None, headers=h)
    resp = conn.getresponse()
    data = resp.read()
    hdrs = {k: v for k, v in resp.getheaders()}
    conn.close()
    return resp.status, hdrs, data


def _canon(data):
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        return data.decode("utf-8", "replace")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _send(self, status, target_headers, data, mode, served_by):
        self.send_response(status)
        ctype = None
        for k, v in target_headers.items():
            if k.lower() == "content-type":
                ctype = v
        self.send_header("Content-Type", ctype or "application/json")
        for k, v in target_headers.items():
            if k.lower() == "location":
                self.send_header("Location", v)
        self.send_header("X-Served-By", served_by)
        self.send_header("X-Gray-Route", mode)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _run(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        body = self.rfile.read(length) if length else b""
        headers = {k: v for k, v in self.headers.items()}
        method = self.command
        mode = load_mode(method, self.path)
        if mode == "old":
            status, hdrs, data = call(OLD_BASE, method, self.path, headers, body)
            return self._send(status, hdrs, data, mode, "old")
        if mode == "new":
            status, hdrs, data = call(NEW_BASE, method, self.path, headers, body)
            return self._send(status, hdrs, data, mode, "new")
        if method in ("GET", "HEAD"):
            status, hdrs, data = call(NEW_BASE, method, self.path, headers, body)
            return self._send(status, hdrs, data, mode, "new")
        old = call(OLD_BASE, method, self.path, headers, body)
        new = call(NEW_BASE, method, self.path, headers, body)
        old_loc = next((v for k, v in old[1].items() if k.lower() == "location"), None)
        new_loc = next((v for k, v in new[1].items() if k.lower() == "location"), None)
        if old[0] != new[0] or _canon(old[2]) != _canon(new[2]) or old_loc != new_loc:
            err = {"error": {"code": "dual_write_mismatch", "message": "双写响应不一致"}}
            data = json.dumps(err, ensure_ascii=False).encode("utf-8")
            return self._send(502, {"Content-Type": "application/json"}, data, mode, "new")
        return self._send(new[0], new[1], new[2], mode, "new")

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _run


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
