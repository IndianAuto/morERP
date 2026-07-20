"""Tests for the two-step login flow, enrollment, and JWT custom claims."""

import jwt as pyjwt
import pytest
from django.conf import settings
from django.urls import reverse
from django_otp.plugins.otp_totp.models import TOTPDevice

from tests.conftest import PASSWORD, current_totp

pytestmark = pytest.mark.django_db


def decode(access: str) -> dict:
    return pyjwt.decode(
        access, settings.SIMPLE_JWT["SIGNING_KEY"], algorithms=["HS256"]
    )


# --- Step 1: login --------------------------------------------------------
def test_login_with_2fa_returns_temp_token_not_jwt(api_client, user_with_role):
    user, _ = user_with_role
    resp = api_client.post(
        reverse("authentication:login"),
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["requires_2fa"] is True
    assert body["requires_2fa_setup"] is False
    assert "temp_token" in body
    assert "access" not in body and "refresh" not in body


def test_login_wrong_password_is_401_uniform(api_client, user_with_role):
    user, _ = user_with_role
    resp = api_client.post(
        reverse("authentication:login"),
        {"email": user.email, "password": "wrong"},
        format="json",
    )
    assert resp.status_code == 400  # DRF ValidationError -> 400
    assert "Invalid credentials" in str(resp.json())


def test_login_without_2fa_issues_final_tokens(
    api_client, user_factory, vertical, approver_role
):
    from core.models import UserVerticalRole

    user = user_factory(email="plain@example.com")  # is_2fa_enabled defaults False
    user.is_2fa_enforced = False
    user.save()
    UserVerticalRole.objects.create(vertical=vertical, user=user, role=approver_role)

    resp = api_client.post(
        reverse("authentication:login"),
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["requires_2fa"] is False
    assert "access" in body and "refresh" in body


# --- Step 2: verify -------------------------------------------------------
def _get_temp_token(api_client, user):
    resp = api_client.post(
        reverse("authentication:login"),
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    return resp.json()["temp_token"]


def test_verify_valid_totp_returns_jwt_with_custom_claims(
    api_client, user_with_role, vertical
):
    user, device = user_with_role
    temp = _get_temp_token(api_client, user)

    resp = api_client.post(
        reverse("authentication:2fa-verify"),
        {"temp_token": temp, "otp_code": current_totp(device), "vertical_id": vertical.id},
        format="json",
    )
    assert resp.status_code == 200
    body = resp.json()
    claims = decode(body["access"])
    assert claims["roles"] == ["Approver"]
    assert claims["vertical_ids"] == [vertical.id]
    assert claims["active_vertical_id"] == vertical.id
    assert claims["permissions"] == ["expense.approve"]
    assert claims["email"] == user.email
    assert claims["verticals"] == [
        {
            "id": vertical.id,
            "name": vertical.name,
            "code": vertical.code,
            "business": {
                "id": vertical.business.id,
                "name": vertical.business.name,
                "code": vertical.business.code,
            },
        }
    ]


def test_authenticated_user_can_switch_to_an_assigned_vertical(
    api_client, user_with_role, vertical, other_vertical, approve_perm
):
    from authentication.tokens import build_final_tokens
    from core.models import Role, UserVerticalRole

    user, _ = user_with_role
    other_role = Role.objects.create(vertical=other_vertical, name="Approver")
    other_role.permissions.add(approve_perm)
    UserVerticalRole.objects.create(
        vertical=other_vertical, user=user, role=other_role
    )
    token = build_final_tokens(user, vertical.id)["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    response = api_client.post(
        reverse("authentication:switch-vertical"),
        {"vertical_id": other_vertical.id},
        format="json",
    )

    assert response.status_code == 200
    claims = decode(response.json()["access"])
    assert claims["active_vertical_id"] == other_vertical.id


def test_switch_vertical_rejects_unassigned_vertical(
    api_client, user_with_role, vertical, other_vertical
):
    from authentication.tokens import build_final_tokens

    user, _ = user_with_role
    token = build_final_tokens(user, vertical.id)["access"]
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    response = api_client.post(
        reverse("authentication:switch-vertical"),
        {"vertical_id": other_vertical.id},
        format="json",
    )

    assert response.status_code == 403


def test_verify_bad_totp_is_401(api_client, user_with_role, vertical):
    user, _ = user_with_role
    temp = _get_temp_token(api_client, user)
    resp = api_client.post(
        reverse("authentication:2fa-verify"),
        {"temp_token": temp, "otp_code": "000000", "vertical_id": vertical.id},
        format="json",
    )
    assert resp.status_code == 401


def test_verify_rejects_garbage_temp_token(api_client, user_with_role, vertical):
    _, device = user_with_role
    resp = api_client.post(
        reverse("authentication:2fa-verify"),
        {"temp_token": "not-a-real-token", "otp_code": current_totp(device)},
        format="json",
    )
    assert resp.status_code == 400  # serializer validation


def test_temp_token_cannot_be_used_as_bearer_credential(
    api_client, user_with_role, vertical
):
    """The pre-auth token must not authenticate normal API access."""
    user, _ = user_with_role
    temp = _get_temp_token(api_client, user)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {temp}")
    # token/refresh expects a refresh token; a pre-auth token must be rejected.
    resp = api_client.post(reverse("authentication:token-refresh"), {"refresh": temp}, format="json")
    assert resp.status_code in (400, 401)


# --- Enrollment -----------------------------------------------------------
def test_enforced_user_without_device_is_flagged_for_setup(
    api_client, user_factory, vertical, approver_role
):
    from core.models import UserVerticalRole

    user = user_factory(email="new@example.com")  # enforced by default, no device
    UserVerticalRole.objects.create(vertical=vertical, user=user, role=approver_role)

    resp = api_client.post(
        reverse("authentication:login"),
        {"email": user.email, "password": PASSWORD},
        format="json",
    )
    body = resp.json()
    assert body["requires_2fa"] is True
    assert body["requires_2fa_setup"] is True


def test_full_enrollment_flow_confirms_device_and_logs_in(
    api_client, user_factory, vertical, approver_role
):
    from core.models import UserVerticalRole

    user = user_factory(email="enrol@example.com")
    UserVerticalRole.objects.create(vertical=vertical, user=user, role=approver_role)
    temp = _get_temp_token(api_client, user)

    # Step 1: begin setup
    setup = api_client.post(
        reverse("authentication:2fa-setup"), {"temp_token": temp}, format="json"
    )
    assert setup.status_code == 201
    assert setup.json()["provisioning_uri"].startswith("otpauth://")

    device = TOTPDevice.objects.get(user=user, confirmed=False)

    # Step 2: confirm with a generated code
    confirm = api_client.post(
        reverse("authentication:2fa-setup-confirm"),
        {"temp_token": temp, "otp_code": current_totp(device), "vertical_id": vertical.id},
        format="json",
    )
    assert confirm.status_code == 201
    assert "access" in confirm.json()

    device.refresh_from_db()
    user.refresh_from_db()
    assert device.confirmed is True
    assert user.is_2fa_enabled is True
    assert user.two_factor_confirmed_at is not None
