"""Custom JWT authentication that binds the request's active vertical.

On every authenticated request the access token's ``active_vertical_id`` claim
is read and bound to the thread-local, so ``VerticalManager`` transparently
scopes all tenant queries for the remainder of the request.
"""

from rest_framework_simplejwt.authentication import JWTAuthentication

from core.models import Vertical, set_current_vertical


class VerticalJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None

        user, validated_token = result
        vertical_id = validated_token.payload.get("active_vertical_id")
        if vertical_id is not None:
            # Vertical is the tenancy root (not a TenantModel), so its default
            # manager is already unscoped — resolving the tenant precedes scope
            # binding.
            vertical = Vertical.objects.filter(
                pk=vertical_id, is_active=True
            ).first()
            set_current_vertical(vertical)

        return user, validated_token
