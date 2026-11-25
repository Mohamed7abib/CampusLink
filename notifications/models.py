from django.conf import settings
from django.db import models


class NotificationPreference(models.Model):

    class Category(models.TextChoices):
        CLUB_APPLICATION = "CLUB_APPLICATION", "Club application"
        MEMBERSHIP = "MEMBERSHIP", "Membership"
        EVENT = "EVENT", "Event"
        CLUB_ANNOUNCEMENT = "CLUB_ANNOUNCEMENT", "Club announcement"
        CAMPAIGN = "CAMPAIGN", "Advertising campaign"
        PARTNERSHIP = "PARTNERSHIP", "Partnership request"
        MODERATION = "MODERATION", "Content moderation"
        MESSAGE = "MESSAGE", "Message"
        ACCOUNT = "ACCOUNT", "Account status"
        CONTENT_MODERATION = "CONTENT_MODERATION", "Content moderation"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    category = models.CharField(max_length=30, choices=Category.choices)
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category"]
        unique_together = [["user", "category"]]

    def __str__(self):
        return f"{self.user.username} - {self.get_category_display()}"


class Notification(models.Model):
    class Type(models.TextChoices):
        CLUB_APPLICATION_SUBMITTED = (
            "CLUB_APPLICATION_SUBMITTED",
            "Club application submitted",
        )
        CLUB_APPLICATION_APPROVED = (
            "CLUB_APPLICATION_APPROVED",
            "Club application approved",
        )
        CLUB_APPLICATION_REJECTED = (
            "CLUB_APPLICATION_REJECTED",
            "Club application rejected",
        )
        CLUB_APPLICATION_CHANGES_REQUESTED = (
            "CLUB_APPLICATION_CHANGES_REQUESTED",
            "Club application changes requested",
        )
        MEMBERSHIP_REQUEST_SUBMITTED = (
            "MEMBERSHIP_REQUEST_SUBMITTED",
            "Membership request submitted",
        )
        MEMBERSHIP_APPROVED = "MEMBERSHIP_APPROVED", "Membership approved"
        MEMBERSHIP_REJECTED = "MEMBERSHIP_REJECTED", "Membership rejected"
        DEPARTMENT_ASSIGNED = "DEPARTMENT_ASSIGNED", "Department assigned"
        CLUB_ANNOUNCEMENT = "CLUB_ANNOUNCEMENT", "Club announcement"
        EVENT_REGISTRATION = "EVENT_REGISTRATION", "Event registration"
        EVENT_REGISTRATION_CANCELLED = (
            "EVENT_REGISTRATION_CANCELLED",
            "Event registration cancelled",
        )
        EVENT_CANCELLED = "EVENT_CANCELLED", "Event cancelled"
        EVENT_UPDATED = "EVENT_UPDATED", "Event updated"
        EVENT_WAITLIST_PROMOTED = (
            "EVENT_WAITLIST_PROMOTED",
            "Event waitlist promotion",
        )
        EVENT_REMINDER = "EVENT_REMINDER", "Event reminder"
        SPONSORSHIP_APPLICATION_SUBMITTED = (
            "SPONSORSHIP_APPLICATION_SUBMITTED",
            "Sponsorship application submitted",
        )
        SPONSORSHIP_APPLICATION_STATUS = (
            "SPONSORSHIP_APPLICATION_STATUS",
            "Sponsorship application status",
        )
        PARTNERSHIP_REQUEST_RECEIVED = (
            "PARTNERSHIP_REQUEST_RECEIVED",
            "Partnership request received",
        )
        PARTNERSHIP_REQUEST_DECISION = (
            "PARTNERSHIP_REQUEST_DECISION",
            "Partnership request decision",
        )
        MESSAGE_RECEIVED = "MESSAGE_RECEIVED", "Message received"
        ACCOUNT_STATUS_CHANGED = "ACCOUNT_STATUS_CHANGED", "Account status changed"
        CONTENT_MODERATION = "CONTENT_MODERATION", "Content moderation"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(max_length=50, choices=Type.choices)
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_url = models.URLField(max_length=500, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
            models.Index(fields=["recipient", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.recipient}: {self.title}"
