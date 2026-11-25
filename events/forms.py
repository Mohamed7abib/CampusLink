from django import forms

from core.upload_validation import validate_image_upload
from .models import Event


def _validate_banner(upload):
    return validate_image_upload(upload, "event banner")


class EventForm(forms.ModelForm):
    start_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"type": "datetime-local", "class": "form-control"},
        ),
    )
    end_at = forms.DateTimeField(
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"type": "datetime-local", "class": "form-control"},
        ),
    )
    registration_deadline = forms.DateTimeField(
        required=False,
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"type": "datetime-local", "class": "form-control"},
        ),
    )

    class Meta:
        model = Event
        fields = [
            "title",
            "description",
            "category",
            "location",
            "organizer",
            "banner",
            "start_at",
            "end_at",
            "registration_deadline",
            "capacity",
            "waitlist_enabled",
            "visibility",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 5}
            ),
            "category": forms.TextInput(attrs={"class": "form-control"}),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "organizer": forms.TextInput(attrs={"class": "form-control"}),
            "banner": forms.ClearableFileInput(
                attrs={"class": "form-control"}
            ),
            "capacity": forms.NumberInput(attrs={"class": "form-control"}),
            "waitlist_enabled": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "visibility": forms.Select(attrs={"class": "form-select"}),
        }

    def clean_banner(self):
        return _validate_banner(self.cleaned_data.get("banner"))

    def clean(self):
        cleaned_data = super().clean()
        start_at = cleaned_data.get("start_at")
        end_at = cleaned_data.get("end_at")
        deadline = cleaned_data.get("registration_deadline")
        if start_at and end_at and start_at >= end_at:
            self.add_error("end_at", "The event must end after it starts.")
        if deadline and start_at and deadline > start_at:
            self.add_error(
                "registration_deadline",
                "The registration deadline cannot be after the event starts.",
            )
        return cleaned_data
