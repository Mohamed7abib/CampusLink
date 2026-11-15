from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.messages.storage.fallback import FallbackStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase
from django.urls import reverse

from .admin import ClubApplicationAdmin
from .models import Club, ClubApplication, ClubApplicationReview, ClubNotification


class ClubManagementSecurityTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.applicant = user_model.objects.create_user(
            username="phase4-applicant",
            email="phase4-applicant@example.com",
            password="UserPassphrase!2026",
        )
        self.other_user = user_model.objects.create_user(
            username="phase4-other",
            email="phase4-other@example.com",
            password="UserPassphrase!2026",
        )
        self.application = ClubApplication.objects.create(
            name="Phase Four Club",
            category="Academic",
            description="A Phase Four club.",
            official_email="phase4-club@example.com",
            president_name="Applicant",
            president_email=self.applicant.email,
            submitted_by=self.applicant,
        )

    def test_only_account_owner_can_open_club_dashboard(self):
        self.client.force_login(self.other_user)
        response = self.client.get(reverse("clubs:dashboard"))
        self.assertEqual(response.status_code, 403)

    def test_applicant_can_track_only_their_own_applications(self):
        self.client.force_login(self.applicant)
        response = self.client.get(reverse("clubs:my_applications"))
        self.assertContains(response, self.application.name)

        self.client.force_login(self.other_user)
        response = self.client.get(reverse("clubs:my_applications"))
        self.assertNotContains(response, self.application.name)

    def test_invalid_upload_is_rejected(self):
        self.client.force_login(self.applicant)
        invalid_file = SimpleUploadedFile(
            "malware.exe",
            b"MZ" + b"x" * 100,
            content_type="application/octet-stream",
        )
        response = self.client.post(
            reverse("clubs:apply_for_club"),
            {
                "name": "Invalid Upload Club",
                "category": "Academic",
                "description": "A club with invalid media.",
                "official_email": "invalid-upload@example.com",
                "president_name": "Applicant",
                "president_email": self.applicant.email,
                "logo": invalid_file,
                "departments-TOTAL_FORMS": "0",
                "departments-INITIAL_FORMS": "0",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            ClubApplication.objects.filter(name="Invalid Upload Club").exists()
        )

    def test_applicant_cannot_approve_own_application(self):
        request = RequestFactory().post("/admin/")
        request.user = self.applicant
        request.session = {}
        request._messages = FallbackStorage(request)
        admin_view = ClubApplicationAdmin(ClubApplication, admin.site)

        admin_view.approve_applications(
            request,
            ClubApplication.objects.filter(pk=self.application.pk),
        )

        self.application.refresh_from_db()
        self.assertEqual(self.application.status, ClubApplication.Status.PENDING)
        self.assertFalse(Club.objects.filter(application=self.application).exists())
        self.assertFalse(
            ClubApplicationReview.objects.filter(
                application=self.application
            ).exists()
        )

    def test_approval_is_history_backed_and_creates_notification(self):
        reviewer = get_user_model().objects.create_superuser(
            username="phase4-admin",
            email="phase4-admin@example.com",
            password="AdminPassphrase!2026",
        )
        request = RequestFactory().post("/admin/")
        request.user = reviewer
        request.session = {}
        request._messages = FallbackStorage(request)
        admin_view = ClubApplicationAdmin(ClubApplication, admin.site)

        admin_view.approve_applications(
            request,
            ClubApplication.objects.filter(pk=self.application.pk),
        )

        self.application.refresh_from_db()
        self.assertEqual(self.application.status, ClubApplication.Status.APPROVED)
        self.assertTrue(
            ClubApplicationReview.objects.filter(
                application=self.application,
                status=ClubApplication.Status.APPROVED,
                reviewer=reviewer,
            ).exists()
        )
        club = Club.objects.get(application=self.application)
        self.assertTrue(
            ClubNotification.objects.filter(
                club=club,
                title="Club application approved",
            ).exists()
        )

    def test_duplicate_approval_does_not_create_second_club(self):
        reviewer = get_user_model().objects.create_superuser(
            username="phase4-admin-duplicate",
            email="phase4-admin-duplicate@example.com",
            password="AdminPassphrase!2026",
        )
        request = RequestFactory().post("/admin/")
        request.user = reviewer
        request.session = {}
        request._messages = FallbackStorage(request)
        admin_view = ClubApplicationAdmin(ClubApplication, admin.site)
        queryset = ClubApplication.objects.filter(pk=self.application.pk)

        admin_view.approve_applications(request, queryset)
        admin_view.approve_applications(request, queryset)

        self.assertEqual(Club.objects.filter(application=self.application).count(), 1)
