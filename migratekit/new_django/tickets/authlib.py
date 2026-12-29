"""令牌兼容（old/new 双密钥、过期、行撤销、跨服务登出撤销表）、旧哈希透明升级支持。"""
import base64
import hashlib
import hmac
import json
import os
import uuid
from datetime import timedelta
from pathlib import Path

from .models import Customer, Token
from .parsing import fmt_utc, now_utc
from .password import (
    make_django_hash, make_legacy_hash, verify_django_hash, verify_legacy_hash, verify_password,
)

OLD_TOKEN_SECRET = "ticketkit-old-token-secret-20261227"
NEW_TOKEN_SECRET = "ticketkit-new-token-secret-20261227"


def _revoked_file():
    env = os.environ.get("TICKETKIT_REVOKED_FILE")
    if env:
        return Path(env)
    p = Path(__file__).resolve()
    for parent in p.parents:
        if (parent / "migratekit").is_dir() and (parent / "verifier").is_dir():
            return parent / "var" / "revoked_jti.txt"
    return p.parent / "revoked_jti.txt"


def _shared_revoked(jti):
    try:
        f = _revoked_file()
        if not f.exists():
            return False
        with open(f, "r", encoding="utf-8", errors="replace") as fh:
            return any(line.strip() == str(jti) for line in fh)
    except OSError:
        return False


def revoke_jti(jti):
    """灰度期间旧/新服务共享的撤销表：登出即写，任一服务校验都拒绝该 jti。"""
    try:
        f = _revoked_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        if _shared_revoked(jti):
            return
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(str(jti) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    except OSError:
        pass


def upgrade_if_needed(user, raw_password):
    """旧 Werkzeug 哈希首次登录成功后透明升级为 Django PBKDF2；返回是否升级。"""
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
    """旧/新令牌都校验签名、kind、exp、共享撤销表、令牌行（有则看撤销）与用户有效性。"""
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
    if _shared_revoked(payload.get("jti")):
        return None, None
    row = Token.objects.filter(jti=payload.get("jti")).first()
    if kind == "old":
        # 迁移后旧服务新签发的 old 令牌在新库可能无行；签名/过期/共享撤销已校验。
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
