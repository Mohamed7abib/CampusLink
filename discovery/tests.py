from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clubs.models import Club, ClubApplication, ClubFollow
from events.models import Event, EventRegistration
from memberships.models import MembershipRequest
from organizations.models import (
    OrganizationProfile,
    PartnershipRequest,
    SponsorshipOpportunity,
)

from .services import get_recommendations


class DiscoveryTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="search-student",
            email="search-student@example.com",
            password="Passphrase!2026",
            role="STUDENT",
        )
        self.other_student = user_model.objects.create_user(
            username="other-search-student",
            email="other-search-student@example.com",
            password="Passphrase!2026",
            role="STUDENT",
        )
        self.club_account = user_model.objects.create_user(
            username="search-club",
            email="search-club@example.com",
            password="Passphrase!2026",
            role="CLUB",
        )
        self.sponsor = user_model.objects.create_user(
            username="search-sponsor",
            email="search-sponsor@example.com",
            password="Passphrase!2026",
            role="SPONSOR",
        )
        self.club = self._club("Robotics Club", "Robotics", account=self.club_account)
        self.other_club = self._club("Debate Club", "Debate")
        self.organization = OrganizationProfile.objects.create(
            owner=self.sponsor,
            name="Innovation Foundation",
            description="Supports robotics projects.",
            industry="Robotics",
            organization_type="SPONSOR",
            contact_email=self.sponsor.email,
        )
        start = timezone.now() + timedelta(days=4)
        self.event = Event.objects.create(
            club=self.club,
            title="Robotics Workshop",
            description="Build a line following robot.",
            category="Robotics",
            location="Lab 1",
            organizer="Robotics Club",
            start_at=start,
            end_at=start + timedelta(hours=2),
            status=Event.Status.PUBLISHED,
        )
        self.private_event = Event.objects.create(
            club=self.club,
            title="Members Only Workshop",
            description="Private member activity.",
            category="Private",
            location="Lab 2",
            organizer="Robotics Club",
            start_at=start,
            end_at=start + timedelta(hours=2),
            visibility=Event.Visibility.MEMBERS,
            status=Event.Status.PUBLISHED,
        )
        self.opportunity = SponsorshipOpportunity.objects.create(
            organization=self.organization,
            title="Robotics Sponsorship",
            description="Fund a student robotics project.",
            category="Robotics",
            application_deadline=timezone.now() + timedelta(days=10),
            status=SponsorshipOpportunity.Status.PUBLISHED,
        )

    def _club(self, name, category, account=None):
        account = account or get_user_model().objects.create_user(
            username=name.lower().replace(" ", "-"),
            email=f"{name.lower().replace(' ', '-')}@example.com",
            password="Passphrase!2026",
            role="CLUB",
        )
        applicant = get_user_model().objects.create_user(
            username=f"applicant-{name.lower().replace(' ', '-')}",
            email=f"applicant-{name.lower().replace(' ', '-')}@example.com",
            password="Passphrase!2026",
        )
        application = ClubApplication.objects.create(
            name=name,
            category=category,
            description=f"{category} community",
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
            category=category,
            description=application.description,
            official_email=account.email,
            president_name="President",
            president_email=applicant.email,
        )

    def test_search_spans_content_types_and_filters(self):
        response = self.client.get(reverse("discovery:search"), {"q": "robotics"})
        self.assertEqual(response.status_code, 200)
        titles = {result["title"] for result in response.context["results"]}
        self.assertTrue({"Robotics Club", "Robotics Workshop", "Innovation Foundation", "Robotics Sponsorship"} <= titles)

        response = self.client.get(
            reverse("discovery:search"),
            {"type": "event", "category": "Robotics", "date_from": "2030-01-01"},
        )
        self.assertNotContains(response, "Robotics Workshop")

    def test_private_events_and_partnerships_are_not_leaked(self):
        response = self.client.get(reverse("discovery:search"), {"q": "Members"})
        self.assertNotContains(response, "Members Only Workshop")

        request = PartnershipRequest.objects.create(
            requesting_club=self.club,
            receiving_organization=self.organization,
            subject="Private robotics partnership",
            description="Private proposal details.",
            partnership_type="PROJECT",
        )
        response = self.client.get(reverse("discovery:search"), {"type": "partnership"})
        self.assertNotContains(response, request.subject)

        self.client.force_login(self.club_account)
        response = self.client.get(reverse("discovery:search"), {"type": "partnership"})
        self.assertContains(response, request.subject)

    def test_recommendations_use_activity_and_exclude_registered_events(self):
        ClubFollow.objects.create(user=self.student, club=self.club)
        registration = EventRegistration.objects.create(
            event=self.event,
            student=self.student,
            status=EventRegistration.Status.REGISTERED,
        )
        recommendations = get_recommendations(self.student)
        titles = {item["title"] for item in recommendations}
        self.assertNotIn(registration.event.title, titles)
        club_recommendation = next(item for item in recommendations if item["title"] == self.other_club.name)
        self.assertIn("Popular", club_recommendation["reasons"][0])

        MembershipRequest.objects.create(
            student=self.student,
            club=self.other_club,
            status=MembershipRequest.Status.APPROVED,
        )
        recommendations = get_recommendations(self.student)
        other_club = next(item for item in recommendations if item["title"] == self.other_club.name)
        self.assertTrue(any("category" in reason for reason in other_club["reasons"]))

    def test_pagination_preserves_query_parameters(self):
        for index in range(13):
            self._club(f"Extra {index}", "Extra")
        response = self.client.get(
            reverse("discovery:search"),
            {"type": "club", "category": "Extra", "sort": "newest"},
        )
        self.assertContains(response, "page=2")
        self.assertContains(response, "category=Extra")
