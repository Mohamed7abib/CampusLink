
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        STUDENT = "STUDENT", "Student"
        TEACHER = "TEACHER", "Teacher"
        SPONSOR = "SPONSOR", "Sponsor"
        PARTNER = "PARTNER", "Partner"
        OTHER = "OTHER", "Other"
        CLUB = "CLUB", "Club"

    email = models.EmailField(
        unique=True,
        verbose_name="Email address"
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT
    )

    phone = models.CharField(max_length=30, blank=True)
    profile_picture_url = models.URLField(blank=True)
    university_id = models.CharField(max_length=50, blank=True)
    is_verified = models.BooleanField(
        default=False,
        help_text="Whether the user's email or university affiliation has been verified.",
    )
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
