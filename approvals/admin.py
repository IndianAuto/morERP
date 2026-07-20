from django import forms
from django.contrib import admin

from approvals.models import ApprovalRule, ApprovalStep, ApprovalWorkflowAudit, DocumentSequence
from core.admin_mixins import GlobalTenantAdminMixin, GlobalTenantInlineMixin, ReadOnlyAdminMixin
from core.admin_site import mor_admin_site


class ApprovalStepAdminForm(forms.ModelForm):
    class Meta:
        model = ApprovalStep
        fields = "__all__"

    def clean(self):
        cleaned = super().clean()
        vertical = cleaned.get("vertical")
        rule = cleaned.get("rule")
        role = cleaned.get("role")
        if vertical and rule and rule.vertical_id != vertical.pk:
            raise forms.ValidationError("The approval rule belongs to a different vertical.")
        if vertical and role and role.vertical_id != vertical.pk:
            raise forms.ValidationError("The approver role belongs to a different vertical.")
        return cleaned


class ApprovalStepInline(GlobalTenantInlineMixin, admin.TabularInline):
    model = ApprovalStep
    form = ApprovalStepAdminForm
    extra = 1
    fields = ("vertical", "order", "role", "is_mandatory")


@admin.register(ApprovalRule, site=mor_admin_site)
class ApprovalRuleAdmin(GlobalTenantAdminMixin, admin.ModelAdmin):
    list_display = ("name", "vertical", "document_type", "amount_range", "routing_type", "priority", "is_active")
    list_filter = ("vertical", "document_type", "routing_type", "is_active")
    search_fields = ("name", "vertical__name", "vertical__code")
    inlines = (ApprovalStepInline,)

    @admin.display(description="Amount range")
    def amount_range(self, obj):
        ceiling = obj.max_amount if obj.max_amount is not None else "unlimited"
        return f"{obj.min_amount} – {ceiling}"


@admin.register(ApprovalStep, site=mor_admin_site)
class ApprovalStepAdmin(GlobalTenantAdminMixin, admin.ModelAdmin):
    form = ApprovalStepAdminForm
    list_display = ("rule", "vertical", "order", "role", "is_mandatory")
    list_filter = ("vertical", "rule__document_type", "is_mandatory")
    search_fields = ("rule__name", "role__name")


@admin.register(ApprovalWorkflowAudit, site=mor_admin_site)
class ApprovalWorkflowAuditAdmin(ReadOnlyAdminMixin, GlobalTenantAdminMixin, admin.ModelAdmin):
    list_display = ("created_at", "vertical", "document_number", "document_type", "action", "actor", "step_order", "amount")
    list_filter = ("vertical", "document_type", "action", "created_at")
    search_fields = ("document_number", "actor__email", "comment")
    date_hierarchy = "created_at"


@admin.register(DocumentSequence, site=mor_admin_site)
class DocumentSequenceAdmin(ReadOnlyAdminMixin, GlobalTenantAdminMixin, admin.ModelAdmin):
    list_display = ("vertical", "document_type", "fiscal_year", "last_number", "updated_at")
    list_filter = ("vertical", "document_type", "fiscal_year")
