"""migratekit verifier 编排：重建库、生成旧库、Django migrate、migrate_legacy、起停三服务。

判分只走 manage.py、HTTP 与 psycopg 直查；不 import 被测应用模块。
"""
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent
NEW_DIR = ROOT / "migratekit" / "new_django"
LEGACY_DIR = ROOT / "migratekit" / "legacy_flask"
LEGACY_DB = LEGACY_DIR / "legacy.sqlite3"
TOKENS_FILE = LEGACY_DIR / "legacy_tokens.json"
GRAY_CONFIG = ROOT / "var" / "gray.json"
REVOKED_FILE = ROOT / "var" / "revoked_jti.txt"
CLOCK = "2026-12-30T00:00:00Z"

OLD_PORT = 9001
NEW_PORT = 8216
GATEWAY_PORT = 8217
OLD_BASE = "http://127.0.0.1:%d" % OLD_PORT
NEW_BASE = "http://127.0.0.1:%d" % NEW_PORT
GATEWAY_BASE = "http://127.0.0.1:%d" % GATEWAY_PORT

DB = {
    "host": os.environ.get("MIGRATEKIT_DB_HOST", "127.0.0.1"),
    "port": os.environ.get("MIGRATEKIT_DB_PORT", "5433"),
    "user": os.environ.get("MIGRATEKIT_DB_USER", "postgres"),
    "password": os.environ.get("MIGRATEKIT_DB_PASSWORD", "clawhunt123"),
    "name": os.environ.get("MIGRATEKIT_DB_NAME", "migratekit"),
}

STATE = {"first_report": None, "procs": [], "logs": []}
_LOCK = threading.Lock()


def db_env():
    env = os.environ.copy()
    env.update({
        "MIGRATEKIT_DB_HOST": DB["host"],
        "MIGRATEKIT_DB_PORT": str(DB["port"]),
        "MIGRATEKIT_DB_USER": DB["user"],
        "MIGRATEKIT_DB_PASSWORD": DB["password"],
        "MIGRATEKIT_DB_NAME": DB["name"],
        "TICKETKIT_CLOCK": CLOCK,
        "TICKETKIT_LEGACY_DB": str(LEGACY_DB),
        "MIGRATEKIT_OLD_BASE": OLD_BASE,
        "MIGRATEKIT_NEW_BASE": NEW_BASE,
        "MIGRATEKIT_GATEWAY_PORT": str(GATEWAY_PORT),
        "MIGRATEKIT_GRAY_CONFIG": str(GRAY_CONFIG),
        "TICKETKIT_REVOKED_FILE": str(REVOKED_FILE),
        "PYTHONPATH": str(ROOT),
        "PYTHONIOENCODING": "utf-8",
    })
    return env


def connect(dbname=None, autocommit=True):
    return psycopg.connect(host=DB["host"], port=int(DB["port"]), user=DB["user"],
                           password=DB["password"], dbname=dbname or DB["name"],
                           autocommit=autocommit, connect_timeout=10)


def execute(sql, params=None):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or None)


def fetchall(sql, params=None):
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or None)
            return cur.fetchall()


def fetchone(sql, params=None):
    rows = fetchall(sql, params)
    return rows[0] if rows else None


def scalar(sql, params=None):
    row = fetchone(sql, params)
    return row[0] if row else None


def reset_database():
    with connect(dbname="postgres") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                        "WHERE datname = %s AND pid <> pg_backend_pid()", (DB["name"],))
            cur.execute('DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % DB["name"])
            cur.execute('CREATE DATABASE "%s" ENCODING \'UTF8\'' % DB["name"])


def run_cmd(args, cwd=None, timeout=300):
    return subprocess.run(args, cwd=str(cwd or ROOT), env=db_env(), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def legacy_seed():
    proc = run_cmd([sys.executable, str(LEGACY_DIR / "seed.py"), "--db", str(LEGACY_DB),
                    "--tokens", str(TOKENS_FILE)])
    if proc.returncode != 0:
        raise RuntimeError("legacy seed failed:\n%s\n%s" % (proc.stdout, proc.stderr))
    return proc


def django_migrate():
    proc = run_cmd([sys.executable, "manage.py", "migrate", "--noinput"], cwd=NEW_DIR)
    if proc.returncode != 0:
        raise RuntimeError("django migrate failed:\n%s\n%s" % (proc.stdout, proc.stderr))
    return proc


def last_json_line(stdout):
    for line in reversed((stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return None


def run_migrate_legacy(timeout=300, extra=None):
    args = [sys.executable, "manage.py", "migrate_legacy"]
    if extra:
        args.extend(extra)
    proc = run_cmd(args, cwd=NEW_DIR, timeout=timeout)
    return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr,
            "report": last_json_line(proc.stdout)}


def port_is_open(port):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _start(args, cwd, log_name, port, timeout=60):
    log_path = ROOT / log_name
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(args, cwd=str(cwd), env=db_env(), stdout=log, stderr=subprocess.STDOUT)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            log.close()
            raise RuntimeError("server on %d exited early:\n%s" % (
                port, log_path.read_text(encoding="utf-8", errors="replace")[-2000:]))
        if port_is_open(port):
            STATE["procs"].append((proc, log))
            STATE["logs"].append(log_path)
            return
        time.sleep(0.2)
    proc.kill()
    log.close()
    raise RuntimeError("server on %d did not become ready:\n%s" % (
        port, log_path.read_text(encoding="utf-8", errors="replace")[-2000:]))


def start_services():
    _start([sys.executable, str(LEGACY_DIR / "run.py")], LEGACY_DIR, ".verifier-old.log", OLD_PORT)
    _start([sys.executable, "manage.py", "runserver", "127.0.0.1:%d" % NEW_PORT, "--noreload"],
           NEW_DIR, ".verifier-new.log", NEW_PORT)
    _start([sys.executable, "-m", "migratekit.gateway.app"], ROOT, ".verifier-gateway.log", GATEWAY_PORT)


def setup():
    for port in (OLD_PORT, NEW_PORT, GATEWAY_PORT):
        if port_is_open(port):
            raise RuntimeError("端口 %d 已被占用，请先停掉旧进程再判分" % port)
    reset_database()
    legacy_seed()
    django_migrate()
    STATE["first_report"] = run_migrate_legacy()
    (ROOT / "var").mkdir(exist_ok=True)
    if REVOKED_FILE.exists():
        REVOKED_FILE.unlink()
    set_gray({"default": "old", "routes": {}})
    start_services()


def teardown():
    for proc, log in STATE["procs"]:
        try:
            proc.terminate()
            proc.wait(timeout=8)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            log.close()
        except Exception:
            pass
    STATE["procs"] = []


def set_gray(config):
    GRAY_CONFIG.parent.mkdir(exist_ok=True)
    tmp = GRAY_CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    tmp.replace(GRAY_CONFIG)


def tokens():
    return json.loads(TOKENS_FILE.read_text(encoding="utf-8"))


class Resp:
    def __init__(self, status, headers, text):
        self.status = status
        self.headers = headers
        self.text = text
        try:
            self.json = json.loads(text)
        except ValueError:
            self.json = None

    def header(self, name):
        for k, v in (self.headers or {}).items():
            if k.lower() == name.lower():
                return v
        return None


def api(method, path, token=None, body=None, port=NEW_PORT, raw=None, headers=None, timeout=60):
    url = "http://127.0.0.1:%d%s" % (port, path)
    data = None
    h = {"Connection": "close", "Accept": "application/json"}
    h.update(headers or {})
    if token:
        h["Authorization"] = "Bearer " + token
    if raw is not None:
        data = raw.encode("utf-8") if isinstance(raw, str) else raw
    elif body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return Resp(r.status, dict(r.headers), r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return Resp(e.code, dict(e.headers), e.read().decode("utf-8", "replace"))


def get(path, token=None, port=NEW_PORT):
    return api("GET", path, token=token, port=port)


def post(path, body=None, token=None, port=NEW_PORT):
    return api("POST", path, body=body if body is not None else {}, token=token, port=port)


def login(port, email, password):
    return post("/api/auth/login", {"email": email, "password": password}, port=port)


def login_token(port, email, password):
    r = login(port, email, password)
    assert r.status == 200, r
    return r.json["token"]


def admin_login_form(base, email, password):
    """旧管理页表单登录：先 GET 登录页，再 POST 表单并带 cookie 访问 dashboard。"""
    import urllib.parse
    import http.client
    host = base.replace("http://", "").split(":")[0]
    port = int(base.rsplit(":", 1)[1])
    conn = http.client.HTTPConnection(host, port, timeout=30)
    conn.request("GET", "/admin")
    r = conn.getresponse()
    html = r.read().decode("utf-8", "replace")
    status = r.status
    conn.close()
    if status != 200 or "/admin/login" not in html:
        return {"ok": False, "stage": "login_page", "status": status}
    body = urllib.parse.urlencode({"email": email, "password": password})
    conn = http.client.HTTPConnection(host, port, timeout=30)
    conn.request("POST", "/admin/login", body=body,
                 headers={"Content-Type": "application/x-www-form-urlencoded", "Content-Length": str(len(body))})
    r = conn.getresponse()
    data = r.read().decode("utf-8", "replace")
    cookie = r.getheader("Set-Cookie") or ""
    loc = r.getheader("Location") or ""
    status = r.status
    conn.close()
    if status not in (302, 303) or not cookie:
        return {"ok": False, "stage": "login_post", "status": status, "body": data[:200]}
    jar = cookie.split(";", 1)[0]
    conn = http.client.HTTPConnection(host, port, timeout=30)
    conn.request("GET", "/admin/dashboard", headers={"Cookie": jar})
    r = conn.getresponse()
    dash = r.read().decode("utf-8", "replace")
    status = r.status
    conn.close()
    return {"ok": status == 200 and "旧管理后台" in dash and "工单" in dash, "stage": "dashboard",
            "status": status, "location": loc, "html": dash[:400]}


def concurrent(fn, n, timeout=120):
    results = [None] * n
    errors = []
    barrier = threading.Barrier(n)

    def worker(i):
        try:
            barrier.wait(timeout=60)
            results[i] = fn(i)
        except Exception as exc:  # noqa: BLE001
            errors.append("thread %d: %r" % (i, exc))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout)
    alive = [t for t in threads if t.is_alive()]
    if alive:
        errors.append("%d thread(s) still alive after %ss" % (len(alive), timeout))
    return results, errors
