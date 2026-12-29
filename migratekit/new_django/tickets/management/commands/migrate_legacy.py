"""参考解迁移命令：全量、保留主键与软删、重跑幂等，输出逐表对平报告。"""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from tickets.migration import migrate_legacy


class Command(BaseCommand):
    help = "旧 SQLite -> 新 PostgreSQL 全量重建迁移（幂等）"

    def add_arguments(self, parser):
        parser.add_argument("--legacy", default="")
        parser.add_argument("--report", default="")

    def handle(self, *args, **opts):
        legacy = Path(opts["legacy"]) if opts["legacy"] else (
            Path(settings.BASE_DIR).parent / "legacy_flask" / "legacy.sqlite3")
        report = migrate_legacy(legacy)
        line = json.dumps(report, ensure_ascii=False, sort_keys=True)
        if opts["report"]:
            with open(opts["report"], "w", encoding="utf-8") as f:
                f.write(line)
        self.stdout.write(line)
