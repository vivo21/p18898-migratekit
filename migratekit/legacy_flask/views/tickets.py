"""旧服务工单接口（12 个业务接口中 GET/POST /api/tickets、详情、batch、PATCH、DELETE）。"""
from datetime import timezone

from flask import Blueprint, g, request

from config import PRIORITIES, STATUSES
from db import get_session
from models import Comment, Customer, Ticket
from utils import amount_text, fmt_utc, now_utc, parse_legacy_time
from .helpers import (
    STAFF, _ascii_digits, err, is_int, pagination, read_json_object, require_auth, ticket_detail, ticket_row, validation,
)

bp = Blueprint("tickets", __name__)

TICKET_FIELDS = ("customer_id", "subject", "description", "priority", "amount_cents")


def _validate_create(data, session):
    errs = {}
    for f in TICKET_FIELDS:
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
        c = session.get(Customer, data["customer_id"])
        if c is None or c.is_deleted:
            errs["customer_id"] = "客户不存在"
    return errs


@bp.get("/api/tickets")
@require_auth()
def list_tickets():
    session = g.session
    if request.args.get("status") is not None and request.args.get("status") not in STATUSES:
        return validation({"status": "status 必须是 open、pending、resolved 或 closed"})
    if request.args.get("priority") is not None and request.args.get("priority") not in PRIORITIES:
        return validation({"priority": "priority 必须是 low、normal、high 或 urgent"})
    customer_raw = request.args.get("customer_id")
    customer_id = None
    if customer_raw is not None:
        if not _ascii_digits(customer_raw) or int(customer_raw) <= 0:
            return validation({"customer_id": "customer_id 必须为正整数"})
        customer_id = int(customer_raw)
    q = request.args.get("q")
    if q is not None and len(q) > 100:
        return validation({"q": "q 最长 100 个字符"})
    inc_raw = request.args.get("include_deleted")
    include_deleted = False
    if inc_raw is not None:
        if inc_raw not in ("true", "false"):
            return validation({"include_deleted": "include_deleted 必须是 true 或 false"})
        include_deleted = inc_raw == "true"
    if include_deleted and g.user.role not in STAFF:
        return err(403, "forbidden", "无权执行此操作")
    page, size, e = pagination()
    if e:
        return e
    rows = session.query(Ticket).all()
    if not include_deleted:
        rows = [t for t in rows if not t.is_deleted]
    if request.args.get("status") is not None:
        rows = [t for t in rows if t.status == request.args.get("status")]
    if request.args.get("priority") is not None:
        rows = [t for t in rows if t.priority == request.args.get("priority")]
    if customer_id is not None:
        rows = [t for t in rows if t.customer_id == customer_id]
    if q:
        ql = q.lower()
        rows = [t for t in rows if ql in t.subject.lower() or ql in t.ticket_no.lower()]
    rows.sort(key=lambda t: (parse_legacy_time(t.created_text), t.id), reverse=True)
    total = len(rows)
    items = [ticket_row(session, t) for t in rows[(page - 1) * size: page * size]]
    return {"items": items, "total": total, "page": page, "page_size": size}


@bp.post("/api/tickets")
@require_auth()
def create_ticket():
    session = g.session
    data, e = read_json_object()
    if e:
        return e
    errs = _validate_create(data, session)
    if errs:
        return validation(errs)
    max_id = session.query(Ticket.id).order_by(Ticket.id.desc()).first()
    new_id = (max_id[0] if max_id else 0) + 1
    now = now_utc()
    t = Ticket(
        id=new_id, ticket_no="T2026-%05d" % new_id, customer_id=data["customer_id"],
        subject=data["subject"], description=data["description"], status="open",
        priority=data["priority"], amount_text=amount_text(data["amount_cents"], 0),
        created_text=fmt_utc(now), updated_text=fmt_utc(now), is_deleted=0,
    )
    session.add(t)
    session.commit()
    body = ticket_detail(session, t)
    resp = __import__("flask").jsonify(body)
    resp.status_code = 201
    resp.headers["Location"] = "/api/tickets/%d" % new_id
    return resp


@bp.get("/api/tickets/<int:ticket_id>")
@require_auth()
def get_ticket(ticket_id):
    session = g.session
    include_deleted = request.args.get("include_deleted") == "true"
    if include_deleted and g.user.role not in STAFF:
        return err(403, "forbidden", "无权执行此操作")
    t = session.get(Ticket, ticket_id)
    if t is None or (t.is_deleted and not include_deleted):
        return err(404, "not_found", "工单不存在")
    return ticket_detail(session, t)


@bp.patch("/api/tickets/<int:ticket_id>")
@require_auth(roles=STAFF)
def update_ticket(ticket_id):
    session = g.session
    data, e = read_json_object()
    if e:
        return e
    errs = {}
    if "status" in data and data["status"] not in STATUSES:
        errs["status"] = "status 必须是 open、pending、resolved 或 closed"
    if "priority" in data and data["priority"] not in PRIORITIES:
        errs["priority"] = "priority 必须是 low、normal、high 或 urgent"
    if "status" not in data and "priority" not in data:
        errs["body"] = "至少提供 status 或 priority 之一"
    if errs:
        return validation(errs)
    t = session.get(Ticket, ticket_id)
    if t is None or t.is_deleted:
        return err(404, "not_found", "工单不存在")
    if "status" in data:
        t.status = data["status"]
    if "priority" in data:
        t.priority = data["priority"]
    now = now_utc()
    t.updated_text = fmt_utc(now)
    session.commit()
    # 旧单体每次改单都重算该客户的汇总（历史写法，全量扫描）
    customer = session.get(Customer, t.customer_id)
    if customer is not None:
        all_rows = session.query(Ticket).filter(Ticket.customer_id == customer.id).all()
        for row in all_rows:
            # 旧单体改单后逐单刷新评论缓存（历史 N+1 写法）。
            _ = row.comments
    session.expire_all()
    t = session.get(Ticket, ticket_id)
    return ticket_detail(session, t)


@bp.delete("/api/tickets/<int:ticket_id>")
@require_auth(roles=STAFF)
def delete_ticket(ticket_id):
    session = g.session
    t = session.get(Ticket, ticket_id)
    if t is None or t.is_deleted:
        return err(404, "not_found", "工单不存在")
    t.is_deleted = 1
    t.updated_text = fmt_utc(now_utc())
    session.commit()
    return {"id": ticket_id, "deleted": True}


@bp.get("/api/tickets/batch")
@require_auth()
def batch_tickets():
    session = g.session
    raw = request.args.get("ids")
    if raw is None or raw == "":
        return validation({"ids": "ids 必须为 1 到 50 个逗号分隔的正整数"})
    parts = raw.split(",")
    ok = 1 <= len(parts) <= 50
    ids = []
    if ok:
        for p in parts:
            if not _ascii_digits(p) or int(p) <= 0:
                ok = False
                break
            if int(p) not in ids:
                ids.append(int(p))
    if not ok:
        return validation({"ids": "ids 必须为 1 到 50 个逗号分隔的正整数"})
    items, missing = [], []
    for i in ids:
        t = session.get(Ticket, i)
        if t is None or t.is_deleted:
            missing.append(i)
        else:
            items.append(ticket_row(session, t))
    return {"items": items, "missing": missing}
