"""verifier 独立工具：迁移 oracle 解析、全表指纹、P95 基准、双跑比对器调用。"""
import hashlib
import http.client
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

import harness

CST = timezone(timedelta(hours=8))

# 9 个基准端点（buyer：逐端点新旧 P95 比 <= 1.2；不能用查询条数替代）
BENCH_ENDPOINTS = [
    {"name": "GET /api/health", "method": "GET", "path": "/api/health", "iterations": 250},
    {"name": "GET /api/tickets", "method": "GET", "path": "/api/tickets?page=1&page_size=20"},
    {"name": "GET /api/tickets/{id}", "method": "GET", "path": "/api/tickets/1", "iterations": 250},
    {"name": "GET /api/tickets/batch", "method": "GET", "path": "/api/tickets/batch?ids=1,2,3,4,5", "iterations": 250},
    {"name": "GET /api/tickets/{id}/comments", "method": "GET",
     "path": "/api/tickets/1/comments?page=1&page_size=20", "iterations": 250},
    {"name": "GET /api/customers", "method": "GET", "path": "/api/customers?page=1&page_size=20"},
    {"name": "GET /api/customers/{id}", "method": "GET", "path": "/api/customers/11", "iterations": 250},
    {"name": "GET /api/stats/overview", "method": "GET", "path": "/api/stats/overview"},
    {"name": "PATCH /api/tickets/{id}", "method": "PATCH", "path": "/api/tickets/1",
     "body": {"priority": "normal"}, "iterations": 40, "warmup": 10, "rounds": 5},
]


def parse_amount_cents(text):
    s = str(text).strip().replace("¥", "").replace("￥", "").replace(",", "").replace(" ", "")
    d = Decimal(s)
    cents = d * 100
    if cents != cents.to_integral_value():
        raise ValueError("bad decimals: %r" % text)
    return int(cents)


def parse_legacy_time(text):
    s = str(text).strip()
    if s.endswith("Z"):
        dt = datetime.fromisoformat(s[:-1] + "+00:00")
    elif re.search(r"[+-]\d{2}:\d{2}$", s):
        dt = datetime.fromisoformat(s)
    else:
        dt = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            raise ValueError("bad time: %r" % text)
        dt = dt.replace(tzinfo=CST)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0)


def _canon_value(v):
    if isinstance(v, datetime):
        return v.astimezone(timezone.utc).isoformat()
    return v


def table_snapshot(table, pk, conn=None):
    """全表指纹：行数、主键集合 SHA256、整行内容 SHA256（按主键排序）。"""
    import psycopg
    own = conn is None
    if own:
        conn = harness.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM %s ORDER BY %s" % (table, pk))
            cols = [d.name for d in cur.description]
            rows = cur.fetchall()
    finally:
        if own:
            conn.close()
    h = hashlib.sha256()
    pkh = hashlib.sha256()
    pki = cols.index(pk)
    for row in rows:
        pkh.update(("%s\n" % row[pki]).encode("utf-8"))
        h.update(("\x1f".join(str(_canon_value(v)) for v in row) + "\n").encode("utf-8"))
    return {"count": len(rows), "pk_sha256": pkh.hexdigest(), "row_sha256": h.hexdigest()}


def compare_normalized(a, b, path=""):
    diffs = []
    if type(a) is not type(b):
        return [{"path": path, "old": a, "new": b}]
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            p = "%s.%s" % (path, k) if path else k
            if k not in a:
                diffs.append({"path": p, "old": "<missing>", "new": b[k]})
            elif k not in b:
                diffs.append({"path": p, "old": a[k], "new": "<missing>"})
            else:
                diffs.extend(compare_normalized(a[k], b[k], p))
    elif isinstance(a, list):
        if len(a) != len(b):
            diffs.append({"path": path + ".length", "old": len(a), "new": len(b)})
        for i in range(min(len(a), len(b))):
            diffs.extend(compare_normalized(a[i], b[i], "%s[%d]" % (path, i)))
    elif a != b:
        diffs.append({"path": path, "old": a, "new": b})
    return diffs


def normalize_resp(resp):
    return {
        "status": resp.status,
        "content_type": (resp.header("Content-Type") or "").split(";")[0].strip().lower(),
        "location": resp.header("Location") or "",
        "body": resp.json if resp.json is not None else resp.text,
    }


def run_comparator(group, timeout=300):
    args = [sys.executable, "-m", "migratekit.comparer.dualrun", "--group", group, "--strict",
            "--old", harness.OLD_BASE, "--new", harness.NEW_BASE, "--tokens", str(harness.TOKENS_FILE),
            "--requests", str(harness.ROOT / "migratekit" / "golden" / "requests.json")]
    proc = subprocess.run(args, cwd=str(harness.ROOT), env=harness.db_env(), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)
    result = None
    for line in reversed((proc.stdout or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                result = json.loads(line)
                break
            except ValueError:
                continue
    return {"returncode": proc.returncode, "result": result, "stdout": proc.stdout,
            "stderr": proc.stderr}


def _http_once(conn, method, path, token, body):
    headers = {"Accept": "application/json", "Authorization": "Bearer " + token}
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    content = resp.read()
    return resp.status, content


def bench_one(base, ep, token, warmup=20, iterations=100):
    u = urlparse(base)
    conn = http.client.HTTPConnection(u.hostname, u.port, timeout=20)
    body = ep.get("body")
    status = None
    try:
        for _ in range(warmup):
            status, _data = _http_once(conn, ep["method"], ep["path"], token, body)
        samples = []
        for _ in range(iterations):
            t0 = time.perf_counter()
            status, _data = _http_once(conn, ep["method"], ep["path"], token, body)
            samples.append((time.perf_counter() - t0) * 1000.0)
        samples.sort()
        n = len(samples)
        p95 = samples[max(0, math.ceil(0.95 * n) - 1)]
        p50 = samples[max(0, math.ceil(0.50 * n) - 1)]
        return {"status": status, "n": n, "p50_ms": round(p50, 4), "p95_ms": round(p95, 4),
                "mean_ms": round(sum(samples) / n, 4), "min_ms": round(samples[0], 4),
                "max_ms": round(samples[-1], 4)}
    finally:
        conn.close()


def bench_rounds(base, ep, token, warmup=10, iterations=40, rounds=5):
    """多轮独立测 P95，取各轮 P95 的中位数，降低单次系统抖动（如 Windows 调度/杀毒扫描）影响。"""
    u = urlparse(base)
    body = ep.get("body")
    round_results = []
    status = None
    for _round in range(rounds):
        conn = http.client.HTTPConnection(u.hostname, u.port, timeout=20)
        try:
            for _ in range(warmup):
                status, _data = _http_once(conn, ep["method"], ep["path"], token, body)
            samples = []
            for _ in range(iterations):
                t0 = time.perf_counter()
                status, _data = _http_once(conn, ep["method"], ep["path"], token, body)
                samples.append((time.perf_counter() - t0) * 1000.0)
        finally:
            conn.close()
        samples.sort()
        n = len(samples)
        round_results.append({
            "p50_ms": round(samples[max(0, math.ceil(0.50 * n) - 1)], 4),
            "p95_ms": round(samples[max(0, math.ceil(0.95 * n) - 1)], 4),
            "mean_ms": round(sum(samples) / n, 4),
            "min_ms": round(samples[0], 4),
            "max_ms": round(samples[-1], 4),
        })
    p95s = sorted(r["p95_ms"] for r in round_results)
    p50s = sorted(r["p50_ms"] for r in round_results)
    mid = len(p95s) // 2
    return {"status": status, "n": iterations * rounds, "rounds": rounds,
            "p50_ms": p50s[mid], "p95_ms": p95s[mid],
            "mean_ms": round(sum(r["mean_ms"] for r in round_results) / rounds, 4),
            "min_ms": min(r["min_ms"] for r in round_results),
            "max_ms": max(r["max_ms"] for r in round_results),
            "round_p95_ms": [r["p95_ms"] for r in round_results]}


def bench_all(old_base, new_base, token, warmup=20, iterations=100, endpoints=None):
    results = []
    for ep in (endpoints or BENCH_ENDPOINTS):
        iters = int(ep.get("iterations", iterations))
        if ep.get("rounds"):
            old = bench_rounds(old_base, ep, token, ep.get("warmup", 10), iters, int(ep["rounds"]))
            new = bench_rounds(new_base, ep, token, ep.get("warmup", 10), iters, int(ep["rounds"]))
        else:
            old = bench_one(old_base, ep, token, ep.get("warmup", warmup), iters)
            new = bench_one(new_base, ep, token, ep.get("warmup", warmup), iters)
        ratio = new["p95_ms"] / old["p95_ms"] if old["p95_ms"] > 0 else float("inf")
        results.append({"name": ep["name"], "method": ep["method"], "path": ep["path"],
                        "old": old, "new": new, "ratio": round(ratio, 4)})
    return results
