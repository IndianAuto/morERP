"""Tests for VerticalManager tenant isolation (ERP_venu.md rule #1)."""

import pytest
from django.db import IntegrityError, transaction

from core.models import (
    Business,
    Role,
    Vertical,
    clear_current_vertical,
    set_current_vertical,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def roles_in_two_verticals(vertical, other_vertical):
    a = Role.objects.create(vertical=vertical, name="Approver")
    b = Role.objects.create(vertical=other_vertical, name="Approver")
    return a, b


def test_default_manager_fails_closed_without_active_vertical(roles_in_two_verticals):
    """No bound vertical => the default manager returns nothing (fail closed)."""
    clear_current_vertical()
    assert list(Role.objects.all()) == []


def test_default_manager_scopes_to_active_vertical(vertical, roles_in_two_verticals):
    role_a, _ = roles_in_two_verticals
    set_current_vertical(vertical)
    result = list(Role.objects.all())
    assert result == [role_a]


def test_switching_active_vertical_changes_scope(
    vertical, other_vertical, roles_in_two_verticals
):
    role_a, role_b = roles_in_two_verticals

    set_current_vertical(vertical)
    assert list(Role.objects.all()) == [role_a]

    set_current_vertical(other_vertical)
    assert list(Role.objects.all()) == [role_b]


def test_for_vertical_bypasses_thread_local(
    vertical, other_vertical, roles_in_two_verticals
):
    role_a, role_b = roles_in_two_verticals
    clear_current_vertical()
    assert list(Role.objects.for_vertical(other_vertical)) == [role_b]


def test_global_objects_sees_all_verticals(roles_in_two_verticals):
    clear_current_vertical()
    assert Role.global_objects.count() == 2


def test_each_business_manages_an_independent_vertical_namespace(business, vertical):
    second_business = Business.objects.create(name="Acme Group", slug="acme-group", code="ACME")
    duplicate_code = Vertical.objects.create(
        business=second_business,
        name="Construction",
        slug="construction",
        code="CON",
    )
    assert duplicate_code.business == second_business

    with pytest.raises(IntegrityError), transaction.atomic():
        Vertical.objects.create(
            business=business,
            name="Another Construction",
            slug="another-construction",
            code=vertical.code,
        )
