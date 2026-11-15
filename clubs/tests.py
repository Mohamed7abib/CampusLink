import json
from io import BytesIO
from urllib.parse import urlsplit
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from django.contrib import admin
from django.contrib import messages
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core import mail
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from .admin import ClubApplicationAdmin
from .email_backends import (
    OutlookOAuth2EmailBackend,
    ResendEmailBackend,
    _get_access_token,
)
from .models import (
    BureauMember,
    Club,
    ClubApplication,
    ClubBureauMember,
    ClubPost,
    PostComment,
    PostLike,
)


class ClubApplicationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="applicant",
            email="applicant@example.com",
            password="test-password",
        )
        self.client.force_login(self.user)

    def test_new_club_application_does_not_collect_bureau_members(self):
        response = self.client.post(
            reverse("clubs:apply_for_club"),
            {
                "name": "New Club",
                "category": "Academic",
                "description": "A new club",
                "official_email": "club@example.com",
                "president_name": "Applicant",
                "president_email": "applicant@example.com",
                "departments-TOTAL_FORMS": "0",
                "departments-INITIAL_FORMS": "0",
            },
        )

        self.assertEqual(response.status_code, 302)
        application = ClubApplication.objects.get(name="New Club")
        self.assertFalse(
            BureauMember.objects.filter(application=application).exists()
        )

    def test_club_application_form_has_no_bureau_member_section(self):
        response = self.client.get(reverse("clubs:apply_for_club"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Bureau Members")

    def test_anonymous_club_registration_creates_pending_club_account(self):
        self.client.logout()
        response = self.client.post(
            reverse("clubs:apply_for_club"),
            {
                "name": "Anonymous Club",
                "category": "Academic",
                "description": "A club applying without a user account.",
                "official_email": "anonymous-club@example.com",
                "phone": "+216 12345678",
                "president_name": "Club President",
                "president_email": "president@example.com",
                "departments-TOTAL_FORMS": "0",
                "departments-INITIAL_FORMS": "0",
            },
        )

        self.assertRedirects(response, reverse("login"))
        application = ClubApplication.objects.get(name="Anonymous Club")
        account = application.submitted_by
        self.assertEqual(account.role, "CLUB")
        self.assertEqual(account.email, "anonymous-club@example.com")
        self.assertEqual(account.phone, "+216 12345678")
        self.assertFalse(account.has_usable_password())

    def test_registration_page_offers_user_and_club_registration(self):
        self.client.logout()
        response = self.client.get(reverse("register"))

        self.assertContains(response, "User account")
        self.assertContains(response, "Club account")
        self.assertContains(response, reverse("clubs:apply_for_club"))

    def test_club_registration_marks_club_account_as_selected(self):
        self.client.logout()
        response = self.client.get(reverse("clubs:apply_for_club"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "User account")
        self.assertContains(response, "Discover clubs, join departments")
        self.assertContains(response, "Club account")
        self.assertContains(response, "Selected")
        self.assertContains(response, reverse("register"))


class ClubAccountInvitationTests(TestCase):
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_approval_sends_one_time_club_password_setup_link(self):
        user_model = get_user_model()
        reviewer = user_model.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="admin-password",
        )
        applicant = user_model.objects.create_user(
            username="applicant",
            email="applicant@example.com",
            password="test-password",
        )
        application = ClubApplication.objects.create(
            name="Approved Club",
            category="Academic",
            description="An approved club",
            official_email="club@example.com",
            president_name="President",
            president_email="president@example.com",
            submitted_by=applicant,
        )

        request = RequestFactory().post("/admin/")
        request.user = reviewer
        request.session = {}
        request._messages = FallbackStorage(request)
        ClubApplicationAdmin(
            ClubApplication,
            admin.site,
        ).approve_applications(
            request,
            ClubApplication.objects.filter(pk=application.pk),
        )

        club = Club.objects.get(application=application)
        self.assertIsNotNone(club.account)
        self.assertEqual(club.account.role, "CLUB")
        self.assertFalse(club.account.has_usable_password())
        self.assertEqual(len(mail.outbox), 1)

        setup_url = next(
            line for line in mail.outbox[0].body.splitlines()
            if line.startswith("http://")
        )
        setup_path = urlsplit(setup_url).path
        response = self.client.get(setup_path)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Set up Approved Club")

        response = self.client.post(
            setup_path,
            {
                "new_password1": "ClubPassphrase!2026",
                "new_password2": "ClubPassphrase!2026",
            },
        )
        self.assertRedirects(response, reverse("login"))
        club.account.refresh_from_db()
        self.assertTrue(club.account.has_usable_password())

        response = self.client.post(
            reverse("login"),
            {
                "account_type": "club",
                "username": "club@example.com",
                "password": "ClubPassphrase!2026",
            },
        )
        self.assertRedirects(response, reverse("clubs:dashboard"))

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
    )
    def test_approval_uses_pending_club_registration_account(self):
        user_model = get_user_model()
        reviewer = user_model.objects.create_superuser(
            username="reviewer",
            email="reviewer@example.com",
            password="reviewer-password",
        )
        pending_club_account = user_model.objects.create_user(
            username="pending-club",
            email="pending@example.com",
            password=None,
            role="CLUB",
        )
        application = ClubApplication.objects.create(
            name="Pending Club",
            category="Academic",
            description="A pending club account",
            official_email="pending@example.com",
            president_name="President",
            president_email="president@example.com",
            submitted_by=pending_club_account,
        )

        request = RequestFactory().post("/admin/")
        request.user = reviewer
        request.session = {}
        request._messages = FallbackStorage(request)
        ClubApplicationAdmin(
            ClubApplication,
            admin.site,
        ).approve_applications(
            request,
            ClubApplication.objects.filter(pk=application.pk),
        )

        club = Club.objects.get(application=application)
        self.assertEqual(club.account, pending_club_account)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend"
    )
    def test_approval_warns_when_email_is_only_printed_to_console(self):
        user_model = get_user_model()
        reviewer = user_model.objects.create_superuser(
            username="reviewer-console",
            email="reviewer-console@example.com",
            password="reviewer-password",
        )
        applicant = user_model.objects.create_user(
            username="console-applicant",
            email="console-applicant@example.com",
            password="applicant-password",
        )
        application = ClubApplication.objects.create(
            name="Console Club",
            category="Academic",
            description="A club application",
            official_email="console-club@example.com",
            president_name="President",
            president_email="president@example.com",
            submitted_by=applicant,
        )
        request = RequestFactory().post("/admin/")
        request.user = reviewer
        request.session = {}
        request._messages = FallbackStorage(request)

        ClubApplicationAdmin(
            ClubApplication,
            admin.site,
        ).approve_applications(
            request,
            ClubApplication.objects.filter(pk=application.pk),
        )

        admin_message = list(request._messages)[0]
        self.assertEqual(admin_message.level, messages.WARNING)
        self.assertIn("Email was not delivered", admin_message.message)

    @override_settings(
        EMAIL_BACKEND="clubs.email_backends.ResendEmailBackend"
    )
    @patch(
        "clubs.admin._send_club_account_invitation",
        side_effect=RuntimeError(
            "Resend rejected the email with HTTP 403: verify your domain."
        ),
    )
    def test_approval_is_kept_when_resend_rejects_invitation(self, _send_invite):
        user_model = get_user_model()
        reviewer = user_model.objects.create_superuser(
            username="reviewer-resend",
            email="reviewer-resend@example.com",
            password="reviewer-password",
        )
        applicant = user_model.objects.create_user(
            username="resend-applicant",
            email="resend-applicant@example.com",
            password="applicant-password",
        )
        application = ClubApplication.objects.create(
            name="Resend Club",
            category="Academic",
            description="A club application",
            official_email="resend-club@example.com",
            president_name="President",
            president_email="president@example.com",
            submitted_by=applicant,
        )
        request = RequestFactory().post("/admin/")
        request.user = reviewer
        request.session = {}
        request._messages = FallbackStorage(request)

        ClubApplicationAdmin(
            ClubApplication,
            admin.site,
        ).approve_applications(
            request,
            ClubApplication.objects.filter(pk=application.pk),
        )

        application.refresh_from_db()
        self.assertEqual(application.status, ClubApplication.Status.APPROVED)
        admin_message = list(request._messages)[0]
        self.assertEqual(admin_message.level, messages.WARNING)
        self.assertIn("HTTP 403", admin_message.message)
        self.assertIn("verify your domain", admin_message.message)


class OutlookOAuth2EmailBackendTests(TestCase):
    @override_settings(
        OUTLOOK_CLIENT_ID="client-id",
        OUTLOOK_REFRESH_TOKEN="refresh-token",
    )
    @patch("clubs.email_backends.urlopen")
    def test_refreshes_access_token_using_graph_mail_send_scope(self, urlopen):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps(
            {"access_token": "access-token"}
        ).encode("utf-8")
        urlopen.return_value = response

        self.assertEqual(_get_access_token(), "access-token")
        request = urlopen.call_args.args[0]
        self.assertIn(b"refresh_token=refresh-token", request.data)
        self.assertIn(b"Mail.Send", request.data)

    @override_settings(OUTLOOK_EMAIL_ADDRESS="owner@outlook.com")
    @patch("clubs.email_backends._get_access_token", return_value="access-token")
    @patch("clubs.email_backends._post_json", return_value=202)
    def test_sends_html_message_using_graph_mail_send(self, post_json, _get_token):
        from django.core.mail import EmailMultiAlternatives

        message = EmailMultiAlternatives(
            "Club invitation",
            "Plain invitation",
            "owner@outlook.com",
            ["club@example.com"],
        )
        message.attach_alternative("<p>Invitation</p>", "text/html")
        backend = OutlookOAuth2EmailBackend()

        self.assertEqual(backend.send_messages([message]), 1)
        url, payload, headers = post_json.call_args.args
        self.assertEqual(
            url,
            "https://graph.microsoft.com/v1.0/me/sendMail",
        )
        self.assertEqual(
            payload["message"]["body"],
            {"contentType": "HTML", "content": "<p>Invitation</p>"},
        )
        self.assertEqual(
            payload["message"]["toRecipients"],
            [{"emailAddress": {"address": "club@example.com"}}],
        )
        self.assertEqual(headers["Authorization"], "Bearer access-token")


class ResendEmailBackendTests(TestCase):
    @override_settings(
        RESEND_API_KEY="test-api-key",
        RESEND_FROM_EMAIL="CampusLink <hello@example.com>",
    )
    @patch("clubs.email_backends._post_json", return_value=200)
    def test_sends_club_invitation_through_resend(self, post_json):
        from django.core.mail import EmailMultiAlternatives

        message = EmailMultiAlternatives(
            "Club invitation",
            "Plain invitation",
            "CampusLink <hello@example.com>",
            ["club@example.com"],
            cc=["admin@example.com"],
            reply_to=["support@example.com"],
        )
        message.attach_alternative("<p>Invitation</p>", "text/html")

        self.assertEqual(ResendEmailBackend().send_messages([message]), 1)
        url, payload, headers = post_json.call_args.args
        self.assertEqual(url, "https://api.resend.com/emails")
        self.assertEqual(payload["from"], "CampusLink <hello@example.com>")
        self.assertEqual(payload["to"], ["club@example.com"])
        self.assertEqual(payload["html"], "<p>Invitation</p>")
        self.assertEqual(payload["text"], "Plain invitation")
        self.assertEqual(payload["cc"], ["admin@example.com"])
        self.assertEqual(payload["reply_to"], ["support@example.com"])
        self.assertEqual(headers["Authorization"], "Bearer test-api-key")

    @override_settings(
        RESEND_API_KEY="test-api-key",
        RESEND_FROM_EMAIL="CampusLink <hello@example.com>",
    )
    @patch(
        "clubs.email_backends._post_json",
        side_effect=HTTPError(
            "https://api.resend.com/emails",
            403,
            "Forbidden",
            {},
            BytesIO(
                b'{"name":"validation_error",'
                b'"message":"Verify a sender domain before sending."}'
            ),
        ),
    )
    def test_surfaces_resend_error_details_without_exposing_api_key(self, _post):
        from django.core.mail import EmailMessage

        message = EmailMessage(
            "Club invitation",
            "Invitation",
            "CampusLink <hello@example.com>",
            ["club@example.com"],
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "HTTP 403: Verify a sender domain before sending",
        ) as raised:
            ResendEmailBackend().send_messages([message])
        self.assertNotIn("test-api-key", str(raised.exception))


class ClubSocialTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.club_account = user_model.objects.create_user(
            username="club-account",
            email="club@example.com",
            password="test-password",
            role="CLUB",
        )
        self.student = user_model.objects.create_user(
            username="student",
            email="student@example.com",
            password="test-password",
        )
        applicant = user_model.objects.create_user(
            username="applicant",
            email="applicant@example.com",
            password="test-password",
        )
        application = ClubApplication.objects.create(
            name="Social Club",
            category="Academic",
            description="A social club",
            official_email="club@example.com",
            president_name="President",
            president_email="president@example.com",
            submitted_by=applicant,
        )
        self.club = Club.objects.create(
            application=application,
            account=self.club_account,
            name=application.name,
            category=application.category,
            description=application.description,
            official_email=application.official_email,
            president_name=application.president_name,
            president_email=application.president_email,
        )
        self.post = ClubPost.objects.create(
            club=self.club,
            content="Welcome to the club.",
        )

    def test_club_account_can_publish_posts(self):
        self.client.force_login(self.club_account)

        response = self.client.post(
            reverse("clubs:create_post"),
            {"content": "Our next event is Friday."},
        )

        self.assertRedirects(response, reverse("clubs:dashboard"))
        self.assertTrue(
            ClubPost.objects.filter(
                club=self.club,
                content="Our next event is Friday.",
            ).exists()
        )

    def test_user_can_like_and_comment_on_club_post(self):
        self.client.force_login(self.student)

        response = self.client.post(
            reverse("clubs:toggle_post_like", kwargs={"post_id": self.post.pk})
        )
        self.assertRedirects(
            response,
            reverse("clubs:club_detail", kwargs={"slug": self.club.slug}),
        )
        self.assertTrue(PostLike.objects.filter(post=self.post, user=self.student).exists())

        response = self.client.post(
            reverse("clubs:add_post_comment", kwargs={"post_id": self.post.pk}),
            {"content": "Looking forward to it!"},
        )
        self.assertRedirects(
            response,
            reverse("clubs:club_detail", kwargs={"slug": self.club.slug}),
        )
        self.assertTrue(
            PostComment.objects.filter(
                post=self.post,
                user=self.student,
                content="Looking forward to it!",
            ).exists()
        )

    def test_club_dashboard_can_edit_bureau_members(self):
        self.client.force_login(self.club_account)

        response = self.client.post(
            reverse("clubs:dashboard"),
            {
                "name": self.club.name,
                "category": self.club.category,
                "description": self.club.description,
                "official_email": self.club.official_email,
                "phone": "",
                "president_name": self.club.president_name,
                "president_email": self.club.president_email,
                "logo_url": "",
                "website": "",
                "instagram": "",
                "facebook": "",
                "linkedin": "",
                "bureau-TOTAL_FORMS": "1",
                "bureau-INITIAL_FORMS": "0",
                "bureau-MIN_NUM_FORMS": "0",
                "bureau-MAX_NUM_FORMS": "20",
                "bureau-0-full_name": "A Bureau Member",
                "bureau-0-role": "Treasurer",
                "bureau-0-email": "treasurer@example.com",
                "departments-TOTAL_FORMS": "1",
                "departments-INITIAL_FORMS": "0",
                "departments-MIN_NUM_FORMS": "0",
                "departments-MAX_NUM_FORMS": "15",
                "departments-0-name": "Events",
                "departments-0-description": "Organize club activities.",
            },
        )

        self.assertRedirects(response, reverse("clubs:dashboard"))
        self.assertTrue(
            ClubBureauMember.objects.filter(
                club=self.club,
                full_name="A Bureau Member",
            ).exists()
        )
        self.assertTrue(
            self.club.departments.filter(name="Events").exists()
        )
