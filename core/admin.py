from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from core.admin_mixins import GlobalTenantAdminMixin, SuperAdminOnlyMixin
from core.admin_site import mor_admin_site
from core.models import Business, Permission, Role, User, UserVerticalRole, Vertical


class UserVerticalRoleAdminForm(forms.ModelForm):
    class Meta:
        model = UserVerticalRole
        fields = "__all__"

    def clean(self):
        cleaned = super().clean()
        vertical = cleaned.get("vertical")
        role = cleaned.get("role")
        if vertical and role and role.vertical_id != vertical.pk:
            raise forms.ValidationError("The selected role belongs to a different vertical.")
        return cleaned


class VerticalInline(admin.TabularInline):
    model = Vertical
    extra = 1
    fields = ("name", "code", "slug", "is_active")


@admin.register(Business, site=mor_admin_site)
class BusinessAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name", "code", "vertical_count", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "code", "slug")
    readonly_fields = ("created_at", "updated_at")
    inlines = (VerticalInline,)

    @admin.display(description="Verticals")
    def vertical_count(self, obj):
        return obj.verticals.count()


@admin.register(Vertical, site=mor_admin_site)
class VerticalAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name", "business", "code", "slug", "is_active", "created_at")
    list_filter = ("business", "is_active")
    search_fields = ("name", "code", "slug", "business__name", "business__code")
    readonly_fields = ("created_at", "updated_at")

    def get_readonly_fields(self, request, obj=None):
        fields = tuple(super().get_readonly_fields(request, obj))
        return fields + (("business",) if obj is not None else ())


@admin.register(User, site=mor_admin_site)
class UserAdmin(SuperAdminOnlyMixin, DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "full_name", "is_active", "is_staff", "is_superuser", "is_2fa_enabled")
    list_filter = ("is_active", "is_staff", "is_superuser", "is_2fa_enabled")
    search_fields = ("email", "first_name", "last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("first_name", "last_name")}),
        ("Two-factor security", {"fields": ("is_2fa_enabled", "is_2fa_enforced", "two_factor_confirmed_at")}),
        ("Django access", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Activity", {"fields": ("last_login", "last_login_ip", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2", "is_staff", "is_superuser")}),
    )
    filter_horizontal = ("groups", "user_permissions")


@admin.register(Permission, site=mor_admin_site)
class PermissionAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("codename", "name", "module")
    list_filter = ("module",)
    search_fields = ("codename", "name", "description")


@admin.register(Role, site=mor_admin_site)
class RoleAdmin(GlobalTenantAdminMixin, admin.ModelAdmin):
    list_display = ("name", "vertical", "is_system", "permission_count")
    list_filter = ("vertical", "is_system")
    search_fields = ("name", "description", "vertical__name", "vertical__code")
    filter_horizontal = ("permissions",)

    @admin.display(description="Permissions")
    def permission_count(self, obj):
        return obj.permissions.count()


@admin.register(UserVerticalRole, site=mor_admin_site)
class UserVerticalRoleAdmin(GlobalTenantAdminMixin, admin.ModelAdmin):
    form = UserVerticalRoleAdminForm
    list_display = ("user", "role", "vertical", "is_active", "created_at")
    list_filter = ("vertical", "role", "is_active")
    search_fields = ("user__email", "role__name", "vertical__name")
    autocomplete_fields = ("user",)
