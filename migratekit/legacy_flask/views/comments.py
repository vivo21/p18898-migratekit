"""旧服务评论接口：GET/POST /api/tickets/<id>/comments。"""
from flask import Blueprint, g, jsonify, request

from db import get_session
from models import Comment, Ticket
from utils import fmt_utc, now_utc, parse_legacy_time
from .helpers import STAFF, comment_row, err, pagination, read_json_object, require_auth, validation

bp = Blueprint("comments", __name__)


@bp.get("/api/tickets/<int:ticket_id>/comments")
@require_auth()
def list_comments(ticket_id):
    session = g.session
    t = session.get(Ticket, ticket_id)
    if t is None or t.is_deleted:
        return err(404, "not_found", "工单不存在")
    page, size, e = pagination()
    if e:
        return e
    rows = session.query(Comment).filter(Comment.ticket_id == ticket_id, Comment.is_deleted == 0).all()
    rows.sort(key=lambda c: (parse_legacy_time(c.created_text), c.id))
    total = len(rows)
    items = [comment_row(session, c) for c in rows[(page - 1) * size: page * size]]
    return {"items": items, "total": total, "page": page, "page_size": size}


@bp.post("/api/tickets/<int:ticket_id>/comments")
@require_auth()
def create_comment(ticket_id):
    session = g.session
    data, e = read_json_object()
    if e:
        return e
    errs = {}
    if "body" not in data:
        errs["body"] = "body 必填"
    elif not isinstance(data["body"], str) or not data["body"].strip() or len(data["body"]) > 2000:
        errs["body"] = "评论内容必须为 1 到 2000 个字符"
    internal = data.get("is_internal", False)
    if "is_internal" in data and not isinstance(data["is_internal"], bool):
        errs["is_internal"] = "is_internal 必须为布尔值"
    if errs:
        return validation(errs)
    t = session.get(Ticket, ticket_id)
    if t is None or t.is_deleted:
        return err(404, "not_found", "工单不存在")
    if internal and g.user.role not in STAFF:
        return err(403, "forbidden", "无权执行此操作")
    max_id = session.query(Comment.id).order_by(Comment.id.desc()).first()
    new_id = (max_id[0] if max_id else 0) + 1
    now = now_utc()
    c = Comment(
        id=new_id, ticket_id=ticket_id, author_id=g.user.id, body=data["body"],
        is_internal=1 if internal else 0, created_text=fmt_utc(now), is_deleted=0,
    )
    session.add(c)
    session.commit()
    body = comment_row(session, c)
    resp = jsonify(body)
    resp.status_code = 201
    resp.headers["Location"] = "/api/tickets/%d/comments/%d" % (ticket_id, new_id)
    return resp
