"""查询注解：工单评论计数（相关子查询，避免大表 JOIN/GROUP BY）与客户工单计数。"""
from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce

from .models import Comment, Customer, Ticket


def annotate_tickets(qs):
    counts = (Comment.objects.filter(ticket_id=OuterRef("pk"), is_deleted=False)
              .values("ticket_id").annotate(c=Count("id")).values("c"))
    return qs.select_related("customer").annotate(
        comment_count=Coalesce(Subquery(counts, output_field=IntegerField()), Value(0)))


def annotate_customers(qs):
    return qs.annotate(
        ticket_count=Count("tickets", filter=Q(tickets__is_deleted=False)),
        open_ticket_count=Count("tickets", filter=Q(tickets__is_deleted=False, tickets__status="open")),
    )
