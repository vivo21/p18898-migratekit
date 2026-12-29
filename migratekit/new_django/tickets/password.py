"""口令哈希：旧 Werkzeug 格式验证与 Django PBKDF2 生成/验证。"""
import base64
import hashlib
import hmac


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
