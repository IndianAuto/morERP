from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(_request):
    """Lightweight liveness endpoint for the platform load balancer."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("healthz", health_check, name="health-check"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("authentication.urls")),
    path("api/", include("accounting.urls")),
]
