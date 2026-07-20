from django.contrib import admin

from accounting.models import Bill, DocumentAttachment, Expense
from core.admin_mixins import GlobalTenantAdminMixin, GlobalTenantInlineMixin, ReadOnlyAdminMixin
from core.admin_site import mor_admin_site


class DocumentAttachmentInline(GlobalTenantInlineMixin, admin.TabularInline):
    model = DocumentAttachment
    extra = 0
    fields = ("original_name", "content_type", "uploaded_by", "created_at")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class FinancialDocumentAdmin(ReadOnlyAdminMixin, GlobalTenantAdminMixin, admin.ModelAdmin):
    list_display = (
        "document_number",
        "display_name",
        "vertical",
        "amount",
        "status",
        "created_by",
        "submitted_at",
        "decided_at",
    )
    list_filter = ("vertical", "status", "approval_rule")
    search_fields = ("document_number", "created_by__email")
    inlines = (DocumentAttachmentInline,)


@admin.register(Expense, site=mor_admin_site)
class ExpenseAdmin(FinancialDocumentAdmin):
    search_fields = FinancialDocumentAdmin.search_fields + ("title", "vendor", "category")

    @admin.display(description="Expense")
    def display_name(self, obj):
        return obj.title


@admin.register(Bill, site=mor_admin_site)
class BillAdmin(FinancialDocumentAdmin):
    search_fields = FinancialDocumentAdmin.search_fields + ("vendor_name", "reference")

    @admin.display(description="Bill")
    def display_name(self, obj):
        return obj.vendor_name


@admin.register(DocumentAttachment, site=mor_admin_site)
class DocumentAttachmentAdmin(ReadOnlyAdminMixin, GlobalTenantAdminMixin, admin.ModelAdmin):
    list_display = ("original_name", "vertical", "document", "content_type", "uploaded_by", "created_at")
    list_filter = ("vertical", "content_type")
    search_fields = ("original_name", "uploaded_by__email")

    @admin.display(description="Document")
    def document(self, obj):
        return obj.expense or obj.bill
