"""DRF viewsets exposing Accounting documents with workflow state transitions.

Every viewset is tenant-safe: querysets go through the default
``VerticalManager`` (auto-scoped to the request's active vertical), and each
action is gated by a custom permission-string check (``core.permissions``).
"""

from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounting.models import Bill, Expense
from accounting.serializers import BillSerializer, ExpenseSerializer
from approvals.models import DocumentSequence
from approvals.services import (
    ApprovalEngine,
    ApprovalError,
    NotEligibleError,
)
from core.models import get_current_vertical
from core.permissions import RequirePermission


class ApprovalActionsMixin:
    """Adds submit/approve/reject transitions backed by the ApprovalEngine.

    Subclasses provide ``permission_action_map`` (action -> permission codename)
    so each endpoint — including the custom actions — enforces the right
    permission string.
    """

    permission_action_map: dict[str, str] = {}
    # Subclasses set the concrete model; the queryset is resolved per-request
    # (NOT as a class attribute) so VerticalManager scopes to the request's
    # active vertical rather than baking in a fail-closed .none() at import.
    model = None

    def get_queryset(self):
        return self.model.objects.all()

    def get_permissions(self):
        codename = self.permission_action_map.get(self.action)
        if codename:
            return [IsAuthenticated(), RequirePermission(codename)()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        serializer.save(
            vertical=get_current_vertical(),
            created_by=self.request.user,
        )

    def _engine(self, document) -> ApprovalEngine:
        return ApprovalEngine(vertical=document.vertical)

    def _run(self, transition, request):
        """Execute an engine transition and render the updated document."""
        document = self.get_object()
        try:
            transition(document, request)
        except NotEligibleError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ApprovalError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(document).data)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        def _do(document, request):
            if not document.document_number:
                document.document_number = DocumentSequence.next_number(
                    vertical=document.vertical,
                    document_type=document.document_type,
                )
                document.submitted_at = timezone.now()
                document.save(update_fields=["document_number", "submitted_at"])
            self._engine(document).start_workflow(document, request.user)

        return self._run(_do, request)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        def _do(document, request):
            self._engine(document).approve(
                document, request.user, comment=request.data.get("comment", "")
            )

        return self._run(_do, request)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        def _do(document, request):
            self._engine(document).reject(
                document, request.user, comment=request.data.get("comment", "")
            )

        return self._run(_do, request)


class ExpenseViewSet(ApprovalActionsMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    model = Expense  # queryset resolved per-request (see mixin.get_queryset)

    permission_action_map = {
        "list": "expense.view",
        "retrieve": "expense.view",
        "create": "expense.create",
        "update": "expense.edit",
        "partial_update": "expense.edit",
        "destroy": "expense.delete",
        "submit": "expense.submit",
        "approve": "expense.approve",
        "reject": "expense.reject",
    }


class BillViewSet(ApprovalActionsMixin, viewsets.ModelViewSet):
    serializer_class = BillSerializer
    model = Bill  # queryset resolved per-request (see mixin.get_queryset)

    permission_action_map = {
        "list": "bill.view",
        "retrieve": "bill.view",
        "create": "bill.create",
        "update": "bill.edit",
        "partial_update": "bill.edit",
        "destroy": "bill.delete",
        "submit": "bill.submit",
        "approve": "bill.approve",
        "reject": "bill.reject",
    }
