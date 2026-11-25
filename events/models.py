import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from clubs.models import Club


def event_banner_path(instance, filename):
    return f"events/{instance.club.slug}/{filename}"


class Event(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        CANCELLED = "CANCELLED", "Cancelled"

    class Visibility(models.TextChoices):
        PUBLIC = "PUBLIC", "Public"
        FOLLOWERS = "FOLLOWERS", "Club followers"
        MEMBERS = "MEMBERS", "Club members"

    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="events",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=100)
    location = models.CharField(max_length=255)
    organizer = models.CharField(max_length=200)
    banner = models.FileField(
        upload_to=event_banner_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    registration_deadline = models.DateTimeField(null=True, blank=True)
    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
    )
    waitlist_enabled = models.BooleanField(default=True)
    visibility = models.CharField(
        max_length=12,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_at", "title"]
        indexes = [
            models.Index(fields=["status", "start_at"]),
            models.Index(fields=["club", "status"]),
        ]

    def clean(self):
        errors = {}
        if self.start_at and self.end_at and self.start_at >= self.end_at:
            errors["end_at"] = "The event must end after it starts."
        if (
            self.registration_deadline
            and self.start_at
            and self.registration_deadline > self.start_at
        ):
            errors["registration_deadline"] = (
                "The registration deadline cannot be after the event starts."
            )
        if errors:
            raise ValidationError(errors)

    @property
    def is_ongoing(self):
        now = timezone.now()
        return (
            self.status == self.Status.PUBLISHED
            and self.start_at <= now < self.end_at
        )

    @property
    def is_past(self):
        return self.end_at <= timezone.now()

    @property
    def registered_count(self):
        return self.registrations.filter(
            status=EventRegistration.Status.REGISTERED,
        ).count()

    @property
    def waitlisted_count(self):
        return self.registrations.filter(
            status=EventRegistration.Status.WAITLISTED,
        ).count()

    @property
    def remaining_places(self):
        if self.capacity is None:
            return None
        return max(self.capacity - self.registered_count, 0)

    def __str__(self):
        return self.title


class EventRegistration(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "REGISTERED", "Registered"
        WAITLISTED = "WAITLISTED", "Waitlisted"
        CANCELLED = "CANCELLED", "Cancelled"

    event = models.ForeignKey(
        Event,
        on_delete=models.CASCADE,
        related_name="registrations",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_registrations",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.REGISTERED,
    )
    attendance_token_hash = models.CharField(max_length=64, blank=True)
    attendance_token_created_at = models.DateTimeField(null=True, blank=True)
    attended_at = models.DateTimeField(null=True, blank=True)
    attended_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_event_attendance",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "student"],
                name="unique_event_student_registration",
            )
        ]
        indexes = [
            models.Index(fields=["event", "status", "created_at"]),
        ]

    def issue_attendance_token(self):
        raw_token = secrets.token_urlsafe(32)
        self.attendance_token_hash = hashlib.sha256(
            raw_token.encode("utf-8")
        ).hexdigest()
        self.attendance_token_created_at = timezone.now()
        self.save(
            update_fields=[
                "attendance_token_hash",
                "attendance_token_created_at",
                "updated_at",
            ]
        )
        return raw_token

    def has_valid_attendance_token(self, raw_token, max_age_hours=24):
        if not raw_token or not self.attendance_token_hash:
            return False
        if (
            not self.attendance_token_created_at
            or self.attendance_token_created_at
            < timezone.now() - timedelta(hours=max_age_hours)
        ):
            return False
        candidate = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        return secrets.compare_digest(candidate, self.attendance_token_hash)

    def __str__(self):
        return f"{self.student} - {self.event}"
