"""Two-step authentication views.

Flow (ERP_venu.md rule #2):

    POST /api/auth/login/          email + password
        -> if 2FA required: { requires_2fa: true, temp_token }
        -> else:            { requires_2fa: false, access, refresh, ... }

    POST /api/auth/2fa/verify/     temp_token + otp_code
        -> { access, refresh, active_vertical_id, ... }
"""

from django.contrib.auth import get_user_model
from django.utils import timezone
from django_otp import devices_for_user, match_token
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from authentication.serializers import (
    LoginSerializer,
    TwoFactorSetupConfirmSerializer,
    TwoFactorSetupSerializer,
    TwoFactorVerifySerializer,
)
from authentication.tokens import (
    build_final_tokens,
    get_user_vertical_ids,
    issue_pre_auth_token,
)

User = get_user_model()


def _has_confirmed_totp(user) -> bool:
    """True if the user has at least one confirmed TOTP device."""
    return any(True for _ in devices_for_user(user, confirmed=True))


def _user_from_temp_token(temp_token):
    """Resolve the active user referenced by a validated pre-auth token."""
    return User.objects.filter(
        pk=temp_token.payload.get("user_id"), is_active=True
    ).first()


def _resolve_active_vertical(user, requested_id):
    """Pick the vertical this session operates in.

    Returns the requested vertical if the user has an active role there;
    otherwise the user's first available vertical (or ``None`` if they have no
    assignments yet).
    """
    vertical_ids = get_user_vertical_ids(user)
    if requested_id is not None and requested_id in vertical_ids:
        return requested_id
    return vertical_ids[0] if vertical_ids else None


class LoginView(APIView):
    """Step 1 — verify password, then either issue a pre-auth token (2FA) or
    the final tokens (when 2FA is not required for this user)."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        if user.requires_2fa:
            needs_setup = not _has_confirmed_totp(user)
            return Response(
                {
                    "requires_2fa": True,
                    # True when the user must enrol a device before they can
                    # present a code (e.g. 2FA enforced but never set up).
                    "requires_2fa_setup": needs_setup,
                    "temp_token": issue_pre_auth_token(user),
                    "detail": (
                        "Password accepted. Set up 2FA to continue."
                        if needs_setup
                        else "Password accepted. Submit your 2FA code to continue."
                    ),
                },
                status=status.HTTP_200_OK,
            )

        # 2FA not required for this user — issue final tokens immediately.
        active_vertical_id = _resolve_active_vertical(
            user, serializer.validated_data.get("vertical_id")
        )
        tokens = build_final_tokens(user, active_vertical_id)
        return Response({"requires_2fa": False, **tokens}, status=status.HTTP_200_OK)


class TwoFactorVerifyView(APIView):
    """Step 2 — redeem the pre-auth token with a TOTP code for final JWTs."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        serializer = TwoFactorVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        temp_token = serializer.validated_data["temp_token"]
        otp_code = serializer.validated_data["otp_code"]

        user = _user_from_temp_token(temp_token)
        if user is None:
            return Response(
                {"detail": "Invalid or expired session. Please log in again."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # django-otp: checks all of the user's *confirmed* TOTP devices and
        # advances the device state to prevent code replay.
        if match_token(user, otp_code) is None:
            return Response(
                {"detail": "Invalid or expired 2FA code."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        active_vertical_id = _resolve_active_vertical(
            user, serializer.validated_data.get("vertical_id")
        )
        tokens = build_final_tokens(user, active_vertical_id)
        return Response(tokens, status=status.HTTP_200_OK)


class TwoFactorSetupView(APIView):
    """2FA enrollment step 1 — provision a TOTP device.

    Redeems the pre-auth token (so a user with 2FA enforced but no device can
    still enrol), creates a fresh *unconfirmed* TOTP device, and returns the
    ``otpauth://`` provisioning URI (render as a QR code) plus the base32 secret
    for manual entry. Any previous unconfirmed devices are discarded so a stale
    secret can't be confirmed later.
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        serializer = TwoFactorSetupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = _user_from_temp_token(serializer.validated_data["temp_token"])
        if user is None:
            return Response(
                {"detail": "Invalid or expired session. Please log in again."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        TOTPDevice.objects.filter(user=user, confirmed=False).delete()
        device = TOTPDevice.objects.create(user=user, name="default", confirmed=False)

        return Response(
            {
                "provisioning_uri": device.config_url,
                "secret": device.bin_key.hex(),
                "detail": "Scan the QR code, then confirm with a generated code.",
            },
            status=status.HTTP_201_CREATED,
        )


class TwoFactorSetupConfirmView(APIView):
    """2FA enrollment step 2 — confirm the device and complete login.

    Verifies the first code against the pending device; on success the device is
    marked confirmed, the user's 2FA flags are set, and the final JWTs are
    issued so enrollment doubles as the login for this session.
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        serializer = TwoFactorSetupConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = _user_from_temp_token(serializer.validated_data["temp_token"])
        if user is None:
            return Response(
                {"detail": "Invalid or expired session. Please log in again."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        device = (
            TOTPDevice.objects.filter(user=user, confirmed=False)
            .order_by("-id")
            .first()
        )
        if device is None:
            return Response(
                {"detail": "No pending 2FA setup found. Start setup again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # verify_token advances the device state, preventing replay.
        if not device.verify_token(serializer.validated_data["otp_code"]):
            return Response(
                {"detail": "Invalid 2FA code."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        device.confirmed = True
        device.save(update_fields=["confirmed"])
        user.is_2fa_enabled = True
        user.two_factor_confirmed_at = timezone.now()
        user.save(update_fields=["is_2fa_enabled", "two_factor_confirmed_at"])

        active_vertical_id = _resolve_active_vertical(
            user, serializer.validated_data.get("vertical_id")
        )
        tokens = build_final_tokens(user, active_vertical_id)
        return Response(tokens, status=status.HTTP_201_CREATED)


class SwitchVerticalView(APIView):
    """Mint a fresh session for another vertical assigned to the user."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            vertical_id = int(request.data.get("vertical_id"))
        except (TypeError, ValueError):
            return Response(
                {"detail": "A valid vertical_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if vertical_id not in get_user_vertical_ids(request.user):
            return Response(
                {"detail": "You do not have access to that vertical."},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response(build_final_tokens(request.user, vertical_id))
