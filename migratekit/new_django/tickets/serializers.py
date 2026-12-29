"""参考解（solution-ref）：DRF Serializer 渲染全部响应。"""
from rest_framework import serializers

from .models import Comment, Customer, Ticket

DT = "%Y-%m-%dT%H:%M:%SZ"


class TicketListSerializer(serializers.ModelSerializer):
    customer_id = serializers.IntegerField(read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    amount_cents = serializers.IntegerField(read_only=True)
    created_at = serializers.DateTimeField(format=DT, read_only=True)
    updated_at = serializers.DateTimeField(format=DT, read_only=True)
    comment_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Ticket
        fields = [
            "id", "ticket_no", "customer_id", "customer_name", "subject", "status", "priority",
            "amount_cents", "created_at", "updated_at", "comment_count",
        ]


class TicketDetailSerializer(TicketListSerializer):
    customer_email = serializers.CharField(source="customer.email", read_only=True)
    description = serializers.CharField(read_only=True)
    is_deleted = serializers.BooleanField(read_only=True)

    class Meta(TicketListSerializer.Meta):
        fields = [
            "id", "ticket_no", "customer_id", "customer_name", "customer_email", "subject",
            "description", "status", "priority", "amount_cents", "created_at", "updated_at",
            "comment_count", "is_deleted",
        ]


class CommentSerializer(serializers.ModelSerializer):
    ticket_id = serializers.IntegerField(read_only=True)
    author_id = serializers.IntegerField(read_only=True)
    author_name = serializers.CharField(source="author.name", read_only=True)
    created_at = serializers.DateTimeField(format=DT, read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "ticket_id", "author_id", "author_name", "body", "is_internal", "created_at"]


class CustomerListSerializer(serializers.ModelSerializer):
    credit_cents = serializers.IntegerField(read_only=True)
    ticket_count = serializers.IntegerField(read_only=True)
    open_ticket_count = serializers.IntegerField(read_only=True)
    created_at = serializers.DateTimeField(format=DT, read_only=True)

    class Meta:
        model = Customer
        fields = [
            "id", "code", "name", "email", "tier", "credit_cents", "ticket_count",
            "open_ticket_count", "created_at",
        ]


class CustomerDetailSerializer(CustomerListSerializer):
    recent_tickets = TicketListSerializer(many=True, read_only=True)

    class Meta(CustomerListSerializer.Meta):
        fields = [
            "id", "code", "name", "email", "tier", "credit_cents", "ticket_count",
            "open_ticket_count", "created_at", "recent_tickets",
        ]
