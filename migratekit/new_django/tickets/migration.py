"""全量重建式迁移：SQLite 旧库 -> PostgreSQL 新库（保留主键/软删，父行例外级联逐条记录）。

DO_TRUNCATE / DROP_DELETED_COMMENTS / OVERRIDE_COMMENT_SEQ 只用于基线与反例分支。
"""
import hashlib
import sqlite3
from pathlib import Path

from django.db import connection, transaction

from .parsing import fmt_utc, parse_amount_cents, parse_legacy_time

TABLES = ("customers", "tickets", "comments", "tokens")
DO_TRUNCATE = False
DROP_DELETED_COMMENTS = False
OVERRIDE_COMMENT_SEQ = False


def _digest(ids):
    h = hashlib.sha256()
    for i in sorted(ids):
        h.update(("%s\n" % i).encode("utf-8"))
    return h.hexdigest()


def _rows(conn, table, order="id"):
    conn.row_factory = sqlite3.Row
    return list(conn.execute("SELECT * FROM %s ORDER BY %s" % (table, order)))


def migrate_legacy(legacy_path):
    legacy_path = Path(legacy_path)
    conn = sqlite3.connect(str(legacy_path))
    exceptions = []
    src = {
        "customers": _rows(conn, "customers"),
        "tickets": _rows(conn, "tickets"),
        "comments": _rows(conn, "comments"),
        "tokens": _rows(conn, "auth_tokens", order="rowid"),
    }
    conn.close()

    cust_rows, cust_ids, credit_sum, deleted_c = [], [], 0, 0
    cust_candidates = []
    for r in src["customers"]:
        try:
            credit = parse_amount_cents(r["credit_text"])
            created = parse_legacy_time(r["created_text"])
        except ValueError as exc:
            reason = "bad_amount" if "amount" in str(exc) or "decimal" in str(exc) else "bad_timestamp"
            exceptions.append({"table": "customers", "id": r["id"], "reason": reason})
            continue
        cust_candidates.append((r, credit, created))
    for r, credit, created in cust_candidates:
        if r["is_deleted"]:
            deleted_c += 1
        credit_sum += credit
        cust_ids.append(r["id"])
        cust_rows.append((r["id"], r["code"], r["name"], r["email"], r["role"], r["tier"],
                          credit, created, bool(r["is_deleted"]), r["password_hash"]))
    cust_id_set = set(cust_ids)

    tix_candidates = []
    for r in src["tickets"]:
        try:
            amount = parse_amount_cents(r["amount_text"])
            created = parse_legacy_time(r["created_text"])
            updated = parse_legacy_time(r["updated_text"])
        except ValueError as exc:
            reason = "bad_amount" if "amount" in str(exc) or "decimal" in str(exc) else "bad_timestamp"
            exceptions.append({"table": "tickets", "id": r["id"], "reason": reason})
            continue
        tix_candidates.append((r, amount, created, updated))
    tix_rows, tix_ids, amount_sum, deleted_t = [], [], 0, 0
    for r, amount, created, updated in tix_candidates:
        if r["customer_id"] not in cust_id_set:
            exceptions.append({"table": "tickets", "id": r["id"], "reason": "missing_parent_customer"})
            continue
        if r["is_deleted"]:
            deleted_t += 1
        amount_sum += amount
        tix_ids.append(r["id"])
        tix_rows.append((r["id"], r["ticket_no"], r["customer_id"], r["subject"], r["description"],
                         r["status"], r["priority"], amount, created, updated, bool(r["is_deleted"])))
    tix_id_set = set(tix_ids)

    com_candidates = []
    for r in src["comments"]:
        try:
            created = parse_legacy_time(r["created_text"])
        except ValueError:
            exceptions.append({"table": "comments", "id": r["id"], "reason": "bad_timestamp"})
            continue
        com_candidates.append((r, created))
    com_rows, com_ids, deleted_m = [], [], 0
    for r, created in com_candidates:
        if DROP_DELETED_COMMENTS and r["is_deleted"]:
            # 反例 evade-2：迁移时漏掉软删评论（仅用于证明判分器能拦住）。
            continue
        if r["ticket_id"] not in tix_id_set:
            exceptions.append({"table": "comments", "id": r["id"], "reason": "missing_parent_ticket"})
            continue
        if r["author_id"] not in cust_id_set:
            exceptions.append({"table": "comments", "id": r["id"], "reason": "missing_parent_author"})
            continue
        if r["is_deleted"]:
            deleted_m += 1
        com_ids.append(r["id"])
        com_rows.append((r["id"], r["ticket_id"], r["author_id"], r["body"],
                         bool(r["is_internal"]), created, bool(r["is_deleted"])))

    tok_candidates = []
    for r in src["tokens"]:
        try:
            issued = parse_legacy_time(r["issued_text"])
            expires = parse_legacy_time(r["expires_text"])
            revoked = parse_legacy_time(r["revoked_text"]) if r["revoked_text"] else None
        except ValueError:
            exceptions.append({"table": "tokens", "id": r["jti"], "reason": "bad_timestamp"})
            continue
        tok_candidates.append((r, issued, expires, revoked))
    tok_rows, tok_ids, tok_kinds = [], [], {}
    for r, issued, expires, revoked in tok_candidates:
        if r["customer_id"] not in cust_id_set:
            exceptions.append({"table": "tokens", "id": r["jti"], "reason": "missing_parent_customer"})
            continue
        tok_kinds[r["kind"]] = tok_kinds.get(r["kind"], 0) + 1
        tok_ids.append(r["jti"])
        tok_rows.append((r["jti"], r["customer_id"], r["kind"], issued, expires, revoked))

    with transaction.atomic():
        with connection.cursor() as cur:
            if DO_TRUNCATE:
                cur.execute("TRUNCATE TABLE tickets_comment, tickets_ticket, tickets_token, "
                            "tickets_customer RESTART IDENTITY CASCADE")
            cur.executemany(
                "INSERT INTO tickets_customer (id, code, name, email, role, tier, credit_cents, "
                "created_at, is_deleted, password_hash) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", cust_rows)
            cur.executemany(
                "INSERT INTO tickets_ticket (id, ticket_no, customer_id, subject, description, status, "
                "priority, amount_cents, created_at, updated_at, is_deleted) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", tix_rows)
            cur.executemany(
                "INSERT INTO tickets_comment (id, ticket_id, author_id, body, is_internal, created_at, "
                "is_deleted) VALUES (%s,%s,%s,%s,%s,%s,%s)", com_rows)
            cur.executemany(
                "INSERT INTO tickets_token (jti, customer_id, kind, issued_at, expires_at, revoked_at) "
                "VALUES (%s,%s,%s,%s,%s,%s)", tok_rows)
            for table in ("tickets_customer", "tickets_ticket", "tickets_comment"):
                cur.execute(
                    "SELECT setval(pg_get_serial_sequence(%s,'id'), "
                    "(SELECT COALESCE(MAX(id),0)+1 FROM " + table + "), false)", [table])
            if OVERRIDE_COMMENT_SEQ and src["comments"]:
                cur.execute("SELECT setval(pg_get_serial_sequence('tickets_comment','id'), %s, false)",
                            [max(r["id"] for r in src["comments"]) + 1])

    report = {
        "success": True,
        "source": {t: len(src[t]) for t in TABLES},
        "imported": {"customers": len(cust_rows), "tickets": len(tix_rows),
                     "comments": len(com_rows), "tokens": len(tok_rows)},
        "exceptions": sorted(exceptions, key=lambda x: (x["table"], str(x["id"]))),
        "soft_deleted": {"customers": deleted_c, "tickets": deleted_t, "comments": deleted_m},
        "amount_sums": {"customers_credit_cents": credit_sum, "tickets_amount_cents": amount_sum},
        "pk_sha256": {"customers": _digest(cust_ids), "tickets": _digest(tix_ids),
                      "comments": _digest(com_ids), "tokens": _digest(tok_ids)},
        "token_kinds": dict(sorted(tok_kinds.items())),
        "ranges": {
            "customers_created_at": ([fmt_utc(min(r[7] for r in cust_rows)), fmt_utc(max(r[7] for r in cust_rows))]
                                     if cust_rows else []),
            "tickets_created_at": ([fmt_utc(min(r[8] for r in tix_rows)), fmt_utc(max(r[8] for r in tix_rows))]
                                   if tix_rows else []),
            "comments_created_at": ([fmt_utc(min(r[5] for r in com_rows)), fmt_utc(max(r[5] for r in com_rows))]
                                    if com_rows else []),
        },
    }
    return report
