"""旧服务认证接口：POST /api/auth/login 与 POST /api/auth/logout。"""
from flask import Blueprint, g

from auth import append_revoked, issue_token, verify_password
from db import get_session
from models import AuthToken, Customer
from utils import fmt_utc, now_utc
from .helpers import err, read_json_object, require_auth, validation

bp = Blueprint("auth_views", __name__)


@bp.post("/api/auth/login")
def login():
    session = get_session()
    data, e = read_json_object()
    if e:
        return e
    errs = {}
    if "email" not in data:
        errs["email"] = "email 必填"
    elif not isinstance(data["email"], str) or not data["email"].strip():
        errs["email"] = "email 必须为非空字符串"
    if "password" not in data:
        errs["password"] = "password 必填"
    elif not isinstance(data["password"], str) or not data["password"]:
        errs["password"] = "password 必须为非空字符串"
    if errs:
        return validation(errs)
    user = session.query(Customer).filter(Customer.email == data["email"].strip().lower()).first()
    if user is None or user.is_deleted or not verify_password(data["password"], user.password_hash):
        return err(401, "unauthorized", "邮箱或密码错误")
    token, expires = issue_token(session, user, kind="old")
    return {
        "token": token,
        "token_type": "Bearer",
        "expires_at": expires,
        "user": {"id": user.id, "email": user.email, "name": user.name, "role": user.role},
    }


@bp.post("/api/auth/logout")
@require_auth()
def logout():
    session = g.session
    row = session.get(AuthToken, g.token_payload["jti"])
    if row is not None and not row.revoked_text:
        row.revoked_text = fmt_utc(now_utc())
        session.commit()
    append_revoked(g.token_payload["jti"])
    return {"ok": True}
