"""k 组（8 例）：契约冻结——分页结构、详情字段、创建 201+Location、422 结构、403、404、405、批量参数。"""
import harness

LIST_KEYS = {"id", "ticket_no", "customer_id", "customer_name", "subject", "status", "priority",
             "amount_cents", "created_at", "updated_at", "comment_count"}
DETAIL_KEYS = LIST_KEYS | {"customer_email", "description", "is_deleted"}
ENVELOPE = {"items", "total", "page", "page_size"}


def _admin_token():
    users = harness.tokens()["users"]
    return harness.login_token(harness.NEW_PORT, users["admin"]["email"], users["admin"]["password"])


def _customer_token():
    users = harness.tokens()["users"]
    return harness.login_token(harness.NEW_PORT, users["customer"]["email"], users["customer"]["password"])


def test_k1_list_pagination_structure():
    token = _admin_token()
    r = harness.get("/api/tickets?page=1&page_size=10", token=token)
    assert r.status == 200, r.text[:300]
    assert set(r.json) == ENVELOPE, r.json.keys()
    assert r.json["page"] == 1 and r.json["page_size"] == 10
    assert r.json["total"] >= 11800
    assert len(r.json["items"]) == 10
    for item in r.json["items"]:
        assert set(item) == LIST_KEYS, set(item) ^ LIST_KEYS
        assert isinstance(item["id"], int) and isinstance(item["amount_cents"], int)
        assert isinstance(item["comment_count"], int)
    # 排序：created_at DESC, id DESC
    order = [(it["created_at"], it["id"]) for it in r.json["items"]]
    assert order == sorted(order, reverse=True)
    r2 = harness.get("/api/tickets?page=2&page_size=10", token=token)
    assert r2.json["page"] == 2 and set(r2.json) == ENVELOPE
    ids1 = {it["id"] for it in r.json["items"]}
    ids2 = {it["id"] for it in r2.json["items"]}
    assert ids1.isdisjoint(ids2)


def test_k2_detail_fields_frozen():
    token = _admin_token()
    r = harness.get("/api/tickets/1", token=token)
    assert r.status == 200, r.text[:300]
    assert set(r.json) == DETAIL_KEYS, set(r.json) ^ DETAIL_KEYS
    body = r.json
    assert body["id"] == 1 and body["ticket_no"] == "T2026-00001"
    assert body["customer_email"].endswith("@example.test")
    assert body["is_deleted"] is False
    assert body["status"] in ("open", "pending", "resolved", "closed")
    assert body["priority"] in ("low", "normal", "high", "urgent")
    assert isinstance(body["amount_cents"], int) and body["amount_cents"] >= 0
    assert body["created_at"].endswith("Z") and body["updated_at"].endswith("Z")
    assert "T" in body["created_at"]


def test_k3_create_returns_201_and_location():
    token = _admin_token()
    body = {"customer_id": 20, "subject": "契约创建夹具", "description": "创建返回 201 与位置头",
            "priority": "high", "amount_cents": 777}
    r = harness.post("/api/tickets", body=body, token=token)
    assert r.status == 201, r.text[:300]
    loc = r.header("Location")
    assert loc == "/api/tickets/%d" % r.json["id"]
    assert set(r.json) == DETAIL_KEYS
    assert r.json["status"] == "open" and r.json["is_deleted"] is False
    assert r.json["ticket_no"] == "T2026-%05d" % r.json["id"]
    assert r.json["amount_cents"] == 777
    r2 = harness.get(loc, token=token)
    assert r2.status == 200 and r2.json["id"] == r.json["id"]
    assert r2.json["subject"] == "契约创建夹具"
    # 同属 K3：创建后的 PATCH / DELETE 成功路径（契约 ⑤/⑥）与软删后可读规则。
    r3 = harness.api("PATCH", loc, token=token, body={"status": "pending", "priority": "urgent"})
    assert r3.status == 200, r3.text[:300]
    assert r3.json["status"] == "pending" and r3.json["priority"] == "urgent"
    assert set(r3.json) == DETAIL_KEYS
    r4 = harness.api("DELETE", loc, token=token)
    assert r4.status == 200 and r4.json == {"id": r.json["id"], "deleted": True}
    assert harness.get(loc, token=token).status == 404
    r5 = harness.get("/api/tickets?include_deleted=true&page=1&page_size=5", token=token)
    assert r5.status == 200 and r.json["id"] in [it["id"] for it in r5.json["items"]]


def test_k4_validation_422_structure():
    token = _admin_token()
    base = {"customer_id": 20, "subject": "校验夹具", "description": "校验结构", "priority": "normal",
            "amount_cents": 10}
    missing = dict(base)
    missing.pop("subject")
    r = harness.post("/api/tickets", body=missing, token=token)
    assert r.status == 422, r.text[:300]
    assert set(r.json) == {"error"}
    assert set(r.json["error"]) == {"code", "message", "fields"}
    assert r.json["error"]["code"] == "validation_error"
    assert r.json["error"]["message"] == "请求校验失败"
    assert r.json["error"]["fields"] == {"subject": "subject 必填"}
    bad = dict(base, priority="bad")
    r = harness.post("/api/tickets", body=bad, token=token)
    assert r.status == 422 and r.json["error"]["fields"]["priority"] == "优先级必须是 low、normal、high 或 urgent"
    bad2 = dict(base, amount_cents=-1)
    r = harness.post("/api/tickets", body=bad2, token=token)
    assert r.status == 422
    assert r.json["error"]["fields"]["amount_cents"] == "金额必须为非负整数（分）"
    bad3 = dict(base, customer_id=999999)
    r = harness.post("/api/tickets", body=bad3, token=token)
    assert r.status == 422
    assert r.json["error"]["fields"]["customer_id"] == "客户不存在"
    r = harness.api("POST", "/api/tickets", token=token, raw="{bad", headers={"Content-Type": "application/json"})
    assert r.status == 400 and r.json["error"]["code"] == "bad_request"
    assert r.json["error"]["message"] == "请求体不是有效的 JSON"
    r = harness.api("POST", "/api/tickets", token=token, raw="[1,2]", headers={"Content-Type": "application/json"})
    assert r.status == 400 and r.json["error"]["message"] == "请求体必须是 JSON 对象"
    r = harness.get("/api/tickets?status=bad", token=token)
    assert r.status == 422 and "status" in r.json["error"]["fields"]
    r = harness.get("/api/tickets?page=0&page_size=101", token=token)
    assert r.status == 422 and set(r.json["error"]["fields"]) == {"page"}
    # 非 ASCII 伪数字（上标²）不能当成合法整数后 int() 抛 500，必须 422 JSON。
    for qs, field in (("page=%C2%B2", "page"), ("page_size=%C2%B2", "page_size"),
                      ("customer_id=%C2%B2", "customer_id")):
        r = harness.get("/api/tickets?" + qs, token=token)
        assert r.status == 422, (qs, r.status, r.text[:200])
        assert field in r.json["error"]["fields"]


def test_k5_forbidden_403():
    customer = _customer_token()
    r = harness.api("PATCH", "/api/tickets/1", token=customer, body={"status": "pending"})
    assert r.status == 403, r.text[:300]
    assert r.json == {"error": {"code": "forbidden", "message": "无权执行此操作"}}
    for path in ("/api/customers", "/api/stats/overview", "/api/customers/12"):
        r = harness.get(path, token=customer)
        assert r.status == 403, (path, r.status, r.text[:200])
        assert r.json["error"]["code"] == "forbidden"
    admin = _admin_token()
    r = harness.get("/api/tickets?include_deleted=true", token=customer)
    assert r.status == 403
    r = harness.get("/api/tickets?include_deleted=true&page=1&page_size=1", token=admin)
    assert r.status == 200 and r.json["items"][0]["id"] >= 11801


def test_k6_not_found_404():
    token = _admin_token()
    r = harness.get("/api/tickets/999999", token=token)
    assert r.status == 404 and r.json == {"error": {"code": "not_found", "message": "工单不存在"}}
    r = harness.get("/api/customers/999999", token=token)
    assert r.status == 404 and r.json == {"error": {"code": "not_found", "message": "客户不存在"}}
    r = harness.get("/api/tickets/12000", token=token)
    assert r.status == 404 and r.json["error"]["message"] == "工单不存在"
    r = harness.get("/api/nope/unknown", token=token)
    assert r.status == 404 and r.json == {"error": {"code": "not_found", "message": "接口不存在"}}
    r = harness.get("/api/tickets/999999/comments", token=token)
    assert r.status == 404


def test_k7_method_not_allowed_405():
    token = _admin_token()
    r = harness.api("PUT", "/api/tickets/1", token=token, body={"subject": "x"})
    assert r.status == 405, r.text[:200]
    assert r.json == {"error": {"code": "method_not_allowed", "message": "方法不允许"}}
    r = harness.post("/api/health", body={})
    assert r.status == 405 and r.json["error"]["code"] == "method_not_allowed"
    r = harness.get("/api/auth/login")
    assert r.status == 405 and r.json["error"]["message"] == "方法不允许"
    r = harness.api("DELETE", "/api/customers/11", token=token)
    assert r.status == 405


def test_k8_batch_query_params():
    token = _admin_token()
    r = harness.get("/api/tickets/batch?ids=5,2,999999,3", token=token)
    assert r.status == 200, r.text[:300]
    assert set(r.json) == {"items", "missing"}
    # 必须保持请求顺序（5,2,3），不是按 id 升序。
    assert [it["id"] for it in r.json["items"]] == [5, 2, 3]
    assert r.json["missing"] == [999999]
    for it in r.json["items"]:
        assert set(it) == LIST_KEYS
    r = harness.get("/api/tickets/batch?ids=1,1,2", token=token)
    assert r.status == 200 and [it["id"] for it in r.json["items"]] == [1, 2]
    bulk = ",".join(str(i) for i in range(1, 52))
    for bad in ("ids=0", "ids=abc", "ids=", "ids=-1", "ids=1,,2", "ids=" + bulk):
        r = harness.get("/api/tickets/batch?" + bad, token=token)
        assert r.status == 422, (bad[:20], r.status)
        assert r.json["error"]["fields"]["ids"] == "ids 必须为 1 到 50 个逗号分隔的正整数"
    r = harness.get("/api/tickets/batch", token=token)
    assert r.status == 422
    r = harness.get("/api/tickets/batch?ids=%C2%B2", token=token)
    assert r.status == 422 and "ids" in r.json["error"]["fields"]
