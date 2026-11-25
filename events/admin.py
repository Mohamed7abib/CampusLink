from django.contrib import admin

from .models import Event, EventRegistration


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "club", "status", "start_at", "capacity")
    list_filter = ("status", "visibility", "category")
    search_fields = ("title", "description", "club__name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(EventRegistration)
class EventRegistrationAdmin(admin.ModelAdmin):
    list_display = ("event", "student", "status", "attended_at", "created_at")
    list_filter = ("status", "attended_at")
    search_fields = ("event__title", "student__username", "student__email")
    readonly_fields = (
        "attendance_token_hash",
        "attendance_token_created_at",
        "attended_at",
        "attended_by",
        "created_at",
        "updated_at",
    )
