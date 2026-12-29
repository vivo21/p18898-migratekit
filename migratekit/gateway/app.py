"""灰度网关（基线缺陷：忽略配置，永远转发旧服务，无灰度切流与双写）。"""
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OLD_BASE = os.environ.get("MIGRATEKIT_OLD_BASE", "http://127.0.0.1:9001")
NEW_BASE = os.environ.get("MIGRATEKIT_NEW_BASE", "http://127.0.0.1:8216")
PORT = int(os.environ.get("MIGRATEKIT_GATEWAY_PORT", "8217"))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def _forward(self):
        import http.client
        from urllib.parse import urlparse
        body = self.rfile.read(int(self.headers.get("Content-Length", "0") or 0))
        target = urlparse(OLD_BASE)
        conn = http.client.HTTPConnection(target.hostname, target.port, timeout=60)
        headers = {"Accept": self.headers.get("Accept", "application/json")}
        for name in ("Authorization", "Content-Type"):
            if self.headers.get(name):
                headers[name] = self.headers[name]
        if body:
            headers["Content-Length"] = str(len(body))
        conn.request(self.command, self.path, body=body or None, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        self.send_response(resp.status)
        ctype = resp.getheader("Content-Type", "application/json")
        self.send_header("Content-Type", ctype)
        loc = resp.getheader("Location")
        if loc:
            self.send_header("Location", loc)
        self.send_header("X-Served-By", "old")
        self.send_header("X-Gray-Route", "old")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        conn.close()

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _forward


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
