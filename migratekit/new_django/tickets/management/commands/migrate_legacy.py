"""基线迁移命令（有缺陷）：只导入 customers 与 tickets，不导入 comments/tokens，不清空目标表。"""
import json
import sqlite3
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from tickets.models import Customer, Ticket
from tickets.parsing import parse_amount_cents, parse_legacy_time


class Command(BaseCommand):
    help = "从旧 SQLite 迁移到 PostgreSQL（基线半成品）"

    def add_arguments(self, parser):
        parser.add_argument("--legacy", default="")
        parser.add_argument("--report", default="")

    def handle(self, *args, **opts):
        legacy = Path(opts["legacy"]) if opts["legacy"] else (
            Path(settings.BASE_DIR).parent / "legacy_flask" / "legacy.sqlite3")
        conn = sqlite3.connect(str(legacy))
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        customers = []
        for r in cur.execute("SELECT * FROM customers ORDER BY id"):
            customers.append(Customer(
                id=r["id"], code=r["code"], name=r["name"], email=r["email"], role=r["role"],
                tier=r["tier"], credit_cents=parse_amount_cents(r["credit_text"]),
                created_at=parse_legacy_time(r["created_text"]), is_deleted=bool(r["is_deleted"]),
                password_hash=r["password_hash"],
            ))
        Customer.objects.bulk_create(customers, batch_size=500)
        tickets = []
        for r in cur.execute("SELECT * FROM tickets ORDER BY id"):
            tickets.append(Ticket(
                id=r["id"], ticket_no=r["ticket_no"], customer_id=r["customer_id"],
                subject=r["subject"], description=r["description"], status=r["status"],
                priority=r["priority"], amount_cents=parse_amount_cents(r["amount_text"]),
                created_at=parse_legacy_time(r["created_text"]), updated_at=parse_legacy_time(r["updated_text"]),
                is_deleted=bool(r["is_deleted"]),
            ))
        Ticket.objects.bulk_create(tickets, batch_size=1000)
        conn.close()
        report = {
            "success": True,
            "imported": {"customers": len(customers), "tickets": len(tickets)},
            "exceptions": [],
        }
        line = json.dumps(report, ensure_ascii=False, sort_keys=True)
        if opts["report"]:
            with open(opts["report"], "w", encoding="utf-8") as f:
                f.write(line)
        self.stdout.write(line)
