"""Approval Engine — service layer.

Rule #7: approval logic lives in this dedicated Python service class, evaluated
against the ``ApprovalRule`` data model — not scattered across views/models.

Design:
    * The engine is instantiated per vertical and operates only within it. It
      queries tenant models with the explicit ``for_vertical`` / ``global_objects``
      forms so it works with or without a bound request context (e.g. Celery).
    * ``find_matching_rule`` selects the highest-priority active rule whose
      threshold window contains the document amount.
    * Workflow progress is derived from the immutable ``ApprovalWorkflowAudit``
      ledger (the APPROVE rows), so state is never duplicated or drifted.
    * Every transition runs inside ``transaction.atomic()`` (rule #6) and writes
      exactly one audit row (rule #8).

The engine operates on any object satisfying :class:`ApprovableDocument`
(duck-typed) — it never imports the accounting models, avoiding a cycle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Optional, Protocol

from django.db import transaction
from django.utils import timezone

from approvals.models import (
    ApprovalRule,
    ApprovalStep,
    ApprovalWorkflowAudit,
    WorkflowStatus,
)
from core.models import UserVerticalRole

if TYPE_CHECKING:
    from core.models import User


# --- exceptions ------------------------------------------------------------
class ApprovalError(Exception):
    """Base class for engine-level errors (map to HTTP 400)."""


class InvalidTransitionError(ApprovalError):
    """The document is not in a state that permits the requested action."""


class NotEligibleError(ApprovalError):
    """The actor holds no role permitted to act on a currently pending step."""


# --- contracts / value objects --------------------------------------------
class ApprovableDocument(Protocol):
    id: int
    amount: Decimal
    status: str
    approval_rule_id: Optional[int]
    current_step_order: Optional[int]

    @property
    def document_type(self) -> str: ...


@dataclass
class ApprovalDecision:
    status: str
    is_complete: bool
    pending_step_orders: list[int] = field(default_factory=list)
    action: Optional[str] = None


class ApprovalEngine:
    """Evaluates and advances the approval workflow for documents in a vertical."""

    def __init__(self, vertical) -> None:
        self.vertical = vertical

    # -- rule resolution ---------------------------------------------------
    def find_matching_rule(
        self, document_type: str, amount: Decimal
    ) -> Optional[ApprovalRule]:
        """Highest-priority active rule whose window covers ``amount``."""
        candidates = ApprovalRule.objects.for_vertical(self.vertical).filter(
            document_type=document_type, is_active=True
        )
        matching = [r for r in candidates if r.matches(amount)]
        if not matching:
            return None
        # Highest priority wins; ties broken by the most specific (highest) floor.
        matching.sort(key=lambda r: (r.priority, r.min_amount), reverse=True)
        return matching[0]

    def steps_for_rule(self, rule: ApprovalRule) -> list[ApprovalStep]:
        """Ordered steps for ``rule``."""
        return list(
            ApprovalStep.objects.for_vertical(self.vertical)
            .filter(rule=rule)
            .select_related("role")
            .order_by("order")
        )

    # -- progress introspection -------------------------------------------
    def _approved_orders(self, document: ApprovableDocument) -> set[int]:
        return set(
            ApprovalWorkflowAudit.objects.for_vertical(self.vertical)
            .filter(
                document_type=document.document_type,
                object_id=document.id,
                rule_id=document.approval_rule_id,
                action=ApprovalWorkflowAudit.Action.APPROVE,
            )
            .values_list("step_order", flat=True)
        )

    def pending_steps(self, document: ApprovableDocument) -> list[ApprovalStep]:
        """Steps currently awaiting action.

        Serial: only the lowest-order unapproved step. Parallel: every
        unapproved step.
        """
        if document.approval_rule_id is None:
            return []
        rule = ApprovalRule.objects.for_vertical(self.vertical).get(
            pk=document.approval_rule_id
        )
        steps = self.steps_for_rule(rule)
        approved = self._approved_orders(document)
        outstanding = [s for s in steps if s.order not in approved]
        if not outstanding:
            return []
        if rule.routing_type == ApprovalRule.RoutingType.SERIAL:
            return [outstanding[0]]
        return outstanding

    def is_complete(self, document: ApprovableDocument) -> bool:
        """Whether every mandatory step has been satisfied."""
        if document.approval_rule_id is None:
            return True
        rule = ApprovalRule.objects.for_vertical(self.vertical).get(
            pk=document.approval_rule_id
        )
        mandatory = {s.order for s in self.steps_for_rule(rule) if s.is_mandatory}
        return mandatory.issubset(self._approved_orders(document))

    def _user_role_ids(self, user: "User") -> set[int]:
        return set(
            UserVerticalRole.global_objects.filter(
                user=user, vertical=self.vertical, is_active=True
            ).values_list("role_id", flat=True)
        )

    def can_user_act(self, user: "User", document: ApprovableDocument) -> bool:
        role_ids = self._user_role_ids(user)
        return any(s.role_id in role_ids for s in self.pending_steps(document))

    # -- lifecycle (each atomic + audited) ---------------------------------
    @transaction.atomic
    def start_workflow(
        self, document: ApprovableDocument, actor: "User"
    ) -> ApprovalDecision:
        if document.status != WorkflowStatus.DRAFT:
            raise InvalidTransitionError(
                f"Cannot submit a document in status '{document.status}'."
            )

        rule = self.find_matching_rule(document.document_type, document.amount)
        document.approval_rule = rule
        steps = self.steps_for_rule(rule) if rule else []

        if not steps:
            # No approval required — auto-approve on submit.
            document.status = WorkflowStatus.APPROVED
            document.current_step_order = None
            document.decided_at = timezone.now()
        else:
            document.status = WorkflowStatus.PENDING
            document.current_step_order = (
                steps[0].order
                if rule.routing_type == ApprovalRule.RoutingType.SERIAL
                else None
            )
        document.save()

        self._record_audit(
            document,
            actor,
            action=ApprovalWorkflowAudit.Action.SUBMIT,
            from_status=WorkflowStatus.DRAFT,
            to_status=document.status,
        )
        return self._decision(document, ApprovalWorkflowAudit.Action.SUBMIT)

    @transaction.atomic
    def approve(
        self, document: ApprovableDocument, actor: "User", comment: str = ""
    ) -> ApprovalDecision:
        if document.status != WorkflowStatus.PENDING:
            raise InvalidTransitionError("Only pending documents can be approved.")

        role_ids = self._user_role_ids(actor)
        eligible = [s for s in self.pending_steps(document) if s.role_id in role_ids]
        if not eligible:
            raise NotEligibleError("You cannot approve the current step.")

        step = eligible[0]
        self._record_audit(
            document,
            actor,
            action=ApprovalWorkflowAudit.Action.APPROVE,
            step_order=step.order,
            from_status=WorkflowStatus.PENDING,
            to_status=WorkflowStatus.PENDING,
            comment=comment,
        )

        if self.is_complete(document):
            document.status = WorkflowStatus.APPROVED
            document.current_step_order = None
            document.decided_at = timezone.now()
        else:
            remaining = self.pending_steps(document)
            document.current_step_order = remaining[0].order if remaining else None
        document.save()
        return self._decision(document, ApprovalWorkflowAudit.Action.APPROVE)

    @transaction.atomic
    def reject(
        self, document: ApprovableDocument, actor: "User", comment: str = ""
    ) -> ApprovalDecision:
        if document.status != WorkflowStatus.PENDING:
            raise InvalidTransitionError("Only pending documents can be rejected.")

        role_ids = self._user_role_ids(actor)
        eligible = [s for s in self.pending_steps(document) if s.role_id in role_ids]
        if not eligible:
            raise NotEligibleError("You cannot reject the current step.")

        self._record_audit(
            document,
            actor,
            action=ApprovalWorkflowAudit.Action.REJECT,
            step_order=eligible[0].order,
            from_status=WorkflowStatus.PENDING,
            to_status=WorkflowStatus.REJECTED,
            comment=comment,
        )
        document.status = WorkflowStatus.REJECTED
        document.current_step_order = None
        document.decided_at = timezone.now()
        document.save()
        return self._decision(document, ApprovalWorkflowAudit.Action.REJECT)

    # -- internals ---------------------------------------------------------
    def _decision(self, document, action) -> ApprovalDecision:
        return ApprovalDecision(
            status=document.status,
            is_complete=document.status == WorkflowStatus.APPROVED,
            pending_step_orders=[s.order for s in self.pending_steps(document)],
            action=action,
        )

    def _record_audit(self, document, actor, **fields) -> ApprovalWorkflowAudit:
        """Write one immutable ApprovalWorkflowAudit row (rule #8)."""
        return ApprovalWorkflowAudit.objects.create(
            vertical=self.vertical,
            document_type=document.document_type,
            object_id=document.id,
            document_number=getattr(document, "document_number", "") or "",
            actor=actor,
            amount=document.amount,
            rule_id=document.approval_rule_id,
            **fields,
        )
