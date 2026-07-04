"""Serializers for the two-step login flow (validation only, no token logic)."""

from django.contrib.auth import authenticate
from rest_framework import serializers

from authentication.tokens import PreAuthToken
from rest_framework_simplejwt.exceptions import TokenError


class LoginSerializer(serializers.Serializer):
    """Step 1: validate email + password (factor 1)."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    # Optional: which vertical to activate for this session. Validated against
    # the user's assignments in the view / token builder.
    vertical_id = serializers.IntegerField(required=False, allow_null=True)

    def validate(self, attrs):
        request = self.context.get("request")
        user = authenticate(
            request,
            username=attrs["email"],
            password=attrs["password"],
        )
        if user is None:
            # Uniform error — do not disclose whether the email exists.
            raise serializers.ValidationError(
                "Invalid credentials.", code="authorization"
            )
        if not user.is_active:
            raise serializers.ValidationError(
                "This account is disabled.", code="authorization"
            )
        attrs["user"] = user
        return attrs


class _TempTokenMixin(serializers.Serializer):
    """Shared validation for endpoints that redeem a pre-auth token."""

    temp_token = serializers.CharField(write_only=True)

    def validate_temp_token(self, value):
        try:
            token = PreAuthToken(value)
        except TokenError:
            raise serializers.ValidationError(
                "Invalid or expired session. Please log in again.",
                code="authorization",
            )
        return token


class TwoFactorVerifySerializer(_TempTokenMixin):
    """Step 2: redeem the pre-auth token with a TOTP code (factor 2)."""

    otp_code = serializers.CharField(
        min_length=6,
        max_length=8,
        trim_whitespace=True,
    )
    vertical_id = serializers.IntegerField(required=False, allow_null=True)


class TwoFactorSetupSerializer(_TempTokenMixin):
    """2FA enrollment step 1: begin provisioning a TOTP device."""


class TwoFactorSetupConfirmSerializer(_TempTokenMixin):
    """2FA enrollment step 2: confirm the device with its first code."""

    otp_code = serializers.CharField(
        min_length=6,
        max_length=8,
        trim_whitespace=True,
    )
    vertical_id = serializers.IntegerField(required=False, allow_null=True)
