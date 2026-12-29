"""金额文本、旧时间文本与确定性时钟（新系统侧）。"""
import os
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

CST = timezone(timedelta(hours=8))
CLOCK_ENV = "TICKETKIT_CLOCK"


def now_utc():
    raw = os.environ.get(CLOCK_ENV, "").strip()
    if raw:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0)
    return datetime.now(timezone.utc).replace(microsecond=0)


def fmt_utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_amount_cents(text):
    if text is None:
        raise ValueError("empty amount")
    s = str(text).strip().replace("¥", "").replace("￥", "").replace(",", "").replace(" ", "")
    if not s:
        raise ValueError("empty amount")
    try:
        d = Decimal(s)
    except InvalidOperation:
        raise ValueError("bad amount: %r" % text)
    cents = d * 100
    if cents != cents.to_integral_value():
        raise ValueError("more than 2 decimals: %r" % text)
    return int(cents)


def parse_legacy_time(text):
    if text is None:
        raise ValueError("empty time")
    s = str(text).strip()
    if not s:
        raise ValueError("empty time")
    if s.endswith("Z"):
        dt = datetime.fromisoformat(s[:-1] + "+00:00")
    elif re.search(r"[+-]\d{2}:\d{2}$", s):
        dt = datetime.fromisoformat(s)
    else:
        dt = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            raise ValueError("bad time: %r" % text)
        dt = dt.replace(tzinfo=CST)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0)
