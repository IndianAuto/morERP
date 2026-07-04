"""Custom DRF permission classes for the IAM permission-string model.

Effective permissions for the request's *active vertical* are baked into the
JWT access token as the ``permissions`` claim at login (see
``authentication.tokens.build_final_tokens``). Checking against the token keeps
authorization stateless and fast; because the token is signed and short-lived,
its claims are trustworthy for the access-token lifetime.
"""

from rest_framework.permissions import BasePermission


def _token_permissions(request) -> set[str]:
    """Return the permission codenames carried by the validated access token."""
    token = getattr(request, "auth", None)
    if token is None:
        return set()
    payload = getattr(token, "payload", None) or {}
    return set(payload.get("permissions", []))


class HasVerticalPermission(BasePermission):
    """
    Grant access only if the token carries the view's ``required_permission``.

    Usage — declare the required codename on the view::

        class ApproveExpenseView(APIView):
            permission_classes = [HasVerticalPermission]
            required_permission = "expense.approve"

    A view with no ``required_permission`` set falls back to requiring an
    authenticated user only (any valid token passes).
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        required = getattr(view, "required_permission", None)
        if not required:
            return bool(getattr(request, "user", None) and request.user.is_authenticated)
        return required in _token_permissions(request)


def RequirePermission(*required_permissions: str, require_all: bool = True):
    """
    Factory returning a ``BasePermission`` subclass for inline use.

    Example::

        permission_classes = [RequirePermission("expense.approve")]
        permission_classes = [RequirePermission("bill.view", "bill.edit")]

    ``require_all=True`` (default) demands every listed permission; set it
    ``False`` to require any one of them.
    """

    needed = set(required_permissions)

    class _RequirePermission(BasePermission):
        message = HasVerticalPermission.message

        def has_permission(self, request, view) -> bool:
            held = _token_permissions(request)
            if require_all:
                return needed.issubset(held)
            return bool(needed & held)

    _RequirePermission.__name__ = "RequirePermission_" + "_".join(
        p.replace(".", "_") for p in required_permissions
    )
    return _RequirePermission
