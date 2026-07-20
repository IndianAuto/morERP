from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from authentication.views import (
    LoginView,
    SwitchVerticalView,
    TwoFactorSetupConfirmView,
    TwoFactorSetupView,
    TwoFactorVerifyView,
)

app_name = "authentication"

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("2fa/setup/", TwoFactorSetupView.as_view(), name="2fa-setup"),
    path("2fa/setup/confirm/", TwoFactorSetupConfirmView.as_view(), name="2fa-setup-confirm"),
    path("2fa/verify/", TwoFactorVerifyView.as_view(), name="2fa-verify"),
    # Refresh the access token (carries the same IAM claims until re-login).
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("switch-vertical/", SwitchVerticalView.as_view(), name="switch-vertical"),
]
