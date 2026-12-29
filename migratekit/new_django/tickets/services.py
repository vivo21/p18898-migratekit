"""查询注解与响应对象构造（供第二实现与统计复用；参考解使用 DRF Serializer 渲染）。"""
from django.db.models import Count, Q

from .models import Comment, Customer, Ticket
from .parsing import fmt_utc


def annotate_tickets(qs):
    return qs.select_related("customer").annotate(
        comment_count=Count("comments", filter=Q(comments__is_deleted=False)))


def ticket_item(t):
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
        "comment_count": t.comment_count,
    }


def ticket_detail(t):
    row = ticket_item(t)
    row.update({
        "customer_email": t.customer.email,
        "description": t.description,
        "is_deleted": bool(t.is_deleted),
    })
    return {
        k: row[k] for k in (
            "id", "ticket_no", "customer_id", "customer_name", "customer_email", "subject",
            "description", "status", "priority", "amount_cents", "created_at", "updated_at",
            "comment_count", "is_deleted",
        )
    }


def comment_item(c):
    return {
        "id": c.id,
        "ticket_id": c.ticket_id,
        "author_id": c.author_id,
        "author_name": c.author.name,
        "body": c.body,
        "is_internal": bool(c.is_internal),
        "created_at": fmt_utc(c.created_at),
    }


def annotate_customers(qs):
    return qs.annotate(
        ticket_count=Count("tickets", filter=Q(tickets__is_deleted=False)),
        open_ticket_count=Count("tickets", filter=Q(tickets__is_deleted=False, tickets__status="open")),
    )


def customer_item(c):
    return {
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "email": c.email,
        "tier": c.tier,
        "credit_cents": c.credit_cents,
        "ticket_count": c.ticket_count,
        "open_ticket_count": c.open_ticket_count,
        "created_at": fmt_utc(c.created_at),
    }


def stats_payload():
    cust = Customer.objects.aggregate(
        active=Count("id", filter=Q(is_deleted=False)), deleted=Count("id", filter=Q(is_deleted=True)))
    tix = Ticket.objects.aggregate(
        active=Count("id", filter=Q(is_deleted=False)), deleted=Count("id", filter=Q(is_deleted=True)))
    com = Comment.objects.aggregate(
        active=Count("id", filter=Q(is_deleted=False)), deleted=Count("id", filter=Q(is_deleted=True)))
    by_status = {s: 0 for s in ("open", "pending", "resolved", "closed")}
    for row in Ticket.objects.filter(is_deleted=False).values("status").annotate(c=Count("id")):
        by_status[row["status"]] = row["c"]
    by_priority = {p: 0 for p in ("low", "normal", "high", "urgent")}
    for row in Ticket.objects.filter(is_deleted=False).values("priority").annotate(c=Count("id")):
        by_priority[row["priority"]] = row["c"]
    return {
        "customers": cust["active"],
        "tickets": tix["active"],
        "comments": com["active"],
        "deleted_customers": cust["deleted"],
        "deleted_tickets": tix["deleted"],
        "deleted_comments": com["deleted"],
        "by_status": by_status,
        "by_priority": by_priority,
    }
