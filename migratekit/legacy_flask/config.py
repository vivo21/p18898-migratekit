"""legacy_flask 配置（全部为本地/合成常量）。"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# 本地判分/开发用 SQLite 旧库路径。
LEGACY_DB = os.environ.get("TICKETKIT_LEGACY_DB", str(BASE_DIR / "legacy.sqlite3"))

# 合成令牌签名密钥（仅本机判分，非真实凭据）。旧系统使用 old 密钥，新系统签发 new 密钥。
OLD_TOKEN_SECRET = "ticketkit-old-token-secret-20261227"
NEW_TOKEN_SECRET = "ticketkit-new-token-secret-20261227"

# 固定演示口令（合成账号），见 seed.py。
DEMO_PASSWORD = "TicketKit#2026"

# 幂等/可比对时钟：设置 TICKETKIT_CLOCK=2026-12-30T00:00:00Z 后所有写入时间固定。
CLOCK_ENV = "TICKETKIT_CLOCK"

SEED = 20261227
CUSTOMERS = 800
TICKETS = 12000
COMMENTS = 40000
SOFT_DELETED_CUSTOMERS = 50
SOFT_DELETED_TICKETS = 200
SOFT_DELETED_COMMENTS = 350

STATUSES = ("open", "pending", "resolved", "closed")
PRIORITIES = ("low", "normal", "high", "urgent")
TIERS = ("free", "pro", "enterprise")
ROLES = ("customer", "agent", "admin")
