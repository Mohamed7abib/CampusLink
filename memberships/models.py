
from django.conf import settings
from django.db import models
from clubs.models import Club, ClubDepartment


class MembershipRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        LEFT = "LEFT", "Left"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="membership_requests"
    )

    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="membership_requests"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    introduction = models.TextField(blank=True)
    motivation = models.TextField(blank=True)
    department = models.ForeignKey(
        ClubDepartment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="membership_requests",
    )
    department_reason = models.TextField(blank=True)
    availability = models.CharField(max_length=1, blank=True)
    confirmed = models.BooleanField(default=False)
    additional_comments = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_membership_requests",
    )
    admin_notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "club"],
                name="unique_student_club_request"
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.student.username} - {self.club.name}"


class MembershipHistory(models.Model):
    membership_request = models.ForeignKey(
        MembershipRequest,
        on_delete=models.CASCADE,
        related_name="history",
    )
    status = models.CharField(max_length=20, choices=MembershipRequest.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="membership_history_changes",
    )
    department = models.ForeignKey(
        ClubDepartment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="membership_history",
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class MembershipNotification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="membership_notifications",
    )
    club = models.ForeignKey(Club, on_delete=models.CASCADE)
    membership_request = models.ForeignKey(
        MembershipRequest,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    kind = models.CharField(max_length=40)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "membership_request", "kind"],
                name="unique_membership_notification",
            )
        ]
