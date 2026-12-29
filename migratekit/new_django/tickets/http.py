"""请求头与 ASCII 数字校验。"""
import os
from pathlib import Path


def bearer_token(request):
    raw = request.headers.get("Authorization", "")
    if raw.startswith("Bearer "):
        return raw[7:].strip()
    return None


def is_ascii_digits(value):
    """只接受 ASCII 0-9；Python str.isdigit() 会把上标²等当成数字后 int() 抛异常。"""
    return isinstance(value, str) and len(value) > 0 and all("0" <= c <= "9" for c in value)
