import pytest
from django.core.management import call_command
from django.test import Client, RequestFactory, override_settings

from accounting.models import Bill, Expense
from approvals.models import ApprovalRule, ApprovalWorkflowAudit
from core.admin_site import mor_admin_site
from core.models import Business, User, Vertical, clear_current_vertical


@pytest.fixture
def demo_password(monkeypatch):
    password = "DemoTest!2468"
    monkeypatch.setenv("DEMO_USER_PASSWORD", password)
    return password


@pytest.mark.django_db
def test_seed_demo_is_idempotent_and_builds_real_workflows(tmp_path, demo_password):
    with override_settings(DEMO_DATA_ENABLED=True, MEDIA_ROOT=tmp_path):
        call_command("seed_demo", verbosity=0)
        first_counts = (
            Expense.global_objects.count(),
            Bill.global_objects.count(),
            ApprovalRule.global_objects.filter(name__startswith="Demo ").count(),
            ApprovalWorkflowAudit.global_objects.count(),
        )
        call_command("seed_demo", verbosity=0)
        second_counts = (
            Expense.global_objects.count(),
            Bill.global_objects.count(),
            ApprovalRule.global_objects.filter(name__startswith="Demo ").count(),
            ApprovalWorkflowAudit.global_objects.count(),
        )

    assert first_counts == second_counts
    assert first_counts[:3] == (8, 8, 12)
    assert first_counts[3] > 0
    assert set(Vertical.objects.values_list("code", flat=True)) == {"CON", "RTY"}
    business = Business.objects.get(code="MOR")
    assert set(business.verticals.values_list("code", flat=True)) == {"CON", "RTY"}
    assert Expense.global_objects.filter(status="draft").exists()
    assert Expense.global_objects.filter(status="pending").exists()
    assert Expense.global_objects.filter(status="approved").exists()
    assert Expense.global_objects.filter(status="rejected").exists()


@pytest.mark.django_db
def test_group_admin_dashboard_is_superuser_only_and_cross_vertical(tmp_path, demo_password):
    with override_settings(DEMO_DATA_ENABLED=True, MEDIA_ROOT=tmp_path):
        call_command("seed_demo", verbosity=0)

    admin_user = User.objects.get(email="admin@mor.demo")
    client = Client()
    client.force_login(admin_user)

    clear_current_vertical()
    response = client.get("/admin/")
    assert response.status_code == 200
    page = response.content.decode()
    assert "Vertical operations overview" in page
    assert "Construction (CON)" in page
    assert "Realty (RTY)" in page


@pytest.mark.django_db
def test_admin_registry_and_immutable_audit_controls(user_factory):
    required = {Business, Vertical, Expense, Bill, ApprovalRule, ApprovalWorkflowAudit}
    assert required.issubset(mor_admin_site._registry)

    superuser = user_factory(email="admin@example.com", is_staff=True, is_superuser=True)
    superuser.is_verified = lambda: True
    request = RequestFactory().get("/admin/approvals/approvalworkflowaudit/")
    request.user = superuser
    audit_admin = mor_admin_site._registry[ApprovalWorkflowAudit]

    assert mor_admin_site.has_permission(request) is True
    assert audit_admin.has_add_permission(request) is False
    assert audit_admin.has_delete_permission(request) is False
    assert set(audit_admin.get_readonly_fields(request)) == {
        field.name for field in ApprovalWorkflowAudit._meta.fields
    }
    post_request = RequestFactory().post("/admin/approvals/approvalworkflowaudit/1/change/")
    post_request.user = superuser
    assert audit_admin.has_change_permission(post_request) is False


@pytest.mark.django_db
def test_group_admin_rejects_verified_non_superuser(user_factory):
    staff = user_factory(email="staff@example.com", is_staff=True)
    staff.is_verified = lambda: True
    request = RequestFactory().get("/admin/")
    request.user = staff
    assert mor_admin_site.has_permission(request) is False
