from django.http import JsonResponse
from django.urls import include, path

from core.admin_site import mor_admin_site


def health_check(_request):
    """Lightweight liveness endpoint for the platform load balancer."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("healthz", health_check, name="health-check"),
    path("admin/", mor_admin_site.urls),
    path("api/auth/", include("authentication.urls")),
    path("api/", include("accounting.urls")),
]
