
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import LoginView
from django.core.mail import send_mail
from django.http import HttpResponseBadRequest
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .forms import AccountTypeAuthenticationForm, ProfileForm, RegisterForm
from .models import User


class CampusLinkLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = AccountTypeAuthenticationForm

    def get_success_url(self):
        if self.request.user.role == User.Role.CLUB:
            return reverse("clubs:dashboard")
        return super().get_success_url()


def register_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            user.is_verified = False
            user.save(update_fields=["is_verified"])
            send_verification_email(request, user)
            login(request, user)
            messages.info(
                request,
                "Your account is active. Please verify your email to unlock all features.",
            )
            return redirect("home")
    else:
        form = RegisterForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form}
    )


def send_verification_email(request, user):
    verification_url = request.build_absolute_uri(
        reverse(
            "verify_email",
            kwargs={
                "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
            },
        )
    )
    send_mail(
        "Verify your CampusLink email",
        (
            f"Hello {user.first_name},\n\n"
            "Verify your CampusLink email address using this link:\n"
            f"{verification_url}\n\n"
            "If you did not create this account, you can ignore this email."
        ),
        None,
        [user.email],
        fail_silently=False,
    )


def verify_email(request, uidb64, token):
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = get_user_model().objects.get(pk=user_id)
    except (
        TypeError,
        ValueError,
        OverflowError,
        UnicodeDecodeError,
        get_user_model().DoesNotExist,
    ):
        return HttpResponseBadRequest("Invalid verification link.")

    if user.is_verified or not default_token_generator.check_token(user, token):
        return render(
            request,
            "accounts/email_verification_result.html",
            {"verified": user.is_verified},
            status=400 if not user.is_verified else 200,
        )

    user.is_verified = True
    user.save(update_fields=["is_verified", "updated_at"])
    messages.success(request, "Your email address has been verified.")
    return render(
        request,
        "accounts/email_verification_result.html",
        {"verified": True},
    )


@login_required
def profile_view(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        email_changed = form.cleaned_data["email"].lower() != request.user.email.lower()
        form.save()
        if email_changed:
            send_verification_email(request, request.user)
            messages.info(request, "Your email changed. Please verify the new address.")
        else:
            messages.success(request, "Your profile has been updated.")
        return redirect("profile")
    return render(request, "accounts/profile.html", {"form": form})


def set_club_password(request, uidb64, token):
    user = None
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = get_user_model().objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, get_user_model().DoesNotExist):
        pass

    if (
        user is None
        or user.role != User.Role.CLUB
        or user.has_usable_password()
        or not default_token_generator.check_token(user, token)
    ):
        return render(
            request,
            "accounts/club_set_password.html",
            {"valid_link": False},
            status=400,
        )

    form = SetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Your club password is ready. You can now sign in.",
        )
        return redirect("login")

    return render(
        request,
        "accounts/club_set_password.html",
        {
            "form": form,
            "valid_link": True,
            "club": user.managed_club,
        },
    )
