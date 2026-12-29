"""时间、金额文本解析与确定性时钟。旧库把金额与时间存成混乱文本，API 输出统一整数分与 UTC。"""
import os
import re
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation

from config import CLOCK_ENV

CST = timezone(timedelta(hours=8))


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
    """'¥ 1,234.56' / '1,234.56' / '1234.56' -> 123456。失败抛 ValueError。"""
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


def amount_text(cents, style=0):
    """生成旧库金额文本：0=¥千分位, 1=千分位, 2=纯数字。"""
    d = (Decimal(int(cents)) / Decimal(100)).quantize(Decimal("0.01"))
    if style == 0:
        return "¥" + format(d, ",.2f")
    if style == 1:
        return format(d, ",.2f")
    return format(d, ".2f")


_TIME_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
)


def parse_legacy_time(text):
    """旧库时间文本 -> aware UTC datetime。无时区按 +08:00 解释。"""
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
        for fmt in _TIME_FORMATS:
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


def time_text(dt, style=0):
    """生成旧库混合时间文本。"""
    utc = dt.astimezone(timezone.utc)
    local = utc.astimezone(CST)
    if style == 0:
        return local.strftime("%Y-%m-%d %H:%M:%S")
    if style == 1:
        return local.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    if style == 2:
        return utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    return local.strftime("%Y-%m-%dT%H:%M:%S")
