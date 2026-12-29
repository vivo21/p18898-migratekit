"""参考解：完整令牌兼容（旧 old 令牌 + 新 new 令牌、过期/篡改/撤销校验）与旧哈希透明升级支持。"""
import base64
import hashlib
import hmac
import json
import uuid
from datetime import timedelta

from .models import Customer, Token
from .parsing import fmt_utc, now_utc

OLD_TOKEN_SECRET = "ticketkit-old-token-secret-20261227"
NEW_TOKEN_SECRET = "ticketkit-new-token-secret-20261227"


def make_legacy_hash(password, salt):
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 1000)
    return "pbkdf2:sha256:1000$%s$%s" % (salt, h.hex())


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


def make_django_hash(password):
    from django.contrib.auth.hashers import make_password
    return make_password(password, hasher="pbkdf2_sha256")


def upgrade_if_needed(user, raw_password):
    """旧密码哈希首次登录成功后透明升级为 Django PBKDF2；返回是否升级。"""
    if user.password_hash.startswith("pbkdf2:sha256:"):
        user.password_hash = make_django_hash(raw_password)
        user.save(update_fields=["password_hash"])
        return True
    return False


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def sign_token(kind, user_id, role, email, jti, iat, exp):
    secret = OLD_TOKEN_SECRET if kind == "old" else NEW_TOKEN_SECRET
    payload = {"sub": int(user_id), "role": role, "email": email, "jti": jti, "iat": int(iat),
               "exp": int(exp), "kind": kind}
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), ("%s.%s" % (kind, body)).encode("ascii"), hashlib.sha256).hexdigest()
    return "%s.%s.%s" % (kind, body, sig)


def verify_token(token):
    """旧 token 与新 token 都必须通过：签名、kind、exp、令牌行存在且未撤销、用户有效。"""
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
        payload = json.loads(base64.urlsafe_b64decode((body + "=" * (-len(body) % 4)).encode("ascii")).decode("utf-8"))
    except Exception:
        return None, None
    if payload.get("kind") != kind:
        return None, None
    now = now_utc()
    try:
        if int(payload["exp"]) <= int(now.timestamp()):
            return None, None
    except Exception:
        return None, None
    row = Token.objects.filter(jti=payload.get("jti")).first()
    if kind == "old":
        # 灰度期间旧服务在迁移后签发的 old 令牌在新库可能还没有行；签名与过期已校验。
        # 若新库存在同 jti 行（迁移来的令牌或新服务登出时落的撤销行），仍按撤销状态校验。
        if row is not None and (row.revoked_at is not None or int(row.customer_id) != int(payload["sub"])):
            return None, None
    else:
        if row is None or row.revoked_at is not None or int(row.customer_id) != int(payload["sub"]):
            return None, None
    user = Customer.objects.filter(id=payload["sub"], is_deleted=False).first()
    if user is None:
        return None, None
    if user.role != payload.get("role") or user.email != payload.get("email"):
        return None, None
    return user, payload


def issue_token(user, kind="new"):
    now = now_utc()
    iat = int(now.timestamp())
    exp = iat + 30 * 86400
    jti = uuid.uuid4().hex
    token = sign_token(kind, user.id, user.role, user.email, jti, iat, exp)
    expires_at = now + timedelta(seconds=30 * 86400)
    Token.objects.create(jti=jti, customer_id=user.id, kind=kind, issued_at=now, expires_at=expires_at)
    return token, fmt_utc(expires_at)
