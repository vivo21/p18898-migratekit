"""旧管理后台页面：GET /admin（登录页）、POST /admin/login、GET /admin/dashboard。"""
from flask import Blueprint, g, make_response, redirect, render_template, request

from auth import issue_token, verify_password, verify_token
from db import get_session
from models import Comment, Customer, Ticket

bp = Blueprint("admin_views", __name__)


@bp.get("/admin")
def admin_login_page():
    return render_template("admin_login.html", error=None)


@bp.post("/admin/login")
def admin_login_submit():
    session = get_session()
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    user = session.query(Customer).filter(Customer.email == email).first()
    if user is None or user.is_deleted or user.role not in ("agent", "admin") or not verify_password(password, user.password_hash):
        return render_template("admin_login.html", error="邮箱或密码错误"), 401
    token, _expires = issue_token(session, user, kind="old")
    resp = make_response(redirect("/admin/dashboard"))
    resp.set_cookie("admin_session", token, httponly=True, samesite="Lax")
    return resp


@bp.get("/admin/dashboard")
def admin_dashboard():
    session = get_session()
    token = request.cookies.get("admin_session")
    user, _payload = verify_token(session, token)
    if user is None or user.role not in ("agent", "admin"):
        return redirect("/admin")
    counts = {
        "tickets": session.query(Ticket).filter(Ticket.is_deleted == 0).count(),
        "customers": session.query(Customer).filter(Customer.is_deleted == 0).count(),
        "comments": session.query(Comment).filter(Comment.is_deleted == 0).count(),
    }
    return render_template("admin_dashboard.html", user=user, counts=counts)
