"""参考解（solution-ref）：DRF APIView + Serializer 渲染；认证/健康/登录/登出为轻量函数视图。"""
from django.db import connection, transaction
from django.db.models import Q
from rest_framework.response import Response
from rest_framework.views import APIView

from . import api_common as C
from .authlib import issue_token, revoke_jti, upgrade_if_needed, verify_password
from .exceptions import err, json_response, read_json_object, validation
from .models import Comment, Customer, Ticket, Token
from .parsing import now_utc
from .serializers import (
    CommentSerializer, CustomerDetailSerializer, CustomerListSerializer,
    TicketDetailSerializer, TicketListSerializer,
)
from .services import annotate_customers, annotate_tickets, stats_payload


class BaseAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def http_method_not_allowed(self, request, *args, **kwargs):
        # 基线缺陷：405 文案未本地化（"Method Not Allowed"），K7 不通过。
        return Response({"error": {"code": "method_not_allowed", "message": "Method Not Allowed"}}, status=405)


def _next_id(table):
    with connection.cursor() as cur:
        cur.execute("SELECT nextval(pg_get_serial_sequence(%s,'id'))", [table])
        return cur.fetchone()[0]


class TicketCollectionView(BaseAPIView):
    def get(self, request):
        user, _payload, e = C.authenticate(request)
        if e:
            return e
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
        return Response({"items": TicketListSerializer(items, many=True).data, "total": total,
                         "page": page, "page_size": size})

    def post(self, request):
        user, _payload, e = C.authenticate(request)
        if e:
            return e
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
                id=new_id, ticket_no="T2026-%05d" % new_id, customer=customer,
                subject=data["subject"], description=data["description"], status="open",
                priority=data["priority"], amount_cents=data["amount_cents"],
                created_at=now, updated_at=now, is_deleted=False,
            )
        t.comment_count = 0
        resp = Response(TicketDetailSerializer(t).data, status=201)
        resp["Location"] = "/api/tickets/%d" % new_id
        return resp


class TicketDetailView(BaseAPIView):
    def _ticket(self, request, ticket_id, allow_deleted=False):
        qs = annotate_tickets(Ticket.objects.all())
        if not allow_deleted:
            qs = qs.filter(is_deleted=False)
        return qs.filter(id=ticket_id).first()

    def get(self, request, ticket_id):
        user, _payload, e = C.authenticate(request)
        if e:
            return e
        inc = request.GET.get("include_deleted", "false")
        if inc not in ("true", "false"):
            return validation({"include_deleted": "include_deleted 必须是 true 或 false"})
        include_deleted = inc == "true"
        if include_deleted and user.role not in C.STAFF:
            return err(403, "forbidden", "无权执行此操作")
        t = self._ticket(request, ticket_id, include_deleted)
        if t is None:
            return err(404, "not_found", "工单不存在")
        return Response(TicketDetailSerializer(t).data)

    def patch(self, request, ticket_id):
        user, _payload, e = C.authenticate(request, roles=C.STAFF)
        if e:
            return e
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
        t = self._ticket(request, ticket_id, False)
        return Response(TicketDetailSerializer(t).data)

    def delete(self, request, ticket_id):
        user, _payload, e = C.authenticate(request, roles=C.STAFF)
        if e:
            return e
        t = Ticket.objects.filter(id=ticket_id, is_deleted=False).first()
        if t is None:
            return err(404, "not_found", "工单不存在")
        t.is_deleted = True
        t.updated_at = now_utc()
        t.save(update_fields=["is_deleted", "updated_at"])
        return Response({"id": ticket_id, "deleted": True})


class TicketBatchView(BaseAPIView):
    def get(self, request):
        user, _payload, e = C.authenticate(request)
        if e:
            return e
        ids, e = C.parse_ids(request.GET.get("ids"))
        if e:
            return e
        qs = annotate_tickets(Ticket.objects.filter(id__in=ids, is_deleted=False))
        by_id = {t.id: t for t in qs}
        # 基线缺陷：批量查询按 id 升序返回，未保持请求顺序，K8 不通过。
        items = sorted([by_id[i] for i in ids if i in by_id], key=lambda t: t.id)
        missing = sorted(i for i in ids if i not in by_id)
        return Response({"items": TicketListSerializer(items, many=True).data, "missing": missing})


class TicketCommentsView(BaseAPIView):
    def get(self, request, ticket_id):
        user, _payload, e = C.authenticate(request)
        if e:
            return e
        if not Ticket.objects.filter(id=ticket_id, is_deleted=False).exists():
            return err(404, "not_found", "工单不存在")
        page, size, e = C.parse_page(request)
        if e:
            return e
        qs = Comment.objects.select_related("author").filter(ticket_id=ticket_id, is_deleted=False).order_by("created_at", "id")
        total = qs.count()
        items = list(qs[(page - 1) * size: page * size])
        return Response({"items": CommentSerializer(items, many=True).data, "total": total,
                         "page": page, "page_size": size})

    def post(self, request, ticket_id):
        user, _payload, e = C.authenticate(request)
        if e:
            return e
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
            c = Comment.objects.create(
                id=new_id, ticket=ticket, author=user, body=data["body"],
                is_internal=internal, created_at=now_utc(), is_deleted=False,
            )
        c.author = user
        resp = Response(CommentSerializer(c).data, status=201)
        resp["Location"] = "/api/tickets/%d/comments/%d" % (ticket_id, new_id)
        return resp


class CustomerCollectionView(BaseAPIView):
    def get(self, request):
        user, _payload, e = C.authenticate(request, roles=C.STAFF)
        if e:
            return e
        page, size, e = C.parse_page(request)
        if e:
            return e
        qs = annotate_customers(Customer.objects.filter(is_deleted=False)).order_by("id")
        total = qs.count()
        items = list(qs[(page - 1) * size: page * size])
        return Response({"items": CustomerListSerializer(items, many=True).data, "total": total,
                         "page": page, "page_size": size})


class CustomerDetailView(BaseAPIView):
    def get(self, request, customer_id):
        user, _payload, e = C.authenticate(request)
        if e:
            return e
        if user.role not in C.STAFF and user.id != customer_id:
            return err(403, "forbidden", "无权执行此操作")
        c = annotate_customers(Customer.objects.filter(id=customer_id, is_deleted=False)).first()
        if c is None:
            return err(404, "not_found", "客户不存在")
        c.recent_tickets = list(
            annotate_tickets(Ticket.objects.filter(customer_id=customer_id, is_deleted=False))
            .order_by("-created_at", "-id")[:5])
        return Response(CustomerDetailSerializer(c).data)


class StatsOverviewView(BaseAPIView):
    def get(self, request):
        user, _payload, e = C.authenticate(request, roles=C.STAFF)
        if e:
            return e
        return Response(stats_payload())


# ---- 轻量函数视图（不经过 DRF 渲染）----

def health(request):
    if request.method != "GET":
        return err(405, "method_not_allowed", "方法不允许")
    # 基线缺陷：健康检查尚未接线（P1 契约自检与 P3 不通过）。
    return err(503, "unavailable", "服务未就绪")


def login(request):
    if request.method != "POST":
        return err(405, "method_not_allowed", "方法不允许")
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
        return err(405, "method_not_allowed", "方法不允许")
    user, payload, e = C.authenticate(request)
    if e:
        return e
    Token.objects.filter(jti=payload["jti"], revoked_at__isnull=True).update(revoked_at=now_utc())
    revoke_jti(payload["jti"])
    return json_response({"ok": True})


tickets_collection = TicketCollectionView.as_view()
ticket_detail = TicketDetailView.as_view()
tickets_batch = TicketBatchView.as_view()
ticket_comments = TicketCommentsView.as_view()
customers_collection = CustomerCollectionView.as_view()
customer_detail = CustomerDetailView.as_view()
stats_overview = StatsOverviewView.as_view()
