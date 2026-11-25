from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clubs.models import Club, ClubApplication
from notifications.models import Notification

from .forms import OrganizationProfileForm
from .models import (
    OrganizationProfile,
    PartnershipRequest,
    SponsorshipApplication,
    SponsorshipOpportunity,
)


class OrganizationPortalTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.sponsor = user_model.objects.create_user(
            username="sponsor",
            email="sponsor@example.com",
            password="Passphrase!2026",
            role="SPONSOR",
        )
        self.other_sponsor = user_model.objects.create_user(
            username="other-sponsor",
            email="other-sponsor@example.com",
            password="Passphrase!2026",
            role="SPONSOR",
        )
        self.partner = user_model.objects.create_user(
            username="partner",
            email="partner@example.com",
            password="Passphrase!2026",
            role="PARTNER",
        )
        self.club_account = user_model.objects.create_user(
            username="portal-club",
            email="portal-club@example.com",
            password="Passphrase!2026",
            role="CLUB",
        )
        self.student = user_model.objects.create_user(
            username="portal-student",
            email="portal-student@example.com",
            password="Passphrase!2026",
            role="STUDENT",
        )
        self.organization = self._profile(self.sponsor, "Sponsor One", "SPONSOR")
        self.other_organization = self._profile(self.other_sponsor, "Sponsor Two", "SPONSOR")
        self.partner_organization = self._profile(self.partner, "Partner One", "PARTNER")
        self.club = self._club()

    def _profile(self, owner, name, organization_type):
        return OrganizationProfile.objects.create(
            owner=owner,
            name=name,
            description="A useful organization.",
            organization_type=organization_type,
            contact_email=owner.email,
        )

    def _club(self):
        applicant = get_user_model().objects.create_user(
            username="club-applicant",
            email="club-applicant@example.com",
            password="Passphrase!2026",
        )
        application = ClubApplication.objects.create(
            name="Portal Club",
            category="Academic",
            description="A club for portal tests.",
            official_email=self.club_account.email,
            president_name="President",
            president_email=applicant.email,
            submitted_by=applicant,
            status=ClubApplication.Status.APPROVED,
        )
        return Club.objects.create(
            application=application,
            account=self.club_account,
            name=application.name,
            category=application.category,
            description=application.description,
            official_email=application.official_email,
            president_name=application.president_name,
            president_email=application.president_email,
        )

    def _opportunity(self, **overrides):
        values = {
            "organization": self.organization,
            "title": "Community sponsorship",
            "description": "Support a student project.",
            "category": "Community",
            "application_deadline": timezone.now() + timedelta(days=5),
            "status": SponsorshipOpportunity.Status.PUBLISHED,
        }
        values.update(overrides)
        return SponsorshipOpportunity.objects.create(**values)

    def test_supporting_document_requires_authorized_download(self):
        application = SponsorshipApplication.objects.create(
            club=self.club,
            opportunity=self._opportunity(),
            proposal_title="Secure proposal",
            proposal_description="Private document",
            supporting_document=SimpleUploadedFile("proposal.pdf", b"%PDF-1.7"),
        )
        self.client.force_login(self.student)
        response = self.client.get(
            reverse(
                "organizations:download_document",
                kwargs={"application_id": application.pk},
            )
        )
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.sponsor)
        response = self.client.get(
            reverse(
                "organizations:download_document",
                kwargs={"application_id": application.pk},
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Disposition"].startswith("attachment;"))

    def test_profile_is_created_for_sponsor_and_not_editable_by_other_user(self):
        new_sponsor = get_user_model().objects.create_user(
            username="new-sponsor",
            email="new-sponsor@example.com",
            password="Passphrase!2026",
            role="SPONSOR",
        )
        self.client.force_login(new_sponsor)
        response = self.client.post(
            reverse("organizations:dashboard"),
            {
                "name": "New Sponsor",
                "description": "Profile description",
                "industry": "Technology",
                "contact_email": new_sponsor.email,
            },
        )
        self.assertRedirects(response, reverse("organizations:dashboard"))
        self.assertEqual(OrganizationProfile.objects.get(owner=new_sponsor).name, "New Sponsor")

        self.client.force_login(self.other_sponsor)
        response = self.client.get(reverse("organizations:application_detail", args=[9999]))
        self.assertEqual(response.status_code, 404)

    def test_organization_profile_form_does_not_expose_moderation_fields(self):
        form = OrganizationProfileForm(instance=self.organization)

        self.assertNotIn("is_hidden", form.fields)
        self.assertNotIn("is_verified", form.fields)

    def test_sponsor_can_publish_and_other_sponsor_cannot_manage_opportunity(self):
        self.client.force_login(self.sponsor)
        response = self.client.post(
            reverse("organizations:create_opportunity"),
            {
                "title": "New opportunity",
                "description": "Description",
                "category": "Education",
                "application_deadline": "2030-01-02T10:00",
            },
        )
        self.assertRedirects(response, reverse("organizations:manage_opportunities"))
        opportunity = SponsorshipOpportunity.objects.get(title="New opportunity")
        self.assertEqual(opportunity.status, SponsorshipOpportunity.Status.DRAFT)

        self.client.force_login(self.other_sponsor)
        response = self.client.post(reverse("organizations:publish_opportunity", args=[opportunity.pk]))
        self.assertEqual(response.status_code, 404)

    def test_past_deadline_cannot_be_published(self):
        opportunity = self._opportunity(
            status=SponsorshipOpportunity.Status.DRAFT,
            application_deadline=timezone.now() - timedelta(hours=1),
        )
        self.client.force_login(self.sponsor)
        response = self.client.post(reverse("organizations:publish_opportunity", args=[opportunity.pk]))
        self.assertRedirects(response, reverse("organizations:manage_opportunities"))
        opportunity.refresh_from_db()
        self.assertEqual(opportunity.status, SponsorshipOpportunity.Status.DRAFT)

    def test_club_application_duplicate_prevention_and_sponsor_notification(self):
        opportunity = self._opportunity()
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("organizations:apply", args=[opportunity.pk]),
            {
                "proposal_title": "Campus project",
                "proposal_description": "A detailed proposal.",
                "requested_budget": "500.00",
                "supporting_document": SimpleUploadedFile("proposal.pdf", b"%PDF"),
            },
        )
        self.assertRedirects(response, reverse("organizations:my_applications"))
        application = SponsorshipApplication.objects.get()
        self.assertEqual(application.club, self.club)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.sponsor,
                notification_type=Notification.Type.SPONSORSHIP_APPLICATION_SUBMITTED,
            ).exists()
        )
        response = self.client.get(reverse("organizations:apply", args=[opportunity.pk]))
        self.assertRedirects(response, reverse("organizations:opportunity_detail", args=[opportunity.pk]))

    def test_sponsor_can_review_application_and_club_is_notified(self):
        application = SponsorshipApplication.objects.create(
            club=self.club,
            opportunity=self._opportunity(),
            proposal_title="Project",
            proposal_description="Description",
        )
        self.client.force_login(self.sponsor)
        response = self.client.post(
            reverse("organizations:review_application", args=[application.pk]),
            {"status": "ACCEPTED", "review_notes": "Approved project."},
        )
        self.assertRedirects(response, reverse("organizations:application_detail", args=[application.pk]))
        application.refresh_from_db()
        self.assertEqual(application.status, SponsorshipApplication.Status.ACCEPTED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.club_account,
                notification_type=Notification.Type.SPONSORSHIP_APPLICATION_STATUS,
            ).exists()
        )

    def test_partnership_recipient_can_accept_but_unrelated_user_cannot(self):
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("organizations:create_partnership", args=[self.partner_organization.pk]),
            {
                "subject": "Joint workshop",
                "description": "Let us collaborate.",
                "partnership_type": "EVENT",
            },
        )
        self.assertRedirects(response, reverse("organizations:partnerships"))
        partnership = PartnershipRequest.objects.get()
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.partner,
                notification_type=Notification.Type.PARTNERSHIP_REQUEST_RECEIVED,
            ).exists()
        )

        self.client.force_login(self.student)
        response = self.client.post(
            reverse("organizations:update_partnership", args=[partnership.pk]),
            {"status": "ACCEPTED"},
        )
        self.assertEqual(response.status_code, 404)

        self.client.force_login(self.partner)
        response = self.client.post(
            reverse("organizations:update_partnership", args=[partnership.pk]),
            {"status": "ACCEPTED", "review_notes": "Welcome."},
        )
        self.assertRedirects(response, reverse("organizations:partnership_detail", args=[partnership.pk]))
        partnership.refresh_from_db()
        self.assertEqual(partnership.status, PartnershipRequest.Status.ACCEPTED)

    def test_supporting_document_size_is_validated(self):
        opportunity = self._opportunity()
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("organizations:apply", args=[opportunity.pk]),
            {
                "proposal_title": "Large proposal",
                "proposal_description": "Description",
                "supporting_document": SimpleUploadedFile("proposal.pdf", b"x" * (5 * 1024 * 1024 + 1)),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(SponsorshipApplication.objects.exists())
