"""MOR's group-level administration site."""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.admin import AdminSite
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger("mor.admin")


class MorAdminSite(AdminSite):
    site_header = "MOR ERP administration"
    site_title = "MOR ERP admin"
    index_title = "Group operations"
    index_template = "admin/mor_index.html"

    def has_permission(self, request):
        """The cross-vertical admin is deliberately superuser-only."""
        return bool(
            super().has_permission(request)
            and request.user.is_superuser
        )

    def each_context(self, request):
        context = super().each_context(request)
        if request.resolver_match and request.resolver_match.url_name == "index":
            context.update(self._operations_context(request))
        return context

    def _operations_context(self, request):
        # Imports stay local so app loading and admin autodiscovery cannot cycle.
        from accounting.models import Bill, Expense
        from approvals.models import ApprovalWorkflowAudit, WorkflowStatus
        from core.models import UserVerticalRole, Vertical

        logger.warning(
            "super_admin_global_dashboard actor_id=%s email=%s",
            request.user.pk,
            request.user.email,
        )
        verticals = list(Vertical.objects.select_related("business").order_by("business__name", "name"))
        overdue_before = timezone.now() - timedelta(hours=settings.OVERDUE_APPROVAL_HOURS)
        summaries = []
        for vertical in verticals:
            expenses = Expense.global_objects.filter(vertical=vertical)
            bills = Bill.global_objects.filter(vertical=vertical)
            summaries.append(
                {
                    "vertical": vertical,
                    "users": UserVerticalRole.global_objects.filter(
                        vertical=vertical, is_active=True
                    )
                    .values("user_id")
                    .distinct()
                    .count(),
                    "draft": expenses.filter(status=WorkflowStatus.DRAFT).count()
                    + bills.filter(status=WorkflowStatus.DRAFT).count(),
                    "pending": expenses.filter(status=WorkflowStatus.PENDING).count()
                    + bills.filter(status=WorkflowStatus.PENDING).count(),
                    "approved": expenses.filter(status=WorkflowStatus.APPROVED).count()
                    + bills.filter(status=WorkflowStatus.APPROVED).count(),
                    "rejected": expenses.filter(status=WorkflowStatus.REJECTED).count()
                    + bills.filter(status=WorkflowStatus.REJECTED).count(),
                    "overdue": expenses.filter(
                        status=WorkflowStatus.PENDING, submitted_at__lt=overdue_before
                    ).count()
                    + bills.filter(
                        status=WorkflowStatus.PENDING, submitted_at__lt=overdue_before
                    ).count(),
                }
            )
        recent_audit = list(
            ApprovalWorkflowAudit.global_objects.select_related("vertical", "actor")
            .filter(
                Q(action=ApprovalWorkflowAudit.Action.APPROVE)
                | Q(action=ApprovalWorkflowAudit.Action.REJECT)
            )
            .order_by("-created_at")[:8]
        )
        return {"vertical_summaries": summaries, "recent_audit": recent_audit}


mor_admin_site = MorAdminSite(name="mor_admin")
