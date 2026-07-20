"""DRF viewsets exposing Accounting documents with workflow state transitions.

Every viewset is tenant-safe: querysets go through the default
``VerticalManager`` (auto-scoped to the request's active vertical), and each
action is gated by a custom permission-string check (``core.permissions``).
"""

from pathlib import Path

from django.http import FileResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounting.document_extraction import DocumentExtractionError, extract_pdf
from accounting.models import ALLOWED_DOCUMENT_EXTENSIONS, Bill, DocumentAttachment, Expense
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
    attachment_parent_field = ""

    def get_queryset(self):
        return self.model.objects.all()

    def get_permissions(self):
        codename = self.permission_action_map.get(self.action)
        if codename:
            return [IsAuthenticated(), RequirePermission(codename)()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        files = self.request.FILES.getlist("attachments")
        validated_files = [(uploaded, _validate_attachment(uploaded)) for uploaded in files]
        document = serializer.save(
            vertical=get_current_vertical(),
            created_by=self.request.user,
        )
        for uploaded, detected_content_type in validated_files:
            DocumentAttachment.objects.create(
                vertical=document.vertical,
                uploaded_by=self.request.user,
                original_name=Path(uploaded.name).name[:255],
                content_type=detected_content_type,
                file=uploaded,
                **{self.attachment_parent_field: document},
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

    @action(detail=True, methods=["get"], url_path=r"attachments/(?P<attachment_id>\d+)")
    def attachment(self, request, pk=None, attachment_id=None):
        document = self.get_object()
        attachment = document.attachments.filter(pk=attachment_id).first()
        if attachment is None:
            return Response({"detail": "Attachment not found."}, status=status.HTTP_404_NOT_FOUND)
        return FileResponse(
            attachment.file.open("rb"),
            content_type=attachment.content_type or "application/octet-stream",
            as_attachment=False,
            filename=attachment.original_name,
        )


class ExpenseViewSet(ApprovalActionsMixin, viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    model = Expense  # queryset resolved per-request (see mixin.get_queryset)
    attachment_parent_field = "expense"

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
        "attachment": "expense.view",
    }


class BillViewSet(ApprovalActionsMixin, viewsets.ModelViewSet):
    serializer_class = BillSerializer
    model = Bill  # queryset resolved per-request (see mixin.get_queryset)
    attachment_parent_field = "bill"

    permission_action_map = {
        "list": "bill.view",
        "retrieve": "bill.view",
        "create": "bill.create",
        "extract": "bill.create",
        "update": "bill.edit",
        "partial_update": "bill.edit",
        "destroy": "bill.delete",
        "submit": "bill.submit",
        "approve": "bill.approve",
        "reject": "bill.reject",
        "attachment": "bill.view",
    }

    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser])
    def extract(self, request):
        document = request.FILES.get("document")
        if document is None:
            return Response({"detail": "Choose a bill or receipt file."}, status=status.HTTP_400_BAD_REQUEST)
        extension = Path(document.name).suffix.lower().lstrip(".")
        _validate_attachment(document)
        if extension == "pdf":
            try:
                result = extract_pdf(document.read(), document.name)
            except DocumentExtractionError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        else:
            stem = Path(document.name).stem.replace("_", " ").replace("-", " ").strip()
            result = {
                "vendor_name": stem,
                "amount": "",
                "reference": stem[:128],
                "bill_date": "",
                "due_date": "",
                "currency": "INR",
                "confidence": 0.2,
                "warnings": ["Receipt image saved for review. Enter the amount and date; image OCR is not configured yet."],
            }
        return Response(result)


def _validate_attachment(uploaded):
    extension = Path(uploaded.name).suffix.lower().lstrip(".")
    if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValidationError({"attachments": "Use PDF, PNG, JPG, WebP, HEIC/HEIF, or TIFF files."})
    if uploaded.size == 0:
        raise ValidationError({"attachments": "The attachment is empty."})
    if uploaded.size > 10 * 1024 * 1024:
        raise ValidationError({"attachments": "Each attachment must be 10 MB or smaller."})
    header = uploaded.read(32)
    uploaded.seek(0)
    detected = _detect_document_type(header)
    valid_extensions = {
        "application/pdf": {"pdf"},
        "image/png": {"png"},
        "image/jpeg": {"jpg", "jpeg"},
        "image/webp": {"webp"},
        "image/heic": {"heic", "heif"},
        "image/tiff": {"tif", "tiff"},
    }
    if detected is None or extension not in valid_extensions[detected]:
        raise ValidationError({"attachments": "The file contents do not match a supported receipt format."})
    return detected


def _detect_document_type(header: bytes) -> str | None:
    if header.startswith(b"%PDF-"):
        return "application/pdf"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "image/webp"
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    if len(header) >= 12 and header[4:8] == b"ftyp" and header[8:12] in {
        b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"
    }:
        return "image/heic"
    return None
