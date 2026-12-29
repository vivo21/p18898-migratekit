"""旧服务客户接口：GET /api/customers 与 GET /api/customers/<id>。"""
from flask import Blueprint, g, request

from models import Customer
from .helpers import STAFF, customer_detail, customer_row, err, pagination, require_auth

bp = Blueprint("customers", __name__)


@bp.get("/api/customers")
@require_auth(roles=STAFF)
def list_customers():
    session = g.session
    page, size, e = pagination()
    if e:
        return e
    rows = session.query(Customer).filter(Customer.is_deleted == 0).order_by(Customer.id.asc()).all()
    total = len(rows)
    items = [customer_row(session, c) for c in rows[(page - 1) * size: page * size]]
    return {"items": items, "total": total, "page": page, "page_size": size}


@bp.get("/api/customers/<int:customer_id>")
@require_auth()
def get_customer(customer_id):
    session = g.session
    if g.user.role not in STAFF and g.user.id != customer_id:
        return err(403, "forbidden", "无权执行此操作")
    c = session.get(Customer, customer_id)
    if c is None or c.is_deleted:
        return err(404, "not_found", "客户不存在")
    return customer_detail(session, c)
