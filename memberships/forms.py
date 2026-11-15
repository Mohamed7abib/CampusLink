from django import forms

from clubs.models import ClubDepartment
from .models import MembershipRequest


class MembershipApplicationForm(forms.ModelForm):
    AVAILABILITY_CHOICES = (
        ("1", "1 - Limited availability"),
        ("2", "2"),
        ("3", "3"),
        ("4", "4"),
        ("5", "5 - Very available"),
    )

    department = forms.ModelChoiceField(
        queryset=ClubDepartment.objects.none(),
        empty_label="Choose a department",
        label="Which Department Would You Like to Join?",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    availability = forms.ChoiceField(
        choices=AVAILABILITY_CHOICES,
        label="Availability",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    confirmed = forms.BooleanField(
        required=True,
        label=(
            "I confirm that my information is accurate and agree to be "
            "contacted about this recruitment process."
        ),
    )

    class Meta:
        model = MembershipRequest
        fields = [
            "introduction",
            "motivation",
            "department",
            "department_reason",
            "availability",
            "confirmed",
            "additional_comments",
        ]
        labels = {
            "introduction": "Introduce yourself briefly",
            "motivation": "Motivation About Joining",
            "department": "Which Department Would You Like to Join?",
            "department_reason": "Why Did You Choose This Department?",
            "availability": "Availability",
            "additional_comments": "Additional Comments (Optional)",
        }
        widgets = {
            "introduction": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
            }),
            "motivation": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
            }),
            "department": forms.Select(attrs={"class": "form-select"}),
            "department_reason": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
            }),
            "availability": forms.Select(attrs={"class": "form-select"}),
            "confirmed": forms.CheckboxInput(attrs={
                "class": "form-check-input",
            }),
            "additional_comments": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
            }),
        }

    def __init__(self, *args, club, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = club.departments.all()
        for field_name, field in self.fields.items():
            field.required = field_name != "additional_comments"


class MembershipReviewForm(forms.ModelForm):
    class Meta:
        model = MembershipRequest
        fields = ["department", "admin_notes"]
        widgets = {
            "department": forms.Select(attrs={"class": "form-select"}),
            "admin_notes": forms.Textarea(
                attrs={"class": "form-control", "rows": 2}
            ),
        }

    def __init__(self, *args, club, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = club.departments.filter(
            status="ACTIVE"
        )
        self.fields["department"].required = False
