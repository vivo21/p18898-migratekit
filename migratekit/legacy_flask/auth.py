"""旧认证：Werkzeug pbkdf2 哈希 + 自签令牌（old/new 双签名兼容，便于灰度回滚）。"""
import base64
import hashlib
import hmac
import json
import uuid

from config import NEW_TOKEN_SECRET, OLD_TOKEN_SECRET
from utils import fmt_utc, now_utc
from models import AuthToken, Customer

PBKDF2_ITERATIONS = 1000
DJANGO_ITERATIONS = 870000


def make_legacy_hash(password, salt):
    """生成 Werkzeug 兼容的 `pbkdf2:sha256:1000$salt$hex`（确定性盐）。"""
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return "pbkdf2:sha256:%d$%s$%s" % (PBKDF2_ITERATIONS, salt, h.hex())


def verify_legacy_hash(password, encoded):
    try:
        method, salt, hexhash = encoded.split("$", 2)
        _, algo, iters = method.split(":")
        if algo != "sha256":
            return False
        h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iters))
        return hmac.compare_digest(h.hex(), hexhash)
    except Exception:
        return False


def verify_django_hash(password, encoded):
    """灰度回滚时旧服务也要能验新系统升级后的 Django PBKDF2 哈希。"""
    try:
        algo, iters, salt, b64 = encoded.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iters))
        return hmac.compare_digest(base64.b64encode(h).decode("ascii").strip(), b64)
    except Exception:
        return False


def verify_password(password, encoded):
    if not encoded:
        return False
    if encoded.startswith("pbkdf2_sha256$"):
        return verify_django_hash(password, encoded)
    if encoded.startswith("pbkdf2:sha256:"):
        return verify_legacy_hash(password, encoded)
    return False


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def sign_token(kind, user_id, role, email, jti, iat, exp):
    secret = OLD_TOKEN_SECRET if kind == "old" else NEW_TOKEN_SECRET
    payload = {"sub": int(user_id), "role": role, "email": email, "jti": jti, "iat": int(iat), "exp": int(exp), "kind": kind}
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), ("%s.%s" % (kind, body)).encode("ascii"), hashlib.sha256).hexdigest()
    return "%s.%s.%s" % (kind, body, sig)


def verify_token(session, token, now=None):
    """校验签名、过期、令牌行与撤销状态；返回 (user, payload) 或 (None, None)。"""
    if not token or not isinstance(token, str):
        return None, None
    parts = token.split(".")
    if len(parts) != 3:
        return None, None
    kind, body, sig = parts
    if kind == "old":
        secret = OLD_TOKEN_SECRET
    elif kind == "new":
        secret = NEW_TOKEN_SECRET
    else:
        return None, None
    expected = hmac.new(secret.encode("utf-8"), ("%s.%s" % (kind, body)).encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return None, None
    try:
        padded = body + "=" * (-len(body) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except Exception:
        return None, None
    if payload.get("kind") != kind:
        return None, None
    now = now or now_utc()
    try:
        if int(payload["exp"]) <= int(now.timestamp()):
            return None, None
    except Exception:
        return None, None
    row = session.get(AuthToken, payload.get("jti"))
    if kind == "old":
        # 旧服务签发的 old 令牌必须能在旧库找到未撤销的行。
        if row is None or row.revoked_text:
            return None, None
        if int(row.customer_id) != int(payload["sub"]):
            return None, None
    else:
        # 灰度回滚：新服务签发的 new 令牌在旧库可能没有行；签名与过期已校验，这里允许通过。
        # 若旧库存在同 jti 行则仍按撤销状态与用户归属校验。
        if row is not None and (row.revoked_text or int(row.customer_id) != int(payload["sub"])):
            return None, None
    user = session.get(Customer, int(payload["sub"]))
    if user is None or user.is_deleted:
        return None, None
    if user.role != payload.get("role") or user.email != payload.get("email"):
        return None, None
    return user, payload


def issue_token(session, user, kind="old"):
    """签发令牌并落 auth_tokens 行。"""
    now = now_utc()
    iat = int(now.timestamp())
    exp = iat + 30 * 86400
    jti = uuid.uuid4().hex
    token = sign_token(kind, user.id, user.role, user.email, jti, iat, exp)
    session.add(AuthToken(jti=jti, customer_id=user.id, kind=kind,
                          issued_text=fmt_utc(now), expires_text=fmt_utc(now + __import__("datetime").timedelta(seconds=30 * 86400)),
                          revoked_text=None))
    session.commit()
    from datetime import datetime, timedelta, timezone
    expires = fmt_utc(datetime.fromtimestamp(exp, tz=timezone.utc))
    return token, expires
