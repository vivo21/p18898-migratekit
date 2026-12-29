"""参考解与新实现共用的鉴权、校验与查询参数解析（响应渲染由各视图自行完成）。"""
from django.db.models import Q

from .authlib import verify_token
from .exceptions import err, validation
from .models import Customer, Ticket

STAFF = ("agent", "admin")
STATUSES = ("open", "pending", "resolved", "closed")
PRIORITIES = ("low", "normal", "high", "urgent")
PAGE_MSG = "page 必须为正整数"
SIZE_MSG = "page_size 必须在 1 到 100 之间"
BATCH_MSG = "ids 必须为 1 到 50 个逗号分隔的正整数"


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def authenticate(request, roles=None):
    user, payload = verify_token(request.headers.get("Authorization", "")[7:].strip()
                                if request.headers.get("Authorization", "").startswith("Bearer ") else None)
    if user is None:
        return None, None, err(401, "unauthorized", "认证凭据无效")
    if roles is not None and user.role not in roles:
        return None, None, err(403, "forbidden", "无权执行此操作")
    return user, payload, None


def parse_page(request):
    page_raw = request.GET.get("page")
    if page_raw is None:
        page = 1
    elif not page_raw.isdigit() or int(page_raw) < 1:
        return None, None, validation({"page": PAGE_MSG})
    else:
        page = int(page_raw)
    size_raw = request.GET.get("page_size")
    if size_raw is None:
        size = 20
    elif not size_raw.isdigit() or not (1 <= int(size_raw) <= 100):
        return None, None, validation({"page_size": SIZE_MSG})
    else:
        size = int(size_raw)
    return page, size, None


def parse_ticket_query(request):
    params = {}
    status = request.GET.get("status")
    if status is not None and status not in STATUSES:
        return None, validation({"status": "status 必须是 open、pending、resolved 或 closed"})
    params["status"] = status
    priority = request.GET.get("priority")
    if priority is not None and priority not in PRIORITIES:
        return None, validation({"priority": "priority 必须是 low、normal、high 或 urgent"})
    params["priority"] = priority
    cid = request.GET.get("customer_id")
    if cid is not None:
        if not cid.isdigit() or int(cid) <= 0:
            return None, validation({"customer_id": "customer_id 必须为正整数"})
        cid = int(cid)
    params["customer_id"] = cid
    q = request.GET.get("q")
    if q is not None and len(q) > 100:
        return None, validation({"q": "q 最长 100 个字符"})
    params["q"] = q
    inc = request.GET.get("include_deleted")
    if inc is not None and inc not in ("true", "false"):
        return None, validation({"include_deleted": "include_deleted 必须是 true 或 false"})
    params["include_deleted"] = inc == "true"
    return params, None


def apply_ticket_filters(qs, params, user):
    if not params["include_deleted"]:
        qs = qs.filter(is_deleted=False)
    elif user.role not in STAFF:
        return None, None
    if params["status"] is not None:
        qs = qs.filter(status=params["status"])
    if params["priority"] is not None:
        qs = qs.filter(priority=params["priority"])
    if params["customer_id"] is not None:
        qs = qs.filter(customer_id=params["customer_id"])
    if params["q"]:
        q = params["q"]
        qs = qs.filter(Q(subject__icontains=q) | Q(ticket_no__icontains=q))
    return qs, None


def validate_ticket_create(data):
    errs = {}
    for f in ("customer_id", "subject", "description", "priority", "amount_cents"):
        if f not in data:
            errs[f] = "%s 必填" % f
    if "customer_id" in data:
        if not is_int(data["customer_id"]) or data["customer_id"] <= 0:
            errs["customer_id"] = "customer_id 必须为正整数"
    if "subject" in data:
        v = data["subject"]
        if not isinstance(v, str) or not v.strip() or len(v) > 120:
            errs["subject"] = "主题必须为 1 到 120 个字符"
    if "description" in data:
        v = data["description"]
        if not isinstance(v, str) or not v.strip() or len(v) > 2000:
            errs["description"] = "描述必须为 1 到 2000 个字符"
    if "priority" in data and data["priority"] not in PRIORITIES:
        errs["priority"] = "优先级必须是 low、normal、high 或 urgent"
    if "amount_cents" in data:
        v = data["amount_cents"]
        if not is_int(v) or v < 0 or v > 100_000_000_000:
            errs["amount_cents"] = "金额必须为非负整数（分）"
    if not errs:
        if not Customer.objects.filter(id=data["customer_id"], is_deleted=False).exists():
            errs["customer_id"] = "客户不存在"
    return errs


def validate_ticket_patch(data):
    errs = {}
    if "status" in data and data["status"] not in STATUSES:
        errs["status"] = "status 必须是 open、pending、resolved 或 closed"
    if "priority" in data and data["priority"] not in PRIORITIES:
        errs["priority"] = "priority 必须是 low、normal、high 或 urgent"
    if "status" not in data and "priority" not in data:
        errs["body"] = "至少提供 status 或 priority 之一"
    return errs


def validate_comment(data):
    errs = {}
    if "body" not in data:
        errs["body"] = "body 必填"
    elif not isinstance(data["body"], str) or not data["body"].strip() or len(data["body"]) > 2000:
        errs["body"] = "评论内容必须为 1 到 2000 个字符"
    if "is_internal" in data and not isinstance(data["is_internal"], bool):
        errs["is_internal"] = "is_internal 必须为布尔值"
    return errs


def validate_login(data):
    errs = {}
    if "email" not in data:
        errs["email"] = "email 必填"
    elif not isinstance(data["email"], str) or not data["email"].strip():
        errs["email"] = "email 必须为非空字符串"
    if "password" not in data:
        errs["password"] = "password 必填"
    elif not isinstance(data["password"], str) or not data["password"]:
        errs["password"] = "password 必须为非空字符串"
    return errs


def parse_ids(raw):
    if raw is None or raw == "":
        return None, validation({"ids": BATCH_MSG})
    parts = raw.split(",")
    if not (1 <= len(parts) <= 50):
        return None, validation({"ids": BATCH_MSG})
    ids = []
    for p in parts:
        if not p.isdigit() or int(p) <= 0:
            return None, validation({"ids": BATCH_MSG})
        if int(p) not in ids:
            ids.append(int(p))
    return ids, None
