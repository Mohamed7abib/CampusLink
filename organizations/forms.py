from django import forms
from core.upload_validation import validate_document_upload, validate_image_upload

from .models import (
    OrganizationProfile,
    PartnershipRequest,
    SponsorshipApplication,
    SponsorshipOpportunity,
)


def validate_upload(upload, extensions, label):
    if label == "Supporting documents":
        return validate_document_upload(upload, extensions, label)
    return validate_image_upload(upload, label)


class OrganizationProfileForm(forms.ModelForm):
    class Meta:
        model = OrganizationProfile
        exclude = ["owner", "slug", "organization_type", "is_verified", "is_hidden"]
        widgets = {
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "logo": forms.ClearableFileInput(attrs={"class": "form-control"}),
        }

    def clean_logo(self):
        return validate_upload(self.cleaned_data.get("logo"), {"jpg", "jpeg", "png", "webp"}, "Logo")


class SponsorshipOpportunityForm(forms.ModelForm):
    application_deadline = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"],
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local", "class": "form-control"}),
    )

    class Meta:
        model = SponsorshipOpportunity
        fields = ["title", "description", "category", "budget_min", "budget_max", "required_activities", "application_deadline"]
        widgets = {"description": forms.Textarea(attrs={"class": "form-control", "rows": 5}), "required_activities": forms.Textarea(attrs={"class": "form-control", "rows": 3})}


class SponsorshipApplicationForm(forms.ModelForm):
    class Meta:
        model = SponsorshipApplication
        fields = ["proposal_title", "proposal_description", "requested_budget", "supporting_document"]
        widgets = {"proposal_description": forms.Textarea(attrs={"class": "form-control", "rows": 5}), "supporting_document": forms.ClearableFileInput(attrs={"class": "form-control"})}

    def clean_supporting_document(self):
        return validate_upload(self.cleaned_data.get("supporting_document"), {"pdf", "doc", "docx"}, "Supporting documents")


class PartnershipRequestForm(forms.ModelForm):
    class Meta:
        model = PartnershipRequest
        fields = ["subject", "description", "partnership_type", "proposed_start", "proposed_end"]
        widgets = {
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
            "proposed_start": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "proposed_end": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start, end = cleaned_data.get("proposed_start"), cleaned_data.get("proposed_end")
        if start and end and start > end:
            self.add_error("proposed_end", "The proposed end date cannot be before the start date.")
        return cleaned_data


class ApplicationReviewForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = [
            (SponsorshipApplication.Status.UNDER_REVIEW, "Under review"),
            (SponsorshipApplication.Status.ACCEPTED, "Accepted"),
            (SponsorshipApplication.Status.REJECTED, "Rejected"),
        ]

    class Meta:
        model = SponsorshipApplication
        fields = ["status", "review_notes"]
        widgets = {"review_notes": forms.Textarea(attrs={"class": "form-control", "rows": 4})}
