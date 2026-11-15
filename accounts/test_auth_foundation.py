from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


class AuthenticationFoundationTests(TestCase):
    def test_registration_sends_verification_email(self):
        response = self.client.post(
            reverse("register"),
            {
                "first_name": "Verify",
                "last_name": "User",
                "email": "verify@example.com",
                "phone": "+216 98765432",
                "role": "STUDENT",
                "password1": "NewStrongPassphrase!2026",
                "password2": "NewStrongPassphrase!2026",
            },
        )

        self.assertRedirects(response, reverse("home"))
        user = get_user_model().objects.get(email="verify@example.com")
        self.assertFalse(user.is_verified)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("verify/", mail.outbox[0].body)

    def test_email_verification_marks_user_verified(self):
        user = get_user_model().objects.create_user(
            username="unverified",
            email="unverified@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
            is_verified=False,
        )
        response = self.client.get(
            reverse(
                "verify_email",
                kwargs={
                    "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
                    "token": default_token_generator.make_token(user),
                },
            )
        )

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_verified)

    def test_profile_update_cannot_change_role(self):
        user = get_user_model().objects.create_user(
            username="profile-user",
            email="profile@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("profile"),
            {
                "first_name": "Updated",
                "last_name": "Student",
                "email": user.email,
                "phone": "+216 98765432",
                "university_id": "ISETR-001",
                "profile_picture_url": "",
                "role": "TEACHER",
            },
        )

        self.assertRedirects(response, reverse("profile"))
        user.refresh_from_db()
        self.assertEqual(user.role, "STUDENT")
        self.assertEqual(user.university_id, "ISETR-001")

    def test_password_reset_does_not_disclose_unknown_email(self):
        response = self.client.post(
            reverse("password_reset"),
            {"email": "unknown@example.com"},
        )

        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)
