from django.contrib import admin

from .models import AccountSuspension, AdministrativeAuditLog, ContentReport, ModerationAction


@admin.register(ContentReport)
class ContentReportAdmin(admin.ModelAdmin):
    list_display = ("id", "content_type", "object_id", "reason", "status", "reporter", "assigned_to", "created_at")
    list_filter = ("status", "reason", "content_type")
    search_fields = ("reporter__username", "reporter__email", "explanation", "resolution_note")
    readonly_fields = [field.name for field in ContentReport._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ModerationAction)
class ModerationActionAdmin(admin.ModelAdmin):
    list_display = ("report", "moderator", "action", "created_at")
    list_filter = ("action", "created_at")
    search_fields = ("moderator__username", "reason")
    readonly_fields = [field.name for field in ModerationAction._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AdministrativeAuditLog)
class AdministrativeAuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "actor", "content_type", "object_id", "created_at")
    list_filter = ("action", "content_type", "created_at")
    search_fields = ("actor__username", "action", "reason")
    readonly_fields = [field.name for field in AdministrativeAuditLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AccountSuspension)
class AccountSuspensionAdmin(admin.ModelAdmin):
    list_display = ("user", "actor", "starts_at", "ends_at", "restored_at")
    list_filter = ("starts_at", "restored_at")
    search_fields = ("user__username", "user__email", "actor__username", "reason")
    readonly_fields = [field.name for field in AccountSuspension._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
