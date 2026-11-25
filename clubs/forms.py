
from django import forms
from django.contrib.auth import get_user_model
from django.forms import inlineformset_factory

from .models import (
    ClubApplication,
    Club,
    ClubBureauMember,
    ClubDepartment,
    ClubPost,
    Department,
    AdvertisingCampaign,
)


def _validate_image_upload(upload):
    if upload and upload.size > 5 * 1024 * 1024:
        raise forms.ValidationError("Images must be 5 MB or smaller.")
    if upload and not upload.content_type.startswith("image/"):
        raise forms.ValidationError("Upload a valid image file.")
    return upload


class ClubApplicationForm(forms.ModelForm):

    class Meta:
        model = ClubApplication

        fields = [
            "name",
            "category",
            "description",
            "official_email",
            "phone",
            "president_name",
            "president_email",
            "logo_url",
            "website",
            "instagram",
            "facebook",
            "linkedin",
            "objectives",
            "activities",
            "logo",
            "cover_image",
        ]
        labels = {
            "logo_url": "Club logo image URL",
        }

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Club name"
            }),
            "category": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Technology, Robotics, Culture..."
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4
            }),
            "official_email": forms.EmailInput(attrs={
                "class": "form-control"
            }),
            "phone": forms.TextInput(attrs={
                "class": "form-control"
            }),
            "president_name": forms.TextInput(attrs={
                "class": "form-control"
            }),
            "president_email": forms.EmailInput(attrs={
                "class": "form-control"
            }),
            "logo_url": forms.URLInput(attrs={
                "class": "form-control"
            }),
            "logo": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "cover_image": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "website": forms.URLInput(attrs={
                "class": "form-control"
            }),
            "instagram": forms.URLInput(attrs={
                "class": "form-control"
            }),
            "facebook": forms.URLInput(attrs={
                "class": "form-control"
            }),
            "linkedin": forms.URLInput(attrs={
                "class": "form-control"
            }),
        }

    def clean_official_email(self):
        email = self.cleaned_data["official_email"]
        existing_account = get_user_model().objects.filter(
            email__iexact=email
        ).first()
        if existing_account and (
            existing_account.role != get_user_model().Role.CLUB
            or existing_account.has_usable_password()
            or Club.objects.filter(account=existing_account).exists()
            or ClubApplication.objects.filter(
                submitted_by=existing_account,
                status=ClubApplication.Status.PENDING,
            ).exists()
        ):
            raise forms.ValidationError(
                "This email is already in use or has a pending club application."
            )
        return email

    def clean_logo(self):
        return _validate_image_upload(self.cleaned_data.get("logo"))

    def clean_cover_image(self):
        return _validate_image_upload(self.cleaned_data.get("cover_image"))


DepartmentFormSet = inlineformset_factory(
    ClubApplication,
    Department,
    fields=["name", "description"],
    extra=1,
    can_delete=True,
    max_num=15,
    validate_max=True
)


class ClubSettingsForm(forms.ModelForm):
    class Meta:
        model = Club
        fields = [
            "name",
            "category",
            "description",
            "official_email",
            "phone",
            "president_name",
            "president_email",
            "logo_url",
            "website",
            "instagram",
            "facebook",
            "linkedin",
            "objectives",
            "activities",
            "logo",
            "cover_image",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean_official_email(self):
        email = self.cleaned_data["official_email"]
        accounts = get_user_model().objects.filter(email__iexact=email)
        if self.instance.account_id:
            accounts = accounts.exclude(pk=self.instance.account_id)
        if accounts.exists():
            raise forms.ValidationError(
                "This email address is already used by another account."
            )
        return email

    def clean_logo(self):
        return _validate_image_upload(self.cleaned_data.get("logo"))

    def clean_cover_image(self):
        return _validate_image_upload(self.cleaned_data.get("cover_image"))


ClubBureauMemberFormSet = inlineformset_factory(
    Club,
    ClubBureauMember,
    fields=["full_name", "role", "email"],
    extra=1,
    can_delete=True,
    max_num=20,
    validate_max=True,
)


class ClubDepartmentForm(forms.ModelForm):
    class Meta:
        model = ClubDepartment
        fields = ["name", "description", "leader", "status"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["leader"].required = False
        self.fields["status"].required = False


ClubDepartmentFormSet = inlineformset_factory(
    Club,
    ClubDepartment,
    form=ClubDepartmentForm,
    fields=["name", "description", "leader", "status"],
    extra=1,
    can_delete=True,
    max_num=15,
    validate_max=True,
)


class ClubPostForm(forms.ModelForm):
    class Meta:
        model = ClubPost
        fields = ["content"]
        widgets = {
            "content": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Share an update with your community...",
            }),
        }

    def clean(self):
        cleaned_data = super().clean()
        # Club admins cannot self-hide posts; moderation handles visibility
        if self.instance.pk and self.instance.is_hidden:
            # Only staff can un-hide, but club admins shouldn't be able to hide
            pass
        return cleaned_data


class PostCommentForm(forms.Form):
    content = forms.CharField(
        max_length=2000,
        strip=True,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Write a comment...",
        }),
    )


class CampaignForm(forms.ModelForm):
    class Meta:
        model = AdvertisingCampaign
        fields = [
            "title",
            "description",
            "poster_image",
            "call_to_action",
            "destination_url",
            "category",
            "target_audience",
            "start_at",
            "end_at",
            "status",
        ]
        widgets = {
            "title": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Campaign title"
            }),
            "description": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Describe the campaign..."
            }),
            "call_to_action": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. Join now, Learn more"
            }),
            "destination_url": forms.URLInput(attrs={
                "class": "form-control",
                "placeholder": "https://example.com"
            }),
            "category": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. Workshop, Recruitment"
            }),
            "target_audience": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "e.g. All students, CS department"
            }),
            "start_at": forms.DateTimeInput(attrs={
                "class": "form-control",
                "type": "datetime-local"
            }),
            "end_at": forms.DateTimeInput(attrs={
                "class": "form-control",
                "type": "datetime-local"
            }),
            "poster_image": forms.ClearableFileInput(attrs={
                "class": "form-control"
            }),
            "status": forms.Select(attrs={"class": "form-select"}),
        }

    def clean_status(self):
        status = self.cleaned_data["status"]
        if self.instance.pk and self.instance.status not in (
            AdvertisingCampaign.Status.DRAFT,
            AdvertisingCampaign.Status.CHANGES_REQUESTED,
        ):
            return self.instance.status
        if status not in (
            AdvertisingCampaign.Status.DRAFT,
            AdvertisingCampaign.Status.CHANGES_REQUESTED,
        ):
            return AdvertisingCampaign.Status.DRAFT
        return status

    def clean_poster_image(self):
        poster = self.cleaned_data.get("poster_image")
        if poster:
            # Use the existing validation function
            from .forms import _validate_image_upload
            return _validate_image_upload(poster, "image file")
        return poster
