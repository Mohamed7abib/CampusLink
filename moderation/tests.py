from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from clubs.models import Club, ClubApplication
from notifications.models import Notification

from .models import AccountSuspension, AdministrativeAuditLog, ContentReport


User = get_user_model()


class AdministrationAccessTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="student",
            email="student@example.com",
            password="password123",
        )
        self.staff = User.objects.create_user(
            username="staff",
            email="staff@example.com",
            password="password123",
            is_staff=True,
        )

    def test_dashboard_is_staff_only(self):
        response = self.client.get(reverse("moderation:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(
            self.client.get(reverse("moderation:dashboard")).status_code,
            403,
        )
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.get(reverse("moderation:dashboard")).status_code,
            200,
        )


class ModerationWorkflowTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="club-owner",
            email="owner@example.com",
            password="password123",
            role=User.Role.CLUB,
        )
        self.reporter = User.objects.create_user(
            username="reporter",
            email="reporter@example.com",
            password="password123",
        )
        self.staff = User.objects.create_user(
            username="moderator",
            email="moderator@example.com",
            password="password123",
            is_staff=True,
        )
        application = ClubApplication.objects.create(
            name="Reported Club",
            category="Academic",
            description="A public club.",
            official_email="club@example.com",
            president_name="Owner",
            president_email="owner@example.com",
            submitted_by=self.owner,
        )
        self.club = Club.objects.create(
            application=application,
            account=self.owner,
            name=application.name,
            slug="reported-club",
            category=application.category,
            description=application.description,
            official_email=application.official_email,
            president_name=application.president_name,
            president_email=application.president_email,
        )

    def test_report_can_be_submitted_and_hidden_by_staff(self):
        self.client.force_login(self.reporter)
        response = self.client.post(
            reverse("moderation:report_content", kwargs={
                "target_type": "club",
                "object_id": self.club.pk,
            }),
            {"reason": ContentReport.Reason.SPAM, "explanation": "Spam content."},
        )
        self.assertEqual(response.status_code, 302)
        report = ContentReport.objects.get()
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("moderation:report_decision", kwargs={"report_id": report.pk}),
            {
                "action": "hide",
                "reason": "Confirmed spam.",
                "confirm": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.club.refresh_from_db()
        self.assertTrue(self.club.is_hidden)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.owner,
                notification_type=Notification.Type.CONTENT_MODERATION,
            ).exists()
        )
        self.assertTrue(
            AdministrativeAuditLog.objects.filter(action="HIDE").exists()
        )

    def test_staff_can_suspend_and_restore_account(self):
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.post(
                reverse("moderation:suspend", kwargs={"user_id": self.reporter.pk}),
                {"reason": "Abuse", "duration_days": 7, "confirm": "on"},
            ).status_code,
            302,
        )
        self.reporter.refresh_from_db()
        self.assertFalse(self.reporter.is_active)
        self.assertTrue(AccountSuspension.objects.filter(user=self.reporter).exists())
        self.assertEqual(
            self.client.post(
                reverse("moderation:restore", kwargs={"user_id": self.reporter.pk}),
                {"confirm": "on"},
            ).status_code,
            302,
        )
        self.reporter.refresh_from_db()
        self.assertTrue(self.reporter.is_active)

    def test_non_superuser_cannot_change_role(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse("moderation:role", kwargs={"user_id": self.reporter.pk}),
            {"role": User.Role.TEACHER, "confirm": "on"},
        )
        self.assertEqual(response.status_code, 403)
        self.reporter.refresh_from_db()
        self.assertEqual(self.reporter.role, User.Role.STUDENT)
