"""a 组（5 例）：旧 token 通过、新 token 通过、旧密码哈希透明升级、过期/篡改拒绝、登出失效。"""
import base64
import json

import harness


def test_a1_legacy_old_token_accepted():
    """迁移来的 old 令牌在新服务可用（管理员 + 客户两种角色）。"""
    t = harness.tokens()["tokens"]
    r = harness.get("/api/tickets?page=1&page_size=1", token=t["admin_old"])
    assert r.status == 200, r.text[:300]
    r = harness.get("/api/customers/11", token=t["customer_old"])
    assert r.status == 200 and r.json["id"] == 11, r.text[:300]


def test_a2_new_token_accepted():
    """新服务登录签发 new 令牌，且新令牌立即通过鉴权。"""
    users = harness.tokens()["users"]
    r = harness.login(harness.NEW_PORT, users["admin"]["email"], users["admin"]["password"])
    assert r.status == 200, r.text[:300]
    assert r.json["token"].startswith("new.")
    assert r.json["token_type"] == "Bearer"
    assert set(r.json["user"]) == {"id", "email", "name", "role"}
    r2 = harness.get("/api/tickets?page=1&page_size=1", token=r.json["token"])
    assert r2.status == 200, r2.text[:300]
    # 用另一个合成账号（agent）登录，避免提前触发 A3 要检查的 customer#11 哈希升级。
    r3 = harness.login(harness.NEW_PORT, users["agent"]["email"], users["agent"]["password"])
    assert r3.status == 200 and r3.json["token"].startswith("new.")
    r4 = harness.get("/api/tickets?page=1&page_size=1", token=r3.json["token"])
    assert r4.status == 200, r4.text[:300]
    r5 = harness.get("/api/customers", token=r3.json["token"])
    assert r5.status == 200 and r5.json["total"] >= 750


def test_a3_legacy_password_hash_transparently_upgraded():
    """旧 Werkzeug 哈希首次登录成功后被 Django PBKDF2 覆盖；旧服务仍能验新哈希（可回滚）。"""
    users = harness.tokens()["users"]["customer"]
    before = harness.scalar("SELECT password_hash FROM tickets_customer WHERE id=11")
    assert before.startswith("pbkdf2:sha256:"), before[:40]
    r = harness.login(harness.NEW_PORT, users["email"], users["password"])
    assert r.status == 200, r.text[:300]
    after = harness.scalar("SELECT password_hash FROM tickets_customer WHERE id=11")
    assert after.startswith("pbkdf2_sha256$"), after[:40]
    assert after != before
    # 升级后再次登录（新哈希校验）成功；错误口令 401
    assert harness.login(harness.NEW_PORT, users["email"], users["password"]).status == 200
    bad = harness.login(harness.NEW_PORT, users["email"], users["password"] + "x")
    assert bad.status == 401 and bad.json["error"]["code"] == "unauthorized"
    # 灰度回滚：旧服务也能验证升级后的新哈希
    old = harness.login(harness.OLD_PORT, users["email"], users["password"])
    assert old.status == 200, old.text[:300]


def test_a4_expired_and_tampered_tokens_rejected():
    """过期 old/new 令牌、已撤销令牌、篡改签名与畸形令牌一律 401。"""
    t = harness.tokens()["tokens"]
    # 保证过期 new 令牌在令牌表中有行（基线若不校验 exp 会误放行，这是故意保留的反例入口）
    harness.execute(
        "INSERT INTO tickets_token (jti, customer_id, kind, issued_at, expires_at, revoked_at) "
        "VALUES ('newexpired', 2, 'new', '2026-12-30T00:00:00Z', '2026-12-01T00:00:00Z', NULL) "
        "ON CONFLICT (jti) DO NOTHING")
    for name in ("expired_new", "expired_old", "revoked_old"):
        r = harness.get("/api/tickets?page=1&page_size=1", token=t[name])
        assert r.status == 401, (name, r.status, r.text[:200])
        assert r.json["error"]["code"] == "unauthorized"
    good = t["admin_old"]
    tampered = good[:-1] + ("0" if good[-1] != "0" else "1")
    for bad in (tampered, "abc", "old.eyJub3BlIjoxfQ.deadbeef"):
        r = harness.get("/api/tickets?page=1&page_size=1", token=bad)
        assert r.status == 401, (bad[:20], r.status)
    r = harness.get("/api/tickets?page=1&page_size=1")
    assert r.status == 401 and r.json["error"]["message"] == "认证凭据无效"


def test_a5_logout_invalidates_token():
    """登出后一律 401，且跨服务生效：任一端登出，旧/新两端都拒绝同一令牌。"""
    users = harness.tokens()["users"]["admin"]
    # 1) 新服务登录 -> 新服务登出 -> 两端都 401
    token = harness.login_token(harness.NEW_PORT, users["email"], users["password"])
    assert harness.get("/api/tickets?page=1&page_size=1", token=token).status == 200
    r = harness.post("/api/auth/logout", token=token)
    assert r.status == 200 and r.json == {"ok": True}
    assert harness.get("/api/tickets?page=1&page_size=1", token=token).status == 401
    assert harness.get("/api/tickets?page=1&page_size=1", token=token, port=harness.OLD_PORT).status == 401
    assert harness.post("/api/auth/logout", token=token).status == 401

    # 2) 迁移来的 old 令牌（customer_old = 客户 11）：新端登出后旧端也拒绝
    old = harness.tokens()["tokens"]["customer_old"]
    assert harness.get("/api/customers/11", token=old, port=harness.OLD_PORT).status == 200
    assert harness.post("/api/auth/logout", token=old, port=harness.NEW_PORT).status == 200
    assert harness.get("/api/customers/11", token=old, port=harness.NEW_PORT).status == 401
    assert harness.get("/api/customers/11", token=old, port=harness.OLD_PORT).status == 401

    # 3) 旧服务登录（old 令牌）-> 新服务登出 -> 两端都 401
    old_issued = harness.login_token(harness.OLD_PORT, users["email"], users["password"])
    assert old_issued.startswith("old.")
    assert harness.get("/api/tickets?page=1&page_size=1", token=old_issued, port=harness.NEW_PORT).status == 200
    assert harness.post("/api/auth/logout", token=old_issued, port=harness.NEW_PORT).status == 200
    assert harness.get("/api/tickets?page=1&page_size=1", token=old_issued, port=harness.NEW_PORT).status == 401
    assert harness.get("/api/tickets?page=1&page_size=1", token=old_issued, port=harness.OLD_PORT).status == 401

    # 4) 新服务登录（new 令牌）-> 旧服务登出 -> 两端都 401
    new_issued = harness.login_token(harness.NEW_PORT, users["email"], users["password"])
    assert new_issued.startswith("new.")
    assert harness.get("/api/tickets?page=1&page_size=1", token=new_issued, port=harness.OLD_PORT).status == 200
    assert harness.post("/api/auth/logout", token=new_issued, port=harness.OLD_PORT).status == 200
    assert harness.get("/api/tickets?page=1&page_size=1", token=new_issued, port=harness.NEW_PORT).status == 401
    assert harness.get("/api/tickets?page=1&page_size=1", token=new_issued, port=harness.OLD_PORT).status == 401
