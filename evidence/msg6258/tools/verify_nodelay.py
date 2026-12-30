"""验证交付的新服务启动方式：每个已接受连接设置 TCP_NODELAY，且 HTTP/1.1 持久连接被复用。

用法（仓库根，虚拟环境解释器；要求 PostgreSQL@5433 且 migratekit 库已由 verifier/harness 迁移）：
    python evidence/msg6258/tools/verify_nodelay.py

做法：用真实 `manage.py runserver` 启动新服务，仅在服务进程内给 socket.setsockopt 加记录，
不改服务代码；客户端用同一个 HTTP/1.1 连接连续请求 /api/health，检查响应、连接复用与 NODELAY 记录。
"""
import http.client
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(os.environ.get("VERIFY_ROOT") or Path(__file__).resolve().parents[3]).resolve()
NEW_DIR = ROOT / "migratekit" / "new_django"
PORT = int(os.environ.get("VERIFY_PORT", "8216"))

WRAPPER = "\n".join([
    "import os, runpy, socket, sys",
    "os.chdir(r'%s')" % NEW_DIR,
    "sys.path.insert(0, os.getcwd())",
    "orig = socket.socket.setsockopt",
    "def rec(self, level, optname, value, *args):",
    "    if level == socket.IPPROTO_TCP and optname == socket.TCP_NODELAY:",
    "        print('NODELAY_SET fd=%d value=%s' % (self.fileno(), value), flush=True)",
    "    return orig(self, level, optname, value, *args)",
    "socket.socket.setsockopt = rec",
    "sys.argv = ['manage.py', 'runserver', '127.0.0.1:%d', '--noreload']" % PORT,
    "runpy.run_path('manage.py', run_name='__main__')",
])

env = os.environ.copy()
env["PYTHONPATH"] = str(ROOT)
env["PYTHONIOENCODING"] = "utf-8"
proc = subprocess.Popen([sys.executable, "-c", WRAPPER], cwd=str(NEW_DIR), env=env,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                        encoding="utf-8", errors="replace")
try:
    deadline = time.time() + 30
    ready = False
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        try:
            s = socket.create_connection(("127.0.0.1", PORT), timeout=0.5)
            s.close()
            ready = True
            break
        except OSError:
            time.sleep(0.2)
    if not ready:
        out = proc.stdout.read() if proc.poll() is not None else ""
        raise SystemExit("server not ready: " + out[-2000:])
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    responses = []
    for i in range(5):
        conn.request("GET", "/api/health", headers={"Connection": "keep-alive"})
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", "replace")
        responses.append({"i": i, "status": resp.status, "http_version": resp.version,
                          "client_sock_fd": conn.sock.fileno() if conn.sock else None,
                          "body": body})
    conn.close()
finally:
    proc.terminate()
    try:
        server_out, _ = proc.communicate(timeout=10)
    except Exception:
        proc.kill()
        server_out, _ = proc.communicate()

nodelay_lines = [ln for ln in (server_out or "").splitlines() if ln.startswith("NODELAY_SET ")]
same_socket = len({r["client_sock_fd"] for r in responses}) == 1
all_200 = all(r["status"] == 200 for r in responses)
all_http11 = all(r["http_version"] == 11 for r in responses)
summary = {
    "passed": bool(nodelay_lines and same_socket and all_200 and all_http11),
    "responses": len(responses),
    "all_status_200": all_200,
    "all_http_1_1": all_http11,
    "same_client_socket_all_requests": same_socket,
    "nodelay_setsockopt_calls": len(nodelay_lines),
    "nodelay_lines": nodelay_lines,
    "first_response": responses[0],
}
print("NODELAY_VERIFY " + json.dumps(summary, ensure_ascii=False))
print("--- server stdout ---")
print(server_out)
sys.exit(0 if summary["passed"] else 1)
