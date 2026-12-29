"""令牌与口令兼容（基线版：只认 new 令牌、不校验过期/撤销、不升级旧哈希）。"""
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


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def sign_token(kind, user_id, role, email, jti, iat, exp, secret):
    payload = {"sub": int(user_id), "role": role, "email": email, "jti": jti, "iat": int(iat),
               "exp": int(exp), "kind": kind}
    body = _b64(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(secret.encode("utf-8"), ("%s.%s" % (kind, body)).encode("ascii"), hashlib.sha256).hexdigest()
    return "%s.%s.%s" % (kind, body, sig)


def verify_token(token):
    """基线缺陷：只认 new 前缀；不检查 exp 与 revoked_at。"""
    if not token or not isinstance(token, str):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    kind, body, sig = parts
    if kind != "new":
        return None
    expected = hmac.new(NEW_TOKEN_SECRET.encode("utf-8"), ("new.%s" % body).encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode((body + "=" * (-len(body) % 4)).encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    row = Token.objects.filter(jti=payload.get("jti"), customer_id=payload.get("sub")).first()
    if row is None:
        return None
    user = Customer.objects.filter(id=payload.get("sub"), is_deleted=False).first()
    if user is None:
        return None
    return user, payload


def issue_token(user, kind="new"):
    now = now_utc()
    iat = int(now.timestamp())
    exp = iat + 30 * 86400
    jti = uuid.uuid4().hex
    token = sign_token(kind, user.id, user.role, user.email, jti, iat, exp, NEW_TOKEN_SECRET)
    expires_at = now + timedelta(seconds=30 * 86400)
    Token.objects.create(jti=jti, customer_id=user.id, kind=kind, issued_at=now, expires_at=expires_at)
    return token, fmt_utc(expires_at)
