"""Accounting documents — Expense and Bill.

Both inherit :class:`FinancialDocument`, a tenant-scoped abstract base that
carries the approval-workflow state the :class:`~approvals.services.ApprovalEngine`
reads and mutates. The engine treats these purely via the ``ApprovableDocument``
protocol, so no accounting model is imported by the engine.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from approvals.models import MONEY, ApprovalRule, DocumentType, WorkflowStatus
from core.models import TenantModel


class FinancialDocument(TenantModel):
    """Abstract base for approvable financial documents."""

    # Subclasses set the concrete DocumentType.
    DOCUMENT_TYPE: str | None = None

    document_number = models.CharField(max_length=64, blank=True, db_index=True)
    amount = models.DecimalField(**MONEY)  # rule #4: never FloatField.
    status = models.CharField(
        max_length=16,
        choices=WorkflowStatus.choices,
        default=WorkflowStatus.DRAFT,
        db_index=True,
    )

    # Workflow state (managed by the engine).
    approval_rule = models.ForeignKey(
        ApprovalRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    current_step_order = models.PositiveIntegerField(null=True, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="%(class)ss_created",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    @property
    def document_type(self) -> str:
        return self.DOCUMENT_TYPE


class Expense(FinancialDocument):
    DOCUMENT_TYPE = DocumentType.EXPENSE

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=64, blank=True)
    vendor = models.CharField(max_length=255, blank=True)
    expense_date = models.DateField()

    class Meta:
        ordering = ("-created_at",)
        verbose_name = _("Expense")
        verbose_name_plural = _("Expenses")

    def __str__(self) -> str:
        return self.document_number or f"Expense draft ({self.title})"


class Bill(FinancialDocument):
    DOCUMENT_TYPE = DocumentType.BILL

    vendor_name = models.CharField(max_length=255)
    reference = models.CharField(max_length=128, blank=True)
    bill_date = models.DateField()
    due_date = models.DateField()

    class Meta:
        ordering = ("-created_at",)
        verbose_name = _("Bill")
        verbose_name_plural = _("Bills")

    def __str__(self) -> str:
        return self.document_number or f"Bill draft ({self.vendor_name})"
