from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clubs.models import Club, ClubApplication
from notifications.models import Notification
from organizations.models import OrganizationProfile

from .models import Conversation, Message, MessageReport


class CommunicationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.student = user_model.objects.create_user(
            username="message-student",
            email="message-student@example.com",
            password="Passphrase!2026",
            role="STUDENT",
        )
        self.other_student = user_model.objects.create_user(
            username="other-message-student",
            email="other-message-student@example.com",
            password="Passphrase!2026",
            role="STUDENT",
        )
        self.club_account = user_model.objects.create_user(
            username="message-club",
            email="message-club@example.com",
            password="Passphrase!2026",
            role="CLUB",
        )
        self.sponsor = user_model.objects.create_user(
            username="message-sponsor",
            email="message-sponsor@example.com",
            password="Passphrase!2026",
            role="SPONSOR",
        )
        self.club = self._create_club()
        self.organization = OrganizationProfile.objects.create(
            owner=self.sponsor,
            name="Message Sponsor",
            description="A sponsor.",
            organization_type="SPONSOR",
            contact_email=self.sponsor.email,
        )

    def _create_club(self):
        applicant = get_user_model().objects.create_user(
            username="message-applicant",
            email="message-applicant@example.com",
            password="Passphrase!2026",
        )
        application = ClubApplication.objects.create(
            name="Message Club",
            category="Academic",
            description="A communication test club.",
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
            president_email=applicant.email,
        )

    def _conversation(self):
        return Conversation.objects.create(
            participant_one=self.student,
            participant_two=self.club_account,
        )

    def test_student_can_contact_club_and_club_receives_notification(self):
        self.client.force_login(self.student)
        response = self.client.get(
            reverse("communications:contact_club", args=[self.club.slug]),
        )
        self.assertRedirects(response, reverse("communications:start", args=[self.club_account.pk]))
        response = self.client.post(
            reverse("communications:start", args=[self.club_account.pk]),
            {"body": "Hello club leaders."},
        )
        self.assertEqual(response.status_code, 302)
        conversation = Conversation.objects.get()
        self.assertEqual(conversation.participant_for(self.student), self.club_account)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.club_account,
                notification_type=Notification.Type.MESSAGE_RECEIVED,
            ).exists()
        )

    def test_unrelated_user_cannot_access_conversation(self):
        conversation = self._conversation()
        self.client.force_login(self.other_student)
        response = self.client.get(reverse("communications:conversation", args=[conversation.pk]))
        self.assertEqual(response.status_code, 404)
        response = self.client.post(
            reverse("communications:send", args=[conversation.pk]),
            {"body": "Unauthorized"},
        )
        self.assertEqual(response.status_code, 404)

    def test_send_mark_read_and_unread_count(self):
        conversation = self._conversation()
        Message.objects.create(
            conversation=conversation,
            sender=self.club_account,
            body="A reply",
        )
        self.client.force_login(self.student)
        response = self.client.get(reverse("communications:inbox"))
        self.assertEqual(response.context["conversations"][0].unread_count, 1)
        response = self.client.post(reverse("communications:mark_read", args=[conversation.pk]))
        self.assertRedirects(response, reverse("communications:conversation", args=[conversation.pk]))
        self.assertFalse(Message.objects.filter(conversation=conversation, read_at__isnull=True).exists())

    def test_message_pagination(self):
        conversation = self._conversation()
        Message.objects.bulk_create(
            [
                Message(conversation=conversation, sender=self.student, body=f"Message {index}")
                for index in range(21)
            ]
        )
        self.client.force_login(self.student)
        response = self.client.get(reverse("communications:conversation", args=[conversation.pk]))
        self.assertEqual(response.context["messages_page"].paginator.num_pages, 2)

    def test_student_cannot_contact_organization_but_club_can(self):
        self.client.force_login(self.student)
        response = self.client.get(
            reverse("communications:contact_organization", args=[self.organization.slug])
        )
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.club_account)
        response = self.client.get(
            reverse("communications:contact_organization", args=[self.organization.slug])
        )
        self.assertRedirects(response, reverse("communications:start", args=[self.sponsor.pk]))

    def test_message_validation_edit_window_and_reporting(self):
        conversation = self._conversation()
        message = Message.objects.create(
            conversation=conversation,
            sender=self.student,
            body="Original",
        )
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("communications:edit_message", args=[message.pk]),
            {"body": "Edited"},
        )
        self.assertRedirects(response, reverse("communications:conversation", args=[conversation.pk]))
        message.refresh_from_db()
        self.assertEqual(message.body, "Edited")

        message.created_at = timezone.now() - timedelta(minutes=20)
        Message.objects.filter(pk=message.pk).update(created_at=message.created_at)
        response = self.client.post(
            reverse("communications:delete_message", args=[message.pk]),
        )
        self.assertRedirects(response, reverse("communications:conversation", args=[conversation.pk]))
        message.refresh_from_db()
        self.assertFalse(message.is_deleted)

        other_message = Message.objects.create(
            conversation=conversation,
            sender=self.club_account,
            body="Report this",
        )
        response = self.client.post(
            reverse("communications:report_message", args=[other_message.pk]),
            {"reason": "Inappropriate"},
        )
        self.assertRedirects(response, reverse("communications:conversation", args=[conversation.pk]))
        self.assertTrue(MessageReport.objects.filter(message=other_message, reporter=self.student).exists())
