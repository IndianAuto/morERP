"""Tests for the custom DRF permission classes."""

import pytest
from rest_framework_simplejwt.tokens import AccessToken

from authentication.tokens import build_final_tokens
from core.permissions import HasVerticalPermission, RequirePermission

pytestmark = pytest.mark.django_db


class _Req:
    def __init__(self, access):
        self.auth = AccessToken(access)
        self.user = object()


def _access_for(user, vertical_id):
    return build_final_tokens(user, vertical_id)["access"]


def test_has_vertical_permission_grants_when_claim_present(user_with_role, vertical):
    user, _ = user_with_role
    req = _Req(_access_for(user, vertical.id))

    class View:
        required_permission = "expense.approve"

    assert HasVerticalPermission().has_permission(req, View()) is True


def test_has_vertical_permission_denies_when_claim_absent(user_with_role, vertical):
    user, _ = user_with_role
    req = _Req(_access_for(user, vertical.id))

    class View:
        required_permission = "bill.delete"

    assert HasVerticalPermission().has_permission(req, View()) is False


def test_require_permission_any_of(user_with_role, vertical):
    user, _ = user_with_role
    req = _Req(_access_for(user, vertical.id))
    perm = RequirePermission("bill.delete", "expense.approve", require_all=False)()
    assert perm.has_permission(req, object()) is True


def test_require_permission_all_of_denied(user_with_role, vertical):
    user, _ = user_with_role
    req = _Req(_access_for(user, vertical.id))
    perm = RequirePermission("expense.approve", "bill.delete")()  # require_all=True
    assert perm.has_permission(req, object()) is False
