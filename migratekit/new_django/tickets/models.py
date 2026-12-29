"""目标 PostgreSQL 模型：金额整数分、时间统一 UTC、软删布尔、主键与旧库一致。"""
from django.db import models


class Customer(models.Model):
    id = models.AutoField(primary_key=True)
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)
    email = models.CharField(max_length=190)
    role = models.CharField(max_length=20)
    tier = models.CharField(max_length=20)
    credit_cents = models.BigIntegerField()
    created_at = models.DateTimeField()
    is_deleted = models.BooleanField(default=False)
    password_hash = models.TextField()

    class Meta:
        db_table = "tickets_customer"
        indexes = [
            models.Index(fields=["is_deleted", "id"]),
            models.Index(fields=["email"]),
        ]


class Ticket(models.Model):
    id = models.AutoField(primary_key=True)
    ticket_no = models.CharField(max_length=32, unique=True)
    customer = models.ForeignKey(Customer, on_delete=models.DO_NOTHING, db_column="customer_id",
                                 related_name="tickets")
    subject = models.CharField(max_length=200)
    description = models.TextField()
    status = models.CharField(max_length=20)
    priority = models.CharField(max_length=20)
    amount_cents = models.BigIntegerField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    is_deleted = models.BooleanField(default=False)

    class Meta:
        db_table = "tickets_ticket"
        indexes = [
            models.Index(fields=["is_deleted", "created_at", "id"]),
            models.Index(fields=["customer", "is_deleted"]),
            models.Index(fields=["status", "is_deleted"]),
            models.Index(fields=["priority", "is_deleted"]),
        ]


class Comment(models.Model):
    id = models.AutoField(primary_key=True)
    ticket = models.ForeignKey(Ticket, on_delete=models.DO_NOTHING, db_column="ticket_id",
                               related_name="comments")
    author = models.ForeignKey(Customer, on_delete=models.DO_NOTHING, db_column="author_id",
                               related_name="authored_comments")
    body = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    is_deleted = models.BooleanField(default=False)

    class Meta:
        db_table = "tickets_comment"
        indexes = [
            models.Index(fields=["ticket", "is_deleted", "created_at", "id"]),
        ]


class Token(models.Model):
    jti = models.CharField(max_length=64, primary_key=True)
    customer = models.ForeignKey(Customer, on_delete=models.DO_NOTHING, db_column="customer_id",
                                 related_name="tokens")
    kind = models.CharField(max_length=10)
    issued_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "tickets_token"
        indexes = [models.Index(fields=["customer", "kind"])]
