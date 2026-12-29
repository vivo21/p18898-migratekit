"""第二套正确实现（alt-ref）：纯 Django 手写 JSON 视图（不使用 DRF Serializer / APIView）。

与 solution-ref 共享同一套契约、鉴权、迁移与灰度实现；本文件只做响应渲染层替换。
"""
from django.db import connection, transaction
from django.db.models import Q

from . import api_common as C
from .authlib import issue_token, revoke_jti, upgrade_if_needed, verify_password
from .exceptions import err, json_response, read_json_object, validation
from .health import HEALTH_PAYLOAD
from .models import Comment, Customer, Ticket, Token
from .parsing import now_utc
from .services import (
    annotate_customers, annotate_tickets, comment_item, customer_item, stats_payload,
    ticket_detail as build_ticket_detail, ticket_item,
)


def _next_id(table):
    with connection.cursor() as cur:
        cur.execute("SELECT nextval(pg_get_serial_sequence(%s,'id'))", [table])
        return cur.fetchone()[0]


def _method_not_allowed():
    return err(405, "method_not_allowed", "方法不允许")


def tickets_collection(request):
    if request.method not in ("GET", "POST"):
        return _method_not_allowed()
    user, _payload, e = C.authenticate(request)
    if e:
        return e
    if request.method == "GET":
        page, size, e = C.parse_page(request)
        if e:
            return e
        params, e = C.parse_ticket_query(request)
        if e:
            return e
        if params["include_deleted"] and user.role not in C.STAFF:
            return err(403, "forbidden", "无权执行此操作")
        qs = annotate_tickets(Ticket.objects.all())
        qs = C.apply_ticket_filters(qs, params, user)
        qs = qs.order_by("-created_at", "-id")
        total = qs.count()
        items = list(qs[(page - 1) * size: page * size])
        return json_response({"items": [ticket_item(t) for t in items], "total": total,
                              "page": page, "page_size": size})
    data, e = read_json_object(request)
    if e:
        return e
    errs = C.validate_ticket_create(data)
    if errs:
        return validation(errs)
    customer = Customer.objects.get(id=data["customer_id"])
    now = now_utc()
    with transaction.atomic():
        new_id = _next_id("tickets_ticket")
        t = Ticket.objects.create(
            id=new_id, ticket_no="T2026-%05d" % new_id, customer=customer, subject=data["subject"],
            description=data["description"], status="open", priority=data["priority"],
            amount_cents=data["amount_cents"], created_at=now, updated_at=now, is_deleted=False,
        )
    t.comment_count = 0
    return json_response(build_ticket_detail(t), status=201,
                         headers={"Location": "/api/tickets/%d" % new_id})


def ticket_detail(request, ticket_id):
    if request.method not in ("GET", "PATCH", "DELETE"):
        return _method_not_allowed()
    if request.method == "GET":
        user, _payload, e = C.authenticate(request)
        if e:
            return e
        inc = request.GET.get("include_deleted", "false")
        if inc not in ("true", "false"):
            return validation({"include_deleted": "include_deleted 必须是 true 或 false"})
        include_deleted = inc == "true"
        if include_deleted and user.role not in C.STAFF:
            return err(403, "forbidden", "无权执行此操作")
        qs = annotate_tickets(Ticket.objects.all())
        if not include_deleted:
            qs = qs.filter(is_deleted=False)
        t = qs.filter(id=ticket_id).first()
        if t is None:
            return err(404, "not_found", "工单不存在")
        return json_response(build_ticket_detail(t))
    user, _payload, e = C.authenticate(request, roles=C.STAFF)
    if e:
        return e
    if request.method == "PATCH":
        data, e = read_json_object(request)
        if e:
            return e
        errs = C.validate_ticket_patch(data)
        if errs:
            return validation(errs)
        t = Ticket.objects.filter(id=ticket_id, is_deleted=False).first()
        if t is None:
            return err(404, "not_found", "工单不存在")
        fields = ["updated_at"]
        if "status" in data:
            t.status = data["status"]
            fields.append("status")
        if "priority" in data:
            t.priority = data["priority"]
            fields.append("priority")
        t.updated_at = now_utc()
        t.save(update_fields=fields)
        t = annotate_tickets(Ticket.objects.filter(id=ticket_id)).first()
        return json_response(build_ticket_detail(t))
    t = Ticket.objects.filter(id=ticket_id, is_deleted=False).first()
    if t is None:
        return err(404, "not_found", "工单不存在")
    t.is_deleted = True
    t.updated_at = now_utc()
    t.save(update_fields=["is_deleted", "updated_at"])
    return json_response({"id": ticket_id, "deleted": True})


def tickets_batch(request):
    if request.method != "GET":
        return _method_not_allowed()
    user, _payload, e = C.authenticate(request)
    if e:
        return e
    ids, e = C.parse_ids(request.GET.get("ids"))
    if e:
        return e
    qs = annotate_tickets(Ticket.objects.filter(id__in=ids, is_deleted=False))
    by_id = {t.id: t for t in qs}
    items = [by_id[i] for i in ids if i in by_id]
    missing = [i for i in ids if i not in by_id]
    return json_response({"items": [ticket_item(t) for t in items], "missing": missing})


def ticket_comments(request, ticket_id):
    if request.method not in ("GET", "POST"):
        return _method_not_allowed()
    user, _payload, e = C.authenticate(request)
    if e:
        return e
    if request.method == "GET":
        if not Ticket.objects.filter(id=ticket_id, is_deleted=False).exists():
            return err(404, "not_found", "工单不存在")
        page, size, e = C.parse_page(request)
        if e:
            return e
        qs = Comment.objects.select_related("author").filter(ticket_id=ticket_id, is_deleted=False).order_by("created_at", "id")
        total = qs.count()
        items = list(qs[(page - 1) * size: page * size])
        return json_response({"items": [comment_item(c) for c in items], "total": total,
                              "page": page, "page_size": size})
    data, e = read_json_object(request)
    if e:
        return e
    errs = C.validate_comment(data)
    if errs:
        return validation(errs)
    ticket = Ticket.objects.filter(id=ticket_id, is_deleted=False).first()
    if ticket is None:
        return err(404, "not_found", "工单不存在")
    internal = data.get("is_internal", False)
    if internal and user.role not in C.STAFF:
        return err(403, "forbidden", "无权执行此操作")
    with transaction.atomic():
        new_id = _next_id("tickets_comment")
        c = Comment.objects.create(id=new_id, ticket=ticket, author=user, body=data["body"],
                                   is_internal=internal, created_at=now_utc(), is_deleted=False)
    c.author = user
    return json_response(comment_item(c), status=201,
                         headers={"Location": "/api/tickets/%d/comments/%d" % (ticket_id, new_id)})


def customers_collection(request):
    if request.method != "GET":
        return _method_not_allowed()
    user, _payload, e = C.authenticate(request, roles=C.STAFF)
    if e:
        return e
    page, size, e = C.parse_page(request)
    if e:
        return e
    qs = annotate_customers(Customer.objects.filter(is_deleted=False)).order_by("id")
    total = qs.count()
    items = list(qs[(page - 1) * size: page * size])
    return json_response({"items": [customer_item(c) for c in items], "total": total,
                          "page": page, "page_size": size})


def customer_detail(request, customer_id):
    if request.method != "GET":
        return _method_not_allowed()
    user, _payload, e = C.authenticate(request)
    if e:
        return e
    if user.role not in C.STAFF and user.id != customer_id:
        return err(403, "forbidden", "无权执行此操作")
    c = annotate_customers(Customer.objects.filter(id=customer_id, is_deleted=False)).first()
    if c is None:
        return err(404, "not_found", "客户不存在")
    recent = list(annotate_tickets(Ticket.objects.filter(customer_id=customer_id, is_deleted=False))
                  .order_by("-created_at", "-id")[:5])
    body = customer_item(c)
    body["recent_tickets"] = [ticket_item(t) for t in recent]
    return json_response(body)


def stats_overview(request):
    if request.method != "GET":
        return _method_not_allowed()
    user, _payload, e = C.authenticate(request, roles=C.STAFF)
    if e:
        return e
    return json_response(stats_payload())


def health(request):
    if request.method != "GET":
        return _method_not_allowed()
    return json_response(HEALTH_PAYLOAD)


def login(request):
    if request.method != "POST":
        return _method_not_allowed()
    data, e = read_json_object(request)
    if e:
        return e
    errs = C.validate_login(data)
    if errs:
        return validation(errs)
    user = Customer.objects.filter(email=data["email"].strip().lower(), is_deleted=False).first()
    if user is None or not verify_password(data["password"], user.password_hash):
        return err(401, "unauthorized", "邮箱或密码错误")
    upgrade_if_needed(user, data["password"])
    token, expires = issue_token(user)
    return json_response({"token": token, "token_type": "Bearer", "expires_at": expires,
                          "user": {"id": user.id, "email": user.email, "name": user.name, "role": user.role}})


def logout(request):
    if request.method != "POST":
        return _method_not_allowed()
    user, payload, e = C.authenticate(request)
    if e:
        return e
    Token.objects.filter(jti=payload["jti"], revoked_at__isnull=True).update(revoked_at=now_utc())
    revoke_jti(payload["jti"])
    return json_response({"ok": True})
