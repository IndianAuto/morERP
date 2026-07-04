"""Celery tasks for the Approval Engine."""

import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from approvals.models import WorkflowStatus

logger = logging.getLogger(__name__)


@shared_task(name="approvals.check_overdue_approvals")
def check_overdue_approvals() -> int:
    """Flag documents that have been pending approval for too long.

    Runs on the Celery beat schedule. This is a system-level, cross-tenant
    sweep, so it deliberately uses the unscoped ``global_objects`` manager
    (rule #3) — logged here for traceability. In a later phase each overdue
    document would raise a notification / escalation instead of only logging.

    Returns the number of overdue documents found.
    """
    # Imported lazily so the task module stays importable during app loading.
    from accounting.models import Bill, Expense

    hours = getattr(settings, "OVERDUE_APPROVAL_HOURS", 48)
    cutoff = timezone.now() - timedelta(hours=hours)

    overdue_total = 0
    for model in (Expense, Bill):
        overdue = model.global_objects.filter(
            status=WorkflowStatus.PENDING,
            submitted_at__lt=cutoff,
        )
        for document in overdue.iterator():
            overdue_total += 1
            logger.warning(
                "Overdue approval: %s %s (vertical=%s) pending since %s",
                model.__name__,
                document.document_number or f"#{document.pk}",
                document.vertical_id,
                document.submitted_at,
            )

    logger.info("check_overdue_approvals: %s document(s) overdue", overdue_total)
    return overdue_total
