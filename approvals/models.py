"""Approval Engine — data models.

Implements the persistence layer for the configurable, multi-level approval
matrix described in ERP_venu.md:

    * ApprovalRule / ApprovalStep — threshold-scoped routing configuration.
    * ApprovalWorkflowAudit       — immutable who/what/when ledger (rule #8).
    * DocumentSequence            — atomic, scoped document numbering (rule #5).

Rules honoured:
    #1 every tenant-scoped model inherits TenantModel (vertical FK + manager).
    #4 all monetary columns are DecimalField, never FloatField.
    #5 document numbers come from a DB-level sequence via select_for_update(),
       scoped by vertical + doc type + fiscal year.
    #8 every approve/reject writes an immutable ApprovalWorkflowAudit row.
"""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.models import TenantModel

# Monetary column shape — 18 digits, 2 decimals (rule #4).
MONEY = dict(max_digits=18, decimal_places=2)


class DocumentType(models.TextChoices):
    """Financial documents that flow through the approval matrix."""

    EXPENSE = "expense", _("Expense")
    BILL = "bill", _("Bill")
    INVOICE = "invoice", _("Invoice")
    PURCHASE_ORDER = "purchase_order", _("Purchase Order")


# Short codes used when formatting human-readable document numbers.
DOCUMENT_TYPE_CODES = {
    DocumentType.EXPENSE: "EXP",
    DocumentType.BILL: "BILL",
    DocumentType.INVOICE: "INV",
    DocumentType.PURCHASE_ORDER: "PO",
}


class WorkflowStatus(models.TextChoices):
    """Lifecycle states shared by every approvable financial document.

    Defined here (not in accounting) so the engine and the documents agree on
    the exact string values without the engine importing accounting models.
    """

    DRAFT = "draft", _("Draft")
    PENDING = "pending", _("Pending Approval")
    APPROVED = "approved", _("Approved")
    REJECTED = "rejected", _("Rejected")
    CANCELLED = "cancelled", _("Cancelled")


def current_fiscal_year(on_date=None, start_month: int = 1) -> int:
    """Return the fiscal year for ``on_date`` (defaults to today).

    ``start_month`` lets a vertical run a non-calendar fiscal year (e.g. 4 for
    an April–March year). With the default of January this is just the calendar
    year.
    """
    on_date = on_date or timezone.localdate()
    return on_date.year if on_date.month >= start_month else on_date.year - 1


# ---------------------------------------------------------------------------
# Approval configuration
# ---------------------------------------------------------------------------
class ApprovalRule(TenantModel):
    """A threshold-scoped routing rule for one document type in a vertical.

    A rule matches a document when its amount falls in ``[min_amount,
    max_amount)`` (max ``None`` = unbounded). The engine picks the highest
    ``priority`` active matching rule. Approver roles and their ordering live in
    the related :class:`ApprovalStep` rows; ``routing_type`` decides whether
    those steps are walked in sequence (serial) or opened together (parallel).
    """

    class RoutingType(models.TextChoices):
        SERIAL = "serial", _("Serial")       # one step at a time, in order
        PARALLEL = "parallel", _("Parallel") # all steps active simultaneously

    name = models.CharField(max_length=150)
    document_type = models.CharField(max_length=32, choices=DocumentType.choices)
    routing_type = models.CharField(
        max_length=16,
        choices=RoutingType.choices,
        default=RoutingType.SERIAL,
    )

    min_amount = models.DecimalField(default=Decimal("0"), **MONEY)
    max_amount = models.DecimalField(
        null=True,
        blank=True,
        help_text=_("Upper bound (exclusive). Null means unbounded."),
        **MONEY,
    )

    priority = models.IntegerField(
        default=0,
        help_text=_("Higher wins when multiple rules match the same document."),
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ("document_type", "-priority", "min_amount")
        verbose_name = _("Approval Rule")
        verbose_name_plural = _("Approval Rules")
        constraints = [
            models.CheckConstraint(
                check=models.Q(max_amount__isnull=True)
                | models.Q(max_amount__gt=models.F("min_amount")),
                name="approvalrule_max_gt_min",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} [{self.document_type}] @ {self.vertical.code}"

    def matches(self, amount: Decimal) -> bool:
        """Whether ``amount`` falls within this rule's threshold window."""
        if amount < self.min_amount:
            return False
        return self.max_amount is None or amount < self.max_amount


class ApprovalStep(TenantModel):
    """A single approval level within a rule, satisfied by an approver role.

    For serial rules ``order`` is the sequence position. For parallel rules all
    steps are active at once; ``order`` is then only a display hint.
    """

    rule = models.ForeignKey(
        ApprovalRule,
        on_delete=models.CASCADE,
        related_name="steps",
    )
    order = models.PositiveIntegerField(default=1)
    role = models.ForeignKey(
        "core.Role",
        on_delete=models.PROTECT,
        related_name="approval_steps",
    )
    is_mandatory = models.BooleanField(default=True)

    class Meta:
        ordering = ("rule", "order")
        verbose_name = _("Approval Step")
        verbose_name_plural = _("Approval Steps")
        constraints = [
            models.UniqueConstraint(
                fields=("rule", "order", "role"),
                name="uniq_step_per_rule_order_role",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.rule.name} · step {self.order} · {self.role.name}"


# ---------------------------------------------------------------------------
# Immutable audit ledger (rule #8)
# ---------------------------------------------------------------------------
class ApprovalWorkflowAudit(TenantModel):
    """Append-only record of every approval action: who, what, when.

    Rows are immutable — ``save()`` refuses updates and ``delete()`` is blocked
    — so the ledger is a trustworthy, tamper-evident audit trail. The engine
    writes exactly one row per approve/reject/submit action.
    """

    class Action(models.TextChoices):
        SUBMIT = "submit", _("Submitted")
        APPROVE = "approve", _("Approved")
        REJECT = "reject", _("Rejected")
        CANCEL = "cancel", _("Cancelled")

    # What document — kept loosely coupled (no hard FK) so the ledger survives
    # independently of any single accounting model.
    document_type = models.CharField(max_length=32, choices=DocumentType.choices)
    object_id = models.PositiveBigIntegerField()
    document_number = models.CharField(max_length=64, blank=True)

    # Who + what.
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="approval_actions",
    )
    action = models.CharField(max_length=16, choices=Action.choices)

    # Context snapshot at the moment of the action.
    rule = models.ForeignKey(
        ApprovalRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    step_order = models.PositiveIntegerField(null=True, blank=True)
    from_status = models.CharField(max_length=32, blank=True)
    to_status = models.CharField(max_length=32, blank=True)
    amount = models.DecimalField(null=True, blank=True, **MONEY)
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = _("Approval Workflow Audit")
        verbose_name_plural = _("Approval Workflow Audit")
        indexes = [
            models.Index(fields=("document_type", "object_id")),
        ]

    def __str__(self) -> str:
        return f"{self.action} · {self.document_type}#{self.object_id} · {self.actor_id}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError("ApprovalWorkflowAudit rows are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("ApprovalWorkflowAudit rows cannot be deleted.")


# ---------------------------------------------------------------------------
# Document numbering (rule #5)
# ---------------------------------------------------------------------------
class DocumentSequence(TenantModel):
    """Monotonic counter scoped by (vertical, document_type, fiscal_year).

    Use :meth:`next_number` to allocate the next number; it locks the counter
    row with ``select_for_update()`` inside a transaction so concurrent callers
    can never receive the same number.
    """

    document_type = models.CharField(max_length=32, choices=DocumentType.choices)
    fiscal_year = models.PositiveIntegerField()
    last_number = models.PositiveBigIntegerField(default=0)

    class Meta:
        verbose_name = _("Document Sequence")
        verbose_name_plural = _("Document Sequences")
        constraints = [
            models.UniqueConstraint(
                fields=("vertical", "document_type", "fiscal_year"),
                name="uniq_sequence_scope",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.vertical.code}-{self.document_type}-{self.fiscal_year}: {self.last_number}"

    def format_number(self, number: int) -> str:
        """Render ``number`` as a human-readable document number."""
        code = DOCUMENT_TYPE_CODES.get(self.document_type, self.document_type.upper())
        return f"{self.vertical.code}-{code}-{self.fiscal_year}-{number:05d}"

    @classmethod
    def next_number(cls, *, vertical, document_type, fiscal_year=None) -> str:
        """Atomically allocate and return the next document number.

        Scoped by ``vertical`` + ``document_type`` + ``fiscal_year`` (rule #5).
        The counter row is created on first use, then locked with
        ``select_for_update()`` for the increment so no two callers collide.

        ``global_objects`` is used deliberately: allocation takes an explicit
        vertical and may run outside a request (Celery), where the thread-local
        tenant context isn't bound.
        """
        if fiscal_year is None:
            fiscal_year = current_fiscal_year()

        scope = dict(
            vertical=vertical, document_type=document_type, fiscal_year=fiscal_year
        )
        # Ensure the counter row exists (unique constraint makes this race-safe).
        cls.global_objects.get_or_create(defaults={"last_number": 0}, **scope)

        with transaction.atomic():
            seq = cls.global_objects.select_for_update().get(**scope)
            seq.last_number += 1
            seq.save(update_fields=["last_number", "updated_at"])
            return seq.format_number(seq.last_number)
