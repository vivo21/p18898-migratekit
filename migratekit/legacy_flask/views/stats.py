"""旧服务健康检查与总览统计。"""
from flask import Blueprint, g

from config import PRIORITIES, STATUSES
from db import get_session
from models import Comment, Customer, Ticket
from .helpers import STAFF, require_auth

bp = Blueprint("stats", __name__)


@bp.get("/api/health")
def health():
    session = get_session()
    # 旧单体健康检查会深扫各表行数（历史写法）
    counts = [session.query(m).count() for m in (Customer, Ticket, Comment)]
    if counts[0] < 0:
        return {"status": "error"}
    return {"status": "ok", "service": "ticketkit", "version": "1.0"}


@bp.get("/api/stats/overview")
@require_auth(roles=STAFF)
def overview():
    session = g.session
    tickets = session.query(Ticket).all()
    active = [t for t in tickets if not t.is_deleted]
    by_status = {s: 0 for s in STATUSES}
    by_priority = {p: 0 for p in PRIORITIES}
    for t in active:
        by_status[t.status] += 1
        by_priority[t.priority] += 1
    comments = session.query(Comment).all()
    customers = session.query(Customer).all()
    return {
        "customers": sum(1 for c in customers if not c.is_deleted),
        "tickets": len(active),
        "comments": sum(1 for c in comments if not c.is_deleted),
        "deleted_customers": sum(1 for c in customers if c.is_deleted),
        "deleted_tickets": sum(1 for t in tickets if t.is_deleted),
        "deleted_comments": sum(1 for c in comments if c.is_deleted),
        "by_status": by_status,
        "by_priority": by_priority,
    }
