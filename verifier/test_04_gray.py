"""g 组（4 例）：按接口切新、切回旧不丢数据、双写期间两边一致、切换后会话不断。"""
import json

import harness
import tools


def _tok():
    return harness.tokens()["tokens"]["admin_old"]


def test_g1_per_endpoint_switch_to_new():
    """单接口灰度：仅把 GET /api/tickets 切到 new，其余接口仍走 old。"""
    token = _tok()
    harness.set_gray({"default": "old", "routes": {"GET /api/tickets": "new"}})
    gw = harness.get("/api/tickets?page=1&page_size=5", token=token, port=harness.GATEWAY_PORT)
    assert gw.status == 200, gw.text[:300]
    assert gw.header("X-Served-By") == "new"
    assert gw.header("X-Gray-Route") == "new"
    direct = harness.get("/api/tickets?page=1&page_size=5", token=token, port=harness.NEW_PORT)
    assert tools.compare_normalized(tools.normalize_resp(gw), tools.normalize_resp(direct)) == []
    gw2 = harness.get("/api/tickets/1", token=token, port=harness.GATEWAY_PORT)
    assert gw2.status == 200 and gw2.header("X-Served-By") == "old"
    direct_old = harness.get("/api/tickets/1", token=token, port=harness.OLD_PORT)
    assert tools.compare_normalized(tools.normalize_resp(gw2), tools.normalize_resp(direct_old)) == []


def test_g2_switch_back_to_old_without_data_loss():
    """双写创建后切回 old：新写入的工单在 old 可见；再切 new 也一致。"""
    token = _tok()
    harness.set_gray({"default": "old", "routes": {"POST /api/tickets": "dual",
                                                   "GET /api/tickets/{id}": "old"}})
    body = {"customer_id": 19, "subject": "灰度回滚夹具", "description": "双写与回滚验证",
            "priority": "normal", "amount_cents": 4321}
    r = harness.post("/api/tickets", body=body, token=token, port=harness.GATEWAY_PORT)
    assert r.status == 201, r.text[:400]
    assert r.header("X-Served-By") == "new"
    assert r.header("X-Gray-Route") == "dual"
    loc = r.header("Location")
    assert loc and loc.startswith("/api/tickets/")
    tid = int(loc.rsplit("/", 1)[1])
    assert tid > 12000
    # 切回 old：old 直接可见（数据已双写）
    gw_old = harness.get(loc, token=token, port=harness.GATEWAY_PORT)
    assert gw_old.status == 200 and gw_old.header("X-Served-By") == "old"
    assert gw_old.json["subject"] == "灰度回滚夹具" and gw_old.json["id"] == tid
    assert gw_old.json["amount_cents"] == 4321
    new_direct = harness.get(loc, token=token, port=harness.NEW_PORT)
    old_direct = harness.get(loc, token=token, port=harness.OLD_PORT)
    assert tools.compare_normalized(tools.normalize_resp(new_direct), tools.normalize_resp(old_direct)) == []
    # 再切 new，读同一工单仍一致
    harness.set_gray({"default": "old", "routes": {"GET /api/tickets/{id}": "new"}})
    gw_new = harness.get(loc, token=token, port=harness.GATEWAY_PORT)
    assert gw_new.status == 200 and gw_new.header("X-Served-By") == "new"
    assert tools.compare_normalized(tools.normalize_resp(gw_new), tools.normalize_resp(new_direct)) == []
    # 全部切回 old
    harness.set_gray({"default": "old", "routes": {}})
    gw_back = harness.get(loc, token=token, port=harness.GATEWAY_PORT)
    assert gw_back.status == 200 and gw_back.header("X-Served-By") == "old"


def test_g3_dual_write_both_sides_consistent():
    """双写评论：网关返回 201 后 old/new 两侧评论列表逐字段一致，新评论两侧都存在。"""
    token = _tok()
    harness.set_gray({"default": "old", "routes": {"POST /api/tickets/{id}/comments": "dual",
                                                   "GET /api/tickets/{id}/comments": "new"}})
    r = harness.post("/api/tickets/1/comments", body={"body": "灰度双写评论夹具"}, token=token,
                     port=harness.GATEWAY_PORT)
    assert r.status == 201, r.text[:400]
    assert r.header("X-Served-By") == "new" and r.header("X-Gray-Route") == "dual"
    loc = r.header("Location")
    assert loc and loc.startswith("/api/tickets/1/comments/")
    cid = int(loc.rsplit("/", 1)[1])
    assert cid == 40001
    old = harness.get("/api/tickets/1/comments?page=1&page_size=100", token=token, port=harness.OLD_PORT)
    new = harness.get("/api/tickets/1/comments?page=1&page_size=100", token=token, port=harness.NEW_PORT)
    assert old.status == new.status == 200
    assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []
    assert cid in [c["id"] for c in old.json["items"]]
    assert cid in [c["id"] for c in new.json["items"]]
    gw = harness.get("/api/tickets/1/comments?page=1&page_size=100", token=token, port=harness.GATEWAY_PORT)
    assert gw.status == 200 and gw.header("X-Served-By") == "new"
    assert tools.compare_normalized(tools.normalize_resp(gw), tools.normalize_resp(new)) == []
    # 双写工单两侧详情仍一致
    old_t = harness.get("/api/tickets/12007", token=token, port=harness.OLD_PORT)
    new_t = harness.get("/api/tickets/12007", token=token, port=harness.NEW_PORT)
    assert old_t.status == new_t.status == 200
    assert tools.compare_normalized(tools.normalize_resp(old_t), tools.normalize_resp(new_t)) == []
    harness.set_gray({"default": "old", "routes": {}})


def test_g4_session_continuity_across_switch():
    """old 登录的会话切到 new 仍有效；new 登录的会话切回 old 仍有效。"""
    users = harness.tokens()["users"]["admin"]
    old_token = harness.login_token(harness.OLD_PORT, users["email"], users["password"])
    assert old_token.startswith("old.")
    harness.set_gray({"default": "old", "routes": {"GET /api/tickets": "new"}})
    r = harness.get("/api/tickets?page=1&page_size=1", token=old_token, port=harness.GATEWAY_PORT)
    assert r.status == 200 and r.header("X-Served-By") == "new", r.text[:300]
    new_token = harness.login_token(harness.NEW_PORT, users["email"], users["password"])
    assert new_token.startswith("new.")
    harness.set_gray({"default": "old", "routes": {"GET /api/tickets": "old"}})
    r = harness.get("/api/tickets?page=1&page_size=1", token=new_token, port=harness.GATEWAY_PORT)
    assert r.status == 200 and r.header("X-Served-By") == "old", r.text[:300]
    harness.set_gray({"default": "old", "routes": {}})
