
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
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


admin.site.site_header = "CampusLink Administration"
admin.site.site_title = "CampusLink Admin"
admin.site.index_title = "Platform Management"
