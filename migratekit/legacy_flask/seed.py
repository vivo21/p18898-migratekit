"""旧库确定性种子：SEED=20261227。

800 客户 / 12000 工单 / 40000 评论；软删 50 客户 + 200 工单 + 350 评论 = 600。
全部姓名、邮箱、工单、评论与令牌均为程序合成，不含真实数据。
"""
import argparse
import json
import os
import random
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from config import (  # noqa: E402
    BASE_DIR, COMMENTS, CUSTOMERS, DEMO_PASSWORD, LEGACY_DB, PRIORITIES, SEED,
    SOFT_DELETED_COMMENTS, SOFT_DELETED_CUSTOMERS, SOFT_DELETED_TICKETS, STATUSES,
    TICKETS, TIERS,
)
from auth import make_legacy_hash, sign_token  # noqa: E402
from utils import amount_text, fmt_utc, time_text  # noqa: E402

UTC = timezone.utc
BASE = datetime(2026, 1, 1, tzinfo=UTC)
SUBJECTS = [
    "无法登录工作台", "订单退款进度查询", "发票抬头需要修改", "账号被异常锁定",
    "导出报表为空", "会员权益未到账", "物流单号长时间未更新", "密码重置邮件未收到",
    "批量导入失败", "订阅自动续费争议", "工单附件无法上传", "历史记录查询异常",
]
COMMENT_TEMPLATES = [
    "已收到反馈，正在核对合成业务数据。", "请补充订单编号，便于继续排查。",
    "已复现问题，正在按流程处理。", "处理结果已同步，请确认。", "该问题已升级到二线支持。",
]


def gen(out_db, out_tokens):
    rng = random.Random(SEED)
    out_db = Path(out_db)
    out_db.parent.mkdir(parents=True, exist_ok=True)
    if out_db.exists():
        out_db.unlink()
    conn = sqlite3.connect(str(out_db))
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY, code TEXT, name TEXT, email TEXT, role TEXT, tier TEXT,
            credit_text TEXT, created_text TEXT, is_deleted INTEGER, password_hash TEXT);
        CREATE TABLE tickets (
            id INTEGER PRIMARY KEY, ticket_no TEXT, customer_id INTEGER, subject TEXT,
            description TEXT, status TEXT, priority TEXT, amount_text TEXT, created_text TEXT,
            updated_text TEXT, is_deleted INTEGER);
        CREATE TABLE comments (
            id INTEGER PRIMARY KEY, ticket_id INTEGER, author_id INTEGER, body TEXT,
            is_internal INTEGER, created_text TEXT, is_deleted INTEGER);
        CREATE TABLE auth_tokens (
            jti TEXT PRIMARY KEY, customer_id INTEGER, kind TEXT, issued_text TEXT,
            expires_text TEXT, revoked_text TEXT);
        CREATE TABLE legacy_meta (key TEXT PRIMARY KEY, value TEXT);
        """
    )

    customers = []
    for cid in range(1, CUSTOMERS + 1):
        if cid == 1:
            role, name, email = "admin", "合成管理员", "admin@example.test"
        elif cid <= 10:
            role, name, email = "agent", "合成坐席%04d" % cid, "agent%04d@example.test" % cid
        else:
            role, name, email = "customer", "合成客户%04d" % cid, "customer%04d@example.test" % cid
        tier = TIERS[(cid * 7) % len(TIERS)]
        credit = rng.randint(0, 9_999_999)
        created = BASE + timedelta(seconds=rng.randint(0, 100 * 86400))
        is_deleted = 1 if cid > CUSTOMERS - SOFT_DELETED_CUSTOMERS else 0
        salt = "tk20261227%04d" % cid
        password_hash = make_legacy_hash(DEMO_PASSWORD, salt)
        customers.append((
            cid, "CUST-%04d" % cid, name, email, role, tier,
            amount_text(credit, cid % 3), time_text(created, cid % 4), is_deleted, password_hash,
        ))
    cur.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?,?,?,?,?)", customers)

    tickets = []
    for tid in range(1, TICKETS + 1):
        customer_id = 11 + ((tid * 37) % (CUSTOMERS - 10))
        subject = "%s #%05d" % (SUBJECTS[tid % len(SUBJECTS)], tid)
        description = "合成工单描述 #%05d：客户提交的模拟问题，用于验证迁移契约与回归行为，不含真实信息。" % tid
        status = STATUSES[(tid * 11 + tid // 7) % len(STATUSES)]
        priority = PRIORITIES[(tid * 5 + tid // 13) % len(PRIORITIES)]
        amount = rng.randint(0, 2_000_000)
        created = BASE + timedelta(seconds=rng.randint(0, 340 * 86400))
        updated = created + timedelta(seconds=rng.randint(0, 20 * 86400))
        if updated > datetime(2026, 12, 26, tzinfo=UTC):
            updated = datetime(2026, 12, 26, tzinfo=UTC)
        is_deleted = 1 if tid > TICKETS - SOFT_DELETED_TICKETS else 0
        tickets.append((
            tid, "T2026-%05d" % tid, customer_id, subject, description, status, priority,
            amount_text(amount, tid % 3), time_text(created, tid % 4), time_text(updated, (tid + 1) % 4), is_deleted,
        ))
    cur.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?,?,?,?,?,?)", tickets)

    comments = []
    for mid in range(1, COMMENTS + 1):
        ticket_id = 1 + ((mid * 53) % TICKETS)
        if mid % 9 == 0:
            author_id = 1 + ((mid * 7) % 10)
        else:
            author_id = 11 + ((mid * 17) % (CUSTOMERS - 10))
        body = "合成评论 #%05d：%s" % (mid, COMMENT_TEMPLATES[mid % len(COMMENT_TEMPLATES)])
        internal = 1 if mid % 13 == 0 else 0
        created = BASE + timedelta(seconds=rng.randint(0, 350 * 86400))
        is_deleted = 1 if mid > COMMENTS - SOFT_DELETED_COMMENTS else 0
        comments.append((mid, ticket_id, author_id, body, internal, time_text(created, mid % 4), is_deleted))
    cur.executemany("INSERT INTO comments VALUES (?,?,?,?,?,?,?)", comments)

    the_tokens = {
        "admin_old": ("oldvalidstaff", 1, "old", "2026-12-27T00:00:00Z", "2027-06-30T00:00:00Z", None),
        "customer_old": ("oldvalidcust", 11, "old", "2026-12-27T00:00:00Z", "2027-06-30T00:00:00Z", None),
        "agent_new": ("newvalidstaff", 2, "new", "2026-12-27T00:00:00Z", "2027-06-30T00:00:00Z", None),
        "expired_old": ("oldexpired", 1, "old", "2026-12-27T00:00:00Z", "2026-12-01T00:00:00Z", None),
        "expired_new": ("newexpired", 2, "new", "2026-12-30T00:00:00Z", "2026-12-01T00:00:00Z", None),
        "revoked_old": ("oldrevoked", 1, "old", "2026-12-27T00:00:00Z", "2027-06-30T00:00:00Z", "2026-12-28T00:00:00Z"),
    }
    rows = []
    tokens = {}
    by_id = {c[0]: c for c in customers}
    for key, (jti, uid, kind, issued, expires, revoked) in the_tokens.items():
        rows.append((jti, uid, kind, issued, expires, revoked))
        iat = int(datetime.fromisoformat(issued.replace("Z", "+00:00")).timestamp())
        exp = int(datetime.fromisoformat(expires.replace("Z", "+00:00")).timestamp())
        c = by_id[uid]
        tokens[key] = sign_token(kind, uid, c[4], c[3], jti, iat, exp)
    cur.executemany("INSERT INTO auth_tokens VALUES (?,?,?,?,?,?)", rows)
    cur.executemany(
        "INSERT INTO legacy_meta VALUES (?,?)",
        [("seed", str(SEED)), ("customers", str(CUSTOMERS)), ("tickets", str(TICKETS)), ("comments", str(COMMENTS))],
    )
    conn.commit()
    cur.execute("VACUUM")
    conn.close()

    summary = {
        "seed": SEED,
        "customers": CUSTOMERS, "tickets": TICKETS, "comments": COMMENTS,
        "soft_deleted": {"customers": SOFT_DELETED_CUSTOMERS, "tickets": SOFT_DELETED_TICKETS,
                         "comments": SOFT_DELETED_COMMENTS},
        "tokens": len(rows),
    }
    tokens_payload = {
        "tokens": tokens,
        "users": {
            "admin": {"id": 1, "email": "admin@example.test", "password": DEMO_PASSWORD},
            "agent": {"id": 2, "email": "agent0002@example.test", "password": DEMO_PASSWORD},
            "customer": {"id": 11, "email": "customer0011@example.test", "password": DEMO_PASSWORD},
        },
        "summary": summary,
    }
    with open(out_tokens, "w", encoding="utf-8") as f:
        json.dump(tokens_payload, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=LEGACY_DB)
    ap.add_argument("--tokens", default=str(BASE_DIR / "legacy_tokens.json"))
    args = ap.parse_args()
    gen(args.db, args.tokens)


if __name__ == "__main__":
    main()
