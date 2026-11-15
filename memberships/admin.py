
from django.contrib import admin, messages
from django.utils import timezone
from .models import MembershipRequest


@admin.register(MembershipRequest)
class MembershipRequestAdmin(admin.ModelAdmin):

    list_display = (
        "student",
        "club",
        "status",
        "created_at",
    )

    list_filter = ("status", "created_at")

    search_fields = (
        "student__username",
        "student__email",
        "club__name",
    )

    readonly_fields = ("created_at", "updated_at")

    actions = ("approve_requests", "reject_requests")

    @admin.action(description="Approve selected requests")
    def approve_requests(self, request, queryset):
        updated = queryset.filter(
            status=MembershipRequest.Status.PENDING
        ).update(
            status=MembershipRequest.Status.APPROVED,
            updated_at=timezone.now()
        )

        self.message_user(
            request,
            f"{updated} request(s) approved.",
            messages.SUCCESS
        )

    @admin.action(description="Reject selected requests")
    def reject_requests(self, request, queryset):
        updated = queryset.filter(
            status=MembershipRequest.Status.PENDING
        ).update(
            status=MembershipRequest.Status.REJECTED,
            updated_at=timezone.now()
        )

        self.message_user(
            request,
            f"{updated} request(s) rejected.",
            messages.SUCCESS
        )
