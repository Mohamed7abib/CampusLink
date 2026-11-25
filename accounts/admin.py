
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.core.exceptions import PermissionDenied
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    readonly_fields = ("created_at", "updated_at")

    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "is_staff",
        "is_active",
    )

    list_filter = (
        "role",
        "is_staff",
        "is_active",
    )

    search_fields = (
        "username",
        "email",
        "first_name",
        "last_name",
    )

    fieldsets = BaseUserAdmin.fieldsets + (
        ("CampusLink Information", {
            "fields": (
                "role",
                "phone",
                "profile_picture_url",
                "university_id",
                "is_verified",
                "created_at",
                "updated_at",
            )
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        readonly = set(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            readonly.update({"role", "is_staff", "is_superuser", "groups", "user_permissions"})
        return tuple(readonly)

    def save_model(self, request, obj, form, change):
        if change:
            previous = type(obj).objects.get(pk=obj.pk)
            if previous.is_superuser and not request.user.is_superuser:
                raise PermissionDenied("Superuser accounts are protected.")
            if not request.user.is_superuser and any(
                getattr(previous, field) != getattr(obj, field)
                for field in ("role", "is_staff", "is_superuser")
            ):
                raise PermissionDenied("Only a superuser may change privileged account fields.")
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        if obj and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_delete_permission(request, obj)


admin.site.site_header = "CampusLink Administration"
admin.site.site_title = "CampusLink Admin"
admin.site.index_title = "Platform Management"
