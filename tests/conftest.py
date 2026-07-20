"""Shared fixtures for the test suite."""

import pytest
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient

from core.models import Business, Permission, Role, User, UserVerticalRole, Vertical


@pytest.fixture(autouse=True)
def _clear_vertical():
    """Ensure the thread-local active vertical never leaks between tests."""
    from core.models import clear_current_vertical

    clear_current_vertical()
    yield
    clear_current_vertical()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def business(db):
    return Business.objects.create(name="MOR Group", slug="mor-group", code="MOR")


@pytest.fixture
def vertical(business):
    return Vertical.objects.create(business=business, name="Construction", slug="construction", code="CON")


@pytest.fixture
def other_vertical(business):
    return Vertical.objects.create(business=business, name="Realty", slug="realty", code="RTY")


@pytest.fixture
def approve_perm(db):
    return Permission.objects.create(
        codename="expense.approve", name="Approve Expense", module="accounting"
    )


@pytest.fixture
def approver_role(vertical, approve_perm):
    role = Role.objects.create(vertical=vertical, name="Approver")
    role.permissions.add(approve_perm)
    return role


PASSWORD = "S3cure!pass123"


@pytest.fixture
def user_factory(db):
    def make(email="user@example.com", password=PASSWORD, **kwargs):
        return User.objects.create_user(email=email, password=password, **kwargs)

    return make


@pytest.fixture
def user_with_role(user_factory, vertical, approver_role):
    """A 2FA-enabled user assigned the Approver role in `vertical`, with a
    confirmed TOTP device."""
    user = user_factory(email="boss@example.com", is_2fa_enabled=True)
    UserVerticalRole.objects.create(vertical=vertical, user=user, role=approver_role)
    device = TOTPDevice.objects.create(user=user, name="phone", confirmed=True)
    return user, device


def current_totp(device: TOTPDevice) -> str:
    """Compute the TOTP code a real authenticator would show for `device`."""
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    return format(totp.token(), "06d")
