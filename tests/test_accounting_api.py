"""API-level regression tests for the accounting viewsets.

These exercise the full request stack (VerticalJWTAuthentication -> permission
class -> scoped queryset), which the service/serializer unit tests bypass.
They lock in two bugs found during UAT:

    1. VerticalJWTAuthentication used Vertical.global_objects (Vertical is not a
       TenantModel) -> every authenticated request 500'd.
    2. ExpenseViewSet.queryset was evaluated at import time, baking in a
       fail-closed .none() -> list/retrieve/detail-actions always returned empty.
"""

import datetime
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APIClient

from accounting.models import Expense
from approvals.models import ApprovalRule, ApprovalStep, DocumentType
from authentication.tokens import build_final_tokens
from core.models import Permission, Role, User, UserVerticalRole, Vertical

pytestmark = pytest.mark.django_db


def _perm(code):
    return Permission.objects.get_or_create(
        codename=code, defaults={"name": code, "module": "accounting"}
    )[0]


def _client_for(user, vertical):
    token = build_final_tokens(user, vertical.id)["access"]
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def setup(db):
    from core.models import Business

    business = Business.objects.create(name="MOR Group", slug="mor-group", code="MOR")
    con = Vertical.objects.create(business=business, name="Construction", slug="con", code="CON")
    rty = Vertical.objects.create(business=business, name="Realty", slug="rty", code="RTY")

    submitter = Role.objects.create(vertical=con, name="Submitter")
    submitter.permissions.set(
        [_perm("expense.view"), _perm("expense.create"), _perm("expense.submit")]
    )
    approver = Role.objects.create(vertical=con, name="Approver")
    approver.permissions.set([_perm("expense.view"), _perm("expense.approve")])

    alice = User.objects.create_user(email="alice@x.com", password="x")
    UserVerticalRole.objects.create(vertical=con, user=alice, role=submitter)
    bob = User.objects.create_user(email="bob@x.com", password="x")
    UserVerticalRole.objects.create(vertical=con, user=bob, role=approver)

    rule = ApprovalRule.objects.create(
        vertical=con, name="all", document_type=DocumentType.EXPENSE,
        routing_type=ApprovalRule.RoutingType.SERIAL, min_amount=Decimal("0"),
    )
    ApprovalStep.objects.create(vertical=con, rule=rule, order=1, role=approver)

    # A foreign-vertical expense that must never leak into CON listings.
    foreign = Expense.objects.create(
        vertical=rty, created_by=alice, amount=Decimal("500"),
        title="RTY", expense_date=datetime.date(2026, 7, 1),
    )
    return {"con": con, "rty": rty, "alice": alice, "bob": bob, "foreign": foreign}


def test_authenticated_request_succeeds_and_scopes_to_vertical(setup):
    """Regression for both UAT bugs: request authenticates AND the list is
    scoped to the active vertical (not empty, not leaking other tenants)."""
    alice = _client_for(setup["alice"], setup["con"])

    created = alice.post(
        "/api/expenses/",
        {"title": "Dinner", "amount": "250.00", "expense_date": "2026-07-02"},
        format="json",
    )
    assert created.status_code == 201

    listing = alice.get("/api/expenses/")
    assert listing.status_code == 200
    ids = [row["id"] for row in listing.json()]
    assert created.json()["id"] in ids
    assert setup["foreign"].id not in ids  # tenant isolation


def test_expense_lifecycle_and_permission_enforcement(setup):
    alice = _client_for(setup["alice"], setup["con"])
    bob = _client_for(setup["bob"], setup["con"])

    exp_id = alice.post(
        "/api/expenses/",
        {"title": "Dinner", "amount": "250.00", "expense_date": "2026-07-02"},
        format="json",
    ).json()["id"]

    submitted = alice.post(f"/api/expenses/{exp_id}/submit/", {}, format="json")
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "pending"
    assert submitted.json()["document_number"]

    # Submitter lacks expense.approve -> forbidden.
    assert alice.post(f"/api/expenses/{exp_id}/approve/", {}, format="json").status_code == 403

    # Approver completes it.
    approved = bob.post(f"/api/expenses/{exp_id}/approve/", {}, format="json")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


def test_receipt_is_stored_and_viewable_by_uploader_and_approver(setup, tmp_path):
    alice = _client_for(setup["alice"], setup["con"])
    bob = _client_for(setup["bob"], setup["con"])
    receipt_bytes = b"%PDF-1.4\nMOR receipt\n%%EOF\n"

    with override_settings(MEDIA_ROOT=tmp_path):
        created = alice.post(
            "/api/expenses/",
            {
                "title": "Power bill",
                "amount": "125.00",
                "expense_date": "2026-07-19",
                "attachments": SimpleUploadedFile(
                    "power-bill.pdf", receipt_bytes, content_type="application/pdf"
                ),
            },
            format="multipart",
        )
        assert created.status_code == 201
        attachment = created.json()["attachments"][0]
        assert attachment["original_name"] == "power-bill.pdf"
        assert attachment["content_type"] == "application/pdf"

        url = f"/api/expenses/{created.json()['id']}/attachments/{attachment['id']}/"
        for client in (alice, bob):
            response = client.get(url)
            assert response.status_code == 200
            assert b"".join(response.streaming_content) == receipt_bytes
            assert response["Content-Type"] == "application/pdf"


def test_attachment_rejects_disguised_executable(setup, tmp_path):
    alice = _client_for(setup["alice"], setup["con"])

    with override_settings(MEDIA_ROOT=tmp_path):
        response = alice.post(
            "/api/expenses/",
            {
                "title": "Unsafe upload",
                "amount": "1.00",
                "expense_date": "2026-07-19",
                "attachments": SimpleUploadedFile(
                    "receipt.pdf", b"MZ-not-a-pdf", content_type="application/pdf"
                ),
            },
            format="multipart",
        )

    assert response.status_code == 400
    assert "contents" in str(response.json()["attachments"]).lower()
