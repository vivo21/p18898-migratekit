"""独立迁移对平工具：不 import 被测应用，只用 sqlite3/psycopg + 独立解析器。

流程：重建 PG 库 -> 重新生成旧库 -> django migrate -> migrate_legacy 第一次 -> 快照
-> migrate_legacy 第二次 -> 快照；输出逐表行数、主键集合、软删集合、金额求和、
时间逐行差异、例外逐条列表、报告一致性与全表指纹。
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[2]
UTC = timezone.utc
CST = timezone(timedelta(hours=8))
DB = {k: os.environ.get("MIGRATEKIT_DB_" + k.upper(), v) for k, v in {
    "host": "127.0.0.1", "port": "5433", "user": "postgres", "password": "clawhunt123", "name": "migratekit"}.items()}
ENV = os.environ.copy()
ENV.update({
    "MIGRATEKIT_DB_HOST": DB["host"], "MIGRATEKIT_DB_PORT": DB["port"], "MIGRATEKIT_DB_USER": DB["user"],
    "MIGRATEKIT_DB_PASSWORD": DB["password"], "MIGRATEKIT_DB_NAME": DB["name"],
    "TICKETKIT_CLOCK": "2026-12-30T00:00:00Z", "TICKETKIT_LEGACY_DB": str(ROOT / "migratekit" / "legacy_flask" / "legacy.sqlite3"),
    "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(ROOT),
})
PY = sys.executable
NEW = ROOT / "migratekit" / "new_django"
LEGACY = ROOT / "migratekit" / "legacy_flask"


def parse_amount(text):
    s = str(text).strip().replace("¥", "").replace("￥", "").replace(",", "").replace(" ", "")
    d = Decimal(s)
    cents = d * 100
    assert cents == cents.to_integral_value()
    return int(cents)


def parse_time(text):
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
        dt = dt.replace(tzinfo=CST)
    return dt.astimezone(UTC).replace(microsecond=0)


def sqlite_rows(sql):
    conn = sqlite3.connect(str(LEGACY / "legacy.sqlite3"))
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(sql)]
    conn.close()
    return rows


def pg_conn():
    return psycopg.connect(host=DB["host"], port=int(DB["port"]), user=DB["user"], password=DB["password"],
                           dbname=DB["name"], autocommit=True, connect_timeout=10)


def run(args, cwd=ROOT, timeout=300):
    return subprocess.run([PY] + args, cwd=str(cwd), env=ENV, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def sha_ids(ids):
    h = hashlib.sha256()
    for i in sorted(ids):
        h.update(("%s\n" % i).encode("utf-8"))
    return h.hexdigest()


def snapshot(table, pk):
    with pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM %s ORDER BY %s" % (table, pk))
            rows = cur.fetchall()
    h = hashlib.sha256()
    for row in rows:
        parts = []
        for v in row:
            if isinstance(v, datetime):
                v = v.astimezone(UTC).isoformat()
            parts.append(str(v))
        h.update(("\x1f".join(parts) + "\n").encode("utf-8"))
    return {"count": len(rows), "row_sha256": h.hexdigest()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="solution-ref")
    ap.add_argument("--out-dir", default=str(ROOT / "evidence" / "migration"))
    args = ap.parse_args()
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)

    # 1) 全新 PG 库 + 全新旧库 + Django migrate
    with psycopg.connect(host=DB["host"], port=int(DB["port"]), user=DB["user"], password=DB["password"],
                         dbname="postgres", autocommit=True, connect_timeout=10) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s AND pid<>pg_backend_pid()",
                        (DB["name"],))
            cur.execute('DROP DATABASE IF EXISTS "%s" WITH (FORCE)' % DB["name"])
            cur.execute('CREATE DATABASE "%s" ENCODING \'UTF8\'' % DB["name"])
    for cmd in ([str(LEGACY / "seed.py"), "--db", str(LEGACY / "legacy.sqlite3"), "--tokens", str(LEGACY / "legacy_tokens.json")],
                ["manage.py", "migrate", "--noinput"]):
        p = run(cmd, cwd=LEGACY if cmd[0].endswith("seed.py") else NEW)
        if p.returncode != 0:
            raise SystemExit("setup failed: %s\n%s\n%s" % (cmd, p.stdout, p.stderr))

    # 2) 第一次迁移 + 快照
    p1 = run(["manage.py", "migrate_legacy", "--report", str(outdir / ("report_%s_run1.json" % args.label))], cwd=NEW)
    report1 = json.loads(p1.stdout.strip().splitlines()[-1]) if p1.returncode == 0 else None
    snap1 = {t: snapshot(t, pk) for t, pk in {
        "tickets_customer": "id", "tickets_ticket": "id", "tickets_comment": "id", "tickets_token": "jti"}.items()}
    # 3) 第二次迁移 + 快照
    p2 = run(["manage.py", "migrate_legacy", "--report", str(outdir / ("report_%s_run2.json" % args.label))], cwd=NEW)
    report2 = json.loads(p2.stdout.strip().splitlines()[-1]) if p2.returncode == 0 else None
    snap2 = {t: snapshot(t, pk) for t, pk in {
        "tickets_customer": "id", "tickets_ticket": "id", "tickets_comment": "id", "tickets_token": "jti"}.items()}

    # 4) 独立逐表对平
    result = {"label": args.label, "run1_rc": p1.returncode, "run2_rc": p2.returncode,
              "exceptions_from_report": (report1 or {}).get("exceptions"), "tables": {}}
    pairs = [("customers", "customers", "id", "tickets_customer", "id"),
             ("tickets", "tickets", "id", "tickets_ticket", "id"),
             ("comments", "comments", "id", "tickets_comment", "id"),
             ("tokens", "auth_tokens", "jti", "tickets_token", "jti")]
    with pg_conn() as conn:
        with conn.cursor() as cur:
            for key, src_table, src_pk, dst_table, dst_pk in pairs:
                src = sqlite_rows("SELECT * FROM %s" % src_table)
                src_ids = sorted(r[src_pk] for r in src)
                cur.execute("SELECT %s FROM %s" % (dst_pk, dst_table))
                dst_ids = sorted(r[0] for r in cur.fetchall())
                tinfo = {
                    "source_rows": len(src_ids), "target_rows": len(dst_ids),
                    "pk_sets_equal": set(src_ids) == set(dst_ids),
                    "missing_pks": sorted(set(src_ids) - set(dst_ids)),
                    "extra_pks": sorted(set(dst_ids) - set(src_ids)),
                    "pk_sha256_src": sha_ids(src_ids), "pk_sha256_dst": sha_ids(dst_ids),
                }
                if key in ("customers", "tickets", "comments"):
                    src_sd = sorted(r["id"] for r in src if r["is_deleted"])
                    cur.execute("SELECT id FROM %s WHERE is_deleted" % dst_table)
                    dst_sd = sorted(r[0] for r in cur.fetchall())
                    tinfo.update({"soft_deleted_source": len(src_sd), "soft_deleted_target": len(dst_sd),
                                  "soft_deleted_sets_equal": src_sd == dst_sd})
                else:
                    src_rev = sorted(r["jti"] for r in src if r["revoked_text"])
                    cur.execute("SELECT jti FROM %s WHERE revoked_at IS NOT NULL" % dst_table)
                    dst_rev = sorted(r[0] for r in cur.fetchall())
                    tinfo.update({"revoked_source": len(src_rev), "revoked_target": len(dst_rev),
                                  "revoked_sets_equal": src_rev == dst_rev})
                if key == "customers":
                    cur.execute("SELECT id, credit_cents, created_at FROM tickets_customer")
                    dst = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
                    amt_src = sum(parse_amount(r["credit_text"]) for r in src)
                    amt_dst = sum(v[0] for v in dst.values())
                    ts_bad = sum(1 for r in src if parse_time(r["created_text"]) != dst[r["id"]][1].astimezone(UTC).replace(microsecond=0))
                    tinfo.update({"amount_sum_source": amt_src, "amount_sum_target": amt_dst,
                                  "amount_sum_equal": amt_src == amt_dst, "timestamp_mismatch_rows": ts_bad})
                if key == "tickets":
                    cur.execute("SELECT id, amount_cents, created_at, updated_at FROM tickets_ticket")
                    dst = {r[0]: (r[1], r[2], r[3]) for r in cur.fetchall()}
                    amt_src = sum(parse_amount(r["amount_text"]) for r in src)
                    amt_dst = sum(v[0] for v in dst.values())
                    ts_bad = sum(1 for r in src if (parse_time(r["created_text"]), parse_time(r["updated_text"])) !=
                                 (dst[r["id"]][1].astimezone(UTC).replace(microsecond=0), dst[r["id"]][2].astimezone(UTC).replace(microsecond=0)))
                    tinfo.update({"amount_sum_source": amt_src, "amount_sum_target": amt_dst,
                                  "amount_sum_equal": amt_src == amt_dst, "timestamp_mismatch_rows": ts_bad})
                if key == "comments":
                    cur.execute("SELECT id, created_at FROM tickets_comment")
                    dst = {r[0]: r[1] for r in cur.fetchall()}
                    ts_bad = sum(1 for r in src if parse_time(r["created_text"]) != dst[r["id"]].astimezone(UTC).replace(microsecond=0))
                    tinfo.update({"timestamp_mismatch_rows": ts_bad})
                result["tables"][key] = tinfo
    result["run1_report_equals_run2_report"] = report1 == report2
    result["table_fingerprints_before"] = snap1
    result["table_fingerprints_after"] = snap2
    result["second_run_fingerprints_equal"] = snap1 == snap2
    result["all_pk_sets_equal"] = all(v["pk_sets_equal"] for v in result["tables"].values())
    result["all_soft_deleted_equal"] = all(v.get("soft_deleted_sets_equal", v.get("revoked_sets_equal"))
                                           for v in result["tables"].values())
    (outdir / ("reconcile_%s.json" % args.label)).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
