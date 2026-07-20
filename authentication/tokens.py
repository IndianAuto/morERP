"""Token construction for the two-step login flow.

Step 1 (password OK) issues a short-lived :class:`PreAuthToken` — NOT a usable
API credential. Step 2 (TOTP OK) exchanges it for the real SimpleJWT
access/refresh pair, whose access token carries the IAM custom claims:

    roles[]            — role names the user holds in the active vertical
    vertical_ids[]     — every vertical the user has active roles in
    active_vertical_id — the vertical this session is operating within
    permissions[]      — effective permission codenames for the active vertical

``permissions`` is consumed by ``core.permissions`` for stateless authz.
"""

from __future__ import annotations

from django.conf import settings
from rest_framework_simplejwt.tokens import RefreshToken, Token

from core.models import UserVerticalRole


class PreAuthToken(Token):
    """A signed, short-lived token proving password (factor 1) succeeded.

    It is deliberately its own ``token_type`` so it cannot be used as a Bearer
    credential by the API (JWTAuthentication only accepts ``access`` tokens),
    and can only be redeemed by the 2FA verification view.
    """

    token_type = "pre_auth"  # noqa: S105 - not a secret
    lifetime = settings.PRE_AUTH_TOKEN_LIFETIME


def issue_pre_auth_token(user) -> str:
    return str(PreAuthToken.for_user(user))


def _active_role_assignments(user):
    """Active UserVerticalRole rows for the user, across all verticals.

    Login is a cross-tenant operation (no vertical is bound yet), so this is an
    explicit, user-scoped unscoped read via ``global_objects`` — the sanctioned
    escape hatch from the tenant manager.
    """
    return (
        UserVerticalRole.global_objects.filter(
            user=user,
            is_active=True,
            vertical__is_active=True,
        )
        .select_related("role", "vertical", "vertical__business")
        .prefetch_related("role__permissions")
    )


def get_user_vertical_ids(user) -> list[int]:
    return sorted({a.vertical_id for a in _active_role_assignments(user)})


def build_claims(user, active_vertical_id: int | None) -> dict:
    """Compute the custom JWT claims for ``user`` within ``active_vertical_id``."""
    assignments = list(_active_role_assignments(user))

    vertical_ids = sorted({a.vertical_id for a in assignments})

    active = [a for a in assignments if a.vertical_id == active_vertical_id]
    roles = sorted({a.role.name for a in active})
    permissions = sorted(
        {perm.codename for a in active for perm in a.role.permissions.all()}
    )

    return {
        "email": user.email,
        "name": user.get_full_name(),
        "roles": roles,
        "vertical_ids": vertical_ids,
        "verticals": [
            {
                "id": vertical_id,
                "name": next(
                    a.vertical.name for a in assignments if a.vertical_id == vertical_id
                ),
                "code": next(
                    a.vertical.code for a in assignments if a.vertical_id == vertical_id
                ),
                "business": {
                    "id": next(
                        a.vertical.business_id for a in assignments if a.vertical_id == vertical_id
                    ),
                    "name": next(
                        a.vertical.business.name for a in assignments if a.vertical_id == vertical_id
                    ),
                    "code": next(
                        a.vertical.business.code for a in assignments if a.vertical_id == vertical_id
                    ),
                },
            }
            for vertical_id in vertical_ids
        ],
        "active_vertical_id": active_vertical_id,
        "permissions": permissions,
    }


def build_final_tokens(user, active_vertical_id: int | None) -> dict:
    """Mint the final refresh/access pair with IAM claims injected.

    Claims set on the refresh token propagate to the derived access token
    (SimpleJWT copies all non-reserved claims), so authz middleware sees them
    on the Bearer access token.
    """
    refresh = RefreshToken.for_user(user)
    for claim, value in build_claims(user, active_vertical_id).items():
        refresh[claim] = value

    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
        "active_vertical_id": active_vertical_id,
    }
