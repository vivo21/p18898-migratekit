"""基线（有缺陷）的新 Django 视图。

D1 列表分页结构错误（data/per_page）、列表项缺字段；
D2 详情缺 comment_count/customer_email/is_deleted；
D3 创建返回 200 且无 Location；
D4 校验错误是 400 + message，不是 422 结构化；
D5 无角色 403 校验；
D6 batch 未实现；
D7 旧令牌不兼容/不升级/不撤销/不校验过期；
D8 列表逐行查询（性能基线）。
"""
from django.db import connection

from .authlib import issue_token, verify_password, verify_token
from .exceptions import allow_methods, bearer_token, err, json_response, read_json_object, validation
from .models import Comment, Customer, Ticket
from .parsing import fmt_utc, now_utc


def _auth(request):
    user_payload = verify_token(bearer_token(request))
    if user_payload is None:
        return None, None, err(401, "unauthorized", "认证凭据无效")
    return user_payload[0], user_payload[1], None


def _fmt_ticket(t):
    return {
        "id": t.id,
        "ticket_no": t.ticket_no,
        "customer_id": t.customer_id,
        "customer_name": t.customer.name,
        "subject": t.subject,
        "status": t.status,
        "priority": t.priority,
        "amount_cents": t.amount_cents,
        "created_at": fmt_utc(t.created_at),
        "updated_at": fmt_utc(t.updated_at),
        "comment_count": Comment.objects.filter(ticket_id=t.id, is_deleted=False).count(),
    }


def _fmt_detail(t):
    # D2：缺少 comment_count / customer_email / is_deleted
    return {
        "id": t.id,
        "ticket_no": t.ticket_no,
        "customer_id": t.customer_id,
        "customer_name": t.customer.name,
        "subject": t.subject,
        "description": t.description,
        "status": t.status,
        "priority": t.priority,
        "amount_cents": t.amount_cents,
        "created_at": fmt_utc(t.created_at),
        "updated_at": fmt_utc(t.updated_at),
    }


@allow_methods("GET")
def health(request):
    return json_response({"status": "ok", "service": "ticketkit", "version": "1.0"})


@allow_methods("POST")
def login(request):
    data, e = read_json_object(request)
    if e:
        return e
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    user = Customer.objects.filter(email=email, is_deleted=False).first()
    if user is None or not verify_password(password, user.password_hash):
        return err(401, "unauthorized", "邮箱或密码错误")
    token, expires = issue_token(user)
    return json_response({"token": token, "token_type": "Bearer", "expires_at": expires,
                          "user": {"id": user.id, "email": user.email, "name": user.name, "role": user.role}})


@allow_methods("POST")
def logout(request):
    user, payload, e = _auth(request)
    if e:
        return e
    return json_response({"ok": True})


@allow_methods("GET", "POST")
def tickets_collection(request):
    user, payload, e = _auth(request)
    if e:
        return e
    if request.method == "GET":
        page = int(request.GET.get("page", "1"))
        size = int(request.GET.get("page_size", "20"))
        rows = list(Ticket.objects.filter(is_deleted=False).order_by("-created_at", "-id"))
        total = len(rows)
        items = [_fmt_ticket(t) for t in rows[(page - 1) * size: page * size]]
        # D1：错误的分页键名
        return json_response({"data": items, "total": total, "page": page, "per_page": size})
    data, e = read_json_object(request)
    if e:
        return e
    missing = [f for f in ("customer_id", "subject", "description", "priority", "amount_cents") if f not in data]
    if missing:
        # D4：400 + 旧结构
        return json_response({"message": "请求校验失败", "missing": missing}, status=400)
    customer = Customer.objects.filter(id=data["customer_id"], is_deleted=False).first()
    if customer is None:
        return json_response({"message": "客户不存在"}, status=400)
    max_id = Ticket.objects.order_by("-id").values_list("id", flat=True).first() or 0
    new_id = max_id + 1
    now = now_utc()
    t = Ticket.objects.create(
        id=new_id, ticket_no="T2026-%05d" % new_id, customer=customer, subject=data["subject"],
        description=data["description"], status="open", priority=data["priority"],
        amount_cents=data["amount_cents"], created_at=now, updated_at=now, is_deleted=False,
    )
    # D3：200，且没有 Location
    return json_response(_fmt_detail(t), status=200)


@allow_methods("GET")
def tickets_batch(request):
    user, payload, e = _auth(request)
    if e:
        return e
    # D6：批量接口未实现
    return err(404, "not_found", "接口不存在")


@allow_methods("GET", "PATCH", "DELETE")
def ticket_detail(request, ticket_id):
    user, payload, e = _auth(request)
    if e:
        return e
    t = Ticket.objects.filter(id=ticket_id, is_deleted=False).first()
    if t is None:
        return err(404, "not_found", "工单不存在")
    if request.method == "GET":
        return json_response(_fmt_detail(t))
    if request.method == "PATCH":
        data, e = read_json_object(request)
        if e:
            return e
        # D5：未校验员工角色
        if "status" in data:
            t.status = data["status"]
        if "priority" in data:
            t.priority = data["priority"]
        t.updated_at = now_utc()
        t.save()
        return json_response(_fmt_detail(t))
    t.is_deleted = True
    t.updated_at = now_utc()
    t.save()
    return json_response({"id": ticket_id, "deleted": True})


@allow_methods("GET", "POST")
def ticket_comments(request, ticket_id):
    user, payload, e = _auth(request)
    if e:
        return e
    t = Ticket.objects.filter(id=ticket_id, is_deleted=False).first()
    if t is None:
        return err(404, "not_found", "工单不存在")
    if request.method == "GET":
        page = int(request.GET.get("page", "1"))
        size = int(request.GET.get("page_size", "20"))
        rows = list(Comment.objects.filter(ticket_id=ticket_id, is_deleted=False).select_related("author").order_by("created_at", "id"))
        total = len(rows)
        items = [{"id": c.id, "ticket_id": c.ticket_id, "author_id": c.author_id,
                  "author_name": c.author.name, "body": c.body, "is_internal": c.is_internal,
                  "created_at": fmt_utc(c.created_at)} for c in rows[(page - 1) * size: page * size]]
        return json_response({"items": items, "total": total, "page": page, "page_size": size})
    data, e = read_json_object(request)
    if e:
        return e
    max_id = Comment.objects.order_by("-id").values_list("id", flat=True).first() or 0
    new_id = max_id + 1
    c = Comment.objects.create(id=new_id, ticket=t, author=user, body=data.get("body", ""),
                               is_internal=bool(data.get("is_internal", False)), created_at=now_utc(),
                               is_deleted=False)
    return json_response({"id": c.id, "ticket_id": c.ticket_id, "author_id": c.author_id,
                          "author_name": user.name, "body": c.body, "is_internal": c.is_internal,
                          "created_at": fmt_utc(c.created_at)}, status=201)


@allow_methods("GET")
def customers_collection(request):
    user, payload, e = _auth(request)
    if e:
        return e
    # D5：未限制员工
    page = int(request.GET.get("page", "1"))
    size = int(request.GET.get("page_size", "20"))
    rows = list(Customer.objects.filter(is_deleted=False).order_by("id"))
    total = len(rows)
    items = [{"id": c.id, "code": c.code, "name": c.name, "email": c.email, "tier": c.tier,
              "credit_cents": c.credit_cents, "created_at": fmt_utc(c.created_at)}
             for c in rows[(page - 1) * size: page * size]]
    return json_response({"items": items, "total": total, "page": page, "page_size": size})


@allow_methods("GET")
def customer_detail(request, customer_id):
    user, payload, e = _auth(request)
    if e:
        return e
    c = Customer.objects.filter(id=customer_id, is_deleted=False).first()
    if c is None:
        return err(404, "not_found", "客户不存在")
    return json_response({"id": c.id, "code": c.code, "name": c.name, "email": c.email,
                          "tier": c.tier, "credit_cents": c.credit_cents,
                          "created_at": fmt_utc(c.created_at)})


@allow_methods("GET")
def stats_overview(request):
    user, payload, e = _auth(request)
    if e:
        return e
    # D5：未限制员工；D8：逐表全量加载
    tickets = list(Ticket.objects.all())
    by_status = {}
    by_priority = {}
    for t in tickets:
        if not t.is_deleted:
            by_status[t.status] = by_status.get(t.status, 0) + 1
            by_priority[t.priority] = by_priority.get(t.priority, 0) + 1
    return json_response({
        "customers": Customer.objects.filter(is_deleted=False).count(),
        "tickets": sum(by_status.values()),
        "comments": Comment.objects.filter(is_deleted=False).count(),
        "deleted_customers": Customer.objects.filter(is_deleted=True).count(),
        "deleted_tickets": Ticket.objects.filter(is_deleted=True).count(),
        "deleted_comments": Comment.objects.filter(is_deleted=True).count(),
        "by_status": by_status,
        "by_priority": by_priority,
    })
