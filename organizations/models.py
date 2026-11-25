from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from clubs.models import Club
from .storage import PrivateMediaStorage


def organization_logo_path(instance, filename):
    return f"organizations/{instance.slug}/{filename}"


def supporting_document_path(instance, filename):
    return f"sponsorship-applications/{instance.club.slug}/{filename}"


class OrganizationProfile(models.Model):
    class OrganizationType(models.TextChoices):
        SPONSOR = "SPONSOR", "Sponsor"
        PARTNER = "PARTNER", "Partner"

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="organization_profile",
    )
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=210, unique=True)
    logo = models.FileField(
        upload_to=organization_logo_path,
        blank=True,
        validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
    )
    description = models.TextField()
    organization_type = models.CharField(max_length=10, choices=OrganizationType.choices)
    industry = models.CharField(max_length=120, blank=True)
    website = models.URLField(blank=True)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    linkedin_url = models.URLField(blank=True)
    facebook_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    is_verified = models.BooleanField(default=False)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def clean(self):
        if self.owner_id and self.owner.role not in {
            self.OrganizationType.SPONSOR,
            self.OrganizationType.PARTNER,
        }:
            raise ValidationError({"owner": "Only sponsor or partner accounts may own an organization profile."})
        if self.owner_id and self.organization_type != self.owner.role:
            raise ValidationError({"organization_type": "The organization type must match the account role."})

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "organization"
            self.slug = base_slug
            counter = 1
            while type(self).objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{base_slug}-{counter}"
                counter += 1
        super().save(*args, **kwargs)

    @property
    def completion_percentage(self):
        fields = [
            self.name, self.description, self.logo, self.industry, self.website,
            self.contact_email, self.contact_phone, self.address,
        ]
        return round(sum(bool(value) for value in fields) * 100 / len(fields))

    def __str__(self):
        return self.name


class SponsorshipOpportunity(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        CLOSED = "CLOSED", "Closed"

    organization = models.ForeignKey(
        OrganizationProfile,
        on_delete=models.CASCADE,
        related_name="opportunities",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=100)
    budget_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    budget_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    required_activities = models.TextField(blank=True)
    application_deadline = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["application_deadline", "-created_at"]
        indexes = [models.Index(fields=["status", "application_deadline"])]

    def clean(self):
        errors = {}
        if self.budget_min is not None and self.budget_max is not None and self.budget_min > self.budget_max:
            errors["budget_max"] = "Maximum budget must be at least the minimum budget."
        if self.application_deadline and self.status == self.Status.PUBLISHED and self.application_deadline <= timezone.now():
            errors["application_deadline"] = "Published opportunities must have a future deadline."
        if errors:
            raise ValidationError(errors)

    @property
    def is_open(self):
        return self.status == self.Status.PUBLISHED and self.application_deadline > timezone.now()

    def __str__(self):
        return self.title


class SponsorshipApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        UNDER_REVIEW = "UNDER_REVIEW", "Under review"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="sponsorship_applications")
    opportunity = models.ForeignKey(SponsorshipOpportunity, on_delete=models.CASCADE, related_name="applications")
    proposal_title = models.CharField(max_length=200)
    proposal_description = models.TextField()
    requested_budget = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    supporting_document = models.FileField(
        upload_to=supporting_document_path,
        blank=True,
        storage=PrivateMediaStorage(),
        validators=[FileExtensionValidator(["pdf", "doc", "docx"])],
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    review_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(fields=["club", "opportunity"], name="unique_club_sponsorship_application"),
        ]

    def __str__(self):
        return f"{self.club.name} - {self.opportunity.title}"


class PartnershipRequest(models.Model):
    class PartnershipType(models.TextChoices):
        STRATEGIC = "STRATEGIC", "Strategic"
        EVENT = "EVENT", "Event"
        COMMUNITY = "COMMUNITY", "Community"
        PROJECT = "PROJECT", "Project"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    requesting_organization = models.ForeignKey(
        OrganizationProfile,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sent_partnership_requests",
    )
    requesting_club = models.ForeignKey(
        Club,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sent_partnership_requests",
    )
    receiving_organization = models.ForeignKey(
        OrganizationProfile,
        on_delete=models.CASCADE,
        related_name="received_partnership_requests",
    )
    subject = models.CharField(max_length=200)
    description = models.TextField()
    partnership_type = models.CharField(max_length=20, choices=PartnershipType.choices)
    proposed_start = models.DateField(null=True, blank=True)
    proposed_end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    (models.Q(requesting_organization__isnull=False) & models.Q(requesting_club__isnull=True))
                    | (models.Q(requesting_organization__isnull=True) & models.Q(requesting_club__isnull=False))
                ),
                name="partnership_request_one_requester",
            ),
        ]

    def clean(self):
        if self.proposed_start and self.proposed_end and self.proposed_start > self.proposed_end:
            raise ValidationError({"proposed_end": "The proposed end date cannot be before the start date."})
        if self.requesting_organization_id and self.requesting_organization_id == self.receiving_organization_id:
            raise ValidationError({"receiving_organization": "An organization cannot send a request to itself."})

    @property
    def requester_name(self):
        return self.requesting_organization.name if self.requesting_organization_id else self.requesting_club.name

    def __str__(self):
        return self.subject
