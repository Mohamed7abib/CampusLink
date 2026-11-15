
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError
from .models import User


class RegisterForm(UserCreationForm):

    email = forms.EmailField(required=True)
    first_name = forms.CharField(required=True)
    last_name = forms.CharField(required=True)
    phone = forms.CharField(required=True, max_length=30)

    role = forms.ChoiceField(
        choices=[
            choice for choice in User.Role.choices
            if choice[0] != User.Role.CLUB
        ],
        initial=User.Role.STUDENT
    )

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "password1",
            "password2",
        ]

    def clean_email(self):
        email = self.cleaned_data["email"]

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "This email is already registered."
            )

        return email

    def clean(self):
        cleaned_data = super().clean()
        first_name = cleaned_data.get("first_name")
        last_name = cleaned_data.get("last_name")

        if first_name and last_name:
            username = f"{first_name} {last_name}"
            if len(username) > User._meta.get_field("username").max_length:
                self.add_error(
                    "last_name",
                    "The combined first and last name is too long.",
                )
            elif User.objects.filter(username__iexact=username).exists():
                raise ValidationError(
                    "An account with this first and last name already exists."
                )
            else:
                self.instance.username = username

        return cleaned_data


class AccountTypeAuthenticationForm(AuthenticationForm):
    ACCOUNT_TYPE_CHOICES = (
        ("user", "User"),
        ("club", "Club"),
    )

    account_type = forms.ChoiceField(
        choices=ACCOUNT_TYPE_CHOICES,
        initial="user",
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Email or username"
        self.fields["username"].validators = []

    def clean(self):
        username = self.cleaned_data.get("username")
        if username and "@" in username:
            user = get_user_model().objects.filter(
                email__iexact=username
            ).first()
            if user:
                self.cleaned_data["username"] = user.get_username()

        cleaned_data = super().clean()
        user = self.get_user()
        account_type = cleaned_data.get("account_type")

        if user and account_type:
            is_club_account = user.role == User.Role.CLUB
            if is_club_account != (account_type == "club"):
                raise ValidationError(
                    "These credentials do not match the selected account type."
                )

        return cleaned_data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "email",
            "phone",
            "university_id",
            "profile_picture_url",
        ]
        widgets = {
            "profile_picture_url": forms.URLInput(
                attrs={"placeholder": "https://example.com/profile.jpg"}
            ),
        }

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This email is already registered.")
        return email

    def save(self, commit=True):
        email_changed = self.instance.email.lower() != self.cleaned_data["email"].lower()
        user = super().save(commit=False)
        if email_changed:
            user.is_verified = False
        if commit:
            user.save()
        return user
