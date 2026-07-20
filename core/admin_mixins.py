"""Reusable safeguards for cross-vertical Django admin views."""

from __future__ import annotations

import logging

from django.contrib import admin
from django.core.exceptions import PermissionDenied

logger = logging.getLogger("mor.admin")


class SuperAdminOnlyMixin:
    """Allow access only through MOR's superuser-only admin site."""

    def _is_superuser(self, request):
        return bool(request.user.is_active and request.user.is_superuser)

    def has_module_permission(self, request):
        return self._is_superuser(request)

    def has_view_permission(self, request, obj=None):
        return self._is_superuser(request)

    def has_add_permission(self, request):
        return self._is_superuser(request)

    def has_change_permission(self, request, obj=None):
        return self._is_superuser(request)

    def has_delete_permission(self, request, obj=None):
        return self._is_superuser(request)


class GlobalTenantAdminMixin(SuperAdminOnlyMixin):
    """Use a tenant model's explicit global manager and log the access."""

    def get_queryset(self, request):
        if not self._is_superuser(request):
            raise PermissionDenied
        logger.warning(
            "super_admin_global_queryset actor_id=%s email=%s model=%s",
            request.user.pk,
            request.user.email,
            self.model._meta.label,
        )
        return self.model.global_objects.get_queryset()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        related_model = db_field.remote_field.model
        if hasattr(related_model, "global_objects"):
            kwargs["queryset"] = related_model.global_objects.all()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        fields = tuple(super().get_readonly_fields(request, obj))
        if obj is not None and "vertical" not in fields:
            fields += ("vertical",)
        return fields


class GlobalTenantInlineMixin:
    """Equivalent explicit unscoped access for tenant-scoped admin inlines."""

    def get_queryset(self, request):
        if not request.user.is_active or not request.user.is_superuser:
            raise PermissionDenied
        logger.warning(
            "super_admin_global_inline actor_id=%s email=%s model=%s",
            request.user.pk,
            request.user.email,
            self.model._meta.label,
        )
        return self.model.global_objects.get_queryset()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        related_model = db_field.remote_field.model
        if hasattr(related_model, "global_objects"):
            kwargs["queryset"] = related_model.global_objects.all()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class ReadOnlyAdminMixin:
    """Make an admin model inspectable without mutation controls."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return bool(
            request.method in {"GET", "HEAD", "OPTIONS"}
            and request.user.is_active
            and request.user.is_superuser
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)
