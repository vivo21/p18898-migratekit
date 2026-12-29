"""打印新库各表当前行数（人工核对用）。"""
import json

from django.core.management.base import BaseCommand

from tickets.models import Comment, Customer, Ticket, Token


class Command(BaseCommand):
    help = "打印新库行数"

    def handle(self, *args, **opts):
        counts = {
            "customers": Customer.objects.count(),
            "tickets": Ticket.objects.count(),
            "comments": Comment.objects.count(),
            "tokens": Token.objects.count(),
        }
        self.stdout.write(json.dumps(counts, sort_keys=True))
