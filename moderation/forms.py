from django import forms

from .models import ContentReport


class ContentReportForm(forms.ModelForm):
    class Meta:
        model = ContentReport
        fields = ("reason", "explanation")
        widgets = {
            "explanation": forms.Textarea(attrs={"rows": 4}),
        }


class ModerationDecisionForm(forms.Form):
    action = forms.ChoiceField(choices=(
        ("start", "Start review"),
        ("resolve", "Resolve"),
        ("dismiss", "Dismiss"),
        ("hide", "Hide content"),
        ("restore", "Restore content"),
    ))
    reason = forms.CharField(max_length=2000, required=False, widget=forms.Textarea(attrs={"rows": 3}))
    confirm = forms.BooleanField(required=False)


class AccountActionForm(forms.Form):
    reason = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 3}))
    duration_days = forms.IntegerField(min_value=1, max_value=3650, required=False)
    confirm = forms.BooleanField(required=True)


class RoleChangeForm(forms.Form):
    role = forms.ChoiceField(choices=())
    confirm = forms.BooleanField(required=True)

    def __init__(self, *args, **kwargs):
        from accounts.models import User

        super().__init__(*args, **kwargs)
        self.fields["role"].choices = User.Role.choices
