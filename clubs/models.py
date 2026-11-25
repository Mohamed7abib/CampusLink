
from django.conf import settings
from django.db import models
from django.core.validators import FileExtensionValidator


def club_upload_path(instance, filename):
    return f"clubs/{instance.name.lower().replace(' ', '-')}/{filename}"


class ClubApplication(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CHANGES_REQUESTED = "CHANGES_REQUESTED", "Changes Requested"

    name = models.CharField(max_length=150, unique=True)
    category = models.CharField(max_length=100)
    description = models.TextField()

    official_email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)

    president_name = models.CharField(max_length=150)
    president_email = models.EmailField()

    logo_url = models.URLField(blank=True)
    website = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    facebook = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    objectives = models.TextField(blank=True)
    activities = models.TextField(blank=True)
    logo = models.FileField(
        upload_to=club_upload_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )
    cover_image = models.FileField(
        upload_to=club_upload_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )

    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="club_applications"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING
    )

    admin_notes = models.TextField(blank=True)

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_club_applications"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class BureauMember(models.Model):

    application = models.ForeignKey(
        ClubApplication,
        on_delete=models.CASCADE,
        related_name="bureau_members"
    )

    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=100)
    email = models.EmailField(blank=True)

    def __str__(self):
        return f"{self.full_name} - {self.role}"


class Department(models.Model):

    application = models.ForeignKey(
        ClubApplication,
        on_delete=models.CASCADE,
        related_name="departments"
    )

    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name


class ClubApplicationReview(models.Model):
    application = models.ForeignKey(
        ClubApplication,
        on_delete=models.CASCADE,
        related_name="review_history",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="club_application_reviews",
    )
    previous_status = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=ClubApplication.Status.choices)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.application.name}: {self.get_status_display()}"

class Club(models.Model):
    application = models.OneToOneField(
        ClubApplication,
        on_delete=models.PROTECT,
        related_name="official_club"
    )
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_club",
    )

    name = models.CharField(max_length=150, unique=True)
    slug = models.SlugField(max_length=180, unique=True)

    category = models.CharField(max_length=100)
    description = models.TextField()

    official_email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)

    president_name = models.CharField(max_length=150)
    president_email = models.EmailField()

    logo_url = models.URLField(blank=True)
    website = models.URLField(blank=True)
    instagram = models.URLField(blank=True)
    facebook = models.URLField(blank=True)
    linkedin = models.URLField(blank=True)
    objectives = models.TextField(blank=True)
    activities = models.TextField(blank=True)
    logo = models.FileField(
        upload_to=club_upload_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )
    cover_image = models.FileField(
        upload_to=club_upload_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )

    is_active = models.BooleanField(default=True)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify

            base_slug = slugify(self.name) or "club"
            candidate = base_slug
            counter = 1

            while Club.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{counter}"
                counter += 1

            self.slug = candidate

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ClubBureauMember(models.Model):
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="bureau_members"
    )

    full_name = models.CharField(max_length=150)
    role = models.CharField(max_length=100)
    email = models.EmailField(blank=True)

    def __str__(self):
        return f"{self.full_name} - {self.role}"


class ClubDepartment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"

    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="departments"
    )

    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    leader = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="led_club_departments",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name="club_departments",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    def __str__(self):
        return f"{self.name} - {self.club.name}"


class ClubNotification(models.Model):
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ClubFollow(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="club_follows",
    )
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="followers",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "club"],
                name="unique_user_club_follow",
            )
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} follows {self.club}"


class ClubPost(models.Model):
    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    content = models.TextField(max_length=5000)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.club.name} post {self.pk}"


def campaign_upload_path(instance, filename):
    return f"clubs/{instance.club.slug}/campaigns/{filename}"


class AdvertisingCampaign(models.Model):

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_REVIEW = "PENDING_REVIEW", "Pending Internal Review"
        CHANGES_REQUESTED = "CHANGES_REQUESTED", "Changes Requested"
        APPROVED = "APPROVED", "Approved Internally"
        SCHEDULED = "SCHEDULED", "Scheduled"
        PUBLISHED = "PUBLISHED", "Published"
        REJECTED = "REJECTED", "Rejected"
        ARCHIVED = "ARCHIVED", "Archived"

    club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        related_name="advertising_campaigns",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    poster_image = models.FileField(
        upload_to=campaign_upload_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )
    call_to_action = models.CharField(max_length=100, blank=True)
    destination_url = models.URLField(blank=True)
    category = models.CharField(max_length=100, blank=True)
    target_audience = models.CharField(max_length=100, blank=True)
    start_at = models.DateTimeField(null=True, blank=True)
    end_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["club", "status"]),
            models.Index(fields=["status", "start_at"]),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        from django.utils import timezone as tz
        errors = {}
        if self.start_at and self.end_at and self.start_at >= self.end_at:
            errors["end_at"] = "The campaign must end after it starts."
        if errors:
            raise ValidationError(errors)

    @property
    def is_active(self):
        if self.status != self.Status.PUBLISHED or self.is_hidden:
            return False
        now = tz.now()
        if self.start_at and self.start_at > now:
            return False
        if self.end_at and self.end_at <= now:
            return False
        return True

    def __str__(self):
        return f"{self.club.name}: {self.title}"


class CampaignReview(models.Model):

    class Decision(models.TextChoices):
        APPROVE = "APPROVE", "Approve"
        REQUEST_CHANGES = "REQUEST_CHANGES", "Request Changes"
        REJECT = "REJECT", "Reject"

    campaign = models.ForeignKey(
        AdvertisingCampaign,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="campaign_reviews",
    )
    decision = models.CharField(max_length=20, choices=Decision.choices)
    feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "reviewer"],
                name="unique_campaign_reviewer",
            )
        ]

    def __str__(self):
        return f"Review of {self.campaign} by {self.reviewer}"


class PostLike(models.Model):
    post = models.ForeignKey(
        ClubPost,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="club_post_likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["post", "user"],
                name="unique_user_post_like",
            )
        ]


class PostComment(models.Model):
    post = models.ForeignKey(
        ClubPost,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="club_post_comments",
    )
    content = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Comment by {self.user} on post {self.post_id}"
