"""m 组（6 例）：迁移逐表全量行数、主键集合、软删记录、时间 UTC、金额整数分、二次执行幂等。"""
import hashlib
import shutil
import sqlite3
from datetime import timezone

import harness
import tools

SOURCE_COUNTS = {"customers": 800, "tickets": 12000, "comments": 40000, "tokens": 6}
PG_TABLES = {"customers": "tickets_customer", "tickets": "tickets_ticket",
             "comments": "tickets_comment", "tokens": "tickets_token"}


def _sqlite(sql, params=None):
    conn = sqlite3.connect(str(harness.LEGACY_DB))
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(sql, params or [])]
    conn.close()
    return rows


def _sha(ids):
    h = hashlib.sha256()
    for i in sorted(ids):
        h.update(("%s\n" % i).encode("ascii"))
    return h.hexdigest()


def test_m1_each_table_row_counts():
    """逐表全量行数：旧库 -> 新库源行全部导入，报告 source==imported。"""
    report = harness.STATE["first_report"]["report"]
    assert report is not None, harness.STATE["first_report"]["stderr"]
    assert harness.STATE["first_report"]["returncode"] == 0
    assert report["success"] is True
    assert report["exceptions"] == [], "给定种子应零例外，逐条例外必须在这里列明"
    for key, table in PG_TABLES.items():
        src = len(_sqlite("SELECT 1 FROM %s" % ("auth_tokens" if key == "tokens" else key)))
        dst = harness.scalar("SELECT COUNT(*) FROM %s" % table)
        assert src == SOURCE_COUNTS[key], (key, src)
        assert dst == src, (key, dst, src)
        assert report["source"][key] == src
        assert report["imported"][key] == dst


def test_m2_primary_key_sets_full_equality():
    """逐表主键集合全量相等；新表不存在旧集合之外的主键；金额求和与独立 oracle 一致。"""
    report = harness.STATE["first_report"]["report"]
    pairs = [
        ("customers", "auth_tokens" if False else "customers", "id", "tickets_customer", "id"),
        ("tickets", "tickets", "id", "tickets_ticket", "id"),
        ("comments", "comments", "id", "tickets_comment", "id"),
        ("tokens", "auth_tokens", "jti", "tickets_token", "jti"),
    ]
    for key, src_table, src_pk, dst_table, dst_pk in pairs:
        src_ids = [r[src_pk] for r in _sqlite("SELECT %s FROM %s" % (src_pk, src_table))]
        dst_ids = [r[0] for r in harness.fetchall("SELECT %s FROM %s" % (dst_pk, dst_table))]
        assert set(dst_ids) == set(src_ids), (key, len(set(dst_ids) - set(src_ids)), len(set(src_ids) - set(dst_ids)))
        assert len(dst_ids) == len(set(dst_ids)) == len(src_ids)
        digest = _sha(src_ids)
        assert digest == report["pk_sha256"][key], key
    credit_src = sum(tools.parse_amount_cents(r["credit_text"]) for r in _sqlite("SELECT credit_text FROM customers"))
    amount_src = sum(tools.parse_amount_cents(r["amount_text"]) for r in _sqlite("SELECT amount_text FROM tickets"))
    credit_dst = harness.scalar("SELECT COALESCE(SUM(credit_cents),0) FROM tickets_customer")
    amount_dst = harness.scalar("SELECT COALESCE(SUM(amount_cents),0) FROM tickets_ticket")
    assert credit_src == credit_dst == report["amount_sums"]["customers_credit_cents"]
    assert amount_src == amount_dst == report["amount_sums"]["tickets_amount_cents"]


def test_m3_soft_deleted_records_preserved():
    """软删记录全量保留：客户 50 + 工单 200 + 评论 350 = 600，另含旧令牌撤销状态。"""
    c_src = sorted(r["id"] for r in _sqlite("SELECT id FROM customers WHERE is_deleted=1"))
    t_src = sorted(r["id"] for r in _sqlite("SELECT id FROM tickets WHERE is_deleted=1"))
    m_src = sorted(r["id"] for r in _sqlite("SELECT id FROM comments WHERE is_deleted=1"))
    c_dst = sorted(r[0] for r in harness.fetchall("SELECT id FROM tickets_customer WHERE is_deleted"))
    t_dst = sorted(r[0] for r in harness.fetchall("SELECT id FROM tickets_ticket WHERE is_deleted"))
    m_dst = sorted(r[0] for r in harness.fetchall("SELECT id FROM tickets_comment WHERE is_deleted"))
    assert c_src == c_dst and len(c_src) == 50
    assert t_src == t_dst and len(t_src) == 200
    assert m_src == m_dst and len(m_src) == 350
    assert len(c_src) + len(t_src) + len(m_src) == 600
    r_src = sorted(r["jti"] for r in _sqlite("SELECT jti FROM auth_tokens WHERE revoked_text IS NOT NULL"))
    r_dst = sorted(r[0] for r in harness.fetchall("SELECT jti FROM tickets_token WHERE revoked_at IS NOT NULL"))
    assert r_src == r_dst and len(r_src) == 1


def test_m4_timestamps_unified_utc_all_rows():
    """时间统一 UTC：四个表逐行 compare 独立解析的 UTC 瞬时；列为 timestamptz。"""
    for table in ("tickets_customer", "tickets_ticket", "tickets_comment"):
        row = harness.fetchone("SELECT data_type FROM information_schema.columns WHERE table_name=%s "
                               "AND column_name='created_at'", (table,))
        assert row and row[0] == "timestamp with time zone", (table, row)
    row = harness.fetchone("SELECT data_type FROM information_schema.columns WHERE table_name='tickets_token' "
                           "AND column_name='issued_at'")
    assert row and row[0] == "timestamp with time zone"

    def utc(dt):
        return dt.astimezone(timezone.utc).replace(microsecond=0)

    customers = harness.fetchall("SELECT id, created_at FROM tickets_customer")
    src_c = {r["id"]: tools.parse_legacy_time(r["created_text"]) for r in _sqlite("SELECT id, created_text FROM customers")}
    assert len(customers) == 800
    for cid, created in customers:
        assert utc(created) == src_c[cid], cid
    tickets = harness.fetchall("SELECT id, created_at, updated_at FROM tickets_ticket")
    src_t = {r["id"]: (tools.parse_legacy_time(r["created_text"]), tools.parse_legacy_time(r["updated_text"]))
             for r in _sqlite("SELECT id, created_text, updated_text FROM tickets")}
    assert len(tickets) == 12000
    for tid, created, updated in tickets:
        assert (utc(created), utc(updated)) == src_t[tid], tid
    comments = harness.fetchall("SELECT id, created_at FROM tickets_comment")
    src_m = {r["id"]: tools.parse_legacy_time(r["created_text"]) for r in _sqlite("SELECT id, created_text FROM comments")}
    assert len(comments) == 40000
    for mid, created in comments:
        assert utc(created) == src_m[mid], mid
    tokens = harness.fetchall("SELECT jti, issued_at, expires_at, revoked_at FROM tickets_token")
    src_k = {r["jti"]: (tools.parse_legacy_time(r["issued_text"]), tools.parse_legacy_time(r["expires_text"]),
                        tools.parse_legacy_time(r["revoked_text"]) if r["revoked_text"] else None)
             for r in _sqlite("SELECT * FROM auth_tokens")}
    assert len(tokens) == 6
    for jti, issued, expires, revoked in tokens:
        exp = src_k[jti]
        assert utc(issued) == exp[0], jti
        assert utc(expires) == exp[1], jti
        assert (utc(revoked) if revoked else None) == exp[2], jti


def test_m5_amounts_integer_cents_all_rows():
    """金额整数分：客户 800 与工单 12000 逐行 compare 独立解析；列为 bigint，报告求和一致。"""
    for table, col in (("tickets_customer", "credit_cents"), ("tickets_ticket", "amount_cents")):
        row = harness.fetchone("SELECT data_type FROM information_schema.columns WHERE table_name=%s AND column_name=%s",
                               (table, col))
        assert row and row[0] == "bigint", (table, col, row)
    src_c = {r["id"]: tools.parse_amount_cents(r["credit_text"]) for r in _sqlite("SELECT id, credit_text FROM customers")}
    dst_c = dict(harness.fetchall("SELECT id, credit_cents FROM tickets_customer"))
    assert len(dst_c) == 800 and dst_c == src_c
    src_t = {r["id"]: tools.parse_amount_cents(r["amount_text"]) for r in _sqlite("SELECT id, amount_text FROM tickets")}
    dst_t = dict(harness.fetchall("SELECT id, amount_cents FROM tickets_ticket"))
    assert len(dst_t) == 12000 and dst_t == src_t
    report = harness.STATE["first_report"]["report"]
    assert report["amount_sums"]["customers_credit_cents"] == sum(src_c.values())
    assert report["amount_sums"]["tickets_amount_cents"] == sum(src_t.values())


def test_m6_second_run_idempotent():
    """二次执行幂等：重跑 migrate_legacy 后报告一致，四表全表指纹逐字节一致。"""
    before = {t: tools.table_snapshot(table, pk) for t, (table, pk) in {
        "customers": ("tickets_customer", "id"), "tickets": ("tickets_ticket", "id"),
        "comments": ("tickets_comment", "id"), "tokens": ("tickets_token", "jti")}.items()}
    second = harness.run_migrate_legacy()
    assert second["returncode"] == 0, second["stderr"][-1500:]
    assert second["report"] is not None
    assert second["report"] == harness.STATE["first_report"]["report"]
    assert second["report"]["exceptions"] == []
    after = {t: tools.table_snapshot(table, pk) for t, (table, pk) in {
        "customers": ("tickets_customer", "id"), "tickets": ("tickets_ticket", "id"),
        "comments": ("tickets_comment", "id"), "tokens": ("tickets_token", "jti")}.items()}
    assert before == after
    # 序列已重置到 MAX(id)+1 且尚未调用（下一次插入与旧库 max+1 分配保持一致）。
    expected = {"tickets_customer_id_seq": ("tickets_customer", 801),
                "tickets_ticket_id_seq": ("tickets_ticket", 12001),
                "tickets_comment_id_seq": ("tickets_comment", 40001)}
    for seq, (table, next_id) in expected.items():
        last, called = harness.fetchone("SELECT last_value, is_called FROM %s" % seq)
        assert called is False
        assert last == harness.scalar("SELECT MAX(id) FROM %s" % table) + 1 == next_id

    # 例外逐条解释（同属 M6：迁移必须可完成、不因坏父行外键崩溃、不静默丢行）。
    # 复制旧库，把客户 11 的金额改成坏文本：客户 11 记 bad_amount，其工单/令牌记
    # missing_parent_customer，挂在被跳过工单下的评论记 missing_parent_ticket，作者被跳过的记 missing_parent_author。
    tmp = harness.ROOT / "var" / "review_bad_legacy.sqlite3"
    shutil.copyfile(harness.LEGACY_DB, tmp)
    conn = sqlite3.connect(str(tmp))
    conn.execute("UPDATE customers SET credit_text='not-a-number' WHERE id=11")
    conn.commit()
    conn.close()
    proc = harness.run_migrate_legacy(extra=["--legacy", str(tmp)])
    assert proc["returncode"] == 0, proc["stderr"][-1500:]
    report = proc["report"]
    assert report is not None and report["success"] is True
    reasons = {(e["table"], str(e["id"]), e["reason"]) for e in report["exceptions"]}
    assert ("customers", "11", "bad_amount") in reasons
    assert any(t == "tickets" and r == "missing_parent_customer" for t, _i, r in reasons)
    assert any(t == "comments" and r == "missing_parent_ticket" for t, _i, r in reasons)
    assert any(t == "comments" and r == "missing_parent_author" for t, _i, r in reasons)
    assert any(t == "tokens" and r == "missing_parent_customer" for t, _i, r in reasons)
    for key in ("customers", "tickets", "comments", "tokens"):
        skipped = sum(1 for e in report["exceptions"] if e["table"] == key)
        assert report["source"][key] == report["imported"][key] + skipped, key
        assert skipped > 0 or key == "customers"
    assert report["imported"]["customers"] == 799
    assert len(report["exceptions"]) >= 4
    # 还原给定种子的干净迁移库，供后续双跑/认证/灰度用例使用。
    restore = harness.run_migrate_legacy()
    assert restore["returncode"] == 0
    assert restore["report"] == harness.STATE["first_report"]["report"]
