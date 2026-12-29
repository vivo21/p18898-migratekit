"""d 组（5 例）：同一批请求夹具分别打旧/新服务，归一化后逐字段一致（列表/详情/创建/错误/分页）。"""
import json
import subprocess
import sys

import harness
import tools

LIST_KEYS = {"id", "ticket_no", "customer_id", "customer_name", "subject", "status", "priority",
             "amount_cents", "created_at", "updated_at", "comment_count"}
DETAIL_KEYS = LIST_KEYS | {"customer_email", "description", "is_deleted"}
ENVELOPE = {"items", "total", "page", "page_size"}


def _tok():
    return harness.tokens()["tokens"]["admin_old"]


def _both(method, path, token=None, body=None):
    token = token or _tok()
    old = harness.api(method, path, token=token, body=body, port=harness.OLD_PORT)
    new = harness.api(method, path, token=token, body=body, port=harness.NEW_PORT)
    return old, new


def test_d1_list_requests_normalized_equal():
    """列表类：12 条夹具旧新一致；独立复核一次响应信封与列表项字段集合。"""
    comp = tools.run_comparator("list")
    assert comp["returncode"] == 0, comp["stdout"][-1000:] + comp["stderr"][-1000:]
    assert comp["result"]["equal"] is True and comp["result"]["total"] == 12
    assert comp["result"]["equal_count"] == 12
    old, new = _both("GET", "/api/tickets?page=1&page_size=20")
    assert old.status == new.status == 200
    assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []
    assert set(old.json) == ENVELOPE == set(new.json)
    assert set(old.json["items"][0]) == LIST_KEYS == set(new.json["items"][0])
    assert len(old.json["items"]) == len(new.json["items"]) == 20


def test_d2_detail_requests_normalized_equal():
    """详情类：12 条夹具一致；独立比对一个详情响应（14 键）逐字段相同。"""
    comp = tools.run_comparator("detail")
    assert comp["returncode"] == 0, comp["stdout"][-1000:] + comp["stderr"][-1000:]
    assert comp["result"]["equal"] is True and comp["result"]["total"] == 12
    assert comp["result"]["equal_count"] == 12
    old, new = _both("GET", "/api/tickets/1")
    assert old.status == new.status == 200
    assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []
    assert set(old.json) == DETAIL_KEYS == set(new.json)
    assert isinstance(old.json["comment_count"], int)
    assert old.json["is_deleted"] is False and new.json["is_deleted"] is False


def test_d3_create_requests_normalized_equal():
    """创建类：8 条创建夹具一致（含 201、Location、id/ticket_no/时间）；两库都出现相同新主键。"""
    comp = tools.run_comparator("create")
    assert comp["returncode"] == 0, comp["stdout"][-1000:] + comp["stderr"][-1000:]
    assert comp["result"]["equal"] is True and comp["result"]["total"] == 8
    assert comp["result"]["equal_count"] == 8
    ids = ",".join(str(i) for i in range(12001, 12009))
    old, new = _both("GET", "/api/tickets/batch?ids=" + ids)
    assert old.status == new.status == 200
    assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []
    got = [it["id"] for it in new.json["items"]]
    assert got == list(range(12001, 12009))
    assert [it["id"] for it in old.json["items"]] == got
    assert new.json["missing"] == [] and old.json["missing"] == []


def test_d4_error_requests_normalized_equal_and_comparator_discriminates(tmp_path):
    """错误类：16 条夹具一致；独立比对 404/422/403；比对器必须能发现“同状态、异字段”的差异。"""
    comp = tools.run_comparator("error")
    assert comp["returncode"] == 0, comp["stdout"][-1000:] + comp["stderr"][-1000:]
    assert comp["result"]["equal"] is True and comp["result"]["total"] == 16
    assert comp["result"]["equal_count"] == 16
    old, new = _both("GET", "/api/tickets/999999")
    assert old.status == new.status == 404
    assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []
    old, new = _both("POST", "/api/tickets", body={"customer_id": 11, "description": "x",
                                                   "priority": "normal", "amount_cents": 1})
    assert old.status == new.status == 422
    assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []
    assert set(new.json["error"]) == {"code", "message", "fields"}
    assert new.json["error"]["fields"]["subject"] == "subject 必填"
    old, new = _both("GET", "/api/customers", token=harness.tokens()["tokens"]["customer_old"])
    assert old.status == new.status == 403
    assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []

    # 反例注入：状态码相同，仅响应体某字段不同；比对器必须报 DIFF 并 exit 1。
    a = tmp_path / "old.json"
    b = tmp_path / "new.json"
    a.write_text(json.dumps({"status": 200, "body": {"items": [{"id": 1, "subject": "旧"}]}}, ensure_ascii=False),
                 encoding="utf-8")
    b.write_text(json.dumps({"status": 200, "body": {"items": [{"id": 1, "subject": "新"}]}}, ensure_ascii=False),
                 encoding="utf-8")
    proc = subprocess.run([sys.executable, "-m", "migratekit.comparer.dualrun", "--compare-files", str(a), str(b),
                           "--strict"], cwd=str(harness.ROOT), env=harness.db_env(), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=60)
    assert proc.returncode != 0, "比对器只比状态码会漏掉字段差异：" + proc.stdout
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    assert out["equal"] is False and out["diffs"]


def test_d5_pagination_requests_normalized_equal():
    """分页类：12 条夹具一致；独立比对第 1/2 页的 total/page/page_size/items 顺序。"""
    comp = tools.run_comparator("pagination")
    assert comp["returncode"] == 0, comp["stdout"][-1000:] + comp["stderr"][-1000:]
    assert comp["result"]["equal"] is True and comp["result"]["total"] == 12
    assert comp["result"]["equal_count"] == 12
    for page in ("/api/tickets?page=1&page_size=10", "/api/tickets?page=2&page_size=10"):
        old, new = _both("GET", page)
        assert old.status == new.status == 200
        assert tools.compare_normalized(tools.normalize_resp(old), tools.normalize_resp(new)) == []
        assert set(old.json) == ENVELOPE
        assert len(old.json["items"]) == len(new.json["items"]) == 10
        assert [it["id"] for it in old.json["items"]] == [it["id"] for it in new.json["items"]]
