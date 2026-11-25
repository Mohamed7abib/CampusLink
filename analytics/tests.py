from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clubs.models import Club, ClubApplication
from events.models import Event, EventRegistration
from memberships.models import MembershipHistory, MembershipRequest
from organizations.models import (
    OrganizationProfile,
    SponsorshipApplication,
    SponsorshipOpportunity,
)


class AnalyticsTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_user(
            username="analytics-staff",
            email="analytics-staff@example.com",
            password="Passphrase!2026",
            is_staff=True,
        )
        self.student = user_model.objects.create_user(
            username="analytics-student",
            email="analytics-student@example.com",
            password="Passphrase!2026",
            role="STUDENT",
        )
        self.club_account = user_model.objects.create_user(
            username="analytics-club",
            email="analytics-club@example.com",
            password="Passphrase!2026",
            role="CLUB",
        )
        self.other_club_account = user_model.objects.create_user(
            username="analytics-other-club",
            email="analytics-other-club@example.com",
            password="Passphrase!2026",
            role="CLUB",
        )
        self.sponsor = user_model.objects.create_user(
            username="analytics-sponsor",
            email="analytics-sponsor@example.com",
            password="Passphrase!2026",
            role="SPONSOR",
        )
        self.other_sponsor = user_model.objects.create_user(
            username="analytics-other-sponsor",
            email="analytics-other-sponsor@example.com",
            password="Passphrase!2026",
            role="SPONSOR",
        )
        self.club = self._club("Analytics Club", self.club_account)
        self.other_club = self._club("Other Analytics Club", self.other_club_account)
        self.organization = OrganizationProfile.objects.create(
            owner=self.sponsor,
            name="Analytics Sponsor",
            description="Sponsor analytics fixtures.",
            organization_type="SPONSOR",
            contact_email=self.sponsor.email,
        )
        self.other_organization = OrganizationProfile.objects.create(
            owner=self.other_sponsor,
            name="Other Analytics Sponsor",
            description="Other sponsor analytics fixtures.",
            organization_type="SPONSOR",
            contact_email=self.other_sponsor.email,
        )

    def _club(self, name, account):
        applicant = get_user_model().objects.create_user(
            username=f"applicant-{account.username}",
            email=f"applicant-{account.username}@example.com",
            password="Passphrase!2026",
        )
        application = ClubApplication.objects.create(
            name=name,
            category="Academic",
            description="Analytics club.",
            official_email=account.email,
            president_name="President",
            president_email=applicant.email,
            submitted_by=applicant,
            status=ClubApplication.Status.APPROVED,
        )
        return Club.objects.create(
            application=application,
            account=account,
            name=name,
            category="Academic",
            description=application.description,
            official_email=account.email,
            president_name="President",
            president_email=applicant.email,
        )

    def _event(self, club, title="Analytics event"):
        start = timezone.now() + timedelta(days=3)
        return Event.objects.create(
            club=club,
            title=title,
            description="Analytics event.",
            category="Academic",
            location="Room 1",
            organizer=club.name,
            start_at=start,
            end_at=start + timedelta(hours=2),
            status=Event.Status.PUBLISHED,
        )

    def test_staff_dashboard_has_real_aggregate_counts(self):
        MembershipRequest.objects.create(
            student=self.student,
            club=self.club,
            status=MembershipRequest.Status.APPROVED,
        )
        MembershipRequest.objects.create(
            student=self.staff,
            club=self.club,
            status=MembershipRequest.Status.PENDING,
        )
        self._event(self.club)
        response = self.client.get(reverse("analytics:dashboard"))
        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.staff)
        response = self.client.get(reverse("analytics:dashboard"))
        self.assertEqual(response.status_code, 200)
        labels = {item["label"]: item["value"] for item in response.context["metrics"]}
        self.assertEqual(labels["Total registered users"], 8)
        self.assertEqual(labels["Approved memberships"], 1)
        self.assertEqual(labels["Pending memberships"], 1)
        self.assertEqual(labels["Published events"], 1)

    def test_student_dashboard_is_private_and_date_range_is_validated(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("analytics:dashboard"), {
            "period": "custom",
            "date_from": "2030-02-01",
            "date_to": "2030-01-01",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["period_error"])
        self.assertEqual(response.context["dashboard_type"], "student")
        self.assertNotContains(response, "Platform analytics")

    def test_club_analytics_and_exports_are_owner_scoped(self):
        membership = MembershipRequest.objects.create(
            student=self.student,
            club=self.club,
            status=MembershipRequest.Status.APPROVED,
        )
        MembershipHistory.objects.create(
            membership_request=membership,
            status=MembershipRequest.Status.APPROVED,
        )
        event = self._event(self.club, title="=SUM(A1:A2)")
        EventRegistration.objects.create(
            event=event,
            student=self.student,
            status=EventRegistration.Status.REGISTERED,
            attended_at=timezone.now(),
        )

        self.client.force_login(self.club_account)
        response = self.client.get(reverse("analytics:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["dashboard_type"], "club")
        self.assertContains(response, "100.0%")
        response = self.client.get(
            reverse("analytics:export", args=["club_events"]),
            {"period": "90"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("'=SUM(A1:A2)", response.content.decode())

        self.client.force_login(self.other_club_account)
        self.assertEqual(
            self.client.get(reverse("analytics:export", args=["club_events"])).status_code,
            200,
        )
        self.client.force_login(self.student)
        self.assertEqual(
            self.client.get(reverse("analytics:export", args=["club_events"])).status_code,
            403,
        )

    def test_organization_analytics_respects_ownership(self):
        opportunity = SponsorshipOpportunity.objects.create(
            organization=self.organization,
            title="Analytics opportunity",
            description="Opportunity.",
            category="Academic",
            application_deadline=timezone.now() + timedelta(days=10),
            status=SponsorshipOpportunity.Status.PUBLISHED,
        )
        SponsorshipApplication.objects.create(
            club=self.club,
            opportunity=opportunity,
            proposal_title="Proposal",
            proposal_description="Proposal details.",
            status=SponsorshipApplication.Status.ACCEPTED,
        )
        self.client.force_login(self.sponsor)
        response = self.client.get(reverse("analytics:dashboard"))
        self.assertEqual(response.status_code, 200)
        labels = {item["label"]: item["value"] for item in response.context["metrics"]}
        self.assertEqual(labels["Accepted applications"], 1)
        response = self.client.get(
            reverse("analytics:export", args=["organization_sponsorships"])
        )
        self.assertEqual(response.status_code, 200)
        self.client.force_login(self.other_sponsor)
        response = self.client.get(
            reverse("analytics:export", args=["organization_sponsorships"])
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Analytics opportunity", response.content.decode())

    def test_empty_analytics_has_empty_state(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("analytics:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No data for this period.")

    def test_staff_export_is_protected(self):
        self.client.force_login(self.student)
        response = self.client.get(
            reverse("analytics:export", args=["platform_users"])
        )
        self.assertEqual(response.status_code, 403)
