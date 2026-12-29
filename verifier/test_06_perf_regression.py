"""p 组（4 例）：9 端点逐端点 P95 新旧比 <=1.2（断言进判分器）、50 并发无错、健康检查、旧管理页登录。"""
import json

import harness
import tools

RATIO_LIMIT = 1.2


def _admin_old():
    return harness.tokens()["tokens"]["admin_old"]


def _assert_contract_endpoint(method, path, token, body=None):
    r = harness.api(method, path, token=token, body=body, port=harness.NEW_PORT)
    assert r.status == 200, (method, path, r.status, r.text[:200])
    if path == "/api/health":
        assert r.json["status"] == "ok"
    elif path.startswith("/api/tickets/batch"):
        assert set(r.json) == {"items", "missing"}
    elif path.startswith("/api/tickets/1/comments"):
        assert set(r.json) == {"items", "total", "page", "page_size"}
    elif path.startswith("/api/tickets?"):
        assert set(r.json) == {"items", "total", "page", "page_size"}
    elif path == "/api/tickets/1":
        assert "comment_count" in r.json and "customer_email" in r.json
    elif path.startswith("/api/customers?"):
        assert set(r.json) == {"items", "total", "page", "page_size"}
    elif path == "/api/customers/11":
        assert set(r.json) >= {"id", "ticket_count", "recent_tickets"}
    elif path == "/api/stats/overview":
        assert set(r.json) >= {"tickets", "by_status", "by_priority"}


def test_p1_p95_within_1_2x_old_per_endpoint():
    """性能断言：9 个端点分别测旧服务与新服务 P95（20 预热 + 100 次、同机持久连接、nearest-rank），
    逐端点 new/old <= 1.2；不是查询条数替代。"""
    token = _admin_old()
    for ep in tools.BENCH_ENDPOINTS:
        _assert_contract_endpoint(ep["method"], ep["path"], token, ep.get("body"))
    results = tools.bench_all(harness.OLD_BASE, harness.NEW_BASE, token, warmup=20, iterations=100)
    print("P95_BENCH " + json.dumps({"limit": RATIO_LIMIT, "endpoints": results}, ensure_ascii=False))
    assert len(results) == 9
    bad = [(r["name"], r["ratio"], r["old"]["p95_ms"], r["new"]["p95_ms"])
           for r in results if r["ratio"] > RATIO_LIMIT]
    assert not bad, "P95 比值超过 1.2 的端点: %s" % bad
    for r in results:
        assert r["old"]["status"] == 200 and r["new"]["status"] == 200
        assert r["old"]["p95_ms"] > 0 and r["new"]["p95_ms"] > 0


def test_p2_concurrent_50_requests_no_errors():
    """50 并发（真实线程、独立连接）全部 200 且响应结构仍为契约分页结构。"""
    users = harness.tokens()["users"]
    token = harness.login_token(harness.NEW_PORT, users["admin"]["email"], users["admin"]["password"])

    def one(i):
        r = harness.get("/api/tickets?page=%d&page_size=5" % (1 + i % 3), token=token)
        assert r.status == 200, (i, r.status, r.text[:120])
        assert set(r.json) == {"items", "total", "page", "page_size"}
        assert len(r.json["items"]) == 5
        return r.status

    results, errors = harness.concurrent(one, 50, timeout=120)
    assert not errors, errors
    assert len([x for x in results if x == 200]) == 50


def test_p3_health_check_200():
    new = harness.get("/api/health", port=harness.NEW_PORT)
    assert new.status == 200
    assert new.json == {"status": "ok", "service": "ticketkit", "version": "1.0"}
    old = harness.get("/api/health", port=harness.OLD_PORT)
    assert old.status == 200 and old.json == new.json


def test_p4_old_admin_page_login():
    """旧管理页可登录：GET /admin 表单 -> POST 表单登录 -> 带 cookie 访问 dashboard 200。"""
    users = harness.tokens()["users"]["admin"]
    out = harness.admin_login_form(harness.OLD_BASE, users["email"], users["password"])
    assert out["ok"] is True, out
    assert out["status"] == 200 and out["location"] == "/admin/dashboard"
    assert "旧管理后台" in out["html"] and "当前管理员" in out["html"]
