"""旧服务公共响应/校验/鉴权与对象序列化。"""
from datetime import timedelta
from functools import wraps

from flask import g, jsonify, request

from auth import verify_token
from config import PRIORITIES, ROLES, STATUSES
from db import get_session
from models import AuthToken, Comment, Customer, Ticket
from utils import fmt_utc, parse_amount_cents, parse_legacy_time

STAFF = ("agent", "admin")


def _ascii_digits(value):
    return isinstance(value, str) and len(value) > 0 and all("0" <= c <= "9" for c in value)


def err(status, code, message, fields=None):
    body = {"error": {"code": code, "message": message}}
    if fields is not None:
        body["error"]["fields"] = fields
    return jsonify(body), status


def validation(fields):
    return err(422, "validation_error", "请求校验失败", fields)


def bearer_token():
    raw = request.headers.get("Authorization", "")
    if raw.startswith("Bearer "):
        return raw[7:].strip()
    return None


def require_auth(roles=None):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            session = get_session()
            token = bearer_token()
            user, payload = verify_token(session, token)
            if user is None:
                return err(401, "unauthorized", "认证凭据无效")
            g.user = user
            g.token_payload = payload
            g.session = session
            if roles is not None and user.role not in roles:
                return err(403, "forbidden", "无权执行此操作")
            return fn(*args, **kwargs)
        return wrapper
    return deco


def read_json_object():
    raw = request.get_data(as_text=True)
    import json
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        return None, err(400, "bad_request", "请求体不是有效的 JSON")
    if raw == "" or raw is None:
        return None, err(400, "bad_request", "请求体不是有效的 JSON")
    if not isinstance(data, dict):
        return None, err(400, "bad_request", "请求体必须是 JSON 对象")
    return data, None


def parse_int_param(name, raw, default, lo, hi, message):
    if raw is None:
        return default, None
    if not _ascii_digits(raw):
        return None, validation({name: message})
    val = int(raw)
    if val < lo or (hi is not None and val > hi):
        return None, validation({name: message})
    return val, None


PAGE_MSG = "page 必须为正整数"
SIZE_MSG = "page_size 必须在 1 到 100 之间"


def pagination():
    page, e = parse_int_param("page", request.args.get("page"), 1, 1, None, PAGE_MSG)
    if e:
        return None, None, e
    size, e = parse_int_param("page_size", request.args.get("page_size"), 20, 1, 100, SIZE_MSG)
    if e:
        return None, None, e
    return page, size, None


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def ticket_row(session, t):
    return {
        "id": t.id,
        "ticket_no": t.ticket_no,
        "customer_id": t.customer_id,
        "customer_name": t.customer.name,
        "subject": t.subject,
        "status": t.status,
        "priority": t.priority,
        "amount_cents": parse_amount_cents(t.amount_text),
        "created_at": fmt_utc(parse_legacy_time(t.created_text)),
        "updated_at": fmt_utc(parse_legacy_time(t.updated_text)),
        "comment_count": session.query(Comment).filter(
            Comment.ticket_id == t.id, Comment.is_deleted == 0).count(),
    }


def ticket_detail(session, t):
    row = ticket_row(session, t)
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


def comment_row(session, c):
    return {
        "id": c.id,
        "ticket_id": c.ticket_id,
        "author_id": c.author_id,
        "author_name": c.author.name,
        "body": c.body,
        "is_internal": bool(c.is_internal),
        "created_at": fmt_utc(parse_legacy_time(c.created_text)),
    }


def customer_row(session, c):
    ticket_count = session.query(Ticket).filter(
        Ticket.customer_id == c.id, Ticket.is_deleted == 0).count()
    open_count = session.query(Ticket).filter(
        Ticket.customer_id == c.id, Ticket.is_deleted == 0, Ticket.status == "open").count()
    return {
        "id": c.id,
        "code": c.code,
        "name": c.name,
        "email": c.email,
        "tier": c.tier,
        "credit_cents": parse_amount_cents(c.credit_text),
        "ticket_count": ticket_count,
        "open_ticket_count": open_count,
        "created_at": fmt_utc(parse_legacy_time(c.created_text)),
    }


def customer_detail(session, c):
    row = customer_row(session, c)
    rows = session.query(Ticket).filter(Ticket.customer_id == c.id, Ticket.is_deleted == 0).all()
    rows.sort(key=lambda t: (parse_legacy_time(t.created_text), t.id), reverse=True)
    row["recent_tickets"] = [ticket_row(session, t) for t in rows[:5]]
    return row
