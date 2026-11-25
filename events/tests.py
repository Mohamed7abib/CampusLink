from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clubs.models import Club, ClubApplication
from notifications.models import Notification

from .models import Event, EventRegistration
from .services import notify_upcoming_event_reminders


class EventSystemTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.club_account = user_model.objects.create_user(
            username="event-club",
            email="event-club@example.com",
            password="ClubPassphrase!2026",
            role="CLUB",
        )
        self.other_club_account = user_model.objects.create_user(
            username="other-event-club",
            email="other-event-club@example.com",
            password="ClubPassphrase!2026",
            role="CLUB",
        )
        self.student = user_model.objects.create_user(
            username="event-student",
            email="event-student@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.second_student = user_model.objects.create_user(
            username="event-second-student",
            email="event-second-student@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.other_user = user_model.objects.create_user(
            username="event-other-user",
            email="event-other-user@example.com",
            password="UserPassphrase!2026",
            role="STUDENT",
        )
        self.club = self._create_club(
            "Event Club",
            "event-club@example.com",
            self.club_account,
        )
        self.other_club = self._create_club(
            "Other Event Club",
            "other-event-club@example.com",
            self.other_club_account,
        )

    def _create_club(self, name, email, account):
        applicant = get_user_model().objects.create_user(
            username=f"applicant-{name.lower().replace(' ', '-')}",
            email=f"applicant-{name.lower().replace(' ', '-')}@example.com",
            password="UserPassphrase!2026",
        )
        application = ClubApplication.objects.create(
            name=name,
            category="Academic",
            description="An event test club.",
            official_email=email,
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
            official_email=email,
            president_name="President",
            president_email=applicant.email,
        )

    def _create_event(self, **overrides):
        start = timezone.now() + timedelta(days=3)
        values = {
            "club": self.club,
            "title": "Campus Workshop",
            "description": "A useful workshop.",
            "category": "Academic",
            "location": "Main Hall",
            "organizer": "Event Club",
            "start_at": start,
            "end_at": start + timedelta(hours=2),
            "registration_deadline": start - timedelta(hours=1),
            "capacity": 10,
            "status": Event.Status.PUBLISHED,
        }
        values.update(overrides)
        return Event.objects.create(**values)

    def test_club_can_create_event_draft_and_student_cannot(self):
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("events:create"),
            {
                "title": "New Draft",
                "description": "Draft description",
                "category": "Academic",
                "location": "Room 1",
                "organizer": "Event Club",
                "start_at": "2030-01-02T10:00",
                "end_at": "2030-01-02T12:00",
                "registration_deadline": "2030-01-02T09:00",
                "capacity": "20",
                "waitlist_enabled": "on",
                "visibility": "PUBLIC",
            },
        )
        self.assertRedirects(response, reverse("events:manage"))
        self.assertTrue(Event.objects.filter(title="New Draft", status="DRAFT").exists())

        self.client.force_login(self.student)
        self.assertEqual(
            self.client.get(reverse("events:create")).status_code,
            403,
        )

    def test_only_event_club_owner_can_edit_or_delete(self):
        event = self._create_event(club=self.other_club)
        self.client.force_login(self.club_account)
        self.assertEqual(
            self.client.get(reverse("events:edit", args=[event.pk])).status_code,
            404,
        )
        response = self.client.post(reverse("events:delete", args=[event.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Event.objects.filter(pk=event.pk).exists())

    def test_invalid_dates_are_rejected(self):
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("events:create"),
            {
                "title": "Invalid Dates",
                "description": "Invalid",
                "category": "Academic",
                "location": "Room 1",
                "organizer": "Event Club",
                "start_at": "2030-01-02T12:00",
                "end_at": "2030-01-02T10:00",
                "registration_deadline": "2030-01-02T13:00",
                "capacity": "10",
                "visibility": "PUBLIC",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Event.objects.filter(title="Invalid Dates").exists())

    def test_owner_can_publish_and_cancel_event(self):
        event = self._create_event(status=Event.Status.DRAFT)
        self.client.force_login(self.club_account)
        response = self.client.post(reverse("events:publish", args=[event.pk]))
        self.assertRedirects(response, reverse("events:manage"))
        event.refresh_from_db()
        self.assertEqual(event.status, Event.Status.PUBLISHED)

        response = self.client.post(reverse("events:cancel", args=[event.pk]))
        self.assertRedirects(response, reverse("events:manage"))
        event.refresh_from_db()
        self.assertEqual(event.status, Event.Status.CANCELLED)

    def test_student_registration_duplicate_and_capacity_waitlist(self):
        event = self._create_event(capacity=1)
        self.client.force_login(self.student)
        response = self.client.post(reverse("events:register", args=[event.pk]))
        self.assertRedirects(response, reverse("events:detail", args=[event.pk]))
        registration = EventRegistration.objects.get(
            event=event,
            student=self.student,
        )
        self.assertEqual(registration.status, EventRegistration.Status.REGISTERED)

        duplicate = self.client.post(reverse("events:register", args=[event.pk]))
        self.assertRedirects(duplicate, reverse("events:detail", args=[event.pk]))
        self.assertEqual(EventRegistration.objects.filter(event=event).count(), 1)

        self.client.force_login(self.second_student)
        self.client.post(reverse("events:register", args=[event.pk]))
        waitlisted = EventRegistration.objects.get(
            event=event,
            student=self.second_student,
        )
        self.assertEqual(waitlisted.status, EventRegistration.Status.WAITLISTED)

        self.client.force_login(self.student)
        self.client.post(reverse("events:cancel_registration", args=[event.pk]))
        waitlisted.refresh_from_db()
        self.assertEqual(waitlisted.status, EventRegistration.Status.REGISTERED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.second_student,
                notification_type=Notification.Type.EVENT_WAITLIST_PROMOTED,
            ).exists()
        )

    def test_registration_deadline_and_unpublished_events_are_enforced(self):
        expired = self._create_event(
            registration_deadline=timezone.now() - timedelta(minutes=1)
        )
        self.client.force_login(self.student)
        self.client.post(reverse("events:register", args=[expired.pk]))
        self.assertFalse(
            EventRegistration.objects.filter(event=expired).exists()
        )

        draft = self._create_event(status=Event.Status.DRAFT)
        response = self.client.post(reverse("events:register", args=[draft.pk]))
        self.assertEqual(response.status_code, 404)

    def test_private_and_role_bound_event_access(self):
        private_event = self._create_event(
            visibility=Event.Visibility.FOLLOWERS,
        )
        self.client.force_login(self.student)
        self.assertEqual(
            self.client.get(
                reverse("events:detail", args=[private_event.pk])
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("events:register", args=[private_event.pk])
            ).status_code,
            403,
        )

        self.client.force_login(self.club_account)
        self.assertEqual(
            self.client.get(
                reverse("events:detail", args=[private_event.pk])
            ).status_code,
            200,
        )

    def test_invalid_banner_upload_is_rejected(self):
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("events:create"),
            {
                "title": "Bad Banner",
                "description": "Invalid upload",
                "category": "Academic",
                "location": "Room 1",
                "organizer": "Event Club",
                "start_at": "2030-01-02T10:00",
                "end_at": "2030-01-02T12:00",
                "registration_deadline": "2030-01-02T09:00",
                "capacity": "10",
                "visibility": "PUBLIC",
                "banner": SimpleUploadedFile(
                    "payload.exe",
                    b"MZ" + b"x" * 20,
                    content_type="application/octet-stream",
                ),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Event.objects.filter(title="Bad Banner").exists())

    def test_discovery_filters_and_pagination(self):
        for index in range(10):
            self._create_event(title=f"Workshop {index}")
        response = self.client.get(
            reverse("events:discover"),
            {"q": "Workshop", "category": "Academic", "period": "upcoming"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 2)

    def test_only_owner_can_manage_attendance_and_csv(self):
        event = self._create_event()
        registration = EventRegistration.objects.create(
            event=event,
            student=self.student,
        )
        self.client.force_login(self.other_club_account)
        self.assertEqual(
            self.client.get(
                reverse("events:participants", args=[event.pk])
            ).status_code,
            404,
        )

        self.client.force_login(self.club_account)
        response = self.client.get(
            reverse("events:export_participants", args=[event.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("event-", response["Content-Disposition"])
        self.assertIn(self.student.email, response.content.decode())

        response = self.client.post(
            reverse("events:mark_attendance", args=[event.pk]),
            {"registration_id": registration.pk},
        )
        self.assertRedirects(
            response,
            reverse("events:participants", args=[event.pk]),
        )
        registration.refresh_from_db()
        self.assertIsNotNone(registration.attended_at)

    def test_attendance_token_is_random_expiring_and_owner_validated(self):
        event = self._create_event()
        registration = EventRegistration.objects.create(
            event=event,
            student=self.student,
        )
        self.client.force_login(self.student)
        token_response = self.client.get(
            reverse("events:registration_token", args=[registration.pk])
        )
        token = token_response.context["token"]
        registration.refresh_from_db()
        self.assertEqual(len(registration.attendance_token_hash), 64)
        self.assertNotEqual(token, registration.attendance_token_hash)

        self.client.force_login(self.other_user)
        self.assertEqual(
            self.client.get(
                reverse("events:registration_token", args=[registration.pk])
            ).status_code,
            403,
        )

        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("events:check_in", args=[event.pk]),
            {"token": token},
        )
        self.assertRedirects(
            response,
            reverse("events:participants", args=[event.pk]),
        )
        registration.refresh_from_db()
        self.assertIsNotNone(registration.attended_at)

        expired_registration = EventRegistration.objects.create(
            event=event,
            student=self.second_student,
        )
        expired_token = expired_registration.issue_attendance_token()
        expired_registration.attendance_token_created_at = (
            timezone.now() - timedelta(hours=25)
        )
        expired_registration.save(update_fields=["attendance_token_created_at"])
        response = self.client.post(
            reverse("events:check_in", args=[event.pk]),
            {"token": expired_token},
        )
        self.assertRedirects(
            response,
            reverse("events:participants", args=[event.pk]),
        )
        expired_registration.refresh_from_db()
        self.assertIsNone(expired_registration.attended_at)

    def test_event_cancellation_and_update_notify_registrants(self):
        event = self._create_event()
        EventRegistration.objects.create(event=event, student=self.student)
        self.client.force_login(self.club_account)
        response = self.client.post(
            reverse("events:edit", args=[event.pk]),
            {
                "title": event.title,
                "description": event.description,
                "category": event.category,
                "location": "New Hall",
                "organizer": event.organizer,
                "start_at": event.start_at.strftime("%Y-%m-%dT%H:%M"),
                "end_at": event.end_at.strftime("%Y-%m-%dT%H:%M"),
                "registration_deadline": event.registration_deadline.strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "capacity": event.capacity,
                "visibility": event.visibility,
            },
        )
        self.assertRedirects(response, reverse("events:manage"))
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student,
                notification_type=Notification.Type.EVENT_UPDATED,
            ).exists()
        )

        self.client.post(reverse("events:cancel", args=[event.pk]))
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.student,
                notification_type=Notification.Type.EVENT_CANCELLED,
            ).exists()
        )

    def test_event_reminders_are_idempotent(self):
        start = timezone.now() + timedelta(hours=2)
        event = self._create_event(
            start_at=start,
            end_at=start + timedelta(hours=1),
        )
        EventRegistration.objects.create(event=event, student=self.student)

        self.assertEqual(notify_upcoming_event_reminders(), 1)
        self.assertEqual(notify_upcoming_event_reminders(), 0)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.student,
                notification_type=Notification.Type.EVENT_REMINDER,
            ).count(),
            1,
        )
