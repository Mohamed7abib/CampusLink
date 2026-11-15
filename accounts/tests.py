from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AccountAuthenticationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="student",
            email="student@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.club = user_model.objects.create_user(
            username="club",
            email="club@example.com",
            password="ClubPassphrase!2026",
            role="CLUB",
        )

    def test_user_can_sign_in_with_email_as_user(self):
        response = self.client.post(
            reverse("login"),
            {
                "account_type": "user",
                "username": "student@example.com",
                "password": "UserPassphrase!2026",
            },
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(
            int(self.client.session["_auth_user_id"]),
            self.student.pk,
        )

    def test_club_account_must_choose_club_login(self):
        response = self.client.post(
            reverse("login"),
            {
                "account_type": "club",
                "username": "club@example.com",
                "password": "ClubPassphrase!2026",
            },
        )

        self.assertRedirects(
            response,
            reverse("clubs:dashboard"),
            fetch_redirect_response=False,
        )
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.club.pk)

    def test_wrong_account_type_is_rejected(self):
        response = self.client.post(
            reverse("login"),
            {
                "account_type": "user",
                "username": "club@example.com",
                "password": "ClubPassphrase!2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_registration_requires_phone_and_names(self):
        response = self.client.post(
            reverse("register"),
            {
                "first_name": "New",
                "last_name": "Student",
                "email": "new@example.com",
                "phone": "+216 98765432",
                "role": "STUDENT",
                "password1": "NewStrongPassphrase!2026",
                "password2": "NewStrongPassphrase!2026",
            },
        )

        self.assertRedirects(response, reverse("home"))
        user = get_user_model().objects.get(username="New Student")
        self.assertEqual(user.phone, "+216 98765432")

    def test_registration_hides_username_and_orders_name_fields_first(self):
        self.client.logout()

        response = self.client.get(reverse("register"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="username"')
        self.assertLess(
            response.content.index(b'name="first_name"'),
            response.content.index(b'name="last_name"'),
        )
        self.assertLess(
            response.content.index(b'name="last_name"'),
            response.content.index(b'name="email"'),
        )

    def test_user_can_login_with_generated_full_name_username(self):
        user_model = get_user_model()
        user = user_model.objects.create_user(
            username="Hi Hello",
            email="hi.hello@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )

        response = self.client.post(
            reverse("login"),
            {
                "account_type": "user",
                "username": "Hi Hello",
                "password": "UserPassphrase!2026",
            },
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(
            int(self.client.session["_auth_user_id"]),
            user.pk,
        )
