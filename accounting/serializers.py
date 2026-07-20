"""Serializers for Expense and Bill.

Server-controlled fields (tenant, numbering, workflow state, ownership) are
read-only — the client never sets them. ``vertical`` and ``created_by`` are
injected in the viewset's ``perform_create``.
"""

from rest_framework import serializers

from accounting.models import Bill, Expense


class AttachmentSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    original_name = serializers.CharField()
    content_type = serializers.CharField()
    created_at = serializers.DateTimeField()

# Fields the client must never set directly.
_WORKFLOW_READONLY = (
    "id",
    "vertical",
    "document_number",
    "status",
    "approval_rule",
    "current_step_order",
    "created_by",
    "submitted_at",
    "decided_at",
    "created_at",
    "updated_at",
)


class ExpenseSerializer(serializers.ModelSerializer):
    attachments = AttachmentSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Expense
        fields = _WORKFLOW_READONLY + (
            "title",
            "description",
            "category",
            "vendor",
            "expense_date",
            "amount",
            "attachments",
        )
        read_only_fields = _WORKFLOW_READONLY


class BillSerializer(serializers.ModelSerializer):
    attachments = AttachmentSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Bill
        fields = _WORKFLOW_READONLY + (
            "vendor_name",
            "reference",
            "bill_date",
            "due_date",
            "amount",
            "attachments",
        )
        read_only_fields = _WORKFLOW_READONLY
